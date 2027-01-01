# SESTRAV Roadmap

This roadmap describes the project's intended direction for at least the next
12 months. It is a statement of intent, not a guarantee; priorities may shift
with research findings and contributor availability. Progress is tracked in
GitHub Issues and reflected in `CHANGELOG.md`.

_Last updated: 2026-12._

## Near term (0-3 months)

- **OpenSSF Best Practices badge - Passing attained, and it is the terminal tier.**
  ([project 13191](https://www.bestpractices.dev/projects/13191)). **Silver and Gold
  are formally declined as of 2026-08-17**, not scheduled: both require the
  multi-person criteria (`bus_factor`, `two_person_review`,
  `contributors_unassociated`), SESTRAV has one maintainer, and there is no plan to
  add a second (`BUS_FACTOR.md`). The repository carries documented governance
  (`GOVERNANCE.md`), two-scope coverage measurement (`.coveragerc.library` and
  `pyproject.toml`), Sigstore build-provenance attestations over each release's wheel
  and sdist (`.github/workflows/release.yml`) and a threat model/assurance case
  (`docs/threat_model.md`); these stand on their own merits and continue to be
  maintained. The badge form records Silver and Gold each at 4% complete, with
  `signed_releases` unanswered (read 2026-10-01).
- **Test coverage.** Coverage is measured on two scopes; only the library scope is
  gated in CI:
  - **Library scope** (OpenSSF Silver `test_statement_coverage80`): the importable
    library surface - `src`/`functions` modules without a `__main__` CLI entry
    point. Measured via `.coveragerc.library` (omit list generated mechanically by
    `tools/check_library_coverage.py`, kept in sync by `--check`). Currently
    **~99% statement / ~98% branch** (combined 98.91%), gated at `fail_under=95`.
    This clears the OpenSSF **Gold** targets (>=90% statement, >=80% branch).
  - **Whole-repo floor**: `pyproject.toml`'s `fail_under` blocks regressions across
    the entire tree (research/CLI scripts included), gated at `fail_under=35`,
    currently **49.36%** (branch-inclusive, re-measured 2026-08-16 at `a336360`) -
    comfortably above the floor. This is a local-DX regression gate, not a CI/badge
    gate. **Re-measure rather than carry this figure forward:** it has now moved
    twice in nine days (47.88% on 2026-08-08, 49.71% on 2026-08-15, 49.36% here),
    so a restatement without a fresh run and its own date is not evidence.
    *(Supersedes the previously published 34.37% "measured 2026-06-22", which had
    gone seven weeks stale and described the figure as "a hair under the floor";
    both the number and that characterization were out of date.)*
    Executable scripts (those with `__main__`) are validated by the integration
    tests and CI data/benchmark gates rather than unit statement coverage.

  Raise both floors only as real tests land - never by padding. The library scope
  already clears the Gold targets (>=90% statement / >=80% branch); the whole-repo
  scope is the one with headroom to grow. Subprocess-launched
  modules are measured via the `tools/coverage_subprocess` hook so they are not
  undercounted as 0%.
- **Signed release artifacts - shipped.** Each release's wheel and sdist carry a keyless
  Sigstore/SLSA build-provenance attestation (`.github/workflows/release.yml`),
  with verification documented in `SECURITY.md`'s "Release Integrity &
  Verification" section. `version_tags_signed` (SUGGESTED) is currently **Unmet**,
  but not because tags are unsigned: v2.0.3 IS signed, and GitHub reports it
  `unknown_key` because the key that signed it is not the SSH signing key
  registered on the account. A signing key IS registered; the next tag should be
  signed with it - see `docs/releasing.md`.
- **Container image.** A publish-to-`ghcr.io` workflow with provenance and SBOM
  is in place (`.github/workflows/docker.yml`); it fires on the next version tag.
  It has not run yet - the workflow was added after `v2.0.3`, so no image is
  published.
- **Packaging.** Publish `sestrav` to PyPI as a pip-installable package.
  **Installation is from source today - nothing has been published yet** and the
  package name is still unclaimed. The publish job in
  `.github/workflows/release.yml` is gated on the repository variable
  `PYPI_PUBLISH` (`if: vars.PYPI_PUBLISH == 'true'` on that job), so a `v*` tag
  schedules it only while that variable reads `true`; it then pauses for approval
  under the `pypi` environment's required-reviewer rule. **This roadmap deliberately
  does not record the variable's value.** It is an owner-operated switch that gets
  flipped in both directions, so any value written here is a status claim that rots
  between readings; read the live one with `gh variable list` before cutting a tag,
  and see `docs/releasing.md` for what each setting does and why `true` is the
  irreversible one. The pending Trusted Publisher was confirmed
  registered on 2026-08-17. Two caveats before the first publishing tag: the publish
  path has **never run end to end** (PR CI cannot exercise `release.yml`, which is
  tag-triggered only), and the publisher is bound to the `Gavin-Borges` personal
  account, so the planned GitHub-organization migration should happen first - see the
  ordering constraint in `docs/releasing.md`.
- **Calibrated uncertainty on ranked output - DELIVERED 2026-09-09, by a different
  method than planned.** Shipped as Cross Venn-Abers (CVAP) over the RF mode-31 track
  rather than the split-conformal design this bullet sketched, emitting `lower_bound`,
  `upper_bound` and `interval_width` on `{proteome}_ranked.csv`. The validity boundary
  is narrower than a split-conformal guarantee and is stated in
  `docs/claims_register.md` D40 and in `src/conformal.py`'s module docstring: these are
  multi-probability bounds, not a fixed 1 - alpha coverage set. **The splitter
  condition this bullet imposed was met only in part.** The calibration folds are
  peptide-grouped, which is the leakage half of it and the half that mattered, but they
  come from a bare `sklearn.model_selection.StratifiedGroupKFold` stratified on the
  binary label alone, not from `src.ml_utils.PeptideGroupedKFold` and its composite
  stratification key. Remaining: the calibrator artifact is gitignored and
  `scripts/fit_conformal_calibrator.py` is reachable from no `pipeline.smk` rule, so a
  checkout that has not run it by hand gets no interval columns and is not told so.
- **`torch` moving out of the core dependency set.** `torch` is currently a hard
  `[project].dependencies` requirement, so every install pays the deep-learning
  footprint even though the ANN/GNN tracks are optional benchmarks (see
  "Deep-learning promotion" below). The intent is to move it behind the existing
  `[gnn]` extra and add import guards, so the default install is substantially
  lighter. This is a breaking change for anyone importing the GNN modules without the
  extra, and it will be called out in `CHANGELOG.md` when it lands.

## Mid term (3-9 months)

- **Pathogen expansion.** Curate IEDB-derived training data for additional
  oncogenic viruses (e.g. HBV, HCV, KSHV) and add the corresponding proteomes.
  Target: **pooled AUC-PR >= 0.65 under peptide-grouped 5-fold CV**
  (`src.ml_utils.PeptideGroupedKFold`) on new taxa, without regression on
  HPV/EBV. **Re-anchored 2026-08-10.** This gate previously read ">= 0.80" with
  no splitter stated; that threshold was set against the pre-remediation
  ungrouped baseline (pooled AUC-PR 0.8312), which is retracted as
  peptide-leakage-inflated (`docs/claims_register.md` D15). Against the current
  certified peptide-grouped baseline of 0.6058, a 0.80 target was not a stretch
  goal but an unreachable one. 0.65 is set as a meaningful improvement over the
  current baseline on the honest scale. **Always state the splitter when quoting
  this gate** - a number without one is not comparable across the D15 boundary.
- **Pan-allele modeling - BUILT AND EVALUATED, NOT ADOPTED.** This entry previously
  read "integrate allele-aware pocket pseudo-sequence features to improve
  allele-stratified recall". That promised a future gain which has since been
  measured and did not appear, so the promise is withdrawn rather than restated.
  The 166-feature allele-aware set (20 physicochemical + 10 binding + 136 HLA
  pocket pseudo-sequence features) is implemented - see `FEATURE_COLUMNS_ALLELE`
  in `src/features.py` and `prepare_features_166` in `src/train_classifier.py` -
  is reachable as `--feature-mode 166`, and has tracked artifacts under
  `models/allele_aware/`. **Corrected 2026-08-27: the cited screen statistic is
  retracted, not merely stale.** A 2026-07-19 paired-bootstrap screen (full
  provenance in `docs/claims_register.md` D36) reported the mode-166-vs-mode-31
  AUC-PR delta as not excluding zero (95% CI [-0.0118, 0.0108]), run under a
  comparison deliberately tilted toward mode-166 (its leak-contaminated OOF
  against mode-31's then-honest OOF). That comparison no longer holds under
  currently tracked inputs: the 2026-08-10 peptide-leakage remediation
  (`30f1b76`, `docs/claims_register.md` D15) re-baselined mode-31's out-of-fold
  scores under a peptide-grouped splitter, but mode-166's OOF
  (`models/allele_aware/rf_oof_predictions_mode166.csv`) was never regenerated
  and still reflects the pre-remediation splitter it always had. Re-running the
  identical screen against current tracked files now gives delta +0.0586, 95%
  CI [0.0457, 0.0716] (excludes zero, nominally favoring mode-166) - but
  mode-166's own AUC-PR in that comparison is unchanged from the 2026-07-19 run
  (its OOF was never re-touched); the shift is entirely mode-31 losing its own
  leak inflation. This is a leak-correction asymmetry between arms, not a
  reversal in mode-166's favor, and it does not show allele-conditioning helps.
  Independently (`docs/claims_register.md` D30), the 136 HLA-pocket columns are
  degenerate as currently built: only 10 of 136 vary at all, collapsing to
  exactly 2 distinct joint vectors (one per HLA locus, A vs B, not one per
  allele), and together they carry about 4% of total RF feature importance.
  Allele-conditioning **as currently featurized and evaluated** is an
  evaluated-but-not-adopted extension, not pending work; re-opening it needs
  both a corrected featurization (D30) and a fair, symmetric, peptide-grouped
  re-evaluation of both arms, not a re-run of this retracted comparison.
- **Vaccine cocktail selection - DELIVERED 2026-09-09 as a library module, not yet
  wired to any entry point.** `src/optimizer.py` implements the
  integer-linear-programming selector that chooses a small peptide panel maximising
  modelled population coverage. **It optimises over the conformal LOWER BOUNDS, not
  over point estimates**, falling back to `immunogenicity_score` only when the ranked
  frame carries no `lower_bound` column; that ordering was the whole point, and it
  held, because the uncertainty layer landed first. Both prerequisites this bullet
  listed are now met: `data/population/afnd_frequencies.json` is tracked with a
  provenance sidecar, and `pulp` is a direct pin in `requirements.in` and the compiled
  lockfiles. `pulp` is now declared in `pyproject.toml` as well, added 2026-09-13 in
  commit c176c5b, and it landed in the `dev` extra rather than in core
  `dependencies` - the right home while the module has no caller, since the only
  importer of `src/optimizer.py` is `tests/test_optimizer.py` and no shipped command
  reaches it. What remains is giving the module that caller - nothing in `src/cli.py`
  or `pipeline.smk` reaches it, so today it is exercised only by the test suite. **The population-coverage ceiling will be reported inline as an equity
  constraint rather than a footnote:** the current 10-allele panel's modelled coverage
  is highest in EUR and materially lower in AFR, so a "population coverage" figure
  quoted without its per-population spread overstates the result for exactly the
  groups least represented in the training data.
- **Bias mitigation.** Refresh the data bias audit and recompute sample weights
  for balanced recall across taxa and peptide lengths.
- **Release automation.** Already shipped in `.github/workflows/release.yml`, as of
  2026-10-04: the tag-triggered workflow builds the `src.release_bundle` ZIP, names it
  among the subjects of the build-provenance attestation, generates `SHA256SUMS.txt`
  over every file it uploads, and attaches the ZIP and its manifest to the GitHub
  Release. **What remains is a release cut with it.** Both published releases, v2.0.2
  and v2.0.3, predate this form of the workflow, so the end-to-end path is verified by
  CI and by `--dry-run` only, never yet by a tag.

## Longer term (9-18 months)

- **Deep-learning promotion.** ANN/GNN tracks remain optional benchmarks until they
  meet published quantitative gates. The canonical, machine-checked definitions live
  in `src/verify/promote_gnn.py`; this list mirrors them and must stay in sync:
  - Gate 1 - Generalization: **peptide-grouped 5-fold CV AUC-PR >= 0.65** on the full
    training dataset (**re-anchored 2026-08-10**, was `>= 0.85` with no splitter
    stated; see below). The splitter is a **hard precondition, not a footnote**:
    `gate1_generalization` calls `grouped_splitter_violation` first, and an OOF frame
    that does not carry a `splitter` column naming `PeptideGroupedKFold` on every row
    fails the gate outright, with no AUC-PR computed and none printed. The 0.65
    threshold is absolute, not relative to any other model's score.
  - Gate 2 - Stability: cross-fold AUC-PR std **<= 0.02** across the CV folds,
    computed per fold from the `fold` column the OOF artifact now carries. A frame
    without that column fails, because cross-fold spread is not measurable without
    per-row fold identity; folds containing a single class are reported rather than
    dropped, since dropping them shrinks the std.
  - Gate 3 - Latency: GNN CPU inference <= 2x RF CPU inference (per batch).
  - Gate 4 - Calibration: Expected Calibration Error (ECE) < 0.05.
  - Gate 5 - Escape sensitivity: >= 80% of ALL out-of-fold positives score
    above the median out-of-fold negative, pool-wide - despite its name, NOT
    restricted to IEDB gold-standard epitopes (both training entry points
    exclude those from the pool before any fold is built; see
    `docs/claims_register.md` D26).

  The scorecard can be exercised without side effects: `python -m src.verify.promote_gnn
  --dry-run` evaluates all five gates and reports the mutations that would follow,
  leaving `config.yaml` and `models/model_artifact_checksums.json` untouched.

  On passing all five, a track may be promoted to a second canonical model with its
  own model card. **Two corrections logged 2026-08-10:** (1) the 0.85 AUC-PR
  threshold was anchored to the pre-remediation ungrouped RF baseline (0.8312), which
  is retracted as peptide-leakage-inflated (`docs/claims_register.md` D15); against
  the certified peptide-grouped RF baseline of 0.6058 it was unreachable rather than
  ambitious, so it is re-anchored to 0.65 on the honest scale, matching the pathogen
  expansion gate above. Any promotion candidate must be measured under
  `src.ml_utils.PeptideGroupedKFold` for the comparison to be meaningful. (2) This
  list previously omitted Gate 5 entirely and stated Gate 2 as `< 0.02` where the
  code enforces `<= 0.02`; both are corrected here against
  `src/verify/promote_gnn.py`. **A third correction logged 2026-08-12:** the GNN
  track itself was still splitting with an ungrouped `StratifiedKFold` when the
  re-anchor was written, so the gate asked for a peptide-grouped number that no GNN
  run could produce. `src/train_gnn.py` now builds folds with
  `src.ml_utils.PeptideGroupedKFold` (`build_cv_splits`) at both training entry
  points and stamps `fold` and `splitter` onto every out-of-fold row
  (`build_oof_records`). The tracked `models/gnn_oof_predictions.csv` predates that
  repair, so it fails Gate 1 by precondition and Gate 2 for want of fold identity,
  and **no GNN figure sourced from it is comparable to a peptide-grouped one**.

  **Outcome, and the re-run policy that follows from it (recorded 2026-08-16; run
  executed 2026-08-13).** The v5 GNN was evaluated against these gates and **returned
  a null result on the pre-registered bar**. Because the bar is an AND-conjunction,
  Gate 1 alone settles it: pooled peptide-grouped AUC-PR **0.6458 against a >= 0.65
  threshold, failing by 0.0042**; Gate 2 also failed (cross-fold std 0.0234 against
  <= 0.02, the worst of eight runs on that gate: across the series Gate 2 passes 4 of 8 at ddof=0, 3 of 8 at ddof=1, so it is not a standing FAIL); Gates 3, 4 and 5 passed. The Gate 1 and delta figures are the best of eight runs, not one (`docs/gnn_gate_retry_preregistration.md` section 1.1): across the series Gate 1 spans 0.6298 to 0.6458 and passes 0 of 8, so the null is better supported than a single run implies, while the 0.0042 deficit is the series smallest against a mean of 0.0122 and the +0.0402 delta is the series maximum against a worst seed of +0.0243. The track is **not promoted**. Reported alongside
  it, because omitting either half would misrepresent the run: against RF mode-31 the
  GNN improved AUC-PR by **+0.0402, 95% CI [0.0286, 0.0520], p < 0.0001** (paired
  bootstrap, 10,000 resamples). The architecture is measurably better on
  discrimination and still misses the promotion bar.

  **This evaluation must not be re-run with different hyperparameters against the same
  held-out set.** Tuning until a 0.0042 shortfall closes is precisely the leakage this
  project flags in every other model, and a threshold that moves after the result is
  known is not a threshold. Re-opening the track requires a bar pre-registered *before*
  the run and evaluated on data not used to produce the result above. That applies to a
  new architecture or feature set too: the risk being controlled is selection across
  repeated attempts, not any one model. The same statement is recorded in
  `src/verify/promote_gnn.py`'s module docstring, next to the gates that enforce it.
- **Wet-lab validation (contingent on partnership).** Pre-register and execute an
  IFN-gamma ELISpot validation comparing SESTRAV-ranked epitopes against binding-only
  controls across HPV16/HPV18/EBV.
- **Governance growth - NOT planned, and removed from this roadmap 2026-08-17.**
  SESTRAV is solo-maintained with no backup candidate and no recruitment underway.
  The multi-person OpenSSF criteria (`bus_factor`, `two_person_review`,
  `contributors_unassociated`) are therefore not on the roadmap. `MAINTAINERS.md`
  documents the process should a qualified co-maintainer ever appear unprompted;
  the project is not pursuing one. The realistic bus-factor mitigations for a solo
  project are archival (Zenodo DOI) and making ownership transferable (GitHub
  organization migration) - both tracked in `BUS_FACTOR.md`.
- **Per-file licensing (Gold `license_per_file` / `copyright_per_file`) - not
  pursued.** The repository is licensed as a whole (see `LICENSE`). Per-file SPDX
  and copyright headers were previously deferred "until a second contributor
  lands"; since no second contributor is expected, that deferral was indefinite in
  substance and is now recorded as a decline. Should the position change, the
  headers would be applied in one isolated, reviewable commit using a
  [REUSE](https://reuse.software/)-style workflow:
  - Add `SPDX-License-Identifier:` and `SPDX-FileCopyrightText:` headers via an
    **idempotent** script (re-running it must be a no-op), driven by a
    `.reuse/dep5` (or `REUSE.toml`) config so binary/data assets are covered by
    declaration rather than inline edits.
  - Preserve file preambles exactly: keep any encoding cookie or shebang on
    lines 1-2, and insert headers **after** `from __future__ import ...` lines so
    import ordering and `__future__` semantics are unaffected.
  - Verify with `reuse lint` in CI before merging the headers commit.

- **Study/assay-grouped cross-validation - not pursued, declined 2026-09-16.** The
  corpus metadata cannot support the split, and the blockers below are each sufficient
  on their own. Measured over the 35,597 active rows of
  `data/immunogenicity_dataset_v5.csv`: `reference_pmid` is 29.1% non-null across 918
  distinct values and is confounded with label; `iedb_assay_id` is 63.1% non-null with
  22,467 distinct values over 22,467 non-null rows, an exactly one-to-one mapping that
  makes it a row identifier rather than a group key; `assay_context` carries a single
  value on 6.1% of rows; and `infection_phase`, `antigen_latency_program` and
  `cross_reactivity_tested` are entirely empty. `assay_type` is 90.0% non-null but its
  107 values are dominated by ELISPOT alone at 60.6% of active rows. Grouping by
  peptide, which the released cross-validation already enforces, remains the split.
- **Antigen-processing proxy replacement by a local NetChop container - not pursued,
  declined 2026-09-16.** The values in `data/antigen_processing_cache.csv` are locally
  generated placeholders, disclosed as **D18** in `docs/claims_register.md`. A real
  NetChop deployment carries a DTU academic licence whose output is not redistributable,
  so that cache could no longer be a tracked file: the trade is a tracked, reproducible,
  openly disclosed mock for an untracked, licence-encumbered dependency. The measured
  gain does not justify it. In `models/v5/training_results_ablation.csv`, feature mode 33
  reports AUC-PR 0.6085 with a standard deviation of 0.0089, against mode 31's 0.6058
  with 0.0045 - a difference of +0.0027, which sits inside mode 33's own standard
  deviation, in a feature mode that is not the production track. Disclosure is the
  remedy here, not replacement.
- **mode-166 featurization repair - not pursued, declined 2026-09-16.** The `data/iedb/`
  inputs needed to rebuild the allele-aware artifacts are not tracked, so no clone can
  rebuild them; mode 166 is not the production track, and it backs no number reported in
  `docs/paper.md` (**D30**). Repairing the featurization would also leave the
  "pan-allele" description inaccurate, so the work worth doing is the descriptive
  language D30 gates, not the featurization itself.
- **Expansion candidate portfolio - audited 2026-12-31, nothing promoted.** A proposed
  17-item dry-lab expansion portfolio - artifact caching, a pluggable structure backend,
  evaluation-harness changes, standards-shaped provenance emission, and several new
  feature sets - was audited against this tree and recorded in
  `docs/proposals/2026_expansion_candidate_audit.md`. **No item from it is scheduled, and
  this entry promotes none:** an item earns a line of its own here when it is promoted,
  not when it is audited. The audit declines or merges most of the portfolio, and finds
  five blocking prerequisites as audited on 2026-12-31, all of them ahead of the portfolio
  and none of them a feature. Two are worth naming here because they bear on numbers this
  roadmap already cites: `src/statistical_bootstrap.py` resamples row indices while its
  own docstring states it resamples peptides, so its intervals are anti-conservative
  wherever a peptide carries more than one row (**D48**) - which bears on every bound
  quoted above, including the paired bootstrap under "Deep-learning promotion"; and the default
  Snakemake target reaches an academic, non-commercial-licensed predictor through
  `rule standardize_predictor_outputs`, which is a licensing defect in the default path of
  an MIT-licensed project. That document restates no measured figure by design, so cite
  `docs/claims_register.md` or the tracked ledgers for numbers, not it.

## How to help

Contributions are welcome - see `CONTRIBUTING.md` for the workflow and for the
kinds of significant contributions the project is actively seeking. Issues
labelled `good first issue` and `help wanted` are good entry points.
