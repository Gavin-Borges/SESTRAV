"""
SESTRAV Offline Model Training Script

Trains RandomForest and XGBoost classifiers on cleaned IEDB immunogenicity data.
Produces serialized .joblib models for use in the production scoring pipeline.

Feature modes (--feature-mode; the list is RECOGNIZED_FEATURE_MODES):
  10        binding-only, no physicochemistry: the converse ablation of 21
  21        default, legacy: 21 sequence-only features (p4-p8 physicochemical
            + peptide_length); binding_score is excluded because IEDB exports
            lack allele info
  30        20 physicochemical features + 10 per-allele MHCflurry binding scores
  31        canonical
  33        31 + antigen-processing scores (MOCK scores, not real NetChop/TAPreg
            output - see docs/claims_register.md D18)
  35        33 + self-similarity
  50        expanded
  51        50 + per-allele TCR contact weights (55 columns)
  166       see train_models' feature-selection chain
  30_esm    see train_models' feature-selection chain
  30_graph  see train_models' feature-selection chain

What each mode needs besides --data is stated once, in the help of the input
flags (--binding-matrix, --antigen-processing-cache, --self-similarity-cache).

Evaluation cross-validates on the full training pool (--cv-folds, 5 by default)
for metric estimates, with the folds grouped by peptide unless --cv-group-by
none is passed, or Leave-One-Protein-Out with --lopo. It then retrains on the
full pool for the final serialized model.

--model-dir is required and existing artifacts there are never replaced unless
--allow-overwrite is given, so a run cannot silently rewrite published metrics.

Usage:
    python -m src.train_classifier --data immunogenicity_dataset.csv \\
        --model-dir models/scratch/mode21
    python -m src.train_classifier --data immunogenicity_dataset.csv \\
        --model-dir models/scratch/mode30 \\
        --feature-mode 30 --binding-matrix models/peptide_binding_matrix.csv
"""

import os
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from src.artifact_guard import guard_planned_paths
from src.ml_utils import MultiStratifiedKFold, PeptideGroupedKFold, pin_serial_scoring
from joblib import dump

from src.artifact_integrity import (
    MODEL_CHECKSUM_MANIFEST,
    binding_matrix_provenance_fields,
    sha256_file,
    update_checksum_manifest,
    write_provenance_sidecar,
)
from src.provenance_paths import relative_source
from src.features import (
    compute_features,
    FEATURE_COLUMNS,
    TRAIN_FEATURE_COLUMNS,
    FEATURE_COLUMNS_10,
    FEATURE_COLUMNS_30,
    FEATURE_COLUMNS_31,
    FEATURE_COLUMNS_33,
    FEATURE_COLUMNS_35,
    BINDING_ALLELE_COLUMNS,
    PHYSICO_COLUMNS,
    FEATURE_COLUMNS_ALLELE,
    HLA_PSEUDO_COLS,
    FEATURE_COLUMNS_50,
    EXPANDED_PHYSICO_COLUMNS,
    FEATURE_COLUMNS_51,
    ALLELE_CONTACT_WEIGHTS,
    POPULATION_AVG_CONTACT_WEIGHTS,
    CONTACT_WEIGHT_COLUMNS,
    compute_sample_weights,
    get_esm_cls_token,
    get_cb_cb_edges,
    compute_wl_features,
    FEATURE_COLUMNS_30_ESM,
    FEATURE_COLUMNS_30_GRAPH,
    load_antigen_processing_cache,
    load_self_similarity_cache,
    antigen_processing_cache_medians,
    ANTIGEN_PROCESSING_COLUMNS,
)
from src.evaluate_metrics import evaluate
from src.iedb_data_loader import GOLD_STANDARD_EPITOPES
from src.subgroup_eval import evaluate_subgroups, pick_operating_threshold

# The feature modes train_models dispatches on. Every entry except 21 has its
# own branch in train_models' feature-selection chain; 21 is the chain's final
# else. Kept in the same order as main()'s --feature-mode choices list, which
# stays a literal because tests/test_train_classifier.py reads it out of the
# AST; the two are tied together by
# test_recognized_feature_modes_matches_the_module_cli_choices.
RECOGNIZED_FEATURE_MODES: tuple[int | str, ...] = (
    10,
    21,
    30,
    31,
    33,
    35,
    50,
    51,
    166,
    "30_esm",
    "30_graph",
)


def _xgb_classifier_cls() -> type:
    """Return the XGBClassifier class, importing xgboost at the point of use.

    Deferred rather than imported at module scope so that importing this module
    does not require xgboost to be installed. This module is also the home of
    the prepare_features_* builders, planned_artifact_paths and
    training_provenance_fields, which the read-only verifiers and the results
    guards reach without fitting anything, and 22 non-test modules import it.
    A module-scope ``from xgboost import XGBClassifier`` therefore made the
    whole module unimportable wherever the package is absent: measured on an
    environment without it, 20 of pytest's 56 collection errors traced to that
    one line, and pytest reported "Interrupted: 56 errors during collection"
    and ran nothing at all.

    This does NOT make xgboost optional to training. It stays a declared core
    dependency (``xgboost>=2.0.0`` in pyproject.toml) because the production
    model is an RF/XGB ensemble, and the only two callers of this function are
    both on the training path: a run that reaches them without the package is
    refused here, by name and with the install route, instead of dying at
    import time before argparse has validated a single argument.
    """
    try:
        from xgboost import XGBClassifier
    except ImportError as exc:
        raise ImportError(
            "xgboost is required to train the XGBoost half of the RF/XGB "
            "ensemble and is not installed. It is a declared core dependency "
            "(xgboost>=2.0.0 in pyproject.toml, pinned in requirements.txt); "
            "install it with: pip install --no-deps --require-hashes -r "
            "requirements.txt. The rest of this module (the prepare_features_* "
            "builders, planned_artifact_paths, training_provenance_fields) "
            "needs no XGBoost and is unaffected."
        ) from exc
    return XGBClassifier


def prepare_features(df, include_binding=False, binding_col="binding_score"):
    """Compute feature matrix for all peptides in the DataFrame.

    When include_binding is False (training mode), returns 21 features
    (excluding binding_score).  When True (inference mode), returns all 22.
    """
    feature_records = []
    for _, row in df.iterrows():
        peptide = row["peptide"]
        binding = 0.0
        if include_binding:
            binding = row.get(binding_col, 0.0)
            if pd.isna(binding):
                binding = 0.0
        feats = compute_features(peptide, binding_score=binding)
        feature_records.append(feats)
    cols = FEATURE_COLUMNS if include_binding else TRAIN_FEATURE_COLUMNS
    return pd.DataFrame(feature_records)[cols]


BINDING_COVERAGE_FLOOR_ENV = "SESTRAV_MIN_BINDING_COVERAGE"


class BindingCoverageBelowFloor(RuntimeError):
    """A binding matrix reached less of the corpus than this run was willing to accept."""


def _resolve_binding_coverage_floor(explicit=None):
    """Return the coverage floor for this run as a fraction, or None to only report.

    Precedence is the explicit argument, then SESTRAV_MIN_BINDING_COVERAGE, then
    None. None is the DEFAULT and it preserves the report-only contract exactly:
    unset the variable and this module behaves as it did before the floor existed.

    That default is deliberate rather than timid. The comment on mode 166's
    all-zero path records that whether a coverage shortfall should raise "is an
    owner policy call", and this does not overrule it - it supplies the mechanism
    and leaves the policy switch off until somebody sets it.

    Accepts a fraction in [0, 1]. A malformed or out-of-range value raises rather
    than silently disabling the floor, because a typo that turns a gate off while
    looking like it is on is the failure mode this whole contract exists to stop.
    """
    if explicit is not None:
        floor = float(explicit)
        source = "min_coverage argument"
    else:
        raw = os.environ.get(BINDING_COVERAGE_FLOOR_ENV)
        if raw is None or not raw.strip():
            return None
        try:
            floor = float(raw)
        except ValueError:
            raise ValueError(
                f"{BINDING_COVERAGE_FLOOR_ENV}={raw!r} is not a number. Give a "
                "fraction in [0, 1], for example 0.80, or unset it to report "
                "coverage without enforcing a floor."
            ) from None
        source = BINDING_COVERAGE_FLOOR_ENV

    if not 0.0 <= floor <= 1.0:
        raise ValueError(
            f"{source} is {floor!r}, outside [0, 1]. The floor is a FRACTION of "
            "rows the binding matrix must reach, not a percentage: 0.80, not 80."
        )
    return floor


def _report_binding_coverage(peptides, binding_lookup, binding_matrix_path, min_coverage=None):
    """Report how much of the joined corpus the binding matrix actually reaches.

    A peptide absent from the matrix is zero-filled rather than dropped or raised
    on. That keeps row alignment, which is the right contract, but it makes an
    absent peptide indistinguishable from one that genuinely scored zero against
    all ten alleles. When matrix membership correlates with the label, those
    zeros become a label proxy that a model reads directly.

    That is not hypothetical. Measured on the v5 corpus, peptide_binding_matrix_v4
    reaches 8,725 of 35,555 rows, and those rows are 73.2% positive against 6.1%
    for the rest, because v4 predates the corpus's negative-class expansion and
    covers 0.79% of its tested_negative rows where v5 covers all of them. Holding
    everything else fixed, that swing is worth roughly +0.17 pooled AUC-PR.

    Reported unconditionally, and with print rather than the logging module,
    because silence was the defect: a run recorded the binding matrix it was
    GIVEN but nothing recorded how much of the corpus that matrix reached, so an
    artifact could name a matrix while its features told a different story.

    Reporting alone does not stop the run. Pass ``min_coverage``, or set
    SESTRAV_MIN_BINDING_COVERAGE, to turn the shortfall into a
    BindingCoverageBelowFloor instead of a line of output. Unset, the behaviour
    is unchanged.

    Measured 2026-09-18 against the tracked corpus's 35,597 ACTIVE rows, which is
    the population these figures belong to and is not interchangeable with the
    35,555-row OOF scoring pool the module docstring above quotes:
    peptide_binding_matrix_v5 covers 31,079 rows (87.31%) and
    peptide_binding_matrix_v4 covers 8,767 (24.63%). Any floor between those two
    separates the shipped matrix from the stale one; 0.80 leaves the shipped
    matrix about seven points of headroom. The floor VALUE is a policy choice and
    is deliberately not hardcoded here.
    """
    total = len(peptides)
    if total == 0:
        return 0
    covered = int(pd.Index(peptides).isin(binding_lookup.index).sum())
    missing = total - covered
    prefix = "Binding coverage" if missing == 0 else "WARNING: binding coverage"
    print(
        f"{prefix}: {covered}/{total} rows ({covered / total:.1%}) found in "
        f"{binding_matrix_path}; {missing} zero-filled across "
        f"{len(BINDING_ALLELE_COLUMNS)} allele columns"
    )
    floor = _resolve_binding_coverage_floor(min_coverage)
    fraction = covered / total
    if floor is not None and fraction < floor:
        raise BindingCoverageBelowFloor(
            f"Binding coverage {covered}/{total} ({fraction:.2%}) from "
            f"{binding_matrix_path} is below the required floor of {floor:.2%}. "
            f"{missing} rows would train on an all-zero binding vector, which is "
            "indistinguishable from a peptide that genuinely scored zero against "
            "every allele, so a shortfall this large makes matrix membership a "
            "label proxy rather than a feature. Point --binding-matrix at a matrix "
            "built from this corpus, or lower "
            f"{BINDING_COVERAGE_FLOOR_ENV} deliberately and record why."
        )
    return missing


def prepare_features_30(df, binding_matrix_path):
    """Build the 30-feature matrix by joining physico features with per-allele binding.

    Returns a DataFrame with columns matching FEATURE_COLUMNS_30.
    """
    binding_df = pd.read_csv(binding_matrix_path)
    bind_cols_present = [c for c in BINDING_ALLELE_COLUMNS if c in binding_df.columns]
    if len(bind_cols_present) < 10:
        raise ValueError(
            f"Binding matrix has only {len(bind_cols_present)}/10 expected allele columns"
        )
    binding_lookup = binding_df.set_index("peptide")[bind_cols_present]

    physico_records = []
    for _, row in df.iterrows():
        feats = compute_features(row["peptide"], binding_score=0.0)
        physico_records.append(feats)
    physico_df = pd.DataFrame(physico_records)[PHYSICO_COLUMNS]

    peptides = df["peptide"].values
    _report_binding_coverage(peptides, binding_lookup, binding_matrix_path)
    bind_rows = []
    for pep in peptides:
        if pep in binding_lookup.index:
            bind_rows.append(binding_lookup.loc[pep].values)
        else:
            bind_rows.append(np.zeros(10))
    bind_df = pd.DataFrame(bind_rows, columns=BINDING_ALLELE_COLUMNS)

    return pd.concat([physico_df.reset_index(drop=True), bind_df.reset_index(drop=True)], axis=1)[
        FEATURE_COLUMNS_30
    ]


def prepare_features_10(df, binding_matrix_path):
    """Build the 10-feature binding-only matrix: the converse ablation of mode 21.

    No physicochemistry, no peptide_length - just the 10 per-allele MHCflurry
    presentation scores, joined the same way prepare_features_30 joins them.
    Returns a DataFrame with columns matching FEATURE_COLUMNS_10.
    """
    binding_df = pd.read_csv(binding_matrix_path)
    bind_cols_present = [c for c in BINDING_ALLELE_COLUMNS if c in binding_df.columns]
    if len(bind_cols_present) < 10:
        raise ValueError(
            f"Binding matrix has only {len(bind_cols_present)}/10 expected allele columns"
        )
    binding_lookup = binding_df.set_index("peptide")[bind_cols_present]

    peptides = df["peptide"].values
    _report_binding_coverage(peptides, binding_lookup, binding_matrix_path)
    bind_rows = []
    for pep in peptides:
        if pep in binding_lookup.index:
            bind_rows.append(binding_lookup.loc[pep].values)
        else:
            bind_rows.append(np.zeros(10))
    bind_df = pd.DataFrame(bind_rows, columns=BINDING_ALLELE_COLUMNS)

    return bind_df.reset_index(drop=True)[FEATURE_COLUMNS_10]


def prepare_features_31(df, binding_matrix_path):
    """Build the 31-feature canonical matrix: 30-feature baseline + peptide_length."""
    base_30 = prepare_features_30(df, binding_matrix_path)
    lengths = df["peptide"].str.len().values
    length_df = pd.DataFrame({"peptide_length": lengths}).reset_index(drop=True)
    return pd.concat([base_30.reset_index(drop=True), length_df], axis=1)[FEATURE_COLUMNS_31]


def prepare_features_33(df, binding_matrix_path, cache_path, *, impute=True):
    """Build the 33-feature extended matrix: 31-feature canonical + netchop_score + tap_score.

    WARNING: netchop_score / tap_score come from a MOCK generator, not real
    NetChop 3.1 / TAPreg output, and are not reproducible
    (docs/claims_register.md D18). mode_31 is the canonical production track.

    impute=True (default) matches every pre-Phase-0 caller: missing peptides
    are median-imputed from the whole cache. Cross-validation callers pass
    impute=False and fit the median inside each fold on training rows only
    (docs/claims_register.md D15) - see _cross_validate's fold_impute_columns.
    """
    base_31 = prepare_features_31(df, binding_matrix_path)
    df_with_scores = load_antigen_processing_cache(
        cache_path, df.reset_index(drop=True), impute=impute
    )
    proc_df = df_with_scores[["netchop_score", "tap_score"]].reset_index(drop=True)
    return pd.concat([base_31.reset_index(drop=True), proc_df], axis=1)[FEATURE_COLUMNS_33]


def prepare_features_35(df, binding_matrix_path, ap_cache_path, sim_cache_path, *, impute=True):
    """Build the 35-feature tolerance-aware matrix: 33-feature extended + self-similarity.

    Adds two columns from the human-proteome k-mer lookup cache:
      self_similarity_max_identity  - float [0, 1]; 1.0 = exact match
      self_similarity_exact_match   - float 0/1 (cast from bool for homogeneous dtype)

    Self-peptide matches indicate central-tolerance targets (thymic deletion),
    the mechanistic basis for non-immunogenicity in hard decoys.

    impute is forwarded to prepare_features_33's antigen-processing join; the
    self-similarity join always fills missing peptides with a constant 0.0
    (fold-independent, so it needs no in-fold variant).
    """
    base_33 = prepare_features_33(df, binding_matrix_path, ap_cache_path, impute=impute)
    df_with_sim = load_self_similarity_cache(sim_cache_path, df.reset_index(drop=True))
    sim_df = df_with_sim[
        ["self_similarity_max_identity", "self_similarity_exact_match"]
    ].reset_index(drop=True)
    return pd.concat([base_33.reset_index(drop=True), sim_df], axis=1)[FEATURE_COLUMNS_35]


def prepare_features_30_esm(df, binding_matrix_path):
    """Build the 350-feature matrix by combining 30-feature baseline with ESM CLS tokens."""
    base_30 = prepare_features_30(df, binding_matrix_path)
    esm_rows = []
    for pep in df["peptide"].values:
        esm_rows.append(get_esm_cls_token(pep))
    esm_df = pd.DataFrame(esm_rows, columns=[f"esm_{i}" for i in range(320)])
    return pd.concat([base_30.reset_index(drop=True), esm_df.reset_index(drop=True)], axis=1)[
        FEATURE_COLUMNS_30_ESM
    ]


def prepare_features_30_graph(df, binding_matrix_path):
    """Build the 62-feature matrix by combining 30-feature baseline with WL graph descriptors."""
    base_30 = prepare_features_30(df, binding_matrix_path)
    graph_rows = []
    for pep in df["peptide"].values:
        edges = get_cb_cb_edges(len(pep))
        graph_rows.append(compute_wl_features(pep, edges))
    graph_df = pd.DataFrame(graph_rows, columns=[f"graph_wl_{i}" for i in range(32)])
    return pd.concat([base_30.reset_index(drop=True), graph_df.reset_index(drop=True)], axis=1)[
        FEATURE_COLUMNS_30_GRAPH
    ]


def prepare_features_50(df, binding_matrix_path):
    """Build the 50-feature expanded matrix."""
    binding_df = pd.read_csv(binding_matrix_path)
    bind_cols_present = [c for c in BINDING_ALLELE_COLUMNS if c in binding_df.columns]
    if len(bind_cols_present) < 10:
        raise ValueError(
            f"Binding matrix has only {len(bind_cols_present)}/10 expected allele columns"
        )
    binding_lookup = binding_df.set_index("peptide")[bind_cols_present]

    physico_records = []
    for _, row in df.iterrows():
        feats = compute_features(row["peptide"], binding_score=0.0)
        physico_records.append(feats)
    physico_df = pd.DataFrame(physico_records)[EXPANDED_PHYSICO_COLUMNS]

    peptides = df["peptide"].values
    _report_binding_coverage(peptides, binding_lookup, binding_matrix_path)
    bind_rows = []
    for pep in peptides:
        if pep in binding_lookup.index:
            bind_rows.append(binding_lookup.loc[pep].values)
        else:
            bind_rows.append(np.zeros(10))
    bind_df = pd.DataFrame(bind_rows, columns=BINDING_ALLELE_COLUMNS)

    return pd.concat([physico_df.reset_index(drop=True), bind_df.reset_index(drop=True)], axis=1)[
        FEATURE_COLUMNS_50
    ]


def _report_contact_weight_coverage(alleles, allele_col, column_present):
    """Report how many rows matched a real per-allele TCR contact-weight panel.

    A row whose allele is absent from ALLELE_CONTACT_WEIGHTS receives
    POPULATION_AVG_CONTACT_WEIGHTS. That fallback is deliberate, documented and
    UNCHANGED here. What was missing is any record of how many rows took it. The
    substituted values sit in the same scale as measured ones, so a fallback row
    is indistinguishable from a row whose allele genuinely is average, and
    nothing in a run's output said how far the panel reached.

    That matters more here than the name "fallback" suggests: the table carries
    ten alleles, so on a corpus with hundreds of distinct alleles this is the
    MAJORITY path rather than an edge case.

    print rather than the logging module, matching the binding-coverage report in
    this file: nothing configures logging here, so a logger call would be
    swallowed and a diagnostic a missing basicConfig can swallow is not a
    diagnostic. No threshold is imposed and nothing raises; what coverage is
    acceptable is an owner policy question. This makes the fact observable.
    """
    total = len(alleles)
    if total == 0:
        return 0
    fallback = sum(1 for allele in alleles if allele not in ALLELE_CONTACT_WEIGHTS)
    matched = total - fallback
    prefix = "Contact-weight coverage" if fallback == 0 else "WARNING: contact-weight coverage"
    detail = "" if column_present else f"; column '{allele_col}' is ABSENT from the frame"
    print(
        f"{prefix}: {matched}/{total} rows ({matched / total:.1%}) matched an allele in "
        f"ALLELE_CONTACT_WEIGHTS ({len(ALLELE_CONTACT_WEIGHTS)} alleles); {fallback} fell "
        f"back to POPULATION_AVG_CONTACT_WEIGHTS{detail}"
    )
    return fallback


def prepare_features_51(df, binding_matrix_path, allele_col="hla_allele"):
    """Build the 55-feature matrix: mode-50 expanded + per-allele TCR contact weights.

    Contact weights at positions p4-p8 are looked up from ALLELE_CONTACT_WEIGHTS
    using the allele in allele_col. Rows with missing or unrecognized alleles
    receive POPULATION_AVG_CONTACT_WEIGHTS (backward-compatible fallback).
    """
    base_50 = prepare_features_50(df, binding_matrix_path)

    column_present = allele_col in df.columns
    alleles = df[allele_col].values if column_present else [None] * len(df)
    _report_contact_weight_coverage(alleles, allele_col, column_present)
    weight_records = []
    for allele in alleles:
        weights = ALLELE_CONTACT_WEIGHTS.get(allele, POPULATION_AVG_CONTACT_WEIGHTS)
        weight_records.append(dict(zip(CONTACT_WEIGHT_COLUMNS, weights)))
    weight_df = pd.DataFrame(weight_records)

    return pd.concat([base_50.reset_index(drop=True), weight_df.reset_index(drop=True)], axis=1)[
        FEATURE_COLUMNS_51
    ]


def prepare_features_166(df, binding_matrix_path):
    """Build the 166-feature allele-aware matrix.

    Combines:
    - 20 physicochemical features (p4-p8 positions)
    - 10 per-allele MHCflurry binding scores
    - 136 HLA pocket pseudo-sequence features (pre-computed in the allele-aware CSV)

    The HLA pseudo-sequence columns (hla_p1_hydrophobicity ... hla_p34_charge)
    are expected to already be present in `df` (written by extract_allele_aware_data.py).
    The binding scores are looked up from the binding_matrix_path by peptide.

    Returns a DataFrame with columns matching FEATURE_COLUMNS_ALLELE (166 cols).
    """
    # Check pseudo-sequence columns are present
    missing_pseudo = [c for c in HLA_PSEUDO_COLS if c not in df.columns]
    if missing_pseudo:
        raise ValueError(
            f"Allele-aware dataset is missing {len(missing_pseudo)} HLA pseudo-sequence columns "
            f"(e.g. {missing_pseudo[0]}). Re-run scripts/extract_allele_aware_data.py."
        )

    # 20 physico features
    physico_records = []
    for _, row in df.iterrows():
        feats = compute_features(row["peptide"], binding_score=0.0)
        physico_records.append(feats)
    physico_df = pd.DataFrame(physico_records)[PHYSICO_COLUMNS]

    # 10 binding scores from matrix
    binding_df = pd.read_csv(binding_matrix_path)
    bind_cols_present = [c for c in BINDING_ALLELE_COLUMNS if c in binding_df.columns]
    if bind_cols_present:
        binding_lookup = binding_df.set_index("peptide")[bind_cols_present]
        peptides = df["peptide"].values
        _report_binding_coverage(peptides, binding_lookup, binding_matrix_path)
        bind_rows = []
        for pep in peptides:
            if pep in binding_lookup.index:
                bind_rows.append(binding_lookup.loc[pep].values)
            else:
                bind_rows.append(np.zeros(len(bind_cols_present)))
        bind_df_out = pd.DataFrame(bind_rows, columns=BINDING_ALLELE_COLUMNS)
    else:
        # Unlike modes 10, 30 and 50, which raise below ten allele columns, mode
        # 166 substitutes an all-zero block for the WHOLE corpus. That contract is
        # pinned by tests/test_train_classifier.py and is left unchanged here:
        # whether it should raise instead is an owner policy call, and this work
        # is about silence, not behaviour. What changes is that it now says so.
        # An all-zero block from a matrix with no allele columns at all is
        # indistinguishable from a corpus that genuinely scores zero everywhere.
        print(
            f"WARNING: binding coverage: 0/{len(df)} rows (0.0%) found in "
            f"{binding_matrix_path}; it carries NONE of the "
            f"{len(BINDING_ALLELE_COLUMNS)} expected allele columns, so every "
            f"binding feature is zero-filled"
        )
        bind_df_out = pd.DataFrame(np.zeros((len(df), 10)), columns=BINDING_ALLELE_COLUMNS)

    # 136 HLA pseudo-sequence features (already in df)
    pseudo_df = df[HLA_PSEUDO_COLS].reset_index(drop=True)

    return pd.concat(
        [
            physico_df.reset_index(drop=True),
            bind_df_out.reset_index(drop=True),
            pseudo_df,
        ],
        axis=1,
    )[FEATURE_COLUMNS_ALLELE]


def load_all_proteins():
    """Parse panel8/panel4/panel1 proteome FASTAs and full UniProt FASTAs to get protein name -> sequence mapping.

    THIS LIST IS A SECOND SOURCE OF TRUTH AND IT ONCE DIVERGED (D20).
    config.yaml's `proteome_files` map registers 8 of these files
    independently, and this hardcoded list drifted out of step with it:
    through 2026-08-12 it named only the 4 EBV/HPV files, so peptides from the
    other target viruses could never resolve to a real parent protein no
    matter what config.yaml said. It is NOT the case that those proteomes were
    unused elsewhere - config.yaml registered them and src/naming.py carried
    their canonical IDs, which is why the gap survived review. The
    config -> loader direction is pinned mechanically by
    tests/test_train_classifier.py::test_config_proteomes_are_all_loaded (only
    that direction: extra files here are legal, so the gate is deliberately not
    a two-way sync);
    config.yaml is deliberately NOT read directly here, because it is not a
    superset - DENV2_NGC_panel1.fasta and both *_uniprot_reviewed.fasta files
    are absent from it, so sourcing this list from config alone would silently
    drop 3 of the 11 files.

    Scope of the pre-fix defect, stated precisely: it affects 12,339 of 35,597
    active rows (34.7%) belonging to the 7 newly-covered viruses, of which
    7,139 (57.9%) now resolve, PLUS 8 rows in two viruses this list still does
    not cover (YFV 4, ZIKV 4) that now resolve to DENV's POLG_DEN27 by
    cross-species homology - see the mis-attribution note below. It is NOT the
    explanation for the 97.9% SYNTH_ rate in the shipped
    models/rf_oof_predictions_mode31.csv: 21,432 of those rows are
    Orthopoxvirus vaccinia, which has no proteome FASTA in this repository at
    all, so 77.7% of active rows still resolve to SYNTH_ after this fix.

    The human proteome (data/proteomes/human_uniprot_UP000005640.fasta) is
    deliberately NOT included, for two reasons, in this order.
    (1) COST: the consuming scan - in train_models, not in this function - is
    O(rows x proteins) and iterates every ROW rather than every unique peptide,
    with no memoisation, so adding a file of 20,416 sequences to this list's 103
    dominates the runtime. An earlier version of this docstring called that
    "impractically slow"; that was an unmeasured assertion and is retracted. No
    figure is substituted, because no recorded measurement exists to cite -
    treat the cost as unquantified, and reason (2) as the sufficient one.
    (2) IT WOULD DO ACTIVE HARM, not merely add weight. An earlier version of
    this docstring claimed "every row it could serve is a Self row", which is
    FALSE and is retracted: no Self row reaches the scan (all 8,811 are dropped
    by _filter_quarantined() at the top of train_models, before this function is
    called), but 109 active rows across 35 distinct peptides DO carry a peptide
    present in the human proteome - 103 Orthopoxvirus vaccinia, 2 DENV, 2 EBV,
    1 Human betaherpesvirus 6B, 1 SARS-CoV-2. Those 103 vaccinia rows correctly
    fall to SYNTH_ today; wiring in the human proteome would hand them a human
    parent protein by substring homology, which is the same mis-attribution
    channel documented below. So the exclusion is a correctness decision, not
    just a performance one.

    SECOND LATENT HAZARD IN THIS LIST, disclosed because the sync gate does not
    cover it: these 11 files hold 107 FASTA records but this function returns
    103 keys, because `proteins[name] = ...` below silently overwrites on
    duplicate protein names. Four HPV16 entries (VE2/VE5/VE6/VE7_HPV16) appear
    in both HPV16_18_panel8.fasta and HPV16_uniprot_reviewed.fasta, and the
    later file in this list wins. No stated figure is wrong - the code uses
    len(dict) - but a future *_uniprot_reviewed.fasta added here could shadow a
    panel entry with no warning. Order in this list is therefore semantic, not
    cosmetic.

    KNOWN LIMITATION OF THIS MAPPER, disclosed rather than left to be found:
    the scan is virus-agnostic - it takes the first sequence containing the
    peptide, with no check that the protein belongs to the row's own virus. On
    the active corpus that mis-attributes 9 rows (8 distinct peptides): YFV and
    ZIKV to DENV's POLG_DEN27 (genuine flavivirus homology) and one IAV row to
    HIV-1 NEF_HV1H2 (an exact 10-mer match, PLTFGWCYKL - too long to be
    coincidence, most likely a mislabelled source row; no cause is asserted).
    """
    fasta_files = [
        "data/proteomes/EBV_B95_8_panel8.fasta",
        "data/proteomes/HPV16_18_panel8.fasta",
        "data/proteomes/EBV_B95_8_uniprot_reviewed.fasta",
        "data/proteomes/HPV16_uniprot_reviewed.fasta",
        "data/proteomes/CMV_AD169_panel4.fasta",
        "data/proteomes/DENV2_NGC_panel1.fasta",
        "data/proteomes/HBV_ayw_panel4.fasta",
        "data/proteomes/HCV_1a_panel4.fasta",
        "data/proteomes/HIV1_HXB2_panel4.fasta",
        "data/proteomes/IAV_PR8_panel4.fasta",
        "data/proteomes/SARSCOV2_wuhan1_panel4.fasta",
    ]
    proteins = {}
    for fpath in fasta_files:
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8") as f:
                header = None
                seq_parts = []
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith(">"):
                        if header is not None:
                            name = _get_protein_name_from_header(header)
                            proteins[name] = "".join(seq_parts).upper()
                        header = line[1:]
                        seq_parts = []
                    else:
                        seq_parts.append(line.upper())
                if header is not None:
                    name = _get_protein_name_from_header(header)
                    proteins[name] = "".join(seq_parts).upper()
    return proteins


def _get_protein_name_from_header(header: str) -> str:
    """Extract clean protein identifier from fasta header."""
    parts = header.split()
    if not parts:
        return ""
    first_token = parts[0]
    if first_token.startswith("sp|"):
        return first_token.split("|")[-1]
    return first_token


def _cross_validate(
    X,
    y,
    metadata,
    model_cls,
    model_kwargs,
    n_splits=5,
    random_state=42,
    subgroup_columns=None,
    min_group_size=15,
    sample_weights=None,
    use_lopo=False,
    *,
    cv_group_by=None,
    fold_impute_columns=None,
):
    """Run stratified k-fold or Leave-One-Protein-Out (LOPO) CV and return metrics.

    cv_group_by selects the composite-stratified splitter:
      - None (default): MultiStratifiedKFold. NOT peptide-grouped - rows
        sharing a peptide can land on both sides of a fold boundary
        (docs/claims_register.md D15). Reproduces pre-Phase-0 numbers.
      - "peptide": PeptideGroupedKFold. Every row for a given peptide lands
        in exactly one fold. Use this for any certified generalization
        estimate.
    A string rather than a bool so a future rung (e.g. "protein") needs no
    second flag, and so the choice is recorded verbatim wherever it is logged.

    fold_impute_columns, if given, names columns in X that may carry NaN
    (feature modes 33/35's antigen-processing scores) and should be median-
    imputed from each fold's TRAINING rows only, rather than from a
    whole-pool statistic computed before CV even starts - the latter leaks
    the held-out fold's peptides into the training features
    (docs/claims_register.md D15). None (default) is a no-op: for every
    caller and feature mode that has no NaN to fill, the fold loop below is
    unchanged.
    """
    if use_lopo and cv_group_by:
        raise ValueError(
            f"use_lopo=True and cv_group_by={cv_group_by!r} select different "
            "splitters; pass exactly one."
        )
    if use_lopo:
        from sklearn.model_selection import LeaveOneGroupOut

        logo = LeaveOneGroupOut()
        groups = metadata["protein"].values
        splits = list(logo.split(X, y, groups=groups))
        print(f"  LOPO CV: detected {len(np.unique(groups))} unique groups -> {len(splits)} folds")
    else:
        if cv_group_by is None:
            splitter = MultiStratifiedKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
        elif cv_group_by == "peptide":
            if "peptide" not in metadata.columns:
                raise ValueError("cv_group_by='peptide' requires a 'peptide' column in metadata.")
            splitter = PeptideGroupedKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
        else:
            raise ValueError(f"Unsupported cv_group_by={cv_group_by!r}; expected None or 'peptide'.")

        splits = list(
            splitter.split(
                X,
                y,
                negative_origin=metadata["negative_origin"]
                if "negative_origin" in metadata.columns
                else None,
                hla_alleles=metadata["hla_allele"] if "hla_allele" in metadata.columns else None,
                peptides=metadata["peptide"] if "peptide" in metadata.columns else None,
            )
        )
        components = getattr(splitter, "stratification_components_", None)
        if components is not None:
            print(
                f"  {type(splitter).__name__}: {len(splits)} folds, "
                f"stratified on {'|'.join(components)}"
                + (
                    ", grouped by peptide"
                    if cv_group_by == "peptide"
                    else ", UNGROUPED (peptide leakage: docs/claims_register.md D15)"
                )
            )

    fold_metrics = []
    subgroup_rows = []
    oof_rows = []
    for fold_idx, (train_idx, val_idx) in enumerate(splits, 1):
        X_tr, X_val = X.iloc[train_idx], X.iloc[val_idx]
        y_tr, y_val = y[train_idx], y[val_idx]

        if fold_impute_columns:
            # Fit the imputation statistic on this fold's TRAINING rows only,
            # then apply it to both sides. A statistic computed over all rows
            # (as load_antigen_processing_cache's default impute=True does)
            # puts the held-out fold's peptides into the training features.
            # Series.median() skips NaN, so this is the train-rows-only
            # median; DataFrame.fillna(dict) touches only the named columns.
            medians = {col: float(X_tr[col].median()) for col in fold_impute_columns}
            X_tr = X_tr.fillna(medians)
            X_val = X_val.fillna(medians)

        # Sample weights for this fold's training split (if provided)
        sw_tr = None
        if sample_weights is not None:
            sw_tr = sample_weights[train_idx]

        model = model_cls(**model_kwargs)
        model.fit(X_tr, y_tr, sample_weight=sw_tr)
        pin_serial_scoring(model)
        scores = model.predict_proba(X_val)[:, 1]
        m = evaluate(y_val, scores)
        fold_metrics.append(m)
        fold_meta = metadata.iloc[val_idx].copy().reset_index(drop=True)
        fold_meta["label"] = y_val
        fold_meta["score"] = scores
        fold_meta["fold"] = fold_idx
        oof_rows.append(fold_meta)

        for row in evaluate_subgroups(
            fold_meta,
            score_col="score",
            label_col="label",
            group_columns=subgroup_columns,
            min_group_size=min_group_size,
        ):
            subgroup_rows.append(
                {
                    "fold": fold_idx,
                    **row,
                }
            )
        print(
            f"    Fold {fold_idx}: AUC-ROC={m['auc_roc']:.4f}  "
            f"AUC-PR={m['auc_pr']:.4f}  "
            f"ISSR@10={m['issr_10']:.4f}  "
            f"ISSR@25={m['issr_25']:.4f}"
        )

    avg = {}
    std = {}
    for key in fold_metrics[0]:
        vals = [fm[key] for fm in fold_metrics]
        avg[key] = float(np.nanmean(vals))
        std[key] = float(np.nanstd(vals))
    subgroup_df = pd.DataFrame(subgroup_rows)
    oof_df = pd.concat(oof_rows, ignore_index=True) if oof_rows else pd.DataFrame()
    return avg, std, subgroup_df, oof_df


VACCINIA_VIRUS = "Orthopoxvirus vaccinia"


def _excluded_bloc_cv_metrics(
    oof_df: pd.DataFrame, exclude_virus: str = VACCINIA_VIRUS
) -> tuple[dict, dict]:
    """Per-fold metrics recomputed with one virus bloc dropped from each validation fold.

    This is an EVALUATION-SCOPE re-slice of the folds the production model
    was already scored on, not a refit on a corpus without that bloc. The two
    differ materially: on v5 the Orthopoxvirus vaccinia bloc is 77.8% of
    active negatives. Dropping it RAISES AUC-PR partly mechanically (the
    validation base rate goes from 0.226 to 0.568) and LOWERS AUC-ROC,
    because those negatives leave the negative set and, on average across
    folds, the model ranked them below positives more often than it ranked
    the negatives that remain - AUC-ROC is prevalence-invariant, so the base
    rate does not explain that fall.
    Those rows are NOT decoys, as this docstring called them until 2026-08-10:
    all 21,432 are genuine IEDB assay-confirmed negatives (database_source =
    IEDB), so the honest description is "out-of-panel". See claims_register D19.
    The corpus-refit
    counterpart (retrain without the bloc entirely) lives in
    results/cv_leakage_audit.csv under config peptide_grouped_splitter_no_vaccinia
    - do not conflate the two under one label (docs/claims_register.md D15).
    """
    if oof_df.empty or "virus" not in oof_df.columns:
        return {}, {}
    kept = oof_df[oof_df["virus"] != exclude_virus]
    per_fold = [
        evaluate(grp["label"].to_numpy(), grp["score"].to_numpy())
        for _fold, grp in kept.groupby("fold", sort=True)
        if grp["label"].nunique() >= 2
    ]
    if not per_fold:
        return {}, {}
    keys = per_fold[0].keys()
    avg = {k: float(np.nanmean([f[k] for f in per_fold])) for k in keys}
    std = {k: float(np.nanstd([f[k] for f in per_fold])) for k in keys}
    return avg, std


def _filter_quarantined(df: pd.DataFrame) -> pd.DataFrame:
    """Drop rows where is_quarantined is True.

    If the column is absent (v4 dataset), returns df unchanged.
    NaN values are treated as False (row is kept).
    """
    if "is_quarantined" not in df.columns:
        return df
    n_before = len(df)
    out = df[~df["is_quarantined"].fillna(False).astype(bool)].copy()
    n_dropped = n_before - len(out)
    if n_dropped:
        print(
            f"  Quarantine filter: dropped {n_dropped} rows (is_quarantined=True), {len(out)} remain."
        )
    return out


def _artifact_stems(feature_mode: int | str) -> tuple[str, str]:
    """Return the (rf, xgb) filename stems written for a feature mode."""
    if feature_mode == 21:
        return "rf_21feature_legacy", "xgb_21feature_legacy"
    if feature_mode == 166:
        return "rf_166feature_allele_aware", "xgb_166feature_allele_aware"
    return f"rf_{feature_mode}feature_integrated", f"xgb_{feature_mode}feature_integrated"


def _input_provenance_pair(name: str, path: str | Path) -> dict[str, object]:
    """`{<name>_path, <name>_sha256}` for one input a training run reads.

    The shape is copied from `src.artifact_integrity.model_provenance_fields`
    and `binding_matrix_provenance_fields`: a path plus the file's own sha256,
    and `None` rather than an exception when the file is not present locally,
    matching how `check_provenance` treats a missing referenced artifact as a
    benign SKIP. Parameterized by `name` here only because a training run reads
    four inputs of this shape and the pair-shaped family in
    `src.artifact_integrity` names just one of them
    (`binding_matrix_provenance_fields`); its other member,
    `model_provenance_fields`, describes a model as a scorer's INPUT, which is
    the opposite end from a training run.

    The path is the resolved input recorded through
    `src.provenance_paths.relative_source`: a repo-relative path, or `external:`
    plus at most its file name, which is what an input outside the checkout
    gets. Those two helpers reduce a path
    with `src.artifact_integrity._relative_to_project_root` instead, which
    records a bare file name outside the checkout, so in one sidecar an outside
    training corpus reads `external:<name>` and an outside binding matrix
    `<name>`.
    """
    resolved = Path(path)
    return {
        f"{name}_path": relative_source(resolved.resolve()),
        f"{name}_sha256": sha256_file(resolved) if resolved.is_file() else None,
    }


def training_provenance_fields(
    data_path: str | Path,
    feature_mode: int | str,
    binding_matrix_path: str | Path | None = None,
    antigen_processing_cache_path: str | Path | None = None,
    self_similarity_cache_path: str | Path | None = None,
) -> dict[str, object]:
    """The inputs a `train_models` run's artifacts are a function of.

    Shaped for `write_provenance_sidecar`'s `extra` argument. Every artifact a
    run writes is a function of the SAME inputs, so one payload is recorded
    against all of them, the way `src/h2_tier_a_evaluation.py` records one
    `model_prov` against its three CSVs.

    Why the inputs and not only the artifact: `write_provenance_sidecar` already
    records the output's own sha256, which detects an artifact being overwritten
    but says nothing about what produced it. A model file is reproducible only
    from the corpus and the binding matrix it was fitted on, and the binding
    matrix is not a lesser input than the corpus - `prepare_features_30`
    substitutes `np.zeros(10)` for every peptide the matrix omits without
    raising, so a model is a function of the matrix's COVERAGE as much as of
    its values (see `binding_matrix_provenance_fields`).

    The two cache paths are recorded on the same footing because feature modes
    33 and 35 read them into the feature matrix; both are `None` for every other
    mode, and omitted from the payload rather than recorded as null, so a
    mode-31 sidecar does not carry fields that mode cannot have.

    No library versions are passed through `extra`. Whether this sidecar family
    records them is a property of `write_provenance_sidecar`, which every caller
    shares, and not of this one caller: adding a field type here alone would
    make the trainer's sidecars incomparable with every sidecar already written.
    If the family records them, the trainer's gain them with everyone else's.

    Stated that way on purpose. An earlier draft asserted that NO library
    versions are recorded "because none of the eight other modules that call
    `write_provenance_sidecar` records any", which is a claim about the shared
    writer dressed up as a claim about this function, and PR #539 makes it false
    by adding the field to that writer for every caller at once. The two touch
    different files, so nothing in git or CI can see the collision; the fix is
    to say only what this function decides, which is true in either merge order.
    """
    fields: dict[str, object] = {"feature_mode": feature_mode}
    fields.update(_input_provenance_pair("training_data", data_path))
    if binding_matrix_path:
        # The existing helper, not a local re-implementation: these two keys are
        # already read by other consumers of this sidecar family.
        fields.update(binding_matrix_provenance_fields(binding_matrix_path))
    if antigen_processing_cache_path:
        fields.update(
            _input_provenance_pair("antigen_processing_cache", antigen_processing_cache_path)
        )
    if self_similarity_cache_path:
        fields.update(
            _input_provenance_pair("self_similarity_cache", self_similarity_cache_path)
        )
    return fields


def planned_artifact_paths(model_dir: str, feature_mode: int | str) -> list[str]:
    """Every path a train_models run writes wholesale into model_dir.

    Excludes the checksum manifest, which is upserted rather than replaced.
    """
    rf_stem, xgb_stem = _artifact_stems(feature_mode)
    names = [
        f"{rf_stem}.joblib",
        f"{xgb_stem}.joblib",
        "training_results.csv",
        f"training_results_mode{feature_mode}.csv",
        "training_subgroup_metrics.csv",
        "feature_importances.csv",
        "rf_oof_predictions.csv",
        f"rf_oof_predictions_mode{feature_mode}.csv",
        "optimal_thresholds.json",
    ]
    return [os.path.join(model_dir, name) for name in names]


def _guard_output_dir(model_dir: str, feature_mode: int | str, allow_overwrite: bool) -> None:
    """Refuse to clobber artifacts already on disk unless overwrite is explicit."""
    guard_planned_paths(
        model_dir,
        planned_artifact_paths(model_dir, feature_mode),
        allow_overwrite,
        flag="--model-dir",
        api_hint="train_models(..., allow_overwrite=True)",
        remedy="Point --model-dir at a fresh directory (for example models/scratch/<run-name>), ",
    )


def train_models(
    data_path,
    model_dir: str,
    n_cv_folds=5,
    random_state=42,
    feature_mode=21,
    binding_matrix_path=None,
    antigen_processing_cache_path=None,
    self_similarity_cache_path=None,
    use_sample_weights=False,
    use_lopo=False,
    allow_overwrite: bool = False,
    *,
    cv_group_by: str | None = None,
    fold_impute: bool = False,
):
    """
    Full training pipeline:
    1. Load cleaned IEDB data
    2. Remove gold-standard epitopes from training
    3. Map peptides to parent proteins using FASTAs
    4. Compute feature matrix (21 or 30 features depending on mode)
    5. Stratified 5-fold or LOPO cross-validation for reliable metric estimates
       (optionally with EBV/HPV16 and 9-mer/non-9-mer sample weights)
    6. Retrain on full pool with class-imbalance handling
    7. Serialize final models

    model_dir has no default: the destination of a training run must be a
    deliberate choice. Existing artifacts there are never replaced unless
    allow_overwrite is True.

    feature_mode must be one of RECOGNIZED_FEATURE_MODES; anything else
    raises ValueError before model_dir is created or the corpus is read.
    The artifact stems follow the REQUESTED mode (_artifact_stems), so an
    unrecognized mode falling through to the 21-feature matrix would save a
    21-feature model under the requested mode's name.

    fold_impute=False (default) matches every pre-Phase-0 caller. When True
    and feature_mode is 33 or 35, the antigen-processing scores are median-
    imputed inside each CV fold from that fold's training rows only, instead
    of from the whole cache before CV starts (docs/claims_register.md D15);
    a no-op for every other feature mode. The final full-pool refit always
    uses the whole-cache medians regardless of this flag, since the full
    pool IS that model's own training set.
    """
    try:
        feature_mode = int(feature_mode)
    except (ValueError, TypeError):
        pass

    if feature_mode not in RECOGNIZED_FEATURE_MODES:
        raise ValueError(
            f"Unknown feature_mode {feature_mode!r}; expected one of: "
            + ", ".join(str(mode) for mode in RECOGNIZED_FEATURE_MODES)
        )

    fold_impute_columns = ANTIGEN_PROCESSING_COLUMNS if fold_impute and feature_mode in (33, 35) else None

    _guard_output_dir(model_dir, feature_mode, allow_overwrite)
    os.makedirs(model_dir, exist_ok=True)

    df = pd.read_csv(data_path)
    df = _filter_quarantined(df)
    print(f"Loaded {len(df)} records from {data_path}")

    # Map peptides to parent proteins
    proteins_db = load_all_proteins()
    mapped_proteins = []
    mapped_count = 0
    synth_count = 0
    for pep in df["peptide"].values:
        parent = None
        for name, seq in proteins_db.items():
            if pep.upper() in seq:
                parent = name
                break
        if parent is not None:
            mapped_proteins.append(parent)
            mapped_count += 1
        else:
            mapped_proteins.append(f"SYNTH_{pep.upper()}")
            synth_count += 1

    df["protein"] = mapped_proteins
    print(
        f"Mapped {mapped_count} peptides to parent proteins. Synthetic fallback used for {synth_count} peptides."
    )

    gs_mask = df["peptide"].isin(GOLD_STANDARD_EPITOPES)
    gold_standard_df = df[gs_mask].copy()
    train_pool = df[~gs_mask].copy()
    print(f"Held out {len(gold_standard_df)} gold-standard epitope records")
    print(f"Training pool: {len(train_pool)} records")

    if feature_mode == 166:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 166")
        X = prepare_features_166(train_pool, binding_matrix_path)
        feature_cols_used = FEATURE_COLUMNS_ALLELE
        mode_label = "166-feature allele-aware (20 physico + 10 binding + 136 HLA pseudo-seq)"
    elif feature_mode == 51:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 51")
        X = prepare_features_51(train_pool, binding_matrix_path)
        feature_cols_used = FEATURE_COLUMNS_51
        mode_label = "55-feature (50 expanded + 5 per-allele TCR contact weights)"
    elif feature_mode == 50:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 50")
        X = prepare_features_50(train_pool, binding_matrix_path)
        feature_cols_used = FEATURE_COLUMNS_50
        mode_label = "50-feature expanded multi-allele"
    elif feature_mode == "30_esm":
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 30_esm")
        X = prepare_features_30_esm(train_pool, binding_matrix_path)
        feature_cols_used = FEATURE_COLUMNS_30_ESM
        mode_label = "350-feature (30 baseline + 320 ESM CLS token)"
    elif feature_mode == "30_graph":
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 30_graph")
        X = prepare_features_30_graph(train_pool, binding_matrix_path)
        feature_cols_used = FEATURE_COLUMNS_30_GRAPH
        mode_label = "62-feature (30 baseline + 32 WL graph descriptors)"
    elif feature_mode == 35:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 35")
        if antigen_processing_cache_path is None:
            raise ValueError("--antigen-processing-cache is required for feature-mode 35")
        if self_similarity_cache_path is None:
            raise ValueError("--self-similarity-cache is required for feature-mode 35")
        X = prepare_features_35(
            train_pool,
            binding_matrix_path,
            antigen_processing_cache_path,
            self_similarity_cache_path,
            impute=fold_impute_columns is None,
        )
        feature_cols_used = FEATURE_COLUMNS_35
        mode_label = "35-feature tolerance-aware (33 extended + self_similarity_max_identity + self_similarity_exact_match)"
    elif feature_mode == 33:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 33")
        if antigen_processing_cache_path is None:
            raise ValueError("--antigen-processing-cache is required for feature-mode 33")
        X = prepare_features_33(
            train_pool,
            binding_matrix_path,
            antigen_processing_cache_path,
            impute=fold_impute_columns is None,
        )
        feature_cols_used = FEATURE_COLUMNS_33
        mode_label = (
            "33-feature extended (31 canonical + netchop_score + tap_score; "
            "MOCK antigen-processing scores, D18)"
        )
    elif feature_mode == 31:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 31")
        X = prepare_features_31(train_pool, binding_matrix_path)
        feature_cols_used = FEATURE_COLUMNS_31
        mode_label = "31-feature canonical (20 physico + 10 binding + peptide_length)"
    elif feature_mode == 30:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 30")
        X = prepare_features_30(train_pool, binding_matrix_path)
        feature_cols_used = FEATURE_COLUMNS_30
        mode_label = "30-feature multi-allele"
    elif feature_mode == 10:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 10")
        X = prepare_features_10(train_pool, binding_matrix_path)
        feature_cols_used = FEATURE_COLUMNS_10
        mode_label = "10-feature binding-only (no physicochemistry; converse ablation of mode 21)"
    else:
        X = prepare_features(train_pool, include_binding=False)
        feature_cols_used = TRAIN_FEATURE_COLUMNS
        mode_label = "21-feature sequence-only"

    y = train_pool["label"].values
    metadata_cols = [
        c
        for c in ["peptide", "virus", "strain", "protein", "negative_origin", "hla_allele"]
        if c in train_pool.columns
    ]
    metadata = train_pool[metadata_cols].copy().reset_index(drop=True)
    print(f"Features: {X.shape[1]} ({mode_label})")
    print(f"Class balance: {np.mean(y):.2%} positive, {1 - np.mean(y):.2%} negative")

    n_neg = int(np.sum(y == 0))
    n_pos = int(np.sum(y == 1))
    spw = n_neg / max(n_pos, 1)

    # --- Sample weights (optional bias correction) ---
    sample_weights = None
    if use_sample_weights:
        sample_weights = compute_sample_weights(train_pool)
        # Normalize array to align with X index
        sample_weights = np.array(sample_weights)
        pos_rate_ebv = (
            train_pool[train_pool["virus"] == "EBV"]["label"].mean()
            if "virus" in train_pool.columns
            else None
        )
        pos_rate_hpv = (
            train_pool[train_pool["virus"] == "HPV16"]["label"].mean()
            if "virus" in train_pool.columns
            else None
        )
        nine_mer_pct = (train_pool["peptide"].str.len() == 9).mean()
        print("  Sample weights enabled (virus_weight=0.5, length_weight=0.5)")
        if pos_rate_ebv is not None:
            print(
                f"    EBV positive rate: {pos_rate_ebv:.2%}  |  HPV16 positive rate: {pos_rate_hpv:.2%}"
            )
        print(f"    9-mer fraction: {nine_mer_pct:.2%}")
        print(f"    Weight range: [{sample_weights.min():.3f}, {sample_weights.max():.3f}]")

    rf_kwargs = dict(
        n_estimators=200,
        class_weight="balanced",
        random_state=random_state,
        n_jobs=-1,
    )
    xgb_kwargs = dict(
        n_estimators=200,
        scale_pos_weight=spw,
        random_state=random_state,
        eval_metric="aucpr",
        objective="binary:logistic",
        nthread=-1,
    )

    print(f"\n{'=' * 60}")
    print(f"RandomForest {n_cv_folds}-fold cross-validation:")
    print(f"{'=' * 60}")
    subgroup_columns = [c for c in ["virus", "strain", "protein"] if c in train_pool.columns]
    rf_avg, rf_std, rf_subgroups, rf_oof = _cross_validate(
        X,
        y,
        metadata,
        RandomForestClassifier,
        rf_kwargs,
        n_splits=n_cv_folds,
        random_state=random_state,
        subgroup_columns=subgroup_columns,
        sample_weights=sample_weights,
        use_lopo=use_lopo,
        cv_group_by=cv_group_by,
        fold_impute_columns=fold_impute_columns,
    )
    print("  Mean:  " + "  ".join(f"{k}={v:.4f}" for k, v in rf_avg.items()))
    print("  Stdev: " + "  ".join(f"{k}={v:.4f}" for k, v in rf_std.items()))

    # Resolved here rather than at module scope (see _xgb_classifier_cls) and
    # deliberately at this point in the function: every argument check, the
    # artifact-overwrite guard and the RandomForest CV above keep raising their
    # own errors first, and a run without the package is refused before the
    # first artifact is written, since nothing is dumped until below.
    xgb_model_cls = _xgb_classifier_cls()

    print(f"\n{'=' * 60}")
    print(f"XGBoost {n_cv_folds}-fold cross-validation:")
    print(f"{'=' * 60}")
    xgb_avg, xgb_std, xgb_subgroups, xgb_oof = _cross_validate(
        X,
        y,
        metadata,
        xgb_model_cls,
        xgb_kwargs,
        n_splits=n_cv_folds,
        random_state=random_state,
        subgroup_columns=subgroup_columns,
        sample_weights=sample_weights,
        use_lopo=use_lopo,
        cv_group_by=cv_group_by,
        fold_impute_columns=fold_impute_columns,
    )
    print("  Mean:  " + "  ".join(f"{k}={v:.4f}" for k, v in xgb_avg.items()))
    print("  Stdev: " + "  ".join(f"{k}={v:.4f}" for k, v in xgb_std.items()))

    if fold_impute_columns:
        # The final models train on the whole pool, so a pool-wide statistic
        # is their own training statistic, not leakage - use the same
        # whole-cache medians load_antigen_processing_cache(impute=True)
        # would have applied, so the serialized artifact this run ships is
        # unchanged by the in-fold CV repair. Only the reported CV metric
        # reflects fold_impute; X here still carries the NaN the CV loop
        # imputed per-fold and never wrote back.
        X = X.fillna(antigen_processing_cache_medians(antigen_processing_cache_path))

    print(f"\n{'=' * 60}")
    print("Retraining final models on full training pool...")
    print(f"{'=' * 60}")

    rf_stem, xgb_stem = _artifact_stems(feature_mode)

    rf_final = RandomForestClassifier(**rf_kwargs)
    rf_final.fit(X, y)
    # Pinned before dump: n_jobs is pickled with the forest, so an unpinned
    # artifact would score nondeterministically for every downstream consumer.
    pin_serial_scoring(rf_final)
    rf_path = os.path.join(model_dir, f"{rf_stem}.joblib")
    dump(rf_final, rf_path)
    print(f"  RandomForest saved to {rf_path}")

    xgb_final = xgb_model_cls(**xgb_kwargs)
    xgb_final.fit(X, y)
    # Pinned before dump for the same reason as the forest above: nthread is
    # pickled with the booster, so an unpinned artifact would carry nthread=-1
    # to every downstream consumer. pin_serial_scoring's own contract is to pin
    # XGBoost rather than rely on hist's thread-count invariance holding across
    # future releases; leaving the final booster out of it contradicted that.
    pin_serial_scoring(xgb_final)
    xgb_path = os.path.join(model_dir, f"{xgb_stem}.joblib")
    dump(xgb_final, xgb_path)
    print(f"  XGBoost saved to {xgb_path}")

    rf_nv_avg, rf_nv_std = _excluded_bloc_cv_metrics(rf_oof)
    xgb_nv_avg, xgb_nv_std = _excluded_bloc_cv_metrics(xgb_oof)
    _nan = float("nan")
    results_rows = []
    for metric_key in rf_avg:
        results_rows.append(
            {
                "metric": metric_key,
                "rf_cv_mean": rf_avg[metric_key],
                "rf_cv_std": rf_std[metric_key],
                "xgb_cv_mean": xgb_avg[metric_key],
                "xgb_cv_std": xgb_std[metric_key],
                # OOF re-slice with the Orthopoxvirus vaccinia bloc dropped from
                # validation - NOT a refit on a vaccinia-free corpus. See
                # _excluded_bloc_cv_metrics docstring; nan when the corpus (or a
                # fold) carries no vaccinia rows to exclude (e.g. --lopo, or a
                # non-v5 corpus).
                "rf_cv_mean_no_vaccinia": rf_nv_avg.get(metric_key, _nan),
                "rf_cv_std_no_vaccinia": rf_nv_std.get(metric_key, _nan),
                "xgb_cv_mean_no_vaccinia": xgb_nv_avg.get(metric_key, _nan),
                "xgb_cv_std_no_vaccinia": xgb_nv_std.get(metric_key, _nan),
            }
        )
    results_df = pd.DataFrame(results_rows)
    results_path = os.path.join(model_dir, "training_results.csv")
    results_df.to_csv(results_path, index=False)
    # Also write a per-mode copy so successive runs of different feature modes do
    # not clobber each other's metrics (the generic file always holds the last run).
    results_mode_path = os.path.join(model_dir, f"training_results_mode{feature_mode}.csv")
    results_df.to_csv(results_mode_path, index=False)
    print(f"\nCV comparison saved to {results_path} and {results_mode_path}")

    subgroup_metrics = pd.concat(
        [
            rf_subgroups.assign(method="RandomForest"),
            xgb_subgroups.assign(method="XGBoost"),
        ],
        ignore_index=True,
    )
    subgroup_path = os.path.join(model_dir, "training_subgroup_metrics.csv")
    subgroup_metrics.to_csv(subgroup_path, index=False)
    print(f"Subgroup CV metrics saved to {subgroup_path}")

    feature_imp = pd.DataFrame(
        {
            "feature": feature_cols_used,
            "rf_importance": rf_final.feature_importances_,
            "xgb_importance": xgb_final.feature_importances_,
        }
    ).sort_values("rf_importance", ascending=False)
    imp_path = os.path.join(model_dir, "feature_importances.csv")
    feature_imp.to_csv(imp_path, index=False)
    print(f"Feature importances saved to {imp_path}")

    if not rf_oof.empty:
        rf_oof_out = rf_oof.copy()
        rf_oof_out["method"] = "RandomForest"
        rf_oof_out["feature_mode"] = feature_mode
        rf_oof_path = os.path.join(model_dir, "rf_oof_predictions.csv")
        rf_oof_out.to_csv(rf_oof_path, index=False)
        # Per-mode copy (see note above) so the canonical mode-31 OOF is not
        # overwritten by later mode-33/35 runs. Bound to a name rather than
        # written inline so the provenance loop below can reach it: the per-mode
        # copies are the durable ones (the generic filenames always hold the last
        # run, whatever its mode), and they are what the model card cites.
        rf_oof_mode_path = os.path.join(model_dir, f"rf_oof_predictions_mode{feature_mode}.csv")
        rf_oof_out.to_csv(rf_oof_mode_path, index=False)
        threshold_payload: dict = pick_operating_threshold(
            rf_oof_out,
            score_col="score",
            label_col="label",
            group_col="virus",
            min_group_size=15,
        )
        threshold_payload["method"] = "RandomForest"
        threshold_payload["feature_mode"] = feature_mode
        threshold_payload["selection_objective"] = (
            "maximize minimum subgroup F1, then overall F1, then recall"
        )
        threshold_path = os.path.join(model_dir, "optimal_thresholds.json")
        with open(threshold_path, "w", encoding="utf-8") as f:
            json.dump(threshold_payload, f, indent=2)
        print(f"OOF predictions saved to {rf_oof_path}")
        print(f"Optimal threshold summary saved to {threshold_path}")

    checksum_manifest = os.path.join(model_dir, MODEL_CHECKSUM_MANIFEST)
    update_checksum_manifest(
        checksum_manifest,
        [
            rf_path,
            xgb_path,
            results_path,
            subgroup_path,
            imp_path,
            *([rf_oof_path, threshold_path] if not rf_oof.empty else []),
        ],
    )
    print(f"Artifact checksums updated in {checksum_manifest}")

    # Provenance sidecars. The checksum manifest above records what each artifact
    # HASHES TO; it records nothing about what produced it, so a manifest entry
    # cannot distinguish a mode-31 model fitted on the v5 corpus from one fitted
    # on v4 with the same filename. That is the gap the sidecar closes: it pins
    # the corpus, the binding matrix and the feature mode this run actually read,
    # alongside the artifact's own sha256.
    #
    # Written after every artifact is on disk, because write_provenance_sidecar
    # hashes the file it is given. The same payload goes on every artifact, as in
    # src/h2_tier_a_evaluation.py, since one run's outputs share one input set.
    #
    # Deliberately NOT added to planned_artifact_paths(): the overwrite guard
    # protects published results, and a sidecar is derived from the artifact it
    # sits beside, so guarding the artifact already guards the sidecar. Listing
    # both would double every collision listing the guard prints.
    run_provenance = training_provenance_fields(
        data_path,
        feature_mode,
        binding_matrix_path=binding_matrix_path,
        antigen_processing_cache_path=antigen_processing_cache_path,
        self_similarity_cache_path=self_similarity_cache_path,
    )
    provenanced_artifacts = [
        rf_path,
        xgb_path,
        results_path,
        results_mode_path,
        subgroup_path,
        imp_path,
        *([rf_oof_path, rf_oof_mode_path, threshold_path] if not rf_oof.empty else []),
    ]
    for artifact in provenanced_artifacts:
        write_provenance_sidecar(artifact, script="src/train_classifier.py", extra=run_provenance)
    print(f"Provenance sidecars written for {len(provenanced_artifacts)} artifacts")

    return rf_final, xgb_final, rf_avg, xgb_avg


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train SESTRAV immunogenicity classifiers")
    parser.add_argument("--data", required=True, help="Path to immunogenicity_dataset.csv")
    parser.add_argument(
        "--model-dir",
        required=True,
        help="Output directory for serialized models and metrics. No default: pass "
        "models/ only when you intend to replace the published artifacts, otherwise "
        "use a scratch directory",
    )
    parser.add_argument("--cv-folds", type=int, default=5, help="Number of CV folds (default: 5)")
    parser.add_argument(
        "--feature-mode",
        type=str,
        default="21",
        choices=["10", "21", "30", "31", "33", "35", "50", "51", "166", "30_esm", "30_graph"],
        help="Feature mode: 10 (binding-only, no physicochemistry - converse ablation "
        "of 21) | 21 (sequence-only) | 30 (physico+binding) | 31 canonical | "
        "33 (31+antigen-processing; MOCK scores, not real NetChop/TAPreg output - "
        "see docs/claims_register.md D18) | 35 (33+self-similarity) | 50 (expanded) | "
        "51 (50+per-allele TCR contact weights, 55 cols) | "
        "166 | 30_esm | 30_graph",
    )
    parser.add_argument(
        "--binding-matrix",
        default=None,
        help="Path to peptide_binding_matrix.csv (required for every feature mode except 21)",
    )
    parser.add_argument(
        "--antigen-processing-cache",
        default=None,
        help="Path to antigen processing cache CSV with netchop_score + tap_score "
        "(required for --feature-mode 33 and 35). NOTE: the shipped cache holds MOCK "
        "sequence-derived scores, not real NetChop 3.1 / TAPreg output (D18)",
    )
    parser.add_argument(
        "--self-similarity-cache",
        default=None,
        help="Path to self_similarity_cache.csv with self_similarity_max_identity "
        "and self_similarity_exact_match columns "
        "(required for --feature-mode 35; generate with "
        "scripts/precompute_self_similarity.py)",
    )
    parser.add_argument(
        "--sample-weights",
        action="store_true",
        help="Apply EBV/HPV16 and 9-mer/non-9-mer bias-correction weights during training",
    )
    parser.add_argument(
        "--lopo",
        action="store_true",
        help="Perform Leave-One-Protein-Out (LOPO) cross-validation instead of the "
        "k-fold cross-validation set by --cv-folds and --cv-group-by",
    )
    # dest differs from the resolved value below so a bare --lopo can tell an
    # explicit --cv-group-by peptide apart from the default.
    parser.add_argument(
        "--cv-group-by",
        dest="cv_group_by_explicit",
        default=None,
        choices=["none", "peptide"],
        help="Fold grouping for cross-validation. 'peptide' (default) selects "
        "PeptideGroupedKFold, which keeps every row sharing a peptide in the "
        "same fold - required for a certified generalization estimate, since "
        "every feature_mode=31 feature is a pure function of the peptide "
        "string (docs/claims_register.md D15). Pass 'none' only to reproduce "
        "a pre-Phase-0 figure, and state the splitter wherever the number is "
        "quoted.",
    )
    parser.add_argument(
        "--no-fold-impute",
        dest="fold_impute",
        action="store_false",
        default=True,
        help="Disable in-fold (training-rows-only) median imputation of the "
        "antigen-processing features (feature modes 33/35 only; a no-op for "
        "every other mode). The default imputes each fold's missing "
        "netchop_score/tap_score from that fold's TRAINING rows; a whole-"
        "cache median otherwise leaks the held-out fold's peptides into the "
        "training features (docs/claims_register.md D15). Pass this only to "
        "reproduce a pre-Phase-0 figure.",
    )
    parser.add_argument(
        "--allow-overwrite",
        action="store_true",
        help="Replace training artifacts that already exist in --model-dir "
        "(without this the run aborts before training)",
    )
    args = parser.parse_args()

    # Argument-consistency validation, before any filesystem check.
    # --cv-group-by defaults to "peptide", so a bare --lopo (valid before Phase 0)
    # must not start erroring. Only an explicit grouped choice conflicts; LOPO
    # otherwise wins and selects its own splitter.
    if args.lopo and args.cv_group_by_explicit == "peptide":
        parser.error("--lopo and --cv-group-by select different splitters; pass exactly one.")
    # Default (flag absent) is "peptide"; --lopo selects its own splitter instead.
    resolved = args.cv_group_by_explicit or "peptide"
    cv_group_by = None if (args.lopo or resolved == "none") else resolved

    # Input validation
    if not os.path.isfile(args.data):
        parser.error(f"Data file does not exist: '{args.data}'")
    if args.binding_matrix and not os.path.isfile(args.binding_matrix):
        parser.error(f"Binding matrix file does not exist: '{args.binding_matrix}'")
    if args.antigen_processing_cache and not os.path.isfile(args.antigen_processing_cache):
        parser.error(f"Antigen processing cache does not exist: '{args.antigen_processing_cache}'")
    if args.self_similarity_cache and not os.path.isfile(args.self_similarity_cache):
        parser.error(f"Self-similarity cache does not exist: '{args.self_similarity_cache}'")

    train_models(
        args.data,
        args.model_dir,
        n_cv_folds=args.cv_folds,
        feature_mode=args.feature_mode,
        binding_matrix_path=args.binding_matrix,
        antigen_processing_cache_path=args.antigen_processing_cache,
        self_similarity_cache_path=args.self_similarity_cache,
        use_sample_weights=args.sample_weights,
        use_lopo=args.lopo,
        allow_overwrite=args.allow_overwrite,
        cv_group_by=cv_group_by,
        fold_impute=args.fold_impute,
    )
