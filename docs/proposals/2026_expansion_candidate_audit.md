# 2026 Expansion Candidate Audit

**Status:** Audit only, completed 2026-12-31. **Nothing in this document is
scheduled, approved or promoted.** It records verdicts on a proposed portfolio of
dry-lab expansions, assessed against the tree as it stood at that date.
**Scope:** 17 candidate items spanning artifact caching, structure backends,
evaluation harness changes, provenance emission, and several proposed feature
sets. Production track is `feature_mode` 31; the GNN track remains unpromoted.
**Method:** every verdict below rests on a direct read of the tree. Items were
assessed adversarially - a justified decline was treated as an equally useful
outcome to an approval.

**This document deliberately restates no measured figure.** Where a verdict turns
on a number, the number stays in its tracked artifact and in
`docs/claims_register.md`; cite those, not this file. That convention exists
because this repository has twice had to retract figures duplicated across
documents, and because several published figures are pinned to their qualifiers
by `scripts/check_qualifier_bindings.py`.

**Relationship to the other planning documents.** `ROADMAP.md` carries the
project's intended direction. This audit adds one entry there, which records the
audit and its outcome and promotes nothing: a candidate earns a line of its own
there when it is promoted, not when it is audited.
`docs/proposals/2026_feature_upgrade_roadmap.md` is a sealed record of
an earlier audit and is explicitly not live guidance; its Phase 1 to Phase 3
feature work has not started, and that unstarted backlog is itself a reason to
treat this portfolio's volume with suspicion.

---

## Standing observation for the repository owner

Two facts frame everything below and should be settled before any item here is
scheduled.

1. **The repository is in a hardening posture, not a feature posture.** The
   recent commit history is dominated by dependency, security, documentation and
   test work, with essentially no feature commits. The previous feature roadmap's
   Phases 1 to 3 have never started. Adding a second, larger candidate portfolio
   on top of an unstarted one increases the documented backlog without increasing
   the delivered surface.
2. **The honest margin available to any new feature is small.** A tracked
   artifact compares the production feature set against a binding-only baseline,
   and the sign of that comparison depends on which scoring pool is used; the
   corrected same-pathogen increment is small. See `docs/claims_register.md`
   D43 for the figures and their coverage caveat. A portfolio of feature
   proposals competing inside that margin needs a measurement instrument that can
   resolve it, which is why the prerequisites below are ordered ahead of every
   feature item.

---

## Prerequisites (blocking, cheap, not themselves expansions)

These are defects and gaps found during the audit. None is an expansion. Each is
small, and each blocks something downstream.

- **[PROPOSED] Fix the paired-bootstrap resampling unit.** Verdict: GO.
  Priority: HIGHEST. Target stage: pre-0. Compute target: none.
  Insertion points: `src/statistical_bootstrap.py`, the resample call inside
  `paired_bootstrap`. Prerequisites: none.
  Exit gate: the estimator resamples peptide groups rather than rows, its
  docstring matches its behaviour, and a test demonstrates the interval widens on
  a fixture containing repeated peptides.
  Rationale: the module resamples row indices while its own docstring states it
  resamples peptides. A large minority of peptides in the active corpus carry
  more than one row, and every production feature is a pure function of the
  peptide string, so correlated replicates are being treated as independent
  observations and published intervals are narrower than they should be. No
  confidence bound may become a promotion gate until this is corrected. Recorded,
  with the measured group counts and the affected artifacts, as
  `docs/claims_register.md` D48.

- **[PROPOSED] Ignore the structural cache directory.** Verdict: GO.
  Priority: HIGH. Target stage: pre-0. Compute target: none.
  Insertion points: `.gitignore`, beside the existing ESM-2 embedding cache
  entry. Prerequisites: none.
  Exit gate: `git check-ignore -v` matches a file under `data/structural_cache/`.
  Rationale: the path named by `structural_cache_dir` in `config.yaml` is not
  ignored today and the directory does not yet exist. The first run of any
  structure backend would turn every per-peptide distance matrix into a tracked
  binary file. The sibling cache already has the correct pattern.

- **[PROPOSED] Assert feature-layout width uniqueness.** Verdict: GO.
  Priority: HIGH. Target stage: pre-0. Compute target: none.
  Insertion points: `functions/stage4_immunogenicity_scoring.py`, the
  `_FEATURE_LAYOUTS` mapping and `_select_model_columns`.
  Prerequisites: none.
  Exit gate: a test fails when two feature modes share a column count.
  Rationale: layout dispatch is keyed on the length of each feature-column
  constant, so a new mode whose width collides with an existing one would
  silently select the wrong column list and score against the wrong features with
  no error raised. A related silent-substitution defect has already occurred once
  in the training path and is now guarded there but not here.

- **[PROPOSED] Correct the license-identifier evidence sentence.** Verdict: GO.
  Priority: HIGH. Target stage: pre-0. Compute target: none.
  Insertion points: `docs/openssf_best_practices_readiness.md`, the
  `floss_license` evidence bullet. Prerequisites: none.
  Exit gate: the sentence describes what `LICENSE` actually contains, or
  `LICENSE` carries the identifier the sentence claims for it.
  Rationale: the evidence bullet states that the license file begins with a
  machine-readable SPDX identifier. It does not; `LICENSE` opens with a plain
  title line and contains no SPDX string anywhere. The machine-readable
  expression lives in `pyproject.toml` instead. This is an externally checkable,
  self-flattering claim in a tracked compliance document, which is the class
  `docs/claims_register.md` exists to catch.

- **[PROPOSED] Remove the non-commercial predictor from the default target.**
  Verdict: CONDITIONAL-GO. Priority: HIGH. Target stage: pre-0.
  Compute target: none.
  Insertion points: `pipeline.smk`, the standardized-outputs entry of
  `rule Results`. Prerequisites: confirm no tracked consumer requires that output
  by default; the comparison report under `results/` that cites the tool's
  version is the one surface that needs a decision.
  Exit gate: the dry-run job graph for `rule Results` contains no `run_prime`
  node, and the repository's Snakemake dry-run target is green.
  Rationale: the default target depends, through the standardized-outputs rule,
  on a predictor licensed for academic and non-commercial use only. That is a
  licensing defect in the default path of an MIT-licensed project. It is also the
  repair that the proposed permissive-versus-academic profile machinery was
  reaching for, and it needs no profile mechanism to fix. Note the mitigating
  detail, which is its own problem: the wrapper falls back to simulated scores
  when the binary is absent and marks those rows, so the dependency is soft - the
  third instance in this tree of an academic tool degrading silently to a mock.

---

## Audited expansion candidates

- **[PROPOSED] Publish the existing homology-clustering arm.** Verdict: MERGE.
  Priority: HIGH. Target stage: 0. Compute target: local CPU, minutes.
  Insertion points: `scripts/audit_cv_leakage.py`, its near-homolog and homology
  cluster helpers; output `results/cv_leakage_audit.csv`.
  Prerequisites: none. The code exists and is tested; only its output rows are
  absent from the tracked audit.
  Exit gate: the tracked leakage audit carries homology rows, and near-homolog
  fold exposure becomes a published number rather than a constructibility claim.
  Rationale: this replaces the proposal's request for a new sequence-clustering
  dependency. The capability is already implemented and the script's own comment
  concedes that the clusters are currently only checked to be constructible, not
  used. Running what exists is strictly cheaper than adding what does not.

- **[PROPOSED] Prospective ingest-timestamp policy.** Verdict: GO.
  Priority: HIGHEST scientific value in this portfolio. Target stage: 0.
  Compute target: none.
  Insertion points: the IEDB ingest scripts and `docs/data_registry.md`.
  Prerequisites: none.
  Exit gate: every newly ingested row carries an ingest date, and the policy is
  recorded in the data registry.
  Rationale: the active corpus carries no date column of any kind, so the
  proposed retrospective temporal holdout is not implementable; the only date
  proxy is sparse and is recorded in `ROADMAP.md` as confounded with label. A
  holdout built on it would manufacture a shift correlated with the target and
  then attribute the resulting drop to generalization. Timestamping from now on
  costs nothing and is the cheapest route to the fresh, pre-registered holdout
  that several other candidates require.

- **[PROPOSED] Add MCC and consolidate the calibration-error helpers.**
  Verdict: CONDITIONAL-GO. Priority: MEDIUM. Target stage: 0.
  Compute target: none.
  Insertion points: `src/evaluate_metrics.py`; de-duplicate the three separate
  expected-calibration-error implementations and remove the hardcoded score
  column from the copy inside the promotion scorecard.
  Prerequisites: the bootstrap fix above.
  Exit gate: one implementation with one import site per consumer; MCC reported
  with a peptide-grouped interval and an explicit operating threshold rather than
  an implicit one.
  Rationale: Matthews correlation is genuinely absent from the tree and is cheap.
  Expected calibration error is implemented three times in three places. Note
  that the existing precision-at-K helper takes K as a percentage, not a count,
  so the proposal's absolute-count reading is a different metric from the one
  already shipped.
  Explicitly not proposed: per-pathogen precision-at-K as a promotion gate. It is
  undefined for the all-negative bloc that dominates the corpus and for several
  taxa with single-digit positive counts, and it tracks each virus's positive
  rate, so it is not comparable across pathogens. It belongs with the recorded
  diagnostics, soft-compared and never gating, alongside the pool-identity
  record the scorecard already keeps in that form.

- **[PROPOSED] Harden the pre-registration machinery into artifacts.**
  Verdict: GO. Priority: MEDIUM. Target stage: 0. Compute target: none.
  Insertion points: `src/verify/promote_gnn.py`, the expected-pool constants that
  are currently unset, plus a tracked log of scorecard invocations.
  Prerequisites: none.
  Exit gate: the expected pool row count and digest are populated and gating
  rather than recorded, and every scorecard invocation appends to a tracked run
  log.
  Rationale: `docs/gnn_gate_retry_preregistration.md` is a well-built
  pre-registration, but its attempt budget and one-change-per-evaluation rule
  have no mechanical enforcement at all - they are prose honoured by the
  maintainer, and the module's own docstring names that as the rule most likely
  to be rationalised away under pressure. The pool-identity check is already
  implemented and deliberately non-gating with its constants left unset. Setting
  them converts two prose commitments into artifacts for a few lines.

- **[PROPOSED] Feature-schema version in the cache key.** Verdict: MERGE.
  Priority: MEDIUM. Target stage: 2. Compute target: none.
  Insertion points: a new schema-version constant in `src/features.py`, spliced
  into `_feature_cache_name` in `src/train_gnn.py`. Prerequisites: none.
  Exit gate: a cache entry written under one feature schema cannot be read back
  as another, asserted by a test.
  Rationale: a content-addressed feature cache already exists and already hashes
  the dataset and binding matrix into its key, and it has live callers. The one
  genuine gap the proposal identifies is that the key carries no schema-version
  component, and the module's own comments record a past incident where one
  mode's features were written under another mode's key; the existing validation
  helper checks row count only and its docstring says so.
  Explicitly not proposed: a DuckDB and Parquet storage layer. It would duplicate
  two existing caches, introduce a second authority on whether an output is
  current that the job graph cannot see, change dtype round-tripping behaviour in
  a cache the tree already treats as weakly validated, and promote a dependency
  carrying a live critical advisory into the runtime path - to manage a cache
  well under a gigabyte in a repository of around a hundred megabytes. The disk
  pressure the proposal cites was measured and is not present.

- **[PROPOSED] License and modification fields on data provenance sidecars.**
  Verdict: GO. Priority: MEDIUM. Target stage: 1. Compute target: none.
  Insertion points: the extra payload passed to `write_provenance_sidecar` in
  `src/artifact_integrity.py`; retrofit the existing population-frequency
  sidecar. Prerequisites: none.
  Exit gate: every tracked third-party dataset sidecar carries a license
  identifier, a license URL and a statement of what this repository changed,
  written through the writer rather than by hand so the recorded hash matches the
  bytes git stores.
  Rationale: the existing sidecar pattern is proven, institutionalised in the
  data registry, and already has live instances, but it records citation rather
  than license and carries no modification statement. Attribution by citation
  satisfies academic convention and the current sources' terms; it does not
  satisfy a Creative Commons attribution clause. This is a prerequisite for any
  externally licensed dataset integration, and it hardens the existing sidecar
  at the same time.

- **[PROPOSED] Record the binding-predictor weights license.** Verdict: GO.
  Priority: MEDIUM. Target stage: 1. Compute target: none.
  Insertion points: a provenance sidecar for the fetched MHCflurry model archive,
  alongside the URL and checksum already pinned in `config.yaml`.
  Prerequisites: none.
  Exit gate: the weights archive has a recorded license and a recorded
  training-data provenance.
  Rationale: the package's code license is recorded in the generated dependency
  manifest and the archive is hash-verified on fetch, but nothing in the tree
  states the terms of the model weights themselves or the provenance of the data
  they were trained on. For a project that already tracks real-versus-simulated
  provenance per predictor, that is an inconsistency, and it is closed by one
  file.

- **[PROPOSED] License-policy gate in the dependency manifest job.**
  Verdict: CONDITIONAL-GO. Priority: MEDIUM. Target stage: 1.
  Compute target: none.
  Insertion points: the SBOM job in the security workflow, after its sentinel
  step. Prerequisites: none.
  Exit gate: a deliberately copyleft-licensed test package causes the job to fail
  red, and every package currently reporting an undetermined license is either
  resolved or carries a dated exception with a stated reason.
  Rationale: the existing gate enforces manifest accuracy and is fail-closed, but
  nothing anywhere asks whether a license is acceptable for an MIT project. The
  freshness check compares generated against committed, so a newly arrived
  copyleft or non-commercial dependency agrees with itself and passes. Several
  packages in the shipped manifest already report no determined license at all,
  accurately, with nothing objecting - which is the proof that accuracy and
  policy are different properties.

- **[PROPOSED] Advisory intra-protein relative percentile.** Verdict:
  CONDITIONAL-GO. Priority: MEDIUM. Target stage: 2. Compute target: none.
  Insertion points: the ranking block of
  `functions/stage4_immunogenicity_scoring.py`; adds columns to the per-proteome
  ranked output. Prerequisites: the feature-layout width assertion above.
  Exit gate: the column ships beside the count of peptides in its parent protein
  and the source-protein count; it is named so that it cannot be read as
  calibrated; and it carries a `docs/claims_register.md` row fixing its scope
  before it appears in any reader-facing document.
  Rationale: parent-protein identity is already emitted at stage 1, carried
  through stage 2 and stage 3, and written at stage 4, so this is a grouped rank
  over a column already present in the frame. Two caveats must travel with it.
  Where a peptide maps to several parent proteins the pipeline keeps the first of
  the sorted set, so shared peptides are attributed to one arbitrary parent and
  the source-protein count must be surfaced rather than hidden. A percentile over
  a short protein is far noisier than over a long one, so the per-protein peptide
  count must be emitted with it.
  Two hard constraints. It must never be consumed as a model feature - as an
  input it would be a prediction from its own prediction. And it is invariant to
  any monotone rescaling of the score, so it says nothing whatever about
  calibration, which is precisely what this same portfolio's calibration gates
  measure. Real immunodominance is determined by repertoire competition and
  processing, none of which this pipeline models, so the advisory qualifier is
  load-bearing and not cosmetic.

- **[PROPOSED] Dependency-free offline HTML report sibling.** Verdict: MERGE.
  Priority: LOW. Target stage: 2. Compute target: none.
  Insertion points: `src/final_validation_report.py`, beside the Markdown it
  already writes; declare it as an additional output of the validation-report
  rule in `pipeline.smk` and allowlist it in the results section of `.gitignore`.
  Prerequisites: settle whether the conformal calibrator is wired into a rule or
  removed, so the report does not promise interval columns that a fresh checkout
  cannot produce.
  Exit gate: the file opens offline with no network fetch, embeds the figures the
  pipeline already renders, and adds no JavaScript.
  Rationale: the reporting path exists and already emits Markdown plus figures
  and a mode-tagged set of outputs; an HTML sibling is a small extension of it.
  The allowlist step is not optional: the results directory is ignored with an
  explicit allowlist, so a new report would otherwise be silently unpublished -
  the same failure mode the conformal calibrator already has.
  Explicitly not proposed: a vendored 3D structure viewer, interactive plots,
  counterfactual heatmaps, or plate export. The repository contains no JavaScript
  at all and no manifest that any scanner parses, so a vendored bundle would sit
  outside every supply-chain gate this project maintains - recreating, in a new
  ecosystem, exactly the permanent invisibility that the lock-manifest coverage
  gate was written to convert into an enforced invariant. Plate export has no
  consumer in this tree.

- **[PROPOSED] Scope guard at the inference surface.** Verdict: GO.
  Priority: MEDIUM. Target stage: 2. Compute target: none.
  Insertion points: `src/cli.py` and the stage 4 scoring entry point; reuse the
  class-restriction predicate that `src/iedb_data_loader.py` already applies at
  ingestion. Prerequisites: none.
  Exit gate: an out-of-class allele is refused at scoring time with a named
  error rather than scored, asserted by a test.
  Rationale: the class boundary is enforced at four separate ingestion points and
  is regression-tested there, but nothing guards the inference surface, where the
  only protection today is a free-text research-use disclaimer. This is the one
  piece worth extracting from the proposed de-immunization advisory mode, it
  stands on its own merits, and it is a prerequisite for ever revisiting that
  item or a second-class branch.

- **[PROPOSED] External same-pathogen benchmark as negative-result reporting.**
  Verdict: CONDITIONAL-GO. Priority: LOW. Target stage: 3.
  Compute target: local CPU.
  Insertion points: a new arm of `scripts/run_loo_cross_virus_v5.py`.
  Prerequisites, all four required and none optional: a pathogen-ablated refit,
  because the shipped model artifact is trained on the held-out taxon and cannot
  be used for a zero-shot claim; substring-homology holdout measured rather than
  assumed; the holdout extended to the peptide-keyed binding and
  antigen-processing caches, which leak features independently of row removal;
  and the expected outcome pre-registered before the run.
  Exit gate: the result is published with its chance floor and its lift, whichever
  way it points.
  Rationale: the tracked leave-one-virus-out artifact already reports negative
  lift for the relevant taxa under a true pathogen holdout, using this
  repository's own chance-floor definition. So this is external confirmation of a
  null that is already documented, which is a legitimate and publishable thing to
  do. It is not a differentiator and must not be framed as one. Note also that
  the external benchmark files carry no virus column, so contamination cannot be
  audited from them directly and must be established by joining peptides back to
  the training corpus.

- **[PROPOSED] Permissive structure backend, piloted.** Verdict:
  CONDITIONAL-GO. Priority: LOW. Target stage: 3.
  Compute target: local GPU at pilot scale; burst GPU only if the pilot clears.
  Insertion points: a new rule between the dataset QC rule and the GNN training
  rule in `pipeline.smk`, writing the existing distance-matrix cache contract
  defined in `src/gnn/graph_builder.py` plus a provenance sidecar; the training
  rule then takes its sentinel as an input and the spatial-adjacency flag in
  `config.yaml` is flipped.
  Prerequisites, all six: the gitignore entry above; the backend isolated in its
  own environment and never added to the runtime lock, following the per-rule
  conda pattern the external predictors already use; alignments precomputed once
  for the fixed allele panel and the invariant light chain rather than a local
  sequence database; weights fetched by pinned URL and checksum following the
  existing verified-fetch script; the code and weights license verified in its own
  right rather than inherited from the predecessor release; and the rule shipped
  in the same change as the adapter.
  Exit gate: on a pilot of at most 500 peptides, per-residue confidence and real
  contact features move peptide-grouped AUC-PR by more than the cross-fold
  standard deviation. If they do not, the conformational-ensemble,
  elastic-network and surface-atlas candidates are closed rather than deferred.
  Rationale: this is the only item in the portfolio that could make the word
  structural true rather than aspirational. The current structural module
  fabricates idealised coordinates analytically and ignores the allele argument
  it is given, by its own comment, and no experimental coordinates exist anywhere
  in the tree. Two proposal premises here were checked and do not hold: Blackwell
  GPU support is already shipped and exercised in this tree rather than being an
  open risk, and the graph layer needs no compiled geometric extensions. The real
  cost the proposal omits is alignment generation, which in its naive form needs
  sequence databases far larger than a virtual disk should carry; the allele panel
  is fixed and small, so precomputing a handful of alignments once removes that
  blocker entirely.
  Explicitly not proposed: benchmarking against the comparative-modelling script
  in this tree. It cannot import its upstream package, by its own docstring, and
  it requires a registration-keyed academic dependency. Benchmark against
  experimental structures instead. That script should also be given a disposition
  of its own: it is reachable from no rule and is a third orphan alongside the
  panel optimizer and the conformal calibrator.

- **[PROPOSED] Machine-readable run manifest.** Verdict: CONDITIONAL-GO.
  Priority: LOW. Target stage: 1. Compute target: none.
  Insertion points: a new rule whose inputs mirror the default target, emitting
  one manifest per run; all paths written through `src/provenance_paths.py` so
  that no workstation path is ever recorded.
  Prerequisites: pin a JSON canonicalisation and test it, because an unpinned one
  makes any content hash over the manifest unreproducible - the same defect class
  as an unrecorded hash seed.
  Exit gate: the manifest validates against a vendored schema using the already
  direct `jsonschema` dependency; its content hash reproduces byte-identically
  across two runs on the same inputs in separate processes; and no emitted field
  contains an absolute path.
  Rationale: there is no run manifest today - the workflow files contain no
  manifest or provenance emission at all. Most of what such a manifest would
  carry already exists and is CI-gated, scattered across the artifact-integrity
  helpers, the generated dependency manifest, the release-bundle file list and
  the rule graph's own declared inputs and outputs; the one genuinely missing
  piece is a machine-readable statement of empirical error bounds, whose content
  exists only as prose. Build the manifest as itself. A standards-shaped envelope
  is then a serialisation of it, which is the correct order; building the envelope
  first means building the manifest anyway, inside a wrapper.
  Explicitly not proposed: a regulatory credibility card. Its honest-framing
  premise does not hold against this tree, which makes no regulatory claim - the
  only regulatory mentions anywhere are a disclaimer and a description of a third
  party's benchmark. Its proposed label is weaker than the research-use-only and
  not-for-clinical-use statements already carried at several surfaces, so adopting
  it would loosen the disclaimer while raising regulatory adjacency. Its content
  duplicates the model cards, the limitations statement and the claims register,
  and the real-versus-simulated half is already machine-readable in the
  standardized-output columns. By this repository's own publication rule, a
  mapping table asserting alignment with ten named principles is ten public-facing
  claims, each needing a citation and a scope boundary, re-verified whenever
  either side changes.

---

## Not carried forward, and why

Recorded so that these are not re-proposed without new evidence. A declined item
here is a decision, not an oversight.

- **Cross-allele peptide-disjoint splits.** Already built, already enforced. The
  splitter groups on the bare peptide string regardless of allele restriction, it
  raises rather than degrading when the grouping key is withheld, and an
  out-of-fold frame that does not name it fails the generalization gate as a
  precondition before any metric is computed. Scheduling this would invite
  re-implementing a tested, gate-enforced invariant.
- **Retrospective temporal holdout.** Not implementable. No date column exists in
  the corpus. Replaced by the prospective timestamp policy above.
- **Paired receptor-specificity benchmarking.** Out of scope on the biology. The
  prediction target differs from this pipeline's by an expectation over an
  unobserved receptor repertoire, and no reparameterisation maps a
  receptor-independent score onto it. Receptor sequence columns exist in the
  schema but reach no production feature set.
- **Self-peptidome integration as a binary feature.** The equivalent feature is
  already implemented as a non-production feature mode and was already measured
  as slightly harmful; see the earlier proposal document's self-proteome section
  and the tracked leakage audit for the figures. The identified ceiling is the
  exact-match binary lookup, which this proposal keeps while swapping the data
  source. It therefore does not meet that section's own stated revisit condition,
  which is graded identity. A separate integrity hazard applies: the proposed
  dataset is the one over which this repository published a false claim about a
  competitor's negative-set construction, logged in the claims register. Routing
  it into this project's own negative set would reproduce the construction it
  wrongly alleged. If revisited at all, the deliverable is graded identity on the
  existing corpus first, and presentation filtering second, never as a negative.
- **Assay-modality and ascertainment debiasing as a modelling layer.** Declined
  once already, on measurements this audit independently reproduced. Inverse
  propensity weighting needs observed covariates; the candidate metadata is
  either empty, sparse, or a one-to-one row identifier, and the one column with
  broad coverage is dominated by a single value. Conditioning on assay modality
  also risks encoding the selection mechanism rather than removing it, since the
  study key is recorded as confounded with label. The salvageable part is
  measuring the skew in the existing bias audit, which already has a home there
  and under the bias-mitigation entry in `ROADMAP.md`.
- **Elastic-network mobility descriptors.** The inputs do not exist. The
  structural module fabricates coordinates as a uniformly spaced line plus three
  fixed planes and ignores allele identity, so a contact-topology method would
  return the same mode spectrum for every peptide of a given length, yielding a
  constant column. Attaching a biophysical name to a quantity containing no
  biophysics is the failure class this repository has already had to retract
  twice. Revisit only downstream of the piloted structure backend, and only if
  that pilot clears its exit gate.
- **Evolutionary escape-barrier score.** The formulation takes a minimum over a
  large mutant set of a model score drop, which is the least robust statistic
  available, selects precisely the mutant where the model errs most, and carries
  no error bar - and the underlying model is at or below chance across pathogens
  under a true holdout. The language model's zero-shot fitness is also weakest on
  exactly the families in this panel: overlapping reading frames, where a single
  substitution's true cost falls on two proteins a per-protein model cannot see,
  and positively selected antigenic sites, where the sign of a conservation
  penalty inverts. The repository's pinned checkpoint is the smallest variant,
  not the one proposed, and the proposed one is registered without a pinned
  revision, which the resolver refuses. The one defensible first step is a
  published calibration study against external deep-mutational-scanning
  benchmarks, on its own merits, before any score is built - and the license of at
  least one proposed benchmark is pharma-originated and unverified, which is the
  highest commercial-blocker risk in the portfolio.
- **De-immunization advisory mode.** The intracellular scoping is correct biology
  and the exclusion of exogenous antibody risk is the right boundary. But the
  training support is not there: the relevant capsid taxon contributes a handful
  of rows, all labelled negative, several under restrictions absent from the
  binding panel, and the model does not transfer between closely related human
  viruses. The mode would also invert the error cost onto false negatives, which
  demands calibration on a distribution the model has never seen. The scope guard
  above is the piece worth keeping.
- **Acquisition-function plate selection.** The deliverable already exists as an
  integer-program panel selector over conformal lower bounds with a coverage
  objective that already penalises redundancy, and the fixed plate sizes are a
  parameter of it. With no wet-lab label-return channel there is no sequential
  decision problem for an acquisition function to solve. Epistemic uncertainty is
  also not identifiable here: the scorer is not Bayesian, and the conformal
  module's own docstring states that its intervals are not confidence intervals
  and that their coverage decreases as the calibration set grows, so maximising
  interval width would select by calibration-set sparsity rather than by model
  ignorance. The genuine open item is the missing caller already recorded in
  `ROADMAP.md`.
- **Surface mimicry atlas.** Two unmet prerequisites - the self-peptidome item is
  declined and no experimental coordinates exist - so a surface computed over
  fabricated geometry would retrieve artifacts, and a similarity claim drawn from
  it would be a homology statement wearing a biophysical label. The vector-search
  library also carries community-built rather than upstream-published wheels,
  which collides with the hash-pinning and upstream-provenance discipline.
- **Second MHC class branch.** Declined on scope. The boundary is enforced at
  four ingestion points and regression-tested, and every production feature
  assumes a closed short register: the peptide validator enforces a narrow length
  window that the other class's ligands exceed, and the contact-position helper
  hardcodes offsets from both termini. This is a second pipeline sharing a
  repository, not an extension of this one, and it would double a solo
  maintainer's surface with no shared feature code. The correct move is the
  opposite one - harden the class lock at the inference surface, where today
  there is none.
- **Oncology neoantigen branch.** Deferred rather than declined. Still the same
  class and the same processing pathway, but a different problem domain that the
  README already distinguishes, driven by self-versus-mutant discrimination and
  patient-specific restriction that an allele-blind model does not support.
  Revisit only after cross-pathogen transfer is better than chance.

---

## Audit hygiene notes

One item found during the audit that is not an expansion and not a defect in code,
recorded so it is not lost:

- `STATE.md` is referenced by several tracked documents and scripts but is not a
  tracked file. Those references should either be repointed or removed.
