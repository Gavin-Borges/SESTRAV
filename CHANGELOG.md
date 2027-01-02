# Changelog

All notable changes to the SESTRAV project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

> **Why the subsection headings repeat in this section.** `[Unreleased]` holds several
> runs of `### Added`, `### Changed`, `### Fixed` and `### Security` headings, each opened
> at a different time, so a heading marks where a block of entries was opened rather than
> being the one home for its category. They are deliberately left unconsolidated: a divider
> further down, explained by the note beside it, marks where everything below was staged as
> `## [2.1.0] - 2026-08-07` and folded back here on 2026-08-10, and merging across it would
> relabel which batch an entry belonged to. Entries inside a block are not in date order.

### Added
- **Failure-case tests now pin the advisory gate's scope, the advisory watch's
  acknowledgements and the proteome record guard.** An entry in
  `environments/accepted_advisories.toml` covers one (id, package, lock) triple and nothing
  wider. `tests/test_check_lockfile_advisories.py` now takes the three fields together and
  judges by the exit code of `tools/check_lockfile_advisories.py`: the exact triple is
  accepted, and one wrong field, fields taken from separate entries, and wildcard, prefix
  and suffix near misses are each refused. `tests/test_triage_watch_report.py` judges
  `tools/triage_watch_report.py` the same way: an acknowledgement that matches no row fails
  its own job and not the other one, and an `IN_RANGE` row is refused however exactly it is
  named. `tests/test_fetch_viral_proteomes.py` is new and runs the guard in
  `scripts/fetch_viral_proteomes.py` on synthetic records, without network access: each of
  the four axes wrong alone and in every combination, a record with no `GN=` field, and
  responses that are not FASTA. None of the three guards changes here.
- **`docs/proposals/2026_expansion_candidate_audit.md`** - records verdicts on a proposed
  portfolio of dry-lab expansions, assessed against the tree on 2026-12-31. Nothing in it
  is scheduled, approved or promoted. As audited on that date it lists five blocking
  prerequisites ahead of the portfolio, none of them a feature, and it restates no measured
  figure. `ROADMAP.md` gains one entry recording the audit.

### Disclosed, not fixed
- **Three bootstrap paths resample rows rather than peptide groups, so the intervals and
  p-values they produce are too narrow wherever a peptide carries more than one row.**
  `bootstrap_metric` in `scripts/evaluate_per_virus.py`, `_bootstrap_resample_indices` in
  `src/statistical_bootstrap.py` and `_paired_bootstrap` in
  `scripts/compute_binding_only_comparison.py` each draw row positions with replacement and
  none groups by peptide, while the second module's own docstrings say it resamples peptide
  indices. Measured on the tracked out-of-fold artifacts: 35,555 rows carry 16,344 distinct
  peptides, 6,841 peptides hold more than one row and account for 73.3% of them, and within
  such a peptide every row carries the same score in both feature modes, so the paired
  per-row delta has an intraclass correlation of 1.0000. Point estimates are unaffected,
  `scripts/compute_tier_a_paired_bootstrap.py` is unaffected because its partition holds one
  row per peptide, and nothing is regenerated or withdrawn here. Recorded as
  `docs/claims_register.md` D48, which also carries the per-virus widening estimates, the two
  viruses whose rows are already one per peptide, and the four that publish no per-virus
  interval at all because they carry no positives. The code fix and the artifact
  regeneration are open.

### Fixed
- **Eight false or stale statements in the claims register are annotated with their measured
  replacements.** The originals are kept visible and marked, per this repository's
  annotate-do-not-delete convention, and no row changes status, id or count. **Wrong when
  written, now retracted:** ES1 reported EBV AUC-ROC rising to 0.656 and PASSING the
  Amendment 6 threshold, against a measured 0.711 all-negatives and 0.556 decoy-free, which
  is the column the gate has read since #538, so the verdict is FAIL; ES1 also attributed a
  limitation to D3, which is the GNN promotion-gate row in Section 1 and contains no
  occurrence of "allele", where the statement it rests on is BA4 in Section 3. D48 put the
  resample-with-replacement class at eight tracked non-test modules "re-verified by file";
  it is ten, re-derived here module by module and enumerated, the unassessed remainder is
  seven rather than five, and no re-verification had happened. D48's Limitation column
  separately estimated the interval widening with sqrt(rows / distinct peptides), the
  EQUAL-cluster design effect, on clusters running 1 to 22 rows at a coefficient of
  variation of 0.7665; measured by peptide-cluster bootstrap against a row bootstrap, 30,000
  draws per arm and three replications, the pooled widening is 1.6195 +/- 0.0035 on AUC-ROC
  and 1.5775 +/- 0.0034 on AUC-PR, between sqrt(n/G) = 1.4749 and the unequal-cluster
  reference 1.8584, so every factor in that column is a lower bound biased low in a known
  direction and not a neutral estimate. D24 called one function the single source of the ECE
  definition where three independent implementations exist, which is the measured cause of
  the HIV-1 ECE disagreement between two tracked artifacts: a half-open against a closed
  final bin, HIV-1 being the only virus of sixteen with rows at a score of exactly 1.0.
  **True when written, overtaken since:** D37's "no implementation hit of any kind" for
  conformal prediction, superseded two days later by D40 and disclosed until now only in
  that row's Limitation column; D20's "no tracked artifact is repaired", overtaken by
  `215e207`, whose mode-10 out-of-fold export carries the post-fix protein mapping and is
  the eighth file in a sweep that enumerated seven; D30's "still none of these are
  corrected", of which #899 corrected two of five; D29's "what they lack is a
  provenance-generating script", overtaken about six hours later the same day by `30f75a6`.
  **Narrowed by measurement:** D48 left open whether any reported comparison changes its
  sign or its exclusion of zero; under a peptide-cluster bootstrap of 50,000 draws per
  partition all three published partitions of
  `results/binding_only_comparison_mode31_vs_mode10.csv` keep both, 0 of 50,000 draws
  falling on the far side of zero in any of six cases, while
  `results/per_virus_eval_v5_mode31.csv` was not recomputed and stays open. Nothing is
  regenerated. **Re-anchored:** the two model-card line pointers in D16's Limitation column,
  which #899 left one line short, now cite quoted content instead of a number, which lowers
  this file's exempt-ledger citation count rather than holding it at the ceiling.
- **The proteome fetcher now verifies what came back, not just what was asked for.**
  `scripts/fetch_viral_proteomes.py` built its provenance sidecar from the loop variables,
  so a wrong accession produced a sidecar that looked healthy, and nothing compared a
  returned record's gene, length or organism against the documented value. That is the
  mechanism behind the CMV accession corrected in the previous entry, and it left the other
  six on-demand panels equally unguarded. Every fetch is now checked on **four independent
  axes before anything is written** - returned accession, `GN=` gene, residue count and
  `OX=` NCBI taxon - with the expectations carried beside each accession and measured from
  the shipped files rather than assumed. The sidecar now records the returned identity
  alongside the requested one.
  **The taxon axis is the one that was not obvious and the one that matters.** An accession
  can return the documented gene and the documented residue count and still be the wrong
  organism. Verified against all 25 records across the seven panels: 25 verified, 0
  failures. Verified negatively too - the guard rejects the original `P16785` response on
  accession, gene and length at once; rejects a genuine PR8 hemagglutinin supplied where the
  H3 record is documented, which **only** the taxon axis catches; and rejects a one-residue
  change. Failure raises `ArtifactIntegrityError`, already a `RuntimeError` subclass the
  fetcher's `main` catches, rather than a bare assertion `python -O` would discard. See
  register row D45.
- **Two panels shipped a record from a different strain than the panel claimed, and one
  reader-facing caveat pointed the wrong way.** The influenza panel is documented as
  uniformly A/Puerto Rico/8/1934 H1N1; its hemagglutinin `P03437` is **A/Aichi/2/1968,
  subtype H3N2** (taxon 387139), while the other three records are PR8 (taxon 211044). The
  subtype caveat told readers HA predictions would not generalize to H3N2 **when the shipped
  HA is the H3N2 record** - it is inverted to state that HA predictions are H3-specific,
  not deleted, because three of four records genuinely are PR8 and a reader needs to know
  which is the exception. The dengue panel asserted three times that `P29991` is the New
  Guinea C reference strain; it is **strain 16681-PDK53**, the live-attenuated derivative of
  strain 16681, and 16681 is a different strain from NGC.
  **No sequence is replaced, deliberately.** 197 of the 445 active corpus rows sourced to the
  influenza panel are substrings of the H3 record and of no other record in it, and 1,000 of
  1,855 DENV rows were cut from the 16681-PDK53 record; replacing either would leave those
  rows unreproducible from their declared source, which is the defect D44 discloses for CMV.
  Also corrected here: PB1-F2 documented at 90 AA against a shipped **87**, with its derived
  9-mer window count corrected from 83 to **79**; and the HBV panel's introductory sentence,
  which claimed uniform genotype D subtype ayw while its own table correctly disclosed one
  genotype D subtype adw and one genotype C subtype ad. See register row D47.
- **Three accessions in the antigen reference table named real UniProt entries for entirely
  unrelated proteins.** `P03204`, listed as EBNA3A, is `EBNA6_EBVB9` - nuclear antigen 6,
  which is EBNA3C. `P03205`, listed as EBNA3B, is `GP42_EBVB9` - Glycoprotein 42 at 223 aa,
  an envelope glycoprotein documented as a latent nuclear antigen. `P06929`, listed as HPV18
  E5, is `VE6_HPV1` - protein E6 of Human papillomavirus type 1, wrong on protein, gene and
  virus type together. The table now names what the panels ship: `P12977`, `P03203`,
  `P06792`. **None of the three appears in any shipped FASTA**, so unlike the CMV case there
  is no propagation: every panel was built from the correct accession and only this reference
  table was wrong. The EBV panel also holds **nine** records and was documented as eight; the
  ninth, `Q04360` (ICP27 / BMLF1, 479 aa), carries the gold-standard epitope `GLCTLVAML` and
  is now documented. The `panel8` filename is left alone because corpus rows join on it. See
  register row D46.
- **The EBV LMP2 reference file contained a mouse virus.**
  `data/consensus_sequences/EBV/EBV_LMP2_P12908.fasta` held `VP2_POVMC` - minor capsid
  protein VP2 of Murine polyomavirus, 319 aa, taxon 10637. It is replaced by the genuine
  `LMP2_EBVB9` record (`P13285`, 497 aa), which was already in the tree in the EBV panel, so
  no fetch was needed. Measured reach: the mislabelled file contained **zero** of v5's 250
  unique EBV positives; the correct record contains **37**. No code path reads
  `data/consensus_sequences/`, so nothing propagated. While there, `data/README.md` described
  that directory as serving peptide generation in one place and binding-matrix assembly in
  another, neither realised in code, and claimed the HPV16 files hold E2, E5, E6 and E7 where
  only E6 and E7 exist.

### Fixed
- **The CMV panel's pp50 slot named the wrong UniProt record, and the correction orphans 180
  committed training rows.** `P16785` is `LTP_HCMVA` - large tegument protein deneddylase,
  gene UL48, 2,241 aa - while `docs/antigen_accessions.md` documented that slot as
  pp50 / UL44 / 433 AA and the panel tuple in `scripts/fetch_viral_proteomes.py` carried the
  comment "UL44 DNA polymerase processivity factor" beside it. Both descriptions were right;
  only the accession was wrong, which is what makes this a transcription error rather than a
  choice. Corrected to `P16790` (`VPAP_HCMVA`, UL44 DNA polymerase processivity factor,
  433 aa), read from UniProt directly before the edit rather than from a secondary source.
  **The error was live, not cosmetic.** This repository's own pp50 epitope `VTEHDTLLY`
  occurs in none of the four CMV records as shipped, and occurs at position 245 of `P16790`.
  After the re-fetch `data/proteomes/CMV_AD169_panel4.fasta` totals 2,391 residues, the exact
  sum of the four lengths the table claims; as shipped it totalled 4,199, because UL48's
  2,241 residues stood where pp50's 433 belong.
  **Two committed artifacts were built from the wrong record and are disclosed rather than
  regenerated** (register row D44 carries the measurements; their disposition is a pending
  owner decision). `data/immunogenicity_dataset_v5.csv` holds 300 rows sourced to this panel,
  all label 0 and all `allele_matched_nonbinder`; **180 of them are substrings of `P16785`
  and of no other record in the panel, and none of the 180 occurs anywhere in `P16790`**, so
  they can no longer be reproduced from the file they name as their source. All 180 are
  active: 0.506% of the 35,597-row active pool, 0.654% of its 27,542 active negatives, and
  **none appears as a positive anywhere**, so no label contradiction arises and the rows stay
  valid as scored non-binders - what is false is their provenance. Separately,
  `models/v5/rf_oof_predictions_mode10.csv` carries 190 rows with `protein` `LTP_HCMVA`, 187
  of them label 0 and **3 label 1**: positives attributed to a protein that was never meant
  to be in the panel.
  **No gate caught either, and that is the finding worth keeping.**
  `tools/check_dataset_provenance.py` judges the corpus against its own sidecar, and nothing
  in this repository relates the corpus to the proteome FASTAs it was cut from, so this swap
  fails no check. `scripts/fetch_viral_proteomes.py` writes the *requested* accession and
  name into the provenance sidecar without ever comparing the *returned* record's gene or
  length against the documented value - the proximate mechanism that let a wrong accession
  stand for six months and that leaves the other six on-demand panels equally unguarded.

### Security
- **fastjsonschema raised to 2.22.3 in all three locks that pin it, for a critical
  advisory published the same day.** GHSA-pjxj-h9q3-8gpw (critical, 2026-12-31) lists
  2.22.2 as the fix for the range `>= 2.0, < 2.22.2`; `environments/requirements-ci.txt`
  pinned 2.21.2 and `environments/requirements.lock` pinned 2.22.1, both inside it, while
  `environments/requirements-ci-render.txt` pinned 2.22.2, outside it. All three now pin
  2.22.3, the newest release. It is transitive through `nbformat` in every case, so the two
  compiled locks carry a floor with its exit condition and the hand-maintained tier-4
  closure records why it must not be re-pinned lower.
  **Only `advisory_watch.yml` saw this.** PyPI's own feed reported 2.21.2, 2.22.1, 2.22.2
  and 2.22.3 as clean on 2026-12-31, so both pip-audit gates passed; the watch added on
  2026-12-30 found it on its second scheduled run, one day old. That is the third time in
  two days that GitHub's database carried an advisory PyPI's feed did not.
  GHSA-36vg-4xc4-c286 (medium, same day) covers `<= 2.22.3` with no patched release, so no
  bump clears it, and nor do two others the same maintainer published hours later. All three
  are now risk-accepted: GHSA-4cv5-8hf8-jcq6 (**Critical**, arbitrary code execution from a
  schema key, affects 2.22.3), GHSA-m93g-h9gg-h869 (**High**, quadratic backtracking in the
  `email` format regex) and GHSA-36vg-4xc4-c286 (Moderate, `$id` scope collision bypasses
  validation). None has a patched release.
  **None is reachable as this repository uses the package, and that is measured rather than
  asserted.** fastjsonschema is pinned only transitively through `nbformat`, which calls
  `fastjsonschema.compile(schema)` with no `detailed_exceptions` argument - so the default
  `True` stands, and the Critical fires only at `False`. The eight schemas nbformat ships are
  the only ones compiled, and across all eight there are **zero `$id` keys**, **zero `format`
  keys** and no `dependencies` keyword, which removes the trigger for each of the other
  advisories including the fixed one. Nine entries in
  `environments/accepted_advisories.toml` (three advisories x three locks) and one row in
  `environments/acknowledged_advisory_rows.toml`, for the advisory whose affected-versions
  field is prose and cannot be parsed, all point at a single register entry.
  **Two of the three sit above the band SECURITY.md's own severity table calls
  risk-acceptable**, which only a Medium is; Critical and High require a patch or a
  documented mitigation, and with no release to move to the mitigation relied on is the
  measured non-reachability. The register entry says so in those words rather than quietly
  widening the policy.
  The co-install divergence baseline in `tests/test_workflow_coinstall_pin_divergence.py`
  shrinks by one: `fastjsonschema` leaves the `ci.yml:test` group, because the two files
  that job installs into one environment, `requirements-ci.txt` and
  `requirements-ci-render.txt`, moved UP to the same 2.22.3 and now agree.
- **biopython 1.89, pyyaml 6.0.5, hypothesis 6.177.3, fastapi 0.168.4 and uvicorn 0.58.0**,
  compiled through `tools/update_dependencies.py`. Dependabot proposed the same five in PR
  #892 and its recompile dropped `setuptools==84.2.1` and `cuda-toolkit==13.0.3.0` from
  `requirements.txt` altogether, because its pip-compile runs without `--allow-unsafe`; four
  required checks and the freshness gate caught it ("setuptools==84.2.1 is pinned in
  requirements.in but missing from the compiled output"), and it was closed. setuptools is
  floored at 84.1.0 for GHSA-xmj3-9gf7-h52w, so the drop was a real regression and not a
  cosmetic one. Recompiled here with the repo's own wrapper, exactly these five pins move,
  across `requirements.txt`, `environments/requirements.lock` and the api, demo, ci, security
  and semgrep locks that carry them; setuptools and cuda-toolkit are untouched. PyPI's feed
  reports no advisory against any of the five. **No security fix is claimed**: in particular
  uvicorn 0.58.0 does NOT bound the websockets empty-fragment path recorded in the register -
  measured on 2026-12-30, one connection still held 200,001 empty fragments open under both
  0.54.0 and 0.58.0 - so that acceptance and its re-review triggers stand unchanged.
- **Dependabot stops proposing `python-dateutil`.** It is the eighth package to reach
  `environments/requirements-ci-render.txt`, the hand-maintained tier-4 closure, through a
  grouped update: PR #830 was closed unmerged on 2026-11-02 for exactly the reason #312,
  #396, #397, #515, #517, #569 and #571 were. The name is now in both pip `ignore:` lists,
  added before the next PR rather than after it. No pin moves. The structural fix remains the
  path-scoped step in `dependency-lockfile-check.yml`; this list is keyed by package name, so
  it can only ever be one name behind, as its own comment says.
- **semgrep 1.179.0 to 1.190.0, retiring five of the seven override lines.**
  `environments/semgrep-overrides.txt` lifted the OpenTelemetry family past semgrep's own
  `opentelemetry-api~=1.37.0` for CVE-2026-114603 and CVE-2026-126360. semgrep 1.188.0 and
  later declare `opentelemetry-api~=1.45.2` themselves, which is exactly the exit condition
  those five lines carried, so they are gone and the family resolves from semgrep's metadata
  at 1.45.2 / 0.66b2 - closing the version span the file used to record, where the api sat at
  1.45.2 while the exporters stayed at 1.45.1. The advisory floor is still policed, by
  `tests/test_dependency_tooling.py`, which fails any recompile that walks the family back.
  `mcp` and `wcmatch` stay overridden: 1.190.0 still declares `mcp==1.29.0` and
  `wcmatch~=8.3`. The lock gains `opentelemetry-instrumentation-logging` and `structlog`,
  which 1.190.0 requires, and loses `ruamel-yaml-clib`, which it no longer declares.
  Measured on Linux / Python 3.11 with each lock installed `--require-hashes --no-deps`: the
  blocking custom-rules scan ran the same 7 rules over the same 249 files with 0 findings and
  exit 0 under 1.179.0 and 1.190.0. The advisory `p/python` scan was NOT re-run - the
  registry is unreachable from the machine this was measured on - so that half is unmeasured,
  as it was for the wcmatch moves.
  **mcp 1.x ends at 1.30.0**, since the project moved to 2.x, so that exit condition can now
  be met only by a semgrep release that adopts mcp 2.x.
- **Four files no longer say the maintainer can bypass the required checks.** The bypass list
  of ruleset `16846770` has been empty since 2026-12-28, but comments in
  `dependency-lockfile-check.yml`, `digest_portability.yml` and
  `lock_manifest_coverage.yml`, and the Branch-Protection row of
  `docs/SCORECARD_REMEDIATION.md`, still gave the old bypass as a live fact. Each now states
  the reason that still holds; no trigger or check changes. The disabled
  `tools/apply_protection.sh` gets the same dates.
- **No workflow expands a template inside a script.** `docker.yml` and `fuzzing.yml` were the
  last two to write `${{ ... }}` into a `run:` block; both now pass the values through `env`.
  Neither value was attacker-controlled. A new test keeps it that way.
- **An unaccepted advisory in any lock now fails the `pip-audit` job.** The step that
  audits every tracked lock (`tools/audit_all_locks.py`) was `continue-on-error`, by an owner
  ruling of 2026-10-17 that it first run green for one week. It found nothing on any run on
  `main` from 2026-12-10 to 2026-12-21, so that condition is met. The gap it left showed on
  2026-12-30: the critical pyarrow advisory was pinned only in
  `environments/requirements-demo.txt`, which the job's other gate does not read, so three
  runs on `main` printed it and passed. The job is still not a required status check, so a
  new advisory turns it red without holding an unrelated pull request.
- **The SBOM is written with the standard library, and pip-licenses is gone.**
  GHSA-v5g4-rj82-j6hf (medium) covers the pinned pip-licenses 5.5.5, and its fixed release,
  6.0.2, joins every license field a package declares, which put whole license texts in the
  table. The new `tools/write_sbom.py` reads the same installed metadata, so pip-licenses,
  prettytable and their lock `environments/requirements-sbom.txt` are removed. Its 132 rows
  match the previous files in name and version, and in license for all but `mhcgnomes`,
  which pastes the full Apache text into its license field and is now listed by that text's
  first line; `docs/DEPENDENCY_LICENSES.md` therefore has one line per package.
- **The demo lock moves pyarrow from 25.0.1 to 26.0.1, for a critical flaw in the Brotli
  decoder it bundles.** Dependabot alert #221 (critical, opened 2026-12-30 UTC) reports an
  out-of-bounds write in Brotli, "Node2Shell", against pyarrow in
  `environments/requirements-demo.txt`, the only lock that pins it; Brotli itself is a line
  in no lock. The all-locks step of the `pip-audit` job reported the same pin that day as
  PYSEC-2026-4322, fixed in 26.0.1, but that step does not fail the job. pyarrow arrives
  through streamlit 1.66.1, which requires `pyarrow!=25.0.0,<27,>=10.0.1`, so the new floor
  `pyarrow>=26.0.1` in `environments/requirements-demo.in` resolves to 26.0.1. Scorecard's
  `Vulnerabilities` alert (#15) listed two advisories on that commit, a Brotli one and the
  accepted Pillow one, so it can improve but stays open until Pillow ships a fix.
- **The locks move filelock from 4.3.0 to 4.7.0 and python-multipart from 0.0.32 to
  0.0.37.** The new advisory watch found six advisories against the old pins on its first
  live run (2026-12-30 UTC): GHSA-57mj-2m8m-5rrq, GHSA-fc9f-wpf7-548x and
  GHSA-wr33-425q-xc9r (low) for filelock, and GHSA-2mhv-3mch-9wvq (low),
  GHSA-qj86-fwff-p8c8 and GHSA-v2qr-c7qm-5hwr (medium) for python-multipart. PyPI's feed
  listed none of them that day. filelock is in five locks and python-multipart in two;
  floors in the `.in` files keep a recompile from undoing either.
- **The published SBOM now reports setuptools.** `pip-licenses` leaves out setuptools, pip
  and wheel unless `--with-system` is passed, so `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` listed 131 packages and named setuptools nowhere, although
  `environments/requirements.lock` pins setuptools 84.2.1 behind a security floor raised for
  GHSA-h35f-9h28-mq5c and GHSA-xmj3-9gf7-h52w. A supply-chain artifact that omits a package
  floored for advisories understates the project's posture to anyone reading it. The
  `python-sbom` job passes `--with-system` and both committed artifacts gain the row;
  measured with the pinned pip-licenses 5.5.5 against setuptools 84.2.1, which it reports as
  `MIT`. pip and wheel stay out through `--ignore-packages`.
- **The locks move anyio from 4.14.2 to 4.17.0, closing GHSA-g36m-r6gw-cj73.** The advisory
  (High, CVSS 3.1 7.5, published 2026-11-19) covers `>= 4.5.0, <= 4.16.0`: a `command` given
  to `run_process()` or `open_process()` as one `os.PathLike` was run through the shell, so
  an untrusted component of that path was command injection. anyio 4.17.0, uploaded
  2026-12-29T22:16:40Z, is the first release outside that range and its notes list the fix
  (#1501); measured on Python 3.13 on Linux, a crafted path ran the injected command under
  4.14.2 and raised `FileNotFoundError` under 4.17.0. The risk acceptance recorded in
  SECURITY.md since 2026-11-21 rested on no tracked code calling anyio and no package in
  these locks passing a single path, which still held; this lift ends it, inside the 7-day
  High target from the release. `python tools/update_dependencies.py --target anyio` moved
  that one pin in `requirements.txt`, `environments/requirements.lock`,
  `environments/requirements-api.txt`, `environments/requirements-demo.txt` and
  `environments/requirements-semgrep.txt`, and changed nothing else.
- **A daily job asks for the advisories nothing else here reports.**
  `.github/workflows/advisory_watch.yml` runs three checks, none of them a required status
  check. `tools/watch_upstream_advisories.py`, until now run by hand, lists each pinned
  Python package's own repository advisories, the kind that covered tornado and
  python-dotenv unnoticed. The new `tools/watch_action_advisories.py` does the same for
  every GitHub Action pinned by commit SHA, for which Dependabot raises no alert, and also
  reads GitHub's advisory database; this closes the register's entry on that gap. The new
  `tools/check_register_dates.py` fails once a date in the new
  `environments/register_dates.toml` has passed, and the test suite fails while a
  Risk-Acceptance Register entry has no row there.
- **The watch fails only on a finding nobody has read.** Its first live run, on PR #884,
  reported ten rows no tool can compare with the pin, because upstream's own range or
  patched text does not resolve (`<= 3.1.57` as a patched version, `Pillow 12.1.1`, a
  sentence). They recur on every run, so the job would never have been green. The new
  `tools/triage_watch_report.py` judges each `--json` report against the new
  `environments/acknowledged_advisory_rows.toml`, matched on the job, the advisory, the
  package and the pinned version: a version bump re-opens a row, an entry that matches
  nothing fails its job, and an `IN_RANGE` row is always refused. The watch now also runs on
  pull requests that change a lock.
- **The action watch no longer drops an advisory that names no action.** An entry in
  GitHub's database with an empty name or free text in place of `owner/repo` was skipped
  and the run could print `PASS`; it is now an `UNPARSABLE` finding.
- **The Pillow acceptance of 2026-12-29 is also recorded under its GHSA id.** The watch did
  not match the entries keyed `CVE-2026-137940`, so the accepted row counted as a finding.
  `environments/accepted_advisories.toml` gains the same four locks under
  `GHSA-rr9w-vmjp-9cg9`; the decision, its reasons and its date are unchanged.
- **The Risk-Acceptance Register records three acceptances that have ended.** The websockets
  acceptance (GHSA-6m5v-9gmr-5665) lapsed on 2026-12-13 and is marked resolved by version;
  the related uvicorn path it described stays open and is not accepted, re-measured
  2026-12-30 with uvicorn 0.54.0 and 0.58.0. The acceptance of the missing advisory signal
  for SHA-pinned GitHub Actions expired on 2026-12-18 with the gap still open. The anyio
  acceptance (GHSA-g36m-r6gw-cj73) ended when anyio 4.17.0 shipped the fix on 2026-12-29;
  the locks move to it in a separate change, due by 2027-01-05. The Pillow entry's date for
  the `pillow>=13.0.0` floor is corrected to 2026-10-22, and
  `environments/accepted_advisories.toml` no longer says it is empty or shows an example
  `register_entry` that its own check would refuse.
- **The documentation describes the merge rules in force since 2026-12-28.** `Protect Main
  Branch` requires nineteen status checks instead of seven, has an empty bypass list and
  allows squash merges only, and a second ruleset refuses direct updates of `main`.
  `SECURITY.md` lists the nineteen and re-tiers its CI gate map; `CONTRIBUTING.md` now
  points there instead of keeping a copy, and `README.md`, `ARCHITECTURE.md` and four files
  under `docs/` no longer call required checks advisory.
- **`POST /score` answers a malformed value with 422 instead of 500.** A lone surrogate
  escape, NaN or a deeply nested array in the body made FastAPI's default validation
  handler raise while it echoed the value back, so the client got 500 and the log a
  traceback. `api/main.py` now returns the same 422 body without each error's `input`, so
  clients no longer see the rejected value. Measured over HTTP on Python 3.13 with the
  locked fastapi 0.165.0, starlette 1.11.2 and uvicorn 0.54.0: each of the three went from
  500 and 83 or more log lines to 422 and one.
  `tests/test_api_validation_error_is_renderable.py` covers it.
- **CodeQL analyses the workflow files.** The `CodeQL Static Analysis` job names `actions`
  beside `python`, in the same job, so the required check keeps its name.
  `tests/test_codeql_scans_the_workflows.py` pins both.
- **The commit-citation check measures a pull request from its base branch (#880).** A
  squash merge discards the pull request's own commits, so a document citing one passed
  `Cited commits resolve` in the pull request and would have failed on `main` and on every
  later pull request. `.github/workflows/doc_commit_refs.yml` now passes
  `--reachable-from origin/<base>` on a pull request; a push to `main` still measures from
  `HEAD`. Cite the pull request number instead.
- **The build backend is pinned by a test (#880).** `tests/test_build_backend_is_pinned.py`
  fails the required `test (3.13)` check when `pyproject.toml` names a backend other than
  `setuptools.build_meta`, adds a `backend-path` or another build requirement, or when a
  `setup.py` or `setup.cfg` appears. The release workflow runs that backend before any
  approval.
- **The CI render lock moves tornado from 6.6.1 to 6.6.2, and the semgrep tool lock moves
  python-dotenv from 1.2.2 to 1.2.5, closing four repository advisories that no scanner here
  reports.** tornado 6.6.2 lists fixes for GHSA-qg25-9j46-q7p4 / CVE-2026-156148 (the
  maintainer rates it moderate, CVSS 6.8; OAuth 1.0a login hijack through a relative
  `callback_uri`), GHSA-f7gj-7hhr-3588 / CVE-2026-156149 (quadratic-time regular expression in
  `linkify`) and GHSA-hgp3-38vh-pv72 / CVE-2026-156150 (`SimpleAsyncHTTPClient` sends a
  streamed request body to a redirect target), all published 2026-12-02. python-dotenv 1.2.5
  fixes GHSA-3f4c-pq79-c39p / CVE-2026-142609 (high, CVSS 7.3, published 2026-12-26):
  `dotenv list` with `--format=shell` or `--format=export` prints variable names unquoted, so a
  crafted `.env` can run commands when a shell evaluates that output. Neither package is
  imported by a tracked Python file, and nothing tracked runs the `dotenv` command. No other
  tracked lock pins either one. On 2026-12-29 PyPI's own vulnerability feed listed nothing
  against tornado 6.6.1 or python-dotenv 1.2.2. In
  `environments/requirements-ci-render.txt`, which is maintained by hand, only tornado's
  version and hashes change: all 43 files PyPI publishes for 6.6.2 are hashed. On Linux with
  Python 3.13, `pip install --require-hashes` of that lock into a clean venv installs 6.6.2,
  `pip check` is clean, and nbclient runs a notebook on the python3 kernel;
  `quarto render docs/results_report.qmd` was not run locally. python-dotenv reaches the
  semgrep lock through mcp and pydantic-settings, so `environments/requirements-semgrep.in`
  now floors it at 1.2.5, and `tools/update_dependencies.py --ci-env semgrep --target
  python-dotenv` moved that one package and nothing else.
- **Pillow 13.0.0's ImageMath divide-by-`-1` trap is risk-accepted in the four locks that pin
  it, which turns the `pip-audit` job green.** GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940 (medium,
  CVSS 4.0 base 5.7, CWE-190), published 2026-12-22, is the only finding `pip-audit` reports on
  `main`: `ImageMath`'s `DIV_I` and `MOD_I` macros guard against a zero divisor but not against
  `INT32_MIN / -1`, which overflows and raises a hardware divide exception, and a mode-`I` image
  carrying `INT32_MIN` comes from a crafted TIFF. OSV lists no patched release and names 13.0.0
  as the last affected version, and 13.0.0 is still PyPI's newest, so there is no version to
  move to. It is not reachable here: no tracked Python file imports PIL, and pillow is pinned
  only because matplotlib requires it, in `requirements.txt`, `environments/requirements.lock`,
  `environments/requirements-api.txt` and `environments/requirements-demo.txt` (the demo lock
  also via streamlit). The eight tracked files that import matplotlib all set the `Agg` backend
  and write figures SESTRAV has just rendered; none reads an image the pipeline did not write,
  none evaluates an ImageMath expression, the Streamlit demo has no file or image input, and the
  pipeline's only data inputs are FASTA, CSV and YAML. `SECURITY.md` gains a Risk-Acceptance
  Register entry carrying the measurement and a re-review trigger, and
  `environments/accepted_advisories.toml` gains four entries for (`CVE-2026-137940`, `pillow`),
  one per lock, each pointing back to it; the entry with no `lock` field covers
  `environments/requirements.lock`, which is the lock the fail-closed
  `tools/check_lockfile_advisories.py` step judges. The acceptance lapses when Pillow publishes
  a release the affected range excludes, or at 2027-01-21, the end of the 30-day Medium target
  from publication, whichever comes first. No pin moves.
- **starlette moves to 1.11.2 in the five locks that pin it, closing four advisories that no
  feed carried.** `requirements.txt`, `environments/requirements.lock`,
  `environments/requirements-api.txt` and `environments/requirements-demo.txt` go from 1.10.0,
  and `environments/requirements-semgrep.txt` from 1.3.1. The maintainer published all four in
  the starlette repository on 2026-12-18 and 2026-12-19: GHSA-g2cf-gvmv-xqv6 / CVE-2026-155725
  (high, fixed in 1.11.0), where a multipart request names any Python codec as its charset and
  can hold the event loop; GHSA-r9ph-x68w-rx5r / CVE-2026-155940 (medium, 1.11.1), where a route
  also matches its path with a trailing newline; GHSA-c375-xmjr-3hg8 / CVE-2026-156195 (medium,
  1.11.2), slow matching of path segments that hold more than one parameter; and
  GHSA-x93w-7jmp-whwp / CVE-2026-152758 (low, 1.11.2), NTFS alternate streams served by
  `StaticFiles` on Windows. GitHub's advisory database returned 404 for each on 2026-12-22, so
  Dependabot reported none. `api/` reaches the second only: `/health%0A` returned 200 on 1.10.0
  and returns 404 on 1.11.2, and nothing in this repository restricts access by path in front of
  the API. A multipart POST to `/score` was refused with 422 without the form parser running. For
  the demo this was read from streamlit 1.66.1's source, not run: its upload route parses forms,
  after an XSRF check and an active-session check, so the first is reachable there, and the
  fourth only on a native Windows run that serves a file with an alternate stream.
  `environments/requirements-lock.in` gains a `starlette>=1.11.2` floor, and
  `tests/test_dependency_tooling.py` holds every hash-pinned lock that pins starlette to it.
  Compiled with `tools/update_dependencies.py --target starlette`; no other pin moves.
  `docs/sbom.json` and `docs/DEPENDENCY_LICENSES.md` are regenerated from the new lock.
- **urllib3 moves to 2.8.1 in the seven locks that pin it, and sqlalchemy to 2.0.59 in the two
  that do, closing five advisories that GitHub's advisory database did not carry.** urllib3 goes
  from 2.8.0 in `requirements.txt` and, under `environments/`, `requirements.lock` and the `api`,
  `demo`, `ci`, `pip-audit` and `semgrep` locks. That closes GHSA-rhw4-jf8v-p749 /
  CVE-2026-141412 (high), proxy headers sent to the target server after a low-level redirect;
  GHSA-8qhf-47q9-4g2j / CVE-2026-141413 (high), a multi-member gzip body whose data repeats;
  GHSA-3964-798m-7ccq / CVE-2026-141414 (high), a negative chunk size that buffers without limit;
  and GHSA-c576-wqhc-7pm8 / CVE-2026-141415 (medium), an endless loop under brotlicffi. The
  last one lists 2.8.1 as fixed, but the fix itself is brotlicffi 1.2.1.0. The second and third
  are reachable from `src/external_predictors.py` (NetChop and TAPreg) and
  `src/verify/iedb_multi_virus_extractor.py` (IEDB) if one of those servers, or something able to
  answer for it, sends a hostile body. Measured against a loopback server that declares a chunk
  size of -1 and sends 200 MB: on 2.8.0 each of the three callers read all of it before failing,
  and on 2.8.1 each failed before the first megabyte. The first needs a redirect setting that
  requests turns off, and the fourth a package that no lock pins. sqlalchemy goes from 2.0.51 in
  `environments/requirements.lock` and 2.0.50 in `environments/requirements-ci.txt`, closing
  GHSA-r8f3-r58r-x62g (high), where an untrusted SQL identifier can break out of its quoting. It
  arrives through snakemake, which opens a database only under `--persistence-backend db`, and
  nothing here passes that. `environments/requirements-lock.in` raises its urllib3 floor to 2.8.1
  and gains `sqlalchemy>=2.0.59`, and `tests/test_dependency_tooling.py` holds every hash-pinned
  lock to both. Compiled with `tools/update_dependencies.py --target urllib3`, then
  `--target sqlalchemy`; those two compiles move no other pin. `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` are regenerated from the new lock.
- **docutils moves to 0.23.2 in the two locks that pin it, closing CVE-2026-144963 and
  CVE-2026-144966 (Dependabot alerts 216 and 217).** `environments/requirements.lock` and
  `environments/requirements-ci.txt` go from 0.22.4. CVE-2026-144963 / GHSA-c3cf-rq9c-2hg9 (high)
  is TeX injection in the LaTeX writer through image URIs, and CVE-2026-144966 /
  GHSA-v94f-35v7-v735 (medium) is script injection in the HTML writers through image alt text.
  Both were published on 2026-12-04 and are fixed in 0.23.1, so the high one missed the 7-day
  target in `SECURITY.md`, which was 2026-12-11. docutils arrives only through snakemake, which
  renders report captions with it under `snakemake --report`; nothing in this repository runs that
  or imports docutils. snakemake 9.27.2, the newest release, still declares `docutils<0.23`, so
  both locks now compile with `--overrides environments/docutils-overrides.txt`, which states when
  to retire it. Neither lock satisfies snakemake's own metadata while it stands, so every install
  of either must pass `--no-deps`. The install in `.github/workflows/iedb_benchmark.yml` was the
  one that did not, and now does. snakemake never uses the LaTeX writer. In a
  `snakemake --report` run on Linux, a script in the alt text of an `.svg`, `.swf` or `.mp4`
  caption image reached the report unescaped under 0.22.4, where it could run in a browser, and
  was escaped under 0.23.2. `tests/test_dependency_tooling.py` holds both locks at 0.23.1 or
  later, fails an install of either without `--no-deps`, now in `singularity.def` and `README.md`
  too, and fails once the pinned snakemake admits the fix. `pip install ".[pipeline]"`
  resolves from `pyproject.toml` and still selects docutils below 0.23. No other pin moves.
  `docs/sbom.json` and `docs/DEPENDENCY_LICENSES.md` are regenerated from the new lock.
- **The required Bandit check no longer takes options from a `.bandit` file in a pull
  request's own tree.** The `Run Bandit` step of `.github/workflows/security.yml` now runs
  `bandit -r . -ll --ini /dev/null -x ./tests/,./.ci_test_venv/,./.venv/,./build/`. With no
  `--ini`, bandit 1.9.4 searches every scan target for a file named `.bandit`, without
  applying `-x` to that search, and loads the one it finds, so a pull request could add
  one, under the excluded `tests/` tree included, to narrow or switch off the tests the
  job runs and leave `Bandit Security Scan` green. Given `--ini`, bandit skips that search
  and reads only the file named; `/dev/null` holds no `[bandit]` section, so bandit logs
  "Unable to parse config file" and loads no option from it. Measured with bandit 1.9.4
  on Windows, where an empty file and Git Bash's `nul` stood in for `/dev/null`: a planted
  `tests/.bandit` skipping B307 made a scan with one planted B307 finding exit 0 without
  `--ini` and exit 1 with it; not run on Linux. The Bandit command that
  `tests/test_scanner_configs_are_root_only.py` pins now carries `--ini /dev/null`, and
  the test's cases built from it follow, with three new ones: an abbreviated `--in x.ini`
  and the command as it stood before this change each differ from the pin in `--ini`
  alone, and a later `--ini /dev/null` overriding an earlier `--ini x.ini` reads as the
  pinned command. The `Makefile`'s `bandit` target passes the same flag and quotes the new
  command. `SECURITY.md`'s Register entry on the required Bandit check is marked resolved,
  and the CI gate map's `Bandit Security Scan` row records the gap as closed. No
  dependency changes.
- **The semgrep tool lock moves bracex from 3.2.4 to 3.4 and wcmatch from 13.0 to 13.0.2, closing
  four advisories that GitHub's advisory database did not carry.** bracex 3.3 fixes
  GHSA-pp9p-82pw-f8cj (high), a brace group of long zero runs that can backtrack for over a
  minute. wcmatch 13.0.1 fixes GHSA-pr9p-wrrx-w388 and GHSA-q36h-9cxh-6vvp (medium; slow matching
  and unbounded memory under EXTMATCH), and 13.0.2 fixes GHSA-h4vr-vm2g-mqw3 (medium; slow
  matching under NUMRANGE). None is reached as semgrep is used here: semgrep 1.179.0 calls
  wcmatch only through `glob.globmatch` with `GLOBSTAR` and `DOTGLOB`, and wcmatch calls bracex
  only under `BRACE`.
  bracex 3.3 and later need Python 3.11.5, and uv reads a bare 3.11 as 3.11.0, so
  `tools/update_dependencies.py --target bracex` exited 0 without moving the pin. The semgrep spec
  now compiles for 3.11.5, and `tests/test_tool_locks_match_their_job_python.py` accepts a patch
  release whose minor version the installing jobs select. The wcmatch line of
  `environments/semgrep-overrides.txt` becomes `wcmatch>=13.0.2,<14`; wcmatch 13.0.2 requires
  `bracex>=3.4`, so one compile moves both, and no other pin moves. On Linux the custom-rule scan,
  the advisory `p/python` scan and the rule fixtures gave the same results under both locks.
  `tests/test_dependency_tooling.py` holds the lock at wcmatch 13.0.2 and bracex 3.3 or later.
- **The semgrep tool lock moves wcmatch from 11.2 to 13.0, closing GHSA-5fhc-4v76-7q52
  (medium, no CVE id).** With GLOBSTAR, wcmatch <= 12.0.4 matches a pattern with three or more
  `**` separated by other text in time that grows as a high power of the path length
  (regular-expression denial of service); 13.0 is the fix. 13.0 still leaves text that can match
  `.` or `..`, such as `.*`, between `**` slow under semgrep's flags, which set DOTGLOB without
  NODOTDIR; no custom rule has that shape, and the patterns of the registry `p/python` rules the
  advisory scan fetches were not read. The maintainer published the advisory in the wcmatch
  repository on 2026-12-01 and GitHub's advisory database did not carry it on 2026-12-02, so
  Dependabot did not report it. semgrep 1.179.0, the pinned release, and 1.187.0 both declare
  `wcmatch~=8.3`, so the wcmatch line of `environments/semgrep-overrides.txt` becomes
  `wcmatch>=13.0,<14` and the lock is recompiled with
  `tools/update_dependencies.py --ci-env semgrep --target wcmatch`. Exactly one pin moves: wcmatch
  13.0 requires `bracex>=3.2.3`, which the locked bracex 3.2.4 meets.
  `tests/test_dependency_tooling.py` raises the semgrep lock's wcmatch floor to 13.0. Installs of
  that lock stay `--no-deps`.
- **`SECURITY.md`'s Risk-Acceptance Register records two time-boxed justifications for
  Medium findings from the 2026-11-04 internal audit, and a decision not to renew the
  websockets acceptance.** The required Bandit check could read a `.bandit` file from a
  pull request's own tree, and the register records that gap, accepted until the `Run
  Bandit` step passes `--ini /dev/null` or until 2026-12-18 (UTC). GitHub Actions pinned
  by commit SHA raise no Dependabot alert, and the register records that detection gap,
  and the critical advisory on the publishing action that the gap left unalerted, until a
  scheduled check runs on `main` or until 2026-12-18 (UTC). The websockets
  GHSA-6m5v-9gmr-5665 acceptance is not renewed: it ends at 2026-12-13T13:42:23Z, when it
  is to be marked resolved by version, with the uvicorn websockets-sansio path named as an
  exposure it does not accept. No workflow, test or dependency changes.
- **`scripts/run_prime_wrapper.py` now resolves the native PRIME binary only at the
  installer's own root, and no longer runs a PRIME it finds beside itself or on PATH.**
  The wrapper previously searched the current directory, `./`, `../PRIME2.1/` and
  `~/PRIME2.1/`, then asked `where`/`which PRIME` for the first PRIME on PATH, and
  executed whatever that found; it is reached from a plain `snakemake` run through
  `standardize_outputs.smk`, so a file placed at `../PRIME2.1/PRIME` or
  `~/PRIME2.1/PRIME`, a `PRIME.exe` in the working directory on Windows (whose search for
  a bare name includes the working directory unless `NoDefaultCurrentDirectoryInExePath`
  is set), or a PRIME on any PATH entry ahead of the real tool could be executed in its
  place. A plain `PRIME` in the working directory was not itself run: on Linux a bare
  name is looked up on PATH only, and on Windows the extensionless file is not run by its
  bare name. Measured against an export of the previous tree, with a placeholder file in
  the working directory: the wrapper passed the bare relative name `PRIME` as argv[0],
  leaving the choice of file to the operating system's own search. The one location now
  accepted is `SESTRAV_TOOL_ROOT`, defaulting to `~/tools/sestrav_external`, plus
  `PRIME2.1/PRIME`, which is what `scripts/install_prime_wsl.sh` and
  `scripts/install_prime_wsl.py` write and the same path the WSL route already probed and
  exec'd; a `.exe` of that one file is still accepted, as before, and no installer in this
  repository produces one. Under the installers' default root, none of the four removed
  directory locations is one they write. The removed PATH lookup did serve one install,
  which this change gives up. On Windows, `where` could not have found a PRIME installed
  inside WSL, because the installers' only lasting PATH change is a line appended to
  `~/.bashrc` inside WSL and neither touches the Windows PATH. But `which` ran on Linux
  and inside WSL, where a pipeline started from an interactive shell inherits that
  line's PATH: Ubuntu's stock `~/.bashrc` returns before it only for a non-interactive
  shell. So a Linux or WSL user who installed under a non-default `SESTRAV_TOOL_ROOT`,
  and runs the pipeline from an interactive shell without exporting that variable, used
  to get real PRIME through `which` and now gets simulated scores (`simulated=1`, exit
  0). Neither installer records the variable anywhere, so such an install has to export
  `SESTRAV_TOOL_ROOT` at run time. The simulation fallback when PRIME is absent is
  unchanged, including its exit status and its `simulated=1` rows.
  `tests/test_run_prime_wrapper_resolution.py` plants placeholder files named PRIME in
  all five retired locations under `tmp_path`, stubs `subprocess.run` and
  `subprocess.Popen`, and asserts that none of them is ever argv[0] of any call, that no
  `where`/`which` call is made, that the installer-root file is used when present, and
  that the absent case still simulates. No PRIME is installed on this workstation, so the
  behaviour of a real PRIME run is unmeasured and unchanged by this entry.
- **A new test fails if a tracked file would reconfigure bandit, pytest or ruff from
  outside the repository root, or would put code where the blocking scanners do not
  look.** bandit, given no `--ini`, loads a `.bandit` it finds anywhere under its target,
  pytest takes its configuration from the first of seven candidate files on the way up
  from `tests/` that counts, and ruff lints each file with its closest config, so a pull
  request could narrow the Bandit job, the required test job or the lint by adding a
  file, without touching a workflow. `tests/test_scanner_configs_are_root_only.py` fails
  if a `.bandit` is tracked at any depth; if any of pytest's candidates (`pytest.toml`,
  `.pytest.toml`, `pytest.ini`, `.pytest.ini`, `pyproject.toml`, `tox.ini`, `setup.cfg`)
  is tracked other than the root `pytest.ini` and a section-free root file, or a root
  `pyproject.toml`, `tox.ini` or `setup.cfg` carries a pytest section; if a
  `conftest.py` is tracked off its two-entry allowlist, or an allowlisted one binds at
  module level a name pytest reads from it (any `pytest_*` name, which covers every hook
  and `pytest_plugins`, or `collect_ignore` or `collect_ignore_glob`) by a `def`,
  `async def` or `class`, an assignment (plain, annotated, augmented, unpacked or a
  walrus), a `for` or `with ... as` target, a `type` alias, an import or a `match`
  capture, or declares one `global` anywhere in the module, or uses one as a
  comprehension target at module level, or holds a `from ... import *`; a name set at run
  time through `globals()`, `setattr` on the module or a module-level `__getattr__` is
  not read, though pytest 9.1.1 honours all three; if a `ruff.toml`, a `.ruff.toml` or a
  nested `pyproject.toml` with a `[tool.ruff]` table is tracked; if the `run:` values in
  `.github/workflows/security.yml` hold other than exactly one line with `bandit` as its
  first word, or any line holding the word `bandit` in another position (`echo bandit
  ...`, `true bandit ...`, an assignment before it, or `python -m bandit`, which `-m`
  lets a `bandit` module or package at the checkout root replace), or the exclusion
  bandit would take from that line is not exactly
  `./tests/,./.ci_test_venv/,./.venv/,./build/`, compared whole so that a widened list
  fails as a narrowed one does (each `run:` value is read as YAML folds it and split into
  words at spaces and tabs, a line-ending backslash joining the next (a line where
  `bandit` is quoted or joined to another character, such as `'bandit'` or `(bandit`, is
  not read as naming bandit), and the words after `bandit` are parsed with bandit 1.9.4's
  options declared, so an abbreviated `--excl`, an attached `-x./src/`, a combined `-llx`
  and the last of several values count as bandit counts them; a word on that line holding
  any character but ASCII letters, digits and `._,/=:+@%-`, such as a quote or `$`, fails
  rather than being guessed at); if any other value bandit's parser reads from that line
  differs from the pinned command
  `bandit -r . -ll --ini /dev/null -x ./tests/,./.ci_test_venv/,./.venv/,./build/` (its
  targets, `-r`, the `-l` and `-i` counts or any other option), so that adding
  `--exit-zero`, `-s`, `-t`, `-c`, `-h` or `--version`, dropping or changing `--ini`, or
  changing a target or a level, fails and names the option, while equivalent spellings
  such as `--recursive` or `-l -l` pass, as does a bare `-o`, which parses as no `-o`;
  if the step that runs bandit, or its job, sets `continue-on-error` to a value PyYAML
  does not load equal to false, so that an expression fails while values such as `0`,
  `no` and `off` pass (how GitHub reads those was not measured); or if that step's `run:`
  is more than the bandit line, the step carries a key other than `name`, `run` and
  `continue-on-error` (such as `if`, `working-directory`, `shell` or `env`), its job a
  key other than `name`, `runs-on`, `timeout-minutes`, `steps`, `continue-on-error` and
  `permissions` (such as `if`, `needs`, `defaults`, `env` or `container`), or the
  workflow sets `defaults` or `env`; if a job that runs bandit is not named exactly
  `Bandit Security Scan`, the context the required check matches, or another job in that
  file carries that name or a name holding `${{` (apart from every `run:` value in that
  file, which is read for the word `bandit` as above, the workflow's triggers, `runs-on`,
  the other jobs' keys but `name`, the jobs of other workflow files, and what the job's
  earlier steps check out, install or export are not read; how GitHub resolves a context
  two jobs report was not measured); if anything is tracked under
  `build/`, `.venv/` or `.ci_test_venv/`, or code outside `tests/` imports `tests` or
  `build` by an absolute import or by an `import_module` or `__import__` call naming a
  literal module, read through an import alias and as the `name=` keyword too; or if a
  tracked `.py` file would not parse on Python 3.11, the version the Bandit job runs,
  which skips such a file and still exits 0. On Python 3.12, 3.13 and 3.14, `ast.parse`
  with `feature_version=(3, 11)` rejects PEP 695 syntax but accepts the PEP 701 f-strings
  and the third level of format-spec nesting that 3.11 refuses, so on those versions the
  test adds two checks for them: one reads each f-string replacement field as a single
  span of source text, tracking nested braces, and fails on what 3.11 refuses there (the
  enclosing quote, a backslash, a comment, a line break inside a single-quoted
  f-string's field, or a conversion not followed immediately by `:` or `}`), and one
  walks the syntax tree for the nesting. The check as first written read the fields one
  token at a time, and agreed with the 3.11 grammar on all 7,690 generated f-string
  sources it was compared against; a later comparison over 1,100 further generated
  sources found 156 that it accepted while CPython 3.11.15 refuses them, on CPython
  3.13.15 and 3.14.7 alike, where two adjacent string tokens merge into the closing
  quote (`f'''{'a'''}'''`) or a conversion is not followed immediately by `:` or `}`
  (`f"{x!r }"`). On those two interpreters the current check disagrees with 3.11.15 on
  none of the 1,100; on 3.11 itself `ast.parse` is the 3.11 grammar, so the extra checks
  do not run. The test runs inside pytest, so a pytest configuration file added in the
  same change could deselect it; pinning the workflows' own configuration is separate
  work.
- **The upstream advisory watch now reports doubtful pins it counted as FIXED, and lock
  lines it skipped.** Where this differs from the entry below that adds the watch, this one
  is current. A pin outside a range that no version satisfies (`>= 2.0, < 1.0`,
  `= 1.0, = 2.0`) is UNPARSABLE. A pin that would have read FIXED is now UNDETERMINED when
  it is above a range's upper bound and the entry has a patched-versions text that does not
  resolve it (`< 3.0` patched `3.2` no longer clears 3.1); when it is outside a range whose
  `= X` clause stands beside others, unless it is above X and the patched versions resolve
  it; when it is outside a range while a patched version at or below the lower bound, even
  one written inside a clause the watch cannot otherwise read (`1.26.19 (backport)`,
  `urllib3-1.26.19`), is above it; or when it has a non-zero epoch. Such a version counts
  on any release line, since it shows the range is incomplete below its lower bound, so
  against `>= 2.0.0, < 2.2.2` patched `2.2.2, 1.26.19` the pin 1.25.11 is UNDETERMINED too.
  That does not apply where the readable patched versions at or below the lower bound
  resolve the pin on its own release line, read as the entry below reads a list of several:
  against `>= 1.8.0, < 1.8.2` patched `1.8.2, 1.7.4, 1.6.2` the pin 1.6.3 is FIXED, since
  1.6.2 is the fix on its line, while 1.6.1, below it, is UNDETERMINED. A list holding a
  clause the watch cannot otherwise read has no such exception, whether a version is
  written inside that clause or not, since such a clause may be the fix on the pin's line:
  with `1.6.9 (backport)` or `see notes` added to that list the pin 1.6.3 is UNDETERMINED,
  as it is against `1.8.2, 1.7.4 (backport), 1.6.2 (backport)`. A patched version
  at or below a range's lower bound no longer resolves a pin, so against patched `1.9` the
  pin 2.5 is now IN_RANGE for `>= 2.0` and UNDETERMINED for `= 2.0`. Beside an IN_RANGE row,
  another entry's unread or unresolved row for the same advisory and pin is now reported
  too, so accepting the advisory cannot hide it; the two patched-version doubts about a
  pin outside an entry's range are not, since the IN_RANGE entry answers them, unless the
  doubting entry's own range carries an `= X` clause: such a doubt is then kept beside the
  IN_RANGE row, accepted or not, so against `= 2.0, < 3.0` patched `1.8.2, 1.7.4, 1.6.9`,
  beside an accepted `>= 1.0` entry, the pins 1.7.0 and 1.7.4 both fail the run, where
  before only 1.7.4 did. The watch prints at most one doubt per advisory and pin, so in an
  advisory with three or more entries the row shown for a pin can be a different entry's
  than before; such a run fails either way. Locks are
  now read the way pip joins their lines, so indented or spaced pins and a second version
  of a package under another marker are checked, and a line that can install something
  other than one exact PEP 440 version of a named package (`===1.0.tar.gz` is a local file
  to pip) is printed as UNREAD and makes the run exit 2. On a live run over the 16 locks
  on 2026-11-29, four rows moved from FIXED to UNDETERMINED (one aiohttp, two GitPython
  and one pillow advisory, whose patched-versions texts are `4.14.2` against `<= 3.14.1`,
  `<= 3.1.57` twice and `Pillow 12.1.1`), the other 414 rows were unchanged, no line was
  UNREAD and the exit code stayed 1. All four pins are above the first patched version
  GitHub's global advisory database gave that day (aiohttp 3.14.2, GitPython 3.1.57 for
  both advisories, pillow 12.1.1); the repository advisories' patched text is malformed or
  names another release. An acceptance cannot clear an UNDETERMINED row, so these four
  recur until upstream corrects that text.
- **Pull-request diffs now show the JSON files that hold the reference a gate checks
  other files against, which `.gitattributes` had collapsed along with every other JSON
  file.** Its `*.json linguist-generated=true` marks every JSON file generated, and GitHub
  hides a generated file's diff by default (GitHub Docs, "Customizing how changed files
  appear on GitHub"), so a change to such a file was collapsed exactly where a weakening of
  its gate would be reviewed. Lines at the end of `.gitattributes` unmark them with
  `-linguist-generated`, the form that page gives, and `git check-attr` now reports them
  `unset`: `docs/line_citations.json` (`scripts/check_doc_line_citations.py`),
  `docs/qualifier_bindings.json` (`scripts/check_qualifier_bindings.py`),
  `data/immunogenicity_dataset_v5_provenance.json` (`tools/check_dataset_provenance.py`),
  `docs/strict_typing_ratchet.json` (`tools/check_strict_typing.py`),
  `data/validation_baselines.json` (the baseline `src/continuous_validation.py` compares
  against in `.github/workflows/iedb_benchmark.yml`), and every file that
  `scripts/check_digest_portability.py` reads for recorded digests, through five glob
  lines copied from its `PATTERNS`. The set was found by running `git check-attr` over
  every tracked JSON file and searching the workflows, `scripts/` and `tools/` for each
  name; the digest files needed that gate's own patterns, because it selects them by
  glob. `docs/sbom.json`, which `tools/check_sbom_freshness.py` checks against an
  artifact generated from the lockfile, stays collapsed. A new test,
  `tests/test_gate_json_files_show_in_pr_diffs.py`, checks with `git check-attr`, reading
  the index with the system and per-user attribute files switched off, that exactly these
  files are unmarked, that none is marked binary, and that the SBOM stays collapsed; it
  fails on the old `.gitattributes`.
- **The guard against untargeted bandit suppressions now also refuses three forms that
  name a test but that bandit reads as a blanket: `# nosecurity`, an id bandit does not
  know such as `# nosec B999`, and a comma-joined run such as `# nosec B602,B999`.**
  Bandit finds a suppression with a regex that has no word boundary after `nosec`, drops
  any id it does not know with only a logged warning, and keeps only the last id of a
  comma-joined run, so each of the three resolves to the empty set, which bandit reads as
  "skip every test on this line" (measured 2026-11-30 (UTC) with bandit 1.9.4's own
  parser). `tests/test_no_untargeted_nosec.py` accepted all three. It now reads each
  comment with bandit's two regexes, copied verbatim from bandit 1.9.4, against a frozen
  copy of bandit 1.9.4's 76 test ids, and accepts a comment only when it names at least
  one id and bandit reads every id it names, so `# nosec B602,B603`, which suppresses
  B603 alone, is refused too. Bandit also reads a word after the ids as a test name when
  it is one, so `# nosec B602 exec_used` suppresses B102 as well; the test therefore also
  freezes bandit 1.9.4's test names with the id each resolves to, and refuses a comment
  unless bandit reads exactly the ids it names. Both frozen copies work without bandit,
  as in CI's test job, which does not install it. Where bandit 1.9.4 is installed, the
  test also compares the copied regexes, the frozen ids and names, and its reading of
  each planted form with bandit's own, and runs bandit's parser on every scanned
  suppression. A check that never skips requires the frozen version to equal the bandit
  pin in `environments/requirements-security.txt`, so a bandit bump fails the suite until
  the ids and names are regenerated, with the command in the failure message. The scan
  covers `*.pyw` as well as `*.py`, bandit's default include. All 44 suppressions in the
  scanned tree pass unchanged.
- **A new test fails if any tracked content would be stored through Git LFS (security sweep
  finding N-09).** Git LFS commits a small pointer in place of a file and keeps the content
  elsewhere, so a gate that reads the committed blob, such as the diff-based path scan in
  `pii_scan.yml`, would see only the pointer. Nothing here uses LFS: the root
  `.gitattributes` is the only tracked one and assigns no `filter=lfs` (its one mention of
  "lfs" is the word "CRLFs" in a comment), git resolves no `filter` attribute for any
  tracked file, and no tracked blob is a pointer. The guard is cheap to trip: measured in a
  throwaway repository on a workstation where git-lfs is installed and its filter
  configured, staging a `.gitattributes` holding `*.bin filter=lfs` together with a `.bin`
  file stored the file as a pointer. `tests/test_no_git_lfs_content.py` reads each tracked
  `.gitattributes` for a `filter=lfs` line outside a comment, asks `git check-attr` for the
  `filter` attribute of every tracked path, which also follows a macro, and fails on any
  tracked blob that starts with the LFS pointer line. In throwaway repositories, a control
  holding a commented-out LFS rule and the pointer line inside a file gives no finding; a
  `filter=lfs` rule in a root or a nested `.gitattributes`, or reached through a macro,
  gives one finding in each attribute check; a pointer gives one in the blob check; and a
  rule matching no tracked file is seen by the line check alone.
- **`docs/pipeline/dag.svg` is now stored as UTF-8, and a new test fails if any tracked file
  is stored as UTF-16 or UTF-32 text (security sweep findings SCR-03 and S76-30).** The
  pipeline diagram was ASCII-only text written as UTF-16LE with no byte-order mark, under an
  XML declaration naming UTF-8, so git treated it as binary and a strict XML parser refused
  it: Python's expat 2.8.1 reports `encoding specified in XML declaration is incorrect` on
  the old file and parses the re-encoded one. Re-encoding changes no character: the
  UTF-16LE reading of the old blob and the UTF-8 reading of the new one are the same 7,864
  characters on 117 lines, all ASCII, with no CR and no byte-order mark. Nothing in the
  tracked tree names, regenerates or pins the file, so no other record changes with it. A
  UTF-16 or UTF-32 file puts a NUL byte beside every ASCII character, so a gate that matches
  ASCII patterns against a file's bytes reads past it. `scripts/check_secrets.py` already
  reads the wide encodings, but the path scan in `pii_scan.yml` greps the bytes of a diff:
  measured locally in a throwaway repository with that workflow's own diff options and its
  `/home/` pattern, a home-directory path on an added line of a UTF-8 file gave 1 hit and
  the same line written as UTF-16LE gave 0. The new test,
  `tests/test_tracked_text_is_not_wide_encoded.py`, reads every blob in the index, `data/`
  and `results/` included, and flags a blob that starts with a UTF-16 or UTF-32 byte-order
  mark, or holds a NUL byte, and decodes strictly in one of those encodings to text. The
  decode first drops a trailing partial code unit, so wide text whose byte count is not
  a whole number of code units is flagged too: a UTF-16LE or UTF-32LE body with one byte
  appended read as clean before that. A blob also counts as wide text when, over at
  least 16 code units, at least 95% of the bytes at the offset an ASCII character takes
  in each unit are printable ASCII, a tab, a line break, a vertical tab, a form feed or
  an escape, and at least 95% of the rest are NUL, which catches UTF-16 text holding
  U+0000, whose strict decoding the control-character rule rejects. A binary such as the
  tracked PNG images, which also hold NUL bytes, decodes to no such text, does not carry
  that byte pattern, and passes. On the tree before this change the test flagged
  `docs/pipeline/dag.svg` alone, and after it the test flags nothing. Its binary controls
  now include a four-byte blob that decodes strictly only in UTF-16BE, so the
  control-character rule is what rejects it, and a test fails if that rule stops being
  what decides it; the only binary control before was a 67-byte PNG, whose odd byte
  count failed every strict decode before that rule was reached. The `pii_scan.yml` path
  scan itself is unchanged. UTF-8 text holding a few stray NUL bytes is not flagged: a
  blob without a byte-order mark whose NULs are under 10% of its bytes, which holds no run
  of 16 UTF-16 code units each carrying one byte of ASCII text beside a NUL, and which
  decodes as UTF-8 to text once its NULs are removed, is set aside before the NUL-pattern
  readings. Two ASCII bytes pair into one UTF-16 code unit that is neither a surrogate nor
  a control, so without that rule 131 bytes of ASCII and one NUL read as UTF-16LE, and
  once the decode dropped a trailing partial code unit, 132 bytes and one NUL read as
  UTF-16BE as well. Text in another 8-bit encoding, such as cp1252, holding a stray NUL is
  still named. The cost is any blob that passes those tests while holding wide text, for
  example UTF-16 text whose every byte is ASCII text or NUL, such as hiragana from U+3041
  to U+307E with one newline, which is byte for byte ASCII text holding one NUL; and a
  UTF-8 file holding a UTF-16 segment without a byte-order mark that holds no run of 16
  code units each carrying one byte of ASCII text beside a NUL, such as one 15-character
  UTF-16LE line, which the test named before this change.
- **`api/main.py` now answers 400 to any request whose `Host` header is not `localhost`
  or `127.0.0.1`, as a defence against DNS rebinding.** Binding the API to 127.0.0.1
  keeps other machines out, not a web page the local user visits: a page that
  re-resolves its own hostname to 127.0.0.1 would have its requests to the API treated
  as same-origin by the browser, and could read every route. What was measured is the
  server's half: started on 127.0.0.1 with the locked fastapi 0.163.2, starlette 1.3.1
  and uvicorn 0.54.0, the API answered 200 to `Host: attacker.example:<port>` on
  `/health`, `/model-card` and `/openapi.json`. That a browser completes such an attack
  was not measured. A rebound request still carries the page's own hostname, so the app
  now runs Starlette's `TrustedHostMiddleware`, through fastapi's re-export, allowing
  those two names with or without a port; the same server then answered 400 to that Host
  on those three routes and on `POST /score`. Every Host the repository sends to a running API is
  on the list: the Compose healthcheck probes `http://localhost:8000/ready` and README.md
  documents `http://localhost:8000`. Nothing calls the API by its Compose service name
  (the demo makes no HTTP call), so no override was added, and a caller on `sestrav_net`
  that used `api:8000` would get 400; README.md now says so, and that `0.0.0.0:8000` and
  `[::1]:8000` get 400 too. How the middleware matches changed with the starlette pin.
  Starlette 1.3.1 matched the Host up to its first colon exactly and case-sensitively, so
  it allowed `localhost:evil` and refused `LOCALHOST`, and could not allow an IPv6 literal.
  Starlette 1.10.0, which replaced it in the lock, reads the Host as a name and an optional
  all-digit port and compares the name lowercased, so it refuses `localhost:evil`,
  `localhost:` and `localhost:8000:9` and allows `LOCALHOST` and `Localhost:8000`, as
  measured on Linux with fastapi 0.165.0 and uvicorn 0.54.0; it would allow `[::1]` if
  listed, but the service listens on IPv4 only, so it is not; only spellings of the two
  listed names are newly accepted. `tests/test_api_trusted_host.py` drives the ASGI app
  with foreign, empty, missing and loopback Hosts, checks that the middleware is installed
  once with exactly those two names, and checks the Compose healthcheck's own Host.
  `docs/threat_model.md` gains row T9, and its section 1, its section 3 boundary row and
  the demo's T8 row now point to it. The Streamlit demo is not covered by this change.
- **`api/main.py` now answers 413 to a request body larger than 16 KiB (16,384 bytes), so
  `/score` no longer reads, and echoes back, a body of any size.** Nothing in the stack
  capped a request body: uvicorn 0.54.0 has no body-size setting and Starlette's
  `Request.body()` reads every chunk. Measured on Windows with the locked fastapi 0.163.2,
  starlette 1.3.1 and uvicorn 0.54.0, a 64 MiB `/score` body whose `sequence` was the
  oversized field was read in full, sent with or without `Content-Length`, and answered 422
  with that value echoed in a 64.0 MiB response, while the server process's peak working
  set rose from 61.7 MiB to 318.1 MiB. `PeptideInput` bounds what the model reads, not the
  body: unknown keys are ignored, whitespace is free and a key may repeat. The longest body
  that carries only the two fields is 229 bytes, with every character written as a JSON
  escape, and the README example is 47; the cap is more than 64 times the former. A new
  pure-ASGI `BodySizeLimitMiddleware` answers 413 to a `Content-Length` over the cap before
  reading any body and 400 to one that is repeated or not all digits; otherwise it counts
  the body as it arrives and answers 413 once the count passes the cap, whatever
  `Content-Length` said. Under uvicorn that 400 is defence in depth: h11 answers a signed,
  non-numeric or over-20-digit `Content-Length`, or two different ones, with its own 400
  before the app runs, and merges two identical ones into one. The app is called only
  with a complete body within the cap, so a 413 never follows a response the app had
  started. The middleware runs inside
  `TrustedHostMiddleware`, so a foreign `Host` still gets 400 before the app reads any of
  its body. On the same stack after the change, 64 MiB bodies sent with `Content-Length`
  or chunked got a 39-byte 413 and the server's peak working set was 63.4 MiB, and a body
  at the cap reached `/score`, whose 422 echo is now bounded by the cap. Each of the
  middleware's refusals carries `Connection: close`, so uvicorn closes the connection once
  the response is sent. Without the header it kept a keep-alive connection open and read
  and discarded whatever body the client went on sending, without limit: on Linux with
  fastapi 0.165.0, starlette 1.10.0 and uvicorn 0.54.0, the versions locked then, a client
  that went on streaming a chunked body after reading the 413 had over 20,000 MiB accepted
  in 8 seconds, and one that had declared a 10^15-byte `Content-Length` over 6,000 MiB.
  With the header the same clients' writes were reset instead of being read without limit,
  after no more than the socket buffers could hold; a request pipelined behind a 413 is no
  longer answered, and `Expect: 100-continue` still gets the 413 before any body is sent. A
  client still uploading when the 413 is sent may see the reset instead of the 413: on
  Windows with the earlier pins, one that had sent `Connection: close` itself did; on Linux
  with the new pins, one that streamed without pausing read the 413 in each of three runs
  before its writes were reset. Starlette's 400 to a foreign `Host` sets no `Connection`
  header, so `CloseOnUnreadBodyMiddleware`, the outermost of the app's own middleware, adds
  `Connection: close` to any response passing through it that starts before the server has
  handed over the request's final body message. Without it, after that 400 uvicorn read and
  discarded whatever body the client went on sending: on the same stack, over 28,000 MiB of
  chunked body in 8 seconds and, after a declared 10^15-byte `Content-Length`, over
  6,500 MiB, in each of five runs. With it the client's writes were reset as after the 413,
  and a foreign-`Host` 400 to a request with no body closes the connection too. A
  response that starts after the whole body has been received is unchanged: two `/score`
  requests pipelined in one write were both answered and neither response carried a
  `Connection` header, and every `Host` measured in the entry above gets the same status
  as before. The cap keeps its own `Connection: close`, because a 413 sent on the chunk
  that completes the body comes after that final message. No setting widens the cap.
  `tests/test_api_body_size_cap.py` drives the ASGI app, the cap and the outer wrapper
  directly, checks that every refusal, the foreign-`Host` 400 included, carries one
  `Connection: close` and that a response the app sends after the body carries none, and
  pins the constant and the order of the three middlewares. Only the body is bounded:
  slow senders and many concurrent requests were not measured.
- **The demo's WebSocket now refuses any `Host` other than `localhost` and `127.0.0.1`, so
  a web page re-pointed at loopback by DNS rebinding no longer gets a demo session.**
  Binding `127.0.0.1` keeps other hosts out but not a page the local user visits: once the
  page's own name resolves to `127.0.0.1`, the browser connects to the loopback port with
  that name as `Host` and the page's origin as `Origin`, and with `server.allowedHosts`
  empty, streamlit's default, streamlit accepts the WebSocket that the demo's browser
  sessions run over. Measured on loopback with streamlit 1.66.1 (the demo lock's pin), from exports of
  the previous tree and of this one, launching `streamlit run app/demo.py`: a handshake
  shaped that way got 101 on the previous tree, and with a probe script beside its config
  a session and the script's output; with this change it got HTTP 403, as did the same
  `Host` with no `Origin` and a `Host` of `[::1]`, of a LAN-style address (`192.0.2.10`)
  or of a service name (`demo`), while `localhost` and `127.0.0.1`, with a matching
  `Origin` or none, still got 101 (with a matching `Origin` and the probe script, a
  session and its output too). That a browser completes such an attack was not measured.
  `app/.streamlit/config.toml` now sets
  `server.allowedHosts = ["localhost", "127.0.0.1"]`. In streamlit 1.66.1 it covers the
  WebSocket only: `/`, `/_stcore/health` and `/_stcore/host-config` still answered 200 to
  a foreign `Host`, and with `server.scriptHealthCheckEnabled` off (its default) no HTTP
  route runs a session or the script. 1.67.0, which the `[demo]` floor admits, adds agent
  API routes under `/_stcore/agent/`; with `server.enableAgentApi` on (off by default),
  its interact and MCP routes run a session over HTTP and refuse a `Host` outside the
  list. The WebSocket of a page whose origin streamlit allows is still accepted on any
  port, such as one served from `localhost` (an `Origin` of `http://localhost:3000` got
  101) or `127.0.0.1`. The list stops browsers only: a client that is not a browser, on
  this host or on any host that can reach the port, sends whatever `Host` it likes. A
  `--server.allowedHosts` flag, or the environment variable
  `STREAMLIT_SERVER_ALLOWED_HOSTS` (space-separated) or
  `STREAMLIT_RUN_SERVER_ALLOWEDHOSTS`, replaces the list.
  `Dockerfile.demo`'s CMD flags do not set
  it, so the container enforces it too: a browser that opens the demo as `localhost` or
  `127.0.0.1` is unaffected, and one that reaches it by any other name loads the page but
  gets no session (read from the files; no image was built). streamlit added the option in
  1.61.0, per its tagged `lib/streamlit/config.py` (absent from 1.54.0 to 1.60.0);
  launched from a throwaway `--target` install of each wheel, together with `toml` and
  `blinker` (both releases import them; the demo lock does not carry them), ahead of the
  demo lock's other packages and with `--global.developmentMode=false`, 1.61.0 refused
  the rebinding handshake and 1.60.0 logged that `server.allowedHosts` "is
  not a valid config option" and accepted it. So the `[demo]` floor in `pyproject.toml`
  rises from 1.54.0 to 1.61.0; the demo lock already pins 1.66.1 and does not change.
  `tests/test_streamlit_config_binds_loopback.py` pins the list, with weakened copies
  (absent, empty, `"*"`, an extra name), and fails if the floor admits any release from
  1.54.0 to 1.60.0. Streamlit reads `~/.streamlit/config.toml` and the working
  directory's `.streamlit/config.toml` before the file beside the script, and they decide
  every key that file leaves unset. Measured on loopback, launching
  `streamlit run app/demo.py` from the root of a checkout of the previous tree: with a
  working-directory file setting `server.enableCORS = false`, or a
  `server.corsAllowedOrigins` entry or `browser.serverAddress` naming another site, or
  with a `~/.streamlit/` file setting `server.enableCORS = false`, a handshake with a
  `localhost` `Host` and that site's `Origin` got 101. So `app/.streamlit/config.toml`
  also sets `server.enableCORS = true` (false admits a WebSocket from any origin),
  `server.corsAllowedOrigins = []` (each entry's hostname is admitted) and
  `browser.serverAddress = "127.0.0.1"` (once set, its hostname is admitted too), per
  streamlit 1.66.1's `is_url_from_allowed_origins`; with them each of those four
  handshakes got 403, a same-origin one still got 101, and the URL a bare launch prints
  stayed the `127.0.0.1` one. It also sets `server.scriptHealthCheckEnabled = false`,
  since true adds an HTTP route that runs the script, and
  `global.developmentMode = false`: true does not change which origins may open the
  WebSocket, but makes the HTTP routes that set a CORS header send
  `Access-Control-Allow-Origin: *` and the WebSocket handler stop the runtime on a
  `debug_shutdown_runtime` message. The test fails if any of those five moves, if any
  other tracked file sits in a `.streamlit/` folder, or if a line that is not a comment,
  in a tracked file other than `CHANGELOG.md`, `SECURITY.md` and `docs/threat_model.md`,
  names `server.address`, the Host list or one of the five, in any of the three spellings
  above or as the bare dotted name, or names an env file (`env_file:`, `--env-file`). For
  `server.address` alone it passes over five lines it lists, each matched whole in its own
  file: `Dockerfile.demo`'s `--server.address=0.0.0.0` (the container listens on every
  interface, and `docker-compose.yml` publishes the port on the host's `127.0.0.1` only),
  the config's `browser.serverAddress` line, a sentence in `app/demo.py`'s docstring that
  names the override, and two lines of `tests/test_check_dismissal_justifications.py` that
  read `http.server`'s `server_address`. It reads every tracked file, so a compose override
  file, a `compose.yaml`, a script the image's CMD calls or a Makefile target is covered,
  and a second test runs the same scan over a throwaway repository with planted files; a
  flag assembled from pieces at run time is not covered. In the image,
  `browser.serverAddress` makes streamlit print that one URL in place of its `Local URL`
  and `Network URL` lines, and its `External URL` line when it finds one (read from
  streamlit's `_print_url`; no image was built).
  `docs/threat_model.md` gains a dated paragraph and a T8 row, its T7 row adds the Host
  list and those five to the values it names beside the address and says the test fails
  if the address or any of those values moves, and its section 3 names a web page the
  local user's browser loads as untrusted.
  `SECURITY.md`'s websockets risk acceptance (GHSA-6m5v-9gmr-5665) gains a dated note: the
  advisory's frame pattern is not reachable from a page, by inference from the browser's
  WebSocket API and not measured, and the acceptance, its expiry and its re-review
  triggers do not change. A second dated note in its Scope records that `main` has pinned
  websockets 17.4 since #848, so the entry's 16.1.1 readings are as of 2026-11-28 and what
  it still accepts is the sans-I/O path 17.4 does not bound. The FastAPI service is not
  changed here.
- **The scoring API's allele check admits ASCII digits only.** `api/main.py` validated the
  `/score` allele against `^HLA-[AB]\*\d{2}:\d{2}$`, and pydantic's pattern check and
  Python's `re` both read `\d` as any Unicode decimal digit. Measured from the previous tree
  under Python 3.11.15 with pydantic 2.13.4, and under Python 3.13.15 with the versions
  `requirements.txt` pins (fastapi 0.163.2, pydantic 2.14.4, mhcflurry 2.2.1): an allele
  written with Arabic-Indic, extended Arabic-Indic, Devanagari, fullwidth or mathematical
  bold digits, all of them or one among ASCII digits, passed validation, `POST /score`
  answered 200 and the response echoed the string as sent. Nothing on the way converted it
  to ASCII: mhcgnomes and mhcflurry kept its digits, and mhcflurry's presentation predictor
  raised for it, so `binding_score` came back null, as it does for an ASCII allele the
  predictor has no sequence for. The pattern now reads `[0-9]` where it read `\d`, so such
  an allele is answered 422 before anything is scored; canonical alleles such as
  `HLA-A*02:01` still pass. `tests/test_api_allele_ascii_digits.py` checks digits from those
  five blocks, as every digit, one digit of the first pair or one of the second, against
  pydantic, against `re.fullmatch` and through the app, and pins the pattern string:
  putting `\d` back fails 61 of its 114 tests, putting it back in the second pair alone
  fails 21, and adding U+0660 to U+0669 to the class fails 13. The change also shortens
  the longest two-field body in the request-body cap entry above from 253 bytes to 229:
  the old figure counted each allele digit as a twelve-byte surrogate-pair escape of a
  digit outside the BMP, which only `\d` admitted, where an ASCII digit's escape is six
  bytes. The cap is still more than 64 times the longest body, and
  `tests/test_api_body_size_cap.py` now builds the 229-byte body, checks it validates, and
  checks that the 253-byte one is refused.
- **`SECURITY.md`'s anyio risk acceptance (GHSA-g36m-r6gw-cj73) records a weekly
  re-review, made on 2026-11-29 (UTC), one day after the first date the entry set.**
  anyio still has no release after 4.16.0, and none carries the fix; the advisory is
  still absent from GitHub's advisory database and from pip-audit's OSV and PyPI feeds;
  and in the locked versions of the six packages that require anyio, the only calls to
  its subprocess functions are still mcp 1.30.0's three, each passing an argument list.
  The acceptance and its triggers do not change, and the next weekly re-review is due
  2026-12-05 (UTC).
- **A watch for the security advisories that projects publish in their own GitHub
  repositories, which the advisory feeds can miss: `tools/watch_upstream_advisories.py`,
  with tests, run by hand.** A repository advisory reaches GitHub's global advisory
  database, which Dependabot alerts from, only once GitHub carries it there, and the
  fastapi, configargparse and pydantic advisories in the entry that lifts fastapi to
  0.163.2 were absent from that database and from pip-audit's OSV and PyPI reports when
  they were found. The watch reads every lock `tools/audit_all_locks.py` audits, maps each
  pinned package to the repository its own metadata names through the new
  `environments/upstream_repos.toml` (198 packages mapped; 36 recorded, each with its
  reason, as packages it cannot cover: an off-GitHub host, NVIDIA's bulletin-only
  publication, or no repository URL in the metadata), lists with read-only `gh api` calls
  the advisories of each repository the map assigns a pinned package to, and classifies
  each pinned version as IN_RANGE, FIXED, UNDETERMINED or UNPARSABLE. A pin is inside a
  range when every clause holds for it by PEP 440 ordering or by that clause's own
  specifier membership, so a local build such as 2.0+cpu is inside `> 2.0rc1, <= 2.0` as
  2.0 is, and a `!= X` clause never excludes a local build of X, so `<= 2.0, != 2.0` holds
  2.0+cpu (an over-report, never a false all-clear); outside a single-release range, a
  post-release is also inside wherever the release it is a post-release of is, unless a
  clause bounded above that release excludes it. A range that names a single release other
  than the pin is UNDETERMINED, since upstream assessed that release alone, unless the pin
  is above that release and the patched versions resolve it, which makes the row FIXED.
  Patched versions clear a pin only where the range has no clause other than a lower bound
  (`all` included), names a single release, or holds the pin only through the release it
  is a post-release of; in the last two, a patched list that also resolves the pin's base
  release, where the range holds that release, resolves nothing, so 2.0.post1 stays
  UNDETERMINED against `= 2.0` with 2.0 listed as patched, and 2.9.0.post0 stays IN_RANGE
  against `<= 2.9.0` with 2.8.0 listed. Where patched versions can clear a pin, one
  patched version resolves every pin at or above it; a list of several is read as one fix
  per release line, so a pin below its own line's fix stays open, and fixes on other
  lines clear a pin only when it is at or above every listed fix; a list with a clause
  naming no version resolves nothing. An UNDETERMINED row is never reported as clean,
  and neither is a range
  the watch cannot parse or a repository whose listing failed; a pinned package in neither
  table of the map is printed by name as UNMAPPED. An advisory entry with an empty package
  name, the shape of pytorch/pytorch's GHSA-v32g-mr63-3j83, or with free text where the
  name belongs, is matched by repository instead of being missed, and an entry whose
  distribution name no lock pins, or that is filed under an ecosystem the watch does not
  read, is printed and its advisory named in the verdict line. Exit 2 means the run could
  not certify: a usage error, an output path that cannot be written, a lock that cannot be
  read, a map or acceptance file that cannot be read or is malformed, no lock, no
  repository to query, or a listing that failed. Exit 1 means an unaccepted in-range, an
  undetermined or an unparsable row, and 0 means none of those; `--feed` asks the global
  database about each in-range or undetermined advisory (404 is reported as HIDDEN),
  `--offline` only enumerates, and entries in `environments/accepted_advisories.toml`
  annotate a row as ACCEPTED. It runs in no workflow: whether it should is an open
  maintainer decision. `tests/test_watch_upstream_advisories.py` exercises the matcher,
  the range and patched-version rules and every fail-closed path on fixtures, without the
  network.
- **A bare `streamlit run app/demo.py` binds loopback from any working directory, and
  `docs/threat_model.md` no longer says that it always did.** With `server.address` unset,
  streamlit 1.66.1, the demo lock's pin, binds the dual-stack wildcard `::`, or `0.0.0.0`
  where IPv6 is unavailable. Measured on Windows from an export of the previous tree:
  `streamlit run app/demo.py --server.headless true` listened on `[::]` and `0.0.0.0`, and
  accepted connections made from the same host to its non-loopback IPv4 and IPv6
  addresses. No streamlit config was tracked, yet the threat model's opening section and its
  T7 row said that the service and the demo bind to `127.0.0.1` only. A tracked
  `app/.streamlit/config.toml` now sets `server.address = "127.0.0.1"`,
  `client.showErrorDetails = "none"` (for an uncaught exception the browser gets a generic
  message, where the default `"full"` also showed the exception's type, message and
  traceback), `browser.gatherUsageStats = false` and `server.showEmailPrompt = false`
  (streamlit's source shows that a run with `server.headless` false, its default except on
  a Linux or BSD host with no display, asks in the terminal for an email address when
  `~/.streamlit/credentials.toml` does not exist, and sends an address typed there to
  streamlit's metrics endpoint). Streamlit reads the `.streamlit/` folder beside the main
  script after `~/.streamlit/` and the working directory's `.streamlit/`, so the file
  applies wherever the command runs: launched from the root of an export of this tree, from
  its `app/` and from an unrelated directory, the server listened on `127.0.0.1` only and
  accepted no connection on any non-loopback address, and a config setting `0.0.0.0` in
  `~/.streamlit/` or in the working directory's `.streamlit/` did not change that. A
  `--server.address` flag or `STREAMLIT_SERVER_ADDRESS` still overrides the file: either
  one set to `0.0.0.0` bound `0.0.0.0`. `Dockerfile.demo` copies `app/`, so the demo image
  now carries the file, but its `--server.address=0.0.0.0`, `--server.headless=true` and
  `--browser.gatherUsageStats=false` flags outrank it: the container still binds `0.0.0.0`,
  and of the four values only `client.showErrorDetails` changes its behaviour (read from
  the files; no image was built). `docker-compose.yml` already publishes the demo on the
  host's `127.0.0.1` only. `tests/test_streamlit_config_binds_loopback.py` fails if any of
  the four values moves, if the file is missing, or if `app/demo.py` moves away from it.
- **`SECURITY.md`'s websockets risk acceptance (GHSA-6m5v-9gmr-5665) records that the
  demo's local bind has changed.** Its Mitigation bullet said that on `main` a local
  `streamlit run app/demo.py` binds every interface unless the user's own Streamlit
  configuration sets `server.address`, and that the tracked tree carries no Streamlit
  configuration file. A note dated 2026-11-29 replaces that sentence, records what it
  said, and states what holds now: in a checkout that has `app/.streamlit/config.toml`,
  the command binds `127.0.0.1` unless a `--server.address` flag,
  `STREAMLIT_SERVER_ADDRESS` or `STREAMLIT_RUN_SERVER_ADDRESS` names another address. The
  demo image still listens on `0.0.0.0`, and the acceptance, its expiry and its re-review
  triggers are unchanged.
- **The `pyproject.toml` biopython floor rises from 1.87 to 1.88, outside the range of
  biopython's own repository advisory GHSA-cxcq-r753-xf25 (high).** Per the advisory, a
  crafted NEXUS file parsed by a release before 1.88 can execute arbitrary Python through
  `eval()`, 1.88 is the fix, and the score is CVSS 3.1 8.8. It carries no CVE id, and
  on 2026-11-26 GitHub's global advisory database returned 404 for it; pip-audit's feeds
  were not queried. No tracked Python file mentions Nexus. Every tracked lock that pins
  biopython (`requirements.txt`, `environments/requirements.lock`,
  `environments/requirements-api.txt` and `environments/requirements-demo.txt`) already
  pins 1.88, so no lock changes: the floor stops a resolve from the package metadata from
  selecting 1.87, and
  `tests/test_declared_floors_cover_advisories_and_wheels.py` now names 1.87 as a release
  the core floor must exclude.
  The install hint that `scripts/compute_contact_freqs.py` and
  `scripts/run_pandora_structures.py` print when `Bio.PDB` cannot be imported now reads
  `pip install "biopython>=1.88"`. The previous hint was unquoted and named 1.87, a
  release this floor excludes, and typed into bash it passed no version specifier to pip:
  the unquoted `>=` is a redirect, so bash wrote pip's output to a new file named `=1.87`.
- **filelock moves from 4.2.4 to 4.3.0, platformdirs to 4.14.8 and websockets from 16.1.1
  to 17.4 in every lock that pins each, and `pyproject.toml` excludes torch 2.14.x,
  closing repository advisories that no feed reports.** Four filelock advisories cover
  4.2.4: GHSA-jcf5-mpj4-xfg8 (medium), GHSA-69rv-9gxw-r2jh and GHSA-gvhc-qmqx-22pq (low),
  which affect `>=4.2.1,<=4.2.12` and list 4.3.0 as the fix, and GHSA-386w-3w6q-9c53
  (low), which affects `>=3.13.2,<=4.2.11` and lists 4.2.12. Six low platformdirs
  advisories, GHSA-5pjc-393q-rwmf, GHSA-rjcv-6975-fwqp, GHSA-2gh9-8m4r-2xwh,
  GHSA-jmm4-8x35-q6fq, GHSA-mmf6-974m-4f43 and GHSA-9w45-w2cj-r5hx, affect releases before
  4.14.0, which covers every platformdirs pin at this change (4.9.6, 4.10.0, 4.11.1 and
  4.11.3). websockets GHSA-6m5v-9gmr-5665 (medium) affects `<17.4` and lists 17.4 as the
  fix. That fix caps the fragments per message only in websockets' own asyncio,
  sync, trio and legacy receivers; the demo's server, uvicorn 0.54.0, which streamlit
  1.66.1 starts with `ws="websockets-sansio"`, buffers continuation frames itself
  with no such cap. So this lift takes the demo lock out of the advisory's affected
  range without closing that exposure on the demo's WebSocket path: the message-size
  limit uvicorn passes to websockets (streamlit's `server.maxMessageSize`)
  bounds payload bytes, not the number of empty continuation frames. A further
  27 filelock advisories (4 medium, 23 low) name only 4.2.12 and list 4.3.0
  as the fix, and 10 platformdirs advisories (6 medium, 4 low) name only 4.14.7 and list
  4.14.8; each names the release this change moves to as patched. On 2026-11-22 GitHub's
  global advisory database returned 404 for all 48, and pip-audit 2.10.1 reported none of
  the eleven that cover the previous pins on either its OSV or its PyPI service (a tornado
  6.6 control fired on both), so neither Dependabot nor the `pip-audit` job flagged them.
  filelock moves in `requirements.txt`, `environments/requirements.lock`,
  `environments/requirements-api.txt`, `environments/requirements-demo.txt` and
  `environments/requirements-pip-audit.txt`, the five tracked locks that pin it; torch
  pulls it in, and in the pip-audit lock cachecontrol's `filecache` extra does. platformdirs moves from 4.11.3 in
  `environments/requirements.lock` and 4.9.6 in `environments/requirements-ci.txt` (via
  jupyter-core and snakemake), from 4.10.0 in `environments/requirements-pip-audit.txt`
  (via pip-audit), and from 4.11.1 in `environments/requirements-ci-render.txt`, which is
  maintained by hand; the new block keeps both the wheel and the sdist hash, as the
  previous one did, rather than the wheel-only hash its header's recipe yields, and both
  equal PyPI's published sha256. websockets moves in
  `environments/requirements-demo.txt`, the only lock that pins it, where streamlit pulls
  it in; streamlit 1.66.1 declares `websockets<18,>=12.0.0`, so streamlit does not move.
  `environments/requirements-lock.in` and `environments/requirements-pip-audit.in` gain
  `filelock>=4.3.0` and `platformdirs>=4.14.8`, and `tools/update_dependencies.py
  --target filelock`, `--target platformdirs` and `--target websockets` recompiled the
  locks; no other pin moves in any lock. The same recompile rewrites
  `environments/requirements-pip-audit.txt` through drift unrelated to this change
  (`cachecontrol[filecache]==0.14.4` is written as `cachecontrol==0.14.4`, the `-r`
  annotations name the input by its repository path, and the footer listing the excluded
  pip returns); this time the tool's output is kept as written. torch GHSA-v32g-mr63-3j83
  (high; `torch.load` with `weights_only=True` can read arbitrary files) affects
  `>=2.14.0` and lists 2.15.0 as the fix; its package fields are empty strings, so no
  name-matching audit sees it, and the global database returned 404 for it as well. The
  locks pin torch 2.13.0, outside that range, and the `pyproject.toml` requirement becomes
  `torch>=2.13.0,!=2.14.*`, so a resolve from the package metadata cannot select 2.14.x.
  `tests/test_workflow_coinstall_pin_divergence.py` drops platformdirs from `ci.yml:test`
  and `security.yml:pip-audit` in `KNOWN_DIVERGENCES`, since every lock those jobs install
  that pins platformdirs now pins 4.14.8, and its docstring now counts nine diverging
  packages in five of nine co-install groups. `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md`, which list filelock 4.2.4 and platformdirs 4.11.3 at this
  change, follow in a second commit, from the CI `python-sbom` artifact.
- **`SECURITY.md`'s Risk-Acceptance Register marks the fastapi GHSA-f56c-v883-vx8r
  acceptance resolved and records websockets GHSA-6m5v-9gmr-5665 (medium) as a dated risk
  acceptance.** Every tracked lock that pins fastapi now pins 0.163.2 and every
  `pyproject.toml` fastapi floor requires it, so that acceptance lapsed by its first
  condition before its 2026-12-01T20:24:47Z hard expiry; the entry is kept as the record.
  On 2026-11-28 `environments/requirements-demo.txt` pinned websockets 16.1.1, through
  streamlit, inside GHSA-6m5v-9gmr-5665's affected range `<17.4`: a client that can open a
  WebSocket connection can send zero-length, non-final continuation frames without end. On
  the demo's path, uvicorn's websockets-sansio protocol, which streamlit 1.66.1 selects,
  collects them in its own list with no frame limit, and websockets 17.4's fragment cap
  does not reach that path. The acceptance therefore holds for loopback-only deployment
  until 2026-12-13T13:42:23Z, with a weekly re-review, and does not lapse when websockets
  17.4 lands. `environments/accepted_advisories.toml` is unchanged.
- **fastapi moves from 0.143.2 to 0.163.2, configargparse from 1.7.5 to 1.10.2 and
  pydantic to 2.14.4 in every lock that pins each, closing fastapi GHSA-f56c-v883-vx8r
  (high), configargparse GHSA-6m27-337c-jcgf (high), and pydantic GHSA-qpmf-fgh3-ff25 /
  CVE-2026-133429 and GHSA-3r8g-cqwr-jr29 / CVE-2026-133424 (medium).** All four are
  repository advisories that the maintainers published in their own GitHub repositories;
  the two high ones carry no CVE id. On 2026-11-21 GitHub's global advisory database
  returned 404 for each (and no record for either pydantic CVE id), and pip-audit's OSV and
  PyPI feeds reported none of them, so neither Dependabot nor the `pip-audit` job flagged
  them. fastapi `>=0.123.2,<0.163.2` can spend quadratic CPU time extracting query, header or
  form parameters (denial of service), and 0.163.2 is the fix. At this change
  `requirements.txt`, `environments/requirements.lock`, `environments/requirements-api.txt`
  and `environments/requirements-demo.txt` are the only tracked locks that pin fastapi.
  `requirements.in`, `environments/requirements-api.in` and
  `environments/requirements-demo.in` now pin 0.163.2, and the `pyproject.toml` floors in
  `[dev]`, `[api]` and `[demo]` rise from `fastapi>=0.133.0` to `fastapi>=0.163.2`, so a
  resolve from the package metadata cannot select an affected release either.
  `tools/update_dependencies.py --target fastapi` recompiled the locks: in each of the four,
  only the fastapi pin and its two hashes change, and anyio's `# via` list gains fastapi,
  since 0.163.2 requires `anyio>=4.1.0`. configargparse `>=0.10.0,<=1.7.5` lets a config
  file or environment value select a parser's write-out config file argument, overwriting
  a file and disclosing configuration values; 1.7.6 is the fix. At this change it arrives
  only through snakemake and snakemake-interface-common, in
  `environments/requirements.lock` and `environments/requirements-ci.txt`, and neither
  declares an upper bound, so `tools/update_dependencies.py --target configargparse` moves
  it to 1.10.2, the newest release, with no input-file change and no other pin moving. Per
  the advisory, a parser with no write-out argument is not affected, and the source of
  snakemake 9.27.0, the pinned release, names no write-out argument. snakemake 9.27.0 with
  configargparse 1.10.2 completes both Snakemake dry-run legs of `ci.yml` (measured on
  Windows, 12 and 60 jobs, as with 1.7.5). pydantic `>=2.0,<2.14.2` lets an unvalidated
  value overwrite a validated aliased `TypedDict` or dataclass field when extra data is
  allowed, and `>=2.13.0,<2.14.2` leaves the keys of extra data unvalidated in JSON model
  validation; 2.14.2 fixes both. At this change pydantic is pinned in `requirements.txt`,
  `environments/requirements.lock`, `environments/requirements-api.txt`,
  `environments/requirements-demo.txt` and `environments/requirements-ci.txt` at 2.14.1,
  and in `environments/requirements-semgrep.txt` at 2.13.5. `requirements.in`,
  `environments/requirements-api.in` and `environments/requirements-demo.in` now pin
  2.14.4, the newest release, rather than 2.14.2: `tools/update_dependencies.py --target
  pydantic` resolves 2.14.4 in the two locks whose inputs do not pin pydantic (the CI and
  semgrep tool locks), and CI's `test` job installs `requirements.txt` and
  `environments/requirements-ci.txt` into one environment, where
  `tests/test_workflow_coinstall_pin_divergence.py` fails on any package that newly
  diverges. In the first five locks pydantic moves to 2.14.4 and pydantic-core from 2.50.1
  to 2.50.5, the release pydantic 2.14.4 pins exactly. In the semgrep tool lock pydantic
  moves from 2.13.5 to 2.14.4, pydantic-core from 2.46.5 to 2.50.5, typing-extensions from
  4.15.0 to 4.16.0 and typing-inspection from 0.4.2 to 0.4.5, since pydantic 2.14.4
  requires `typing-extensions>=4.16.0` and `typing-inspection>=0.4.4`. No override line is
  needed there: semgrep 1.179.0 declares no pydantic requirement, mcp 1.30.0 admits
  `pydantic<3.0.0,>=2.11.0` and pydantic-settings 2.15.0 `pydantic>=2.7.0`. That move also
  clears two further pydantic repository advisories that cover 2.13.5 and that GitHub's
  global advisory database did not carry on 2026-11-21, GHSA-955g-x97g-8mcp and
  GHSA-gj4f-r7mf-jjxh (medium, fixed in 2.14.0). The `pyproject.toml` pydantic floors in
  `[dev]`, `[api]` and `[demo]` rise from `pydantic>=2.8.0` to `pydantic>=2.14.2`; 2.14.2
  pins pydantic-core 2.50.2, which publishes CPython 3.11, 3.12 and 3.13 wheels for Linux
  x86_64 and win_amd64. Each recompile also rewrote
  `environments/requirements-pip-audit.txt`, through drift unrelated to this change, and
  that file is left as it was. `tests/test_dependency_tooling.py` adds advisory floors of
  0.163.2 for fastapi, 1.7.6 for configargparse and 2.14.2 for pydantic, checked in every
  lock `tools/check_hash_pins.py` treats as hash-pinned, so each fails against the previous
  locks and passes against these, and
  `tests/test_declared_floors_cover_advisories_and_wheels.py` adds fastapi 0.163.1 and
  pydantic 2.14.1 as releases the `pyproject.toml` floors must exclude. A third such HIGH,
  anyio
  GHSA-g36m-r6gw-cj73, has no fixed release at this change; it is recorded in
  `SECURITY.md`'s Risk-Acceptance Register as a dated risk acceptance with a weekly
  re-review, and `environments/accepted_advisories.toml` is unchanged, since no feed
  reports it. Two text-only corrections from the review of the wcmatch entry below ride
  along: a comment in `tests/test_dependency_tooling.py` now names all three of
  `environments/semgrep-overrides.txt`'s exit conditions rather than "both", and that file's
  wcmatch paragraph records that wcmatch 11.2 and bracex 3.2.4 declare
  `Requires-Python: >=3.11` and that the semgrep jobs run Python 3.11. `docs/sbom.json`
  and `docs/DEPENDENCY_LICENSES.md`, which still list ConfigArgParse 1.7.5, fastapi
  0.143.2, pydantic 2.14.1 and pydantic_core 2.50.1 at this change, follow in a second
  commit, from the CI `python-sbom` artifact.
- **The semgrep tool lock moves wcmatch from 8.5.2 to 11.2 and bracex from 2.6 to 3.2.4,
  closing CVE-2026-132276 / GHSA-53pm-wgxf-c6qf (medium).** wcmatch <= 11.1 turns each `*`
  of a pattern into a lazy `.*?` under default flags, so matching costs grow polynomially
  with the number of stars (regular-expression denial of service); 11.2 is the fix.
  `environments/requirements-semgrep.txt` is the only tracked lock that pins wcmatch at this
  change. semgrep 1.179.0, the pinned release, declares `wcmatch~=8.3`, so
  `environments/semgrep-overrides.txt` gains a seventh line, `wcmatch>=11.2,<12`, and the
  lock is recompiled with `tools/update_dependencies.py --ci-env semgrep --target wcmatch`.
  Exactly two pins move: wcmatch, and bracex because wcmatch 11.2 requires `bracex>=3.2`.
  The same move clears four HIGH advisories that the maintainers published in their own
  repositories and that GitHub's advisory database did not carry on 2026-11-21, so none of
  the feeds this repository reads reported them: wcmatch GHSA-84v8-qmgq-9g88 and bracex
  GHSA-88pj-cgpg-492r, GHSA-q3p5-v4g2-85hm and GHSA-f5rx-pv38-28f9. None is reached as
  semgrep is used here: semgrep 1.179.0 calls wcmatch only through `glob.globmatch` with `GLOBSTAR`
  and `DOTGLOB`, never `BRACE` or `EXTGLOB`, and wcmatch reaches bracex only under `BRACE`.
  The override file states a third exit condition, for wcmatch, and
  `tests/test_dependency_tooling.py` adds wcmatch to the set the override may lift and an
  advisory floor of 11.2 on the semgrep tool lock, so that floor test fails against the
  previous lock and passes against this one. Installs of that lock stay `--no-deps`.
- **opentelemetry-api moves from 1.45.1 to 1.45.2 in all five locks that pin it, closing
  CVE-2026-126360 / GHSA-mf5v-w3w3-f6cg (medium).** Per `gh api
  advisories/GHSA-mf5v-w3w3-f6cg`, `TraceContextTextMapPropagator.extract()` in
  opentelemetry-api <= 1.45.1 is open to regular-expression denial of service on a crafted
  `traceparent` value, and 1.45.2 is the fix. The five are `requirements.txt`,
  `environments/requirements.lock`, `environments/requirements-api.txt`,
  `environments/requirements-demo.txt` and `environments/requirements-semgrep.txt`; no other
  tracked lock pins it. `environments/requirements.lock`, the production lock, has no
  Dependabot alert for this advisory and moves with the other four. All five are recompiled
  with `tools/update_dependencies.py --target opentelemetry-api`, and in the first four only
  the api pin and its two hashes change. In the semgrep tool lock, two further runs
  (`--target opentelemetry-sdk`, then `--target opentelemetry-instrumentation`) move seven
  OpenTelemetry pins together, api and sdk to 1.45.2 and semantic-conventions,
  instrumentation, instrumentation-requests, instrumentation-threading and util-http to
  0.66b2, so that the family's own metadata stays consistent: sdk 1.45.1 and
  semantic-conventions 0.66b1 each require `opentelemetry-api==1.45.1` exactly. The other
  five OpenTelemetry pins in that lock do not move. In `environments/semgrep-overrides.txt`
  the opentelemetry-api line's floor rises from 1.45.1 to 1.45.2, so the override no longer
  admits a release the advisory covers; the other version lines are unchanged, since each
  already admits the new versions. Installs of that lock stay `--no-deps`, as that file
  already requires, and its comments now name the second advisory beside the first.
  `tests/test_dependency_tooling.py` raises its opentelemetry-api advisory floor, which reads
  the semgrep tool lock, to 1.45.2, so that test fails against the previous semgrep lock and
  passes against this one. `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` follow in a second commit, from the CI `python-sbom`
  artifact.
- **The CI render lock moves tornado from 6.6 to 6.6.1 in
  `environments/requirements-ci-render.txt`, closing CVE-2026-126347 / GHSA-5cjw-f85j-cv6r
  (low).** Per the advisory, the open-redirect fix in `RedirectHandler` that 6.6 shipped for
  CVE-2026-116578 is incomplete: browsers treat a string starting with three or more slashes
  as a protocol-level redirect and Python's `urllib` does not. It affects tornado 6.6.0 and
  earlier and lists 6.6.1 as the fix. No other tracked lock pins tornado; ipykernel and
  jupyter_client require it, and they run the Jupyter kernel that executes the report's
  Python cells in `ci.yml`'s Quarto render step. This file is a hand-kept hash closure for
  Linux x86_64 and Python 3.13, and this repository maintains it by hand, not through
  Dependabot (`CONTRIBUTING.md` dependency tier 4): tornado is listed under `ignore:` in both
  pip blocks of `.github/dependabot.yml`, and `dependency-lockfile-check.yml` fails any
  Dependabot pull request that modifies the file. So the pin moves by hand, and only
  tornado's version and hash set change: all 43 files PyPI publishes for 6.6.1 are hashed, as
  6.6's block hashed all 43 of its own, and the 43 sha256 digests PyPI lists for the release
  are the 43 that `sha256sum` gives for the downloaded files.
  6.6.1 satisfies ipykernel 6.29.5's `tornado>=6.1` and jupyter_client 8.9.1's
  `tornado>=6.4.1` and declares no dependencies; under WSL Ubuntu, `pip install
  --require-hashes` of the lock into a clean Python 3.13 venv installs 6.6.1 and nbclient
  runs a notebook on the python3 kernel. `quarto render docs/results_report.qmd` was not
  re-run for this change, because quarto is not installed in that WSL image. `pip-audit -s
  osv -r <lock> --no-deps --disable-pip` reports CVE-2026-126347 against the previous lock
  and nothing against this one. `tools/audit_all_locks.py` reports no finding in this lock;
  across its 16 locks it reports five findings, all CVE-2026-126360 / GHSA-mf5v-w3w3-f6cg
  against opentelemetry-api 1.45.1 in five other locks, which this change does not touch.
- **The CI render lock moves tornado from 6.5.10 to 6.6 in
  `environments/requirements-ci-render.txt`, closing CVE-2026-116577 / GHSA-pcg2-g6cj-q92c,
  CVE-2026-116578 / GHSA-pw9p-v7r6-gx4p and CVE-2026-115927 / GHSA-r4j5-9xpp-3985.** No other
  tracked lock pins tornado; ipykernel and jupyter_client require it, and they run the
  Jupyter kernel that executes the report's Python cells in `ci.yml`'s Quarto render step.
  This file is a hand-kept hash closure for Linux x86_64 and Python 3.13, and this repository
  maintains it by hand, not through Dependabot (`CONTRIBUTING.md` dependency tier 4): tornado
  is listed under `ignore:` in both pip blocks of `.github/dependabot.yml`, and
  `dependency-lockfile-check.yml` fails any Dependabot pull request that modifies the file.
  So the pin moves by hand, and only tornado's version and
  hash set change: all 43 files PyPI publishes for 6.6 are hashed, as 6.5.10's block hashed
  all 10 of its own.
  6.6 satisfies ipykernel 6.29.5's `tornado>=6.1` and jupyter_client 8.9.1's
  `tornado>=6.4.1` and declares no dependencies; under WSL Ubuntu, `pip install
  --require-hashes` of the lock into a clean Python 3.13 venv installs 6.6 and nbclient runs
  a notebook on the python3 kernel, and `quarto render docs/results_report.qmd` succeeds in
  a venv built in the test job's install order. `pip-audit -r <lock> --no-deps
  --disable-pip` reports the three advisories against the previous lock and none against
  this one, and `tools/audit_all_locks.py` reports no finding in any of its 16 locks.
- **`SECURITY.md`'s Risk-Acceptance Register accepts fastapi GHSA-f56c-v883-vx8r (high) until
  2026-12-01T20:24:47Z at the latest, on measured non-reachability.** Per the advisory,
  fastapi `>=0.123.2,<0.163.2` "could perform excessive CPU work when extracting request
  parameters", and 0.163.2 is the fix; the four tracked locks that pin fastapi pin 0.143.2.
  The only FastAPI application in the tracked tree, `app` in `api/main.py`, declares no query,
  header, cookie, form or file parameter and no dependency, so none of the advisory's affected
  scenarios applies to it. The entry claims no mitigation and suppresses nothing:
  `environments/accepted_advisories.toml` gains no entry, and on 2026-11-22 GitHub's global
  advisory database returned 404 for the advisory, this repository had no Dependabot alert
  for fastapi, and pip-audit's OSV audit of every tracked lock reported nothing against it.
  The acceptance lapses earlier once `main` pins fastapi 0.163.2 or later in every tracked
  lock that pins it and every fastapi floor in `pyproject.toml` requires at least 0.163.2,
  and it is then to be marked resolved in the register rather than deleted.
- **Dependabot's root pip block now excludes `environments/`, aimed at the stale root
  dependency-graph snapshot that kept alerts open on those locks.** `.github/dependabot.yml`'s
  `directory: "/"` pip block gains `exclude-paths: ["environments/**"]`; the
  `/environments` block, which already covers those files, is unchanged. The root job scans
  subdirectories: its graph run at `8f032db2` logged `exclude_paths=[]` and submitted 15
  `environments/` manifests beside `/requirements.txt` and `/pyproject.toml`, and that
  snapshot carried mcp 1.29.0, msgpack 1.2.2 and opentelemetry-api 1.37.0, which main has
  since moved past. Dependabot alerts on those locks stayed open after the fixes landed
  (alerts #142, #183, #203) or were raised against versions main no longer pinned (alerts
  #204, #205, #206); these are alert numbers, not pull requests. GitHub's Dependabot options
  reference labels `exclude-paths` "Version updates only", so whether the dependency-graph
  job honours it is to be read from that job's next run log. **Behaviour change:** the root
  `python-minor-patch` version-update group stops editing `environments/` files; the
  `/environments` `python-env-minor-patch` group still covers them. A new test requires every
  pip block whose directory is an ancestor of another pip block's to exclude
  `<relative path>/**`, and fails if a requirements file or `pyproject.toml` in an excluding
  block's directory points a `-r`, `-c`, `--requirement` or `--constraint` option into an
  excluded path.
- **The pip-audit tool lock moves msgpack from 1.2.2 to 1.2.3, closing GHSA-j586-36cw-2gc2 /
  CVE-2026-114613 (high).** Per its title, the advisory is an unbounded memory leak in the
  msgpack C extension on `strict_map_key` validation failure; it affects releases before
  1.2.3 and lists 1.2.3 as the fix. Of the tracked locks, only
  `environments/requirements-pip-audit.txt` pins msgpack, which `security.yml`'s pip-audit
  job installs: it arrives through cachecontrol, which pip-audit uses for its HTTP cache.
  `environments/requirements-pip-audit.in` gains a `msgpack>=1.2.3` floor with the advisory
  named beside it, in the form `environments/requirements-lock.in` uses, so a recompile
  cannot resolve a vulnerable release. With that floor alone,
  `tools/update_dependencies.py --ci-env pip-audit` resolves 1.2.4, first uploaded to PyPI
  on 2026-10-26, the day before this change; the lock takes 1.2.3, the advisory's own fix,
  and uv keeps it as its preference when the committed `.in` is recompiled (two consecutive
  runs write the same file). Only msgpack's version, hash set and `via` block change; the
  other 26 pins and their hashes do not. `pip-audit -r
  environments/requirements-pip-audit.txt --no-deps --disable-pip` reports this advisory
  against the previous lock and nothing against this one, with `-s pypi` and with `-s osv`.
- **The semgrep tool lock moves mcp from 1.29.0 to 1.30.0 and the OpenTelemetry packages
  from 1.37.0 / 0.58b0 to 1.45.1 / 0.66b1, closing CVE-2026-59951 / GHSA-84m7-p3x7-pcfv and
  CVE-2026-114603 / GHSA-xcq7-p3pf-p88h (both medium), through a reinstated uv override.**
  Every semgrep release from 1.179.0 (pinned) through 1.182.1 (the newest on PyPI on
  2026-10-23) declares `mcp==1.29.0` exactly and `opentelemetry-api~=1.37.0`, so no semgrep
  upgrade reaches either fix, and a floor for either in the `.in` makes the spec
  unsatisfiable (uv reports both). The mcp advisory is unbounded session accumulation in
  its server-side StreamableHTTP transport; the OpenTelemetry one is
  `TraceState.from_header` splitting an inbound `tracestate` header with an unbounded
  regex. Neither is reachable as CI uses the tool, read in semgrep 1.179.0's installed
  source: both semgrep jobs only run `semgrep scan`, which starts no MCP server, although
  importing semgrep's CLI loads 47 `mcp.server` modules, the StreamableHTTP one included;
  and semgrep's only call into OpenTelemetry's header extraction, `extract()` in
  `semgrep/telemetry.py`, runs only when tracing is enabled, which `semgrep scan` takes from
  `--trace` (neither job passes it) and which `semgrep mcp`, run by neither job, turns on by
  default; it hands OpenTelemetry a carrier built locally with a `traceparent` and no
  `tracestate`. The lock is fixed
  because patched releases exist. `environments/semgrep-overrides.txt` returns and lifts
  exactly six packages: mcp to the 1.30 series, and opentelemetry-api, -sdk,
  -exporter-otlp-proto-http, -instrumentation-requests and -instrumentation-threading to
  1.45.1 / 0.66b1. The api cannot move alone, because opentelemetry-sdk 1.37.0 requires
  `opentelemetry-api==1.37.0`; the two instrumentation lines change no pin today, since
  semgrep's own `~=0.58b0` already admits 0.66b1, and bound the family so it moves and
  retires as one unit. The file states one exit condition for mcp and one for the
  OpenTelemetry group. Recompiled with `tools/update_dependencies.py --ci-env semgrep` (no
  `--upgrade`), the lock moves mcp and ten OpenTelemetry pins, adds
  opentelemetry-exporter-http-transport and opentelemetry-exporter-otlp-common, drops
  importlib-metadata and zipp, which only opentelemetry-api 1.37.0 pulled in, and leaves the
  other 53 pins and their hash sets unchanged; the same recompile without the override
  reproduces the previous lock byte for byte. `pip-audit -r
  environments/requirements-semgrep.txt --no-deps --disable-pip` reports exactly these two
  advisories against the previous lock and none against this one, with `-s osv` and with
  `-s pypi`. Each lock installed with `--no-deps --require-hashes` into its own location,
  semgrep 1.179.0 on Windows and on Linux (WSL Ubuntu), Python 3.11 both, against the same
  tree: the blocking custom-rules argv ran the same 7 rules over the same 241 files with 0
  results and 0 errors under both locks, the advisory `p/python` scan loaded the same 158
  rules and returned the same 3 SARIF results, all suppressed in source, and
  `scripts/check_semgrep_rule_fixtures.py` passed under both. The lock now contradicts
  semgrep's own metadata: uv, resolving it as its input, reports it unsatisfiable, and a
  resolving `pip install --dry-run --require-hashes` of it on Linux fails with
  `ResolutionImpossible`, while the previous lock resolves under both. So both semgrep
  installs in `security.yml` pass `--no-deps` again. Dependabot's pip updater recompiles
  with pip-compile, from options it derives from the existing lock, and never passes an
  override file (dependabot-core's `pip_compile_file_updater.rb` has no override option),
  so its grouped `/environments` PRs are expected to walk the lock back; finalize them
  with `tools/update_dependencies.py`. In `tests/test_dependency_tooling.py` the
  retired-override guards are inverted rather than deleted: the semgrep spec is the single
  permitted override and its file must exist and be the only one; the override must name
  exactly those six packages and state both exit conditions; the lock must pin a version
  each override line admits; and two floors stated independently of the override file,
  mcp at 1.30.0 and opentelemetry-api at 1.45.1, fail a recompile without it. The
  `--no-deps` install guard, dormant since the pyjwt override was retired, applies again.
  `CONTRIBUTING.md`, `ARCHITECTURE.md` and `environments/requirements-semgrep.in` record
  the override's return.

### Fixed
- **`docs/releasing.md` no longer says that nothing on the server stops a tag push.** It
  said that no ruleset covers `refs/tags/*`. That stopped being true on 2026-12-22, when
  the `release-tags` ruleset was created. By GitHub's documentation, while it is active
  the server refuses to create, move or delete any tag, so the documented release
  commands are expected to fail at the push; no refused push was observed. The page now
  says so and gives the command that reads the live enforcement status, rules and bypass
  list. Documentation only: no workflow, test, dependency or repository setting changes.
- **`scripts/run_prime_wrapper.py`'s WSL PRIME probe now gives up after 20 seconds and
  treats a timeout as "WSL PRIME not available", instead of waiting without limit.** The
  probe `subprocess.run(["wsl", "-e", "bash", "-c", PRIME_WSL_PROBE], ...)` carried no
  `timeout=`, so on a machine where WSL is installed but unresponsive it never returned;
  when this change was built, on 2026-11-30, `wsl.exe -e true` was observed not to return
  on the workstation it was built on, and a pre-push run of the full test suite was
  recorded blocking for 22 minutes on this call. The probe runs on every Windows
  invocation of the wrapper that finds no native PRIME, whether or not PRIME is installed
  in WSL. 20 seconds is far above the `test -x` on a local path that the probe actually
  performs, leaving the budget for `wsl.exe` cold-starting a distribution, and well under
  the 180-second timeout that `tests/test_snakemake_shell_quoting.py`'s `_run` helper puts
  on the snakemake process that reaches this wrapper. The bound has a cost: where PRIME is
  installed in WSL, a cold start slower than 20 seconds now ends in simulated scores
  (`simulated=1`, exit 0) instead of a wait for real PRIME. A timeout further out does not
  substitute for this one: measured on this workstation with no `wsl` involved, a parent
  calling `subprocess.run(..., capture_output=True, timeout=2)` on a child that spawns a
  6-second grandchild and exits raised `TimeoutExpired` only after 6.1 seconds, because
  `run` keeps waiting on the inherited pipe the surviving grandchild holds. The same
  mechanism applies to the probe itself, so the probe now discards its output
  (`subprocess.DEVNULL`) instead of capturing it; it only ever read the return code. On
  Windows, `run`'s timeout path kills the child and then waits, with no limit, for
  end-of-file on every captured pipe. With nothing captured, the wait is the 20 seconds
  plus the time `wsl.exe` takes to exit once killed; the kill reaches `wsl.exe` only, not
  anything it started, and the wrapper no longer waits for those. Measured on
  2026-11-30 on the workstation this change was built on, with a stand-in child in
  place of `wsl` that leaves a 10-second grandchild
  holding its output and then hangs, and the bound patched to 2 seconds: `main()`
  returned after 10.1 seconds with the output captured and after about 2.0 seconds with
  it discarded.
  `subprocess.TimeoutExpired` is a `SubprocessError` subclass, so the pre-existing
  handler already caught it and no exception could escape before this change; it is now
  caught by name so the intent is explicit and so the message says WSL did not answer
  rather than that it answered no. The real PRIME run via WSL deliberately keeps no
  timeout, because its own handler falls back to simulated scores, so any bound short
  enough to catch a hang could convert a slow but working run into silently simulated
  output, and no PRIME runtime has been measured here to size one against.
  `tests/test_run_prime_wrapper_wsl_probe_timeout.py` stubs `subprocess.run`, raises
  `TimeoutExpired` from the probe, and asserts that the probe is called with a finite
  timeout at or below 180 seconds and with both output streams sent to `DEVNULL`, that
  `main()` then takes the not-available path and writes its usual `simulated=1` output,
  that the message names the bound, and that a probe answering yes still reaches the WSL
  run with no timeout on it. One further test hands the probe's own arguments to the real
  `subprocess.run`, with that stand-in in place of `wsl`, and asserts that `main()`
  returns less than 4 seconds after the patched bound. It tells the two forms apart on
  Windows only: on Linux, where `run` raises at the deadline and then waits for the
  killed child alone, it passed with the output captured as well (measured with a Linux
  Python inside WSL). The tests themselves never invoke `wsl`.
- **Verify ingestion run without `--mock` (`src/verify/iedb_multi_virus_extractor.py`)
  now fails closed: when a fetch fails, when the sources leave no usable epitope, or when
  the proteome FASTA can supply no decoy, it raises `VerifyIngestionError`, writes no
  cohort file and exits 1, instead of writing fabricated peptides as the cohort.** A
  security audit measured the old path. `IEDB_URL` names `query.iedb.org`, which did not
  resolve, so `query_iedb_rest` gave up after its retries and returned an empty list;
  `query_vdjdb_cached` also returned one when its download, its parse or its
  taxonomy-column lookup failed; and `process_target`, seeing no records, logged
  "Defaulting to mock generation", called `extract_mock_data` and wrote those rows to the
  cohort's `validation_out` path with exit status 0. Re-measured on the pre-fix module with
  `requests.get` replaced by a connection error and no VDJdb cache present: the file held
  10 rows with the columns peptide, allele, protein and label, and no column marking them
  as mock, so nothing downstream could tell it from an IEDB or VDJdb cohort. By owner
  ruling this class fails closed.
  - `query_iedb_rest` raises once every attempt has failed. An attempt now also fails on a
    200 whose body is not a JSON list of objects, which was previously returned unvalidated
    and crashed later on `.get()`; the message names the cause, so a body that is not JSON
    is not reported as a connection error. An empty list from a reachable IEDB is still
    returned as an empty list.
  - `query_vdjdb_cached` raises when the cache is missing, unreadable or unparsable, when
    it carries no taxonomy-ID column, and when that column holds no numeric value. TaxIDs
    are compared as integers: one blank cell makes pandas read the column as float, whose
    values render as "2697049.0" and never equalled the string "2697049", so a real cache
    could contribute nothing. The lookup also never falls back to a species-name column,
    which equals no TaxID at all and silently dropped VDJdb from the cohort for every
    target on the layout `scripts/ingest_vdjdb.py` documents for current releases. An empty
    list, with a warning, is still returned when a real TaxID column has no matching row. A
    code defect in the parsing propagates as itself rather than as an ingestion failure.
  - `process_target` in real mode raises before it creates the output directory when there
    are no records, when none survives cleaning, when none is labelled positive, and when
    the proteome FASTA is missing or yields no 8 to 11 residue peptide. It also refuses the
    mutated-epitope decoy fallback, which used to write a one-residue mutant of every
    epitope as a label-0 "Decoy" row whenever the proteome was absent. Real mode further
    refuses the unpinned VDJdb download: a missing cache was filled from the `master` branch
    of `antigenomics/vdjdb-db`, so a cohort recorded no VDJdb release, and it now raises,
    naming the cache path to fill from a pinned release.
  - Failure is per target. `main()` runs targets in config order, logs the first failure and
    exits 1, so targets before it keep the cohorts they wrote and targets after it are not
    attempted. Nothing is deleted: a cohort already at a failing target's `validation_out`
    path is left exactly as it was. A cohort written by a pre-fix real-mode run may
    therefore be mock data and should be regenerated rather than trusted.
  - Mock mode (`--mock`, or `process_target(mock=True)`) is unchanged, makes no network call
    and still writes mutated decoys when the proteome is absent. It is what the verify
    benchmarking workflow, the `Makefile` verify target and `pipeline.smk`'s smoke fixture
    run, and the three mock cohort CSVs it writes from `src/verify/targets.json` are
    byte-identical before and after this change. With the shipped `mock_ingestion: false`,
    the `extract_verify_data` rule now fails instead of writing mock cohorts. The
    evaluator's own fallback is not changed here: when a cohort file is missing,
    `src/verify/sestrav_evaluator.py` still calls `process_target(mock=True)`, which writes
    an unmarked mock cohort at that path; that half waits on a separate evaluator change.
    Switching to VDJdb's pinned release archive, a different path and format, is left to a
    later repair, as is a provenance sidecar per cohort.
  - `tests/test_verify_real_mode_never_writes_a_mock_cohort.py` covers the contract through
    `process_target` and `main()` with every network call replaced: 11 failure paths, one
    test that a pre-existing file at the failing path is untouched, two through `main()`
    (non-zero exit, and stopping at the first failing target while an earlier target's
    output survives), a successful real run whose decoys must all be proteome slices and
    none a one-residue mutant, and mock mode. 14 of its 16 tests fail against the pre-fix
    module; the two that pass are those last two controls.
    `tests/test_iedb_extractor.py` covers the two fetchers and `generate_decoys` directly,
    including the blank TaxID cell, the species-only layout and each rejected 200 body; the
    tests there that pinned the old fallback now pin the new contract.
- **`.dockerignore` now keeps `__pycache__` directories and `.pyc` files out of the build
  context at any depth, not only at its root.** Docker matches each pattern from the root
  of the context, and its `*` and `?` stop at a `/`, so the bare `__pycache__` and `*.pyc`
  rules matched only top-level entries, while `**` matches any number of directories,
  including none (Docker's build-context documentation, `.dockerignore` files). The two
  rules now read `**/__pycache__` and `**/*.pyc`. With the `.dockerignore` matcher in
  `tests/test_images_install_only_hashed_dependencies.py`, none of the 22 sources the
  three Dockerfiles copy changes verdict, and a new test there refuses bytecode at the
  root and under `api/`, `src/` and `functions/` while still admitting `src/__init__.py`;
  it fails on the old rules.
- **The Dependabot render-lockfile guard in `.github/workflows/dependency-lockfile-check.yml`
  now runs when the freshness check before it fails, which is the case Dependabot pull
  requests reach.** The `Block Dependabot from editing the hand-maintained render lockfile`
  step's `if:` selected pull requests authored by `dependabot[bot]` and contained no status
  check function. GitHub applies a default status check of `success()` to such an `if:`
  (GitHub Docs, "Status check functions"), so the step was skipped whenever the
  `Check lockfiles are fresh and fully hashed` step before it failed. Measured 2026-10-25 on
  the latest run of the workflow on each open Dependabot pip pull request, #766, #806 and
  #807: the freshness step failed and the guard was skipped on all three, although #766
  edits `environments/requirements-ci-render.txt`, the file the guard exists to protect. So
  the CI gate map in `SECURITY.md`, which says this job also refuses a Dependabot edit to
  that file, described a step that was skipped on every Dependabot pip pull request measured. The
  condition now begins `!cancelled() &&`, which GitHub's documentation recommends over
  `always()` for a step that must run whether earlier steps passed or failed, and keeps the
  event and login conditions unchanged, so a human pull request still never runs the step.
  `failure()` was not used because it would skip the guard whenever the freshness check
  passes. A new test reads the workflow and refuses a guard condition with no status check
  function, a different one, an `||`, a dropped selector or text outside the `${{ }}`
  expression, and refuses a `continue-on-error` or a reordering that would let either check
  be skipped another way. The same step's script now reads the base branch from its `env:`
  (`BASE_REF`) instead of having `${{ github.base_ref }}` expanded into the script text,
  which zizmor 1.30.1 reported as template injection (high) and no longer reports. A second
  test refuses any `${{ }}` expansion of a pull-request ref inside a `run:` block of the
  workflow, and requires the guard to read `BASE_REF`: with that variable renamed or
  missing, its `git diff` fails, `grep` sees no input, and the step passes. The workflow is
  still advisory: its context is not among the
  required status checks of ruleset 16846770 (measured the same day), so the guard turns
  such a pull request red without blocking its merge. Nor does this make a Dependabot pip
  pull request mergeable as compiled: all three measured above still fail the freshness
  check, and the locks that `CONTRIBUTING.md`'s dependency-tier table assigns to
  `tools/update_dependencies.py` are still regenerated with that tool.
- **`scripts/stage4.py` now parses `freeze_mode` and `mc_dropout` instead of calling
  bare `bool()` on them, and `pipeline.smk` parses `freeze_mode`, `mock_ingestion`
  and `mock_evaluation` instead of testing them for truthiness, so
  `snakemake --config freeze_mode=false` turns freeze mode off.** Snakemake does not deliver every spelling of a boolean as a bool. Measured
  with snakemake 9.23.1, by printing the type a `params:` value arrives with in a
  throwaway Snakefile: `--config mc_dropout=false` arrives as the string `'false'`,
  and so do `true`, `TRUE`, `yes`, `no` and `No`; only the exact spellings `True` and
  `False` become bools, and `0` and `1` become ints. A quoted YAML value in a config
  file (`mc_dropout: "false"`) also arrives as a string. `bool('false')` is `True`,
  so the obvious per-run override of the `freeze_mode: true` that `config.yaml` ships
  left freeze mode ON, and `--config mc_dropout=false` switched MC Dropout ON, both
  silently. The shipped `config.yaml` values are unquoted YAML booleans, arrive as
  real bools, and were never affected. Stage 4 now accepts `true`/`false`, `yes`/`no`
  and `1`/`0` in any case, real bools and the ints 0 and 1, and raises on anything
  else, including an empty `--config mc_dropout=` (which arrives as `None`), rather
  than guessing a default. A new test runs the script with a stand-in `snakemake`
  object and asserts the value each spelling reaches `score_immunogenicity` as; the
  static wiring test, which pinned the bare `bool()` call, now pins the parser.
  `pipeline.smk` had the same defect in three rules, each building its flag as
  `"--flag" if config.get(key, False) else ""`: a dry run against the smoke fixture
  printed `--freeze-mode` in `full_validation_report` for `--config freeze_mode=false`,
  and `--mock` in `extract_verify_data` and `evaluate_verify_gnn` for
  `--config mock_ingestion=false mock_evaluation=false`. All three now read their key
  through one `_config_flag` helper that accepts exactly what Stage 4 accepts and
  rejects anything else, naming the key and the value, before any job runs. A new
  test dry-runs the workflow with the keys set to opposite values and asserts each
  flag renders as its own override says.
- **`config.yaml`'s `freeze_mode` and `require_checksum_match_in_freeze_mode` now mean
  the same thing to every reader: the three that re-read the raw YAML parse them as the
  config schema does, instead of testing them for truthiness.** `src/core/config.py`
  declares both as `bool` fields, and pydantic gives such a field a fixed vocabulary:
  `true`, `on`, `yes`, `1`, `t` or `y` in any case is True, `false`, `off`, `no`, `0`, `f`
  or `n` is False, and anything else is refused. `pipeline.py` reads them through that
  schema. `sestrav predict` (`src/cli.py`) set `freeze_mode = bool(configured)`, and
  `src/data_curation_qc.py` and `scripts/data_qc_gate.py` gated the dataset checksum on
  `config.get("freeze_mode") and gov.get("require_checksum_match_in_freeze_mode")`. An
  unquoted YAML `false` arrives from `yaml.safe_load` as a real bool and was fine, but a
  QUOTED `"false"` arrives as a string and `bool("false")` is True, so
  `freeze_mode: "false"` turned freeze mode on at those three readers while the schema
  read it as off, and `require_checksum_match_in_freeze_mode: "false"` still enforced
  the checksum. Both failed toward the stricter mode, so nothing unsafe passed, but the
  same `config.yaml` meant two things depending on which entry point read it, and a run
  the operator had switched off could still be refused. A new `src.config_flags.config_bool`
  parses them; a missing or null key is still each reader's default (off), and a value
  that is not a boolean is refused with the key named, rather than read as on. It
  reimplements the schema's vocabulary rather than importing pydantic, because pydantic
  comes only with the `dev`, `api` and `demo` extras and `sestrav predict` must keep
  working on a core-only install; a new test checks it against `SestravConfig` and
  `DatasetGovernanceConfig` themselves on 48 spellings, and a second confirms it imports
  with pydantic absent. Behavioural tests drive all three readers end to end, in both
  directions, and twelve mutants, each removing one part, all fail them. Found widening
  the census of a review NIT that named two of the three readers; the third,
  `scripts/data_qc_gate.py`, is the dataset QC gate CI's `test` job runs.
- **`pipeline.smk` and `scripts/stage4.py` now accept every spelling of a boolean that the
  config schema accepts, so a quoted `freeze_mode: "off"` or `--config freeze_mode=off`
  turns freeze mode off instead of being refused by the Snakemake workflow alone.** The two
  entries above, for `scripts/stage4.py` and for `config.yaml`, parsed the same keys with
  two vocabularies. `src.config_flags.config_bool`, checked against the schema's own
  pydantic fields, accepts `on`/`off`, `t`/`f`, `y`/`n` and the floats 1.0 and 0.0 besides
  `true`/`false`, `yes`/`no` and `1`/`0`; the Snakefile's `_config_flag` and Stage 4's
  `_parse_flag` accepted only the last three pairs and refused the rest, although
  `freeze_mode`, `mc_dropout`, `mock_ingestion` and `mock_evaluation` are all `bool` fields
  in `src/core/config.py`. Both now call `config_bool`, so the vocabulary is stated once.
  Both still refuse `None` (an empty `--config key=`), which `config_bool` reads as its
  default, and still reject any other value, naming the key and the value. The tests of
  both parsers now carry each new spelling in several cases, a cross-check of both sites
  against `config_bool` on 59 values, and a real dry run that renders each flag for
  `off`/`ON`, `F`/`t` and `n`/`Y`. Written first, 105 of their cases failed against the
  previous parsers, every one a newly accepted spelling or a new dry run.
- **`scripts/fit_conformal_calibrator.py` and `scripts/compute_pooled_honest_metric.py`
  no longer record an absolute source as a workstation path.** The coverage report the
  calibrator writes, tracked as `models/v5/conformal_coverage_mode31.json`, recorded
  `source_model.path` and `source_oof.path`, and the Def A row the metric script writes,
  tracked as `results/pooled_honest_same_pathogen.csv`, recorded `source_oof`, each as the
  argument given with its backslashes turned into `/`, so an absolute `--model` or `--oof`
  put a `C:/Users/<user>/...` or `/home/<user>/...` path into a tracked file. All three now
  go through `src.provenance_paths.relative_source`, as the other provenance writers do;
  the entry that moved those writers onto it named these three keys among the ones it left
  unchanged. A source outside the checkout is recorded as `external:<name>`, an absolute
  source inside it as its repo-relative path, and a relative source as given with `/`
  separators, exactly as before. The `sha256` fields and the metric itself are still
  computed from the files the arguments name. **Neither committed output is regenerated,
  and neither needs to be:** each was written from its default relative sources, which
  record the same strings before and after, and new tests pin those strings to the
  committed values.
  `tests/test_fit_conformal_calibrator_relative_sources.py` drives
  `compute_coverage_report` and `main()`, with the fold assignment and interval steps
  stubbed so nothing is fitted; three of its four tests fail on the previous writer.
  `tests/test_compute_pooled_honest_metric_relative_sources.py` drives `compute` and
  `main()` on synthetic out-of-fold files and never reads the committed one; three of its
  four tests fail on the previous writer.
- **Three more writers record a caller-supplied path through `relative_source`, so an
  absolute argument no longer writes a workstation path.** The entry that moved the other
  provenance writers onto `src.provenance_paths.relative_source` named, among the fields it
  left as given, `base_input` and `oof_predictions` in `src/external_benchmark_comparison.py`,
  `train_source` in `src/external_validation_fairness.py` and `peptide_list_path` in
  `scripts/prepare_netmhcpan_inputs.py`. `run_comparison` writes the first two, and the
  `predig_file` and `prime_file` beside them, which that entry's grep did not name, into the
  Provenance section of its Markdown report, tracked as
  `results/external_benchmark_comparison.md`; `base_input` defaults to a file under
  `--results-dir`, so an absolute `--results-dir` alone was enough to record one.
  `run_fairness` writes each training list's `train_source` into
  `manifests/training_overlap.json` and `processed/fairness_analysis.md` under its run
  directory, and `prepare_inputs` writes `peptide_list_path` into `inputs/manifest.csv`;
  neither output is tracked. Each now records an absolute path outside the checkout as
  `external:<name>`, an absolute path inside it repo-relative, and a relative path exactly
  as given, so the default arguments record the same strings as before. The NetMHCpan
  runner, `run_netmhcpan.sh`, took each peptide list's file name from the recorded path,
  which names no file once it reads `external:<name>`; it now names the list from its
  (virus, allele) group, as `prepare_inputs` names the file, so its commands are unchanged.
  **No committed file is regenerated or changes:** a new test checks that every path the
  tracked report's Provenance section records is already a fixed point of
  `relative_source`, so regenerating it from the same arguments records the same strings.
  `tests/test_remaining_writers_record_relative_sources.py` drives each writer with paths
  built under pytest's temporary directory and `relative_source`'s root pointed at a
  scratch checkout, with the comparison's metric, figure and parser steps stubbed; seven of
  its eleven tests fail on the previous code, and the four that pass there pin the default
  and tracked values. `tests/test_netmhcpan_harness.py`'s grouping test now reads the
  peptide list from the manifest's directory, since its temporary `--out-dir` is outside
  the checkout. `src/cli.py`'s report lines, also named in that entry, are left to the
  separate change that edits that file.
- **The pipeline smoke test now RUNS wherever snakemake is installed, instead of skipping
  when its launcher directory is off PATH.** `tests/test_pipeline_smoke_executes.py`, the
  one test that executes the pipeline, resolved snakemake with `shutil.which` alone and
  skipped when that returned None. When a suite is run by naming a conda env's interpreter
  directly, without activating the env, the env's launcher directory is not on PATH:
  `which` returns None while snakemake is installed and importable, the test skips, and a
  skip reads as green. Measured by an outside reviewer with PATH as the only variable (same
  interpreter, tree and argv): 25 passed and 1 skipped without the launcher directory on
  PATH, 26 passed with it, which at suite scale is exactly the difference between two
  otherwise identical certification runs of an integration batch. The repository had
  already found this hazard once: `tests/test_snakemake_shell_quoting.py` looked beside the
  running interpreter after PATH, and its docstring named this case. Both files now use one
  shared resolver, `tests/_snakemake_launcher.py`, whose lookup moved unchanged from that
  file (its docstring is new). A new `tests/test_snakemake_launcher.py` checks that, with
  every directory holding a snakemake launcher removed from PATH, the resolver still finds
  the launcher beside the interpreter, and the smoke test, run under that same PATH, passes
  rather than skips. A further test guards the defect class rather than this one instance:
  across `tests/`, any scope that asks PATH for snakemake must also look beside
  `sys.executable`. The scopes are each function and the module's code outside every
  function, because a module-level `NAME = shutil.which(...)` feeding a `skipif` is how this
  suite gates on a program, with 15 such calls for bash, grep and git. A correct private
  copy elsewhere is not refused, and a call given `path=`, which does not consult PATH, is
  not counted. Run over the whole of `tests/` on `origin/main`, it flags only the smoke
  test fixed here. Six mutants, each removing one part, are all killed. With the fix, the
  full suite gives the same passed and skipped counts whether or not the env's launcher
  directory is on PATH.
- **The documented `gh attestation verify` commands now pin the signing workflow and the
  tag.** `SECURITY.md` and `docs/releasing.md` told consumers to verify a release with
  `--repo Gavin-Borges/SESTRAV` alone, which accepts an attestation signed by any
  workflow in the repository, at any ref. Both now add `--signer-workflow
  Gavin-Borges/SESTRAV/.github/workflows/release.yml` and `--source-ref
  refs/tags/v<version>`. Checked on 2026-10-19 against the published releases: the
  pinned command exits 0 for the v2.0.2 and v2.0.3 wheels and the v2.0.3 sdist, and
  exits 1 when it names `ci.yml` as the signer or v2.0.2 as the ref of the v2.0.3 wheel.
  A new test fails if any tracked Markdown instruction drops either flag.
- **`SECURITY.md` no longer says GitHub's private vulnerability reports are "end-to-end
  encrypted".** GitHub's own pages on privately reporting a vulnerability and on
  coordinated disclosure describe the report as private, made to the repository's
  maintainers, and never describe it as encrypted (both read 2026-10-19). A reporter
  choosing a channel on that promise was relying on a guarantee nobody made. The step
  now says what the form does: the report goes to the maintainers rather than to a
  public issue, and GitHub adds the reporter to it as a collaborator.
- **The affiliation gate now reads a wrapped own-institution name through a
  blockquote, comment, list or table marker, and only accepts the wrap when the
  remaining words end where the name ends.** `scripts/check_affiliation_claims.py`
  scans line by line, so `is_wrapped_own_institution` accepts a truncated own
  institution when the NEXT line supplies its remaining words. It compared those words
  with the next line as written, so a wrap inside a Markdown blockquote, a `#`, `//`,
  `;` or `%` comment, a ` * ` block-comment line, a `-`, `+` or numbered list or a `|`
  table, each of which repeats its marker at the start of the next line, reported the
  project's own institution as unreviewed. Re-flowing one paragraph that names it at
  every width from 20 to 80, with the marker put in front of every line after
  wrapping, gave a finding the unwrapped paragraph does not at 20 of the 61 widths for
  each of `> `, `- `, `# `, `* `, `// `, `1. `, `; ` and `% `, and at none for a bare
  or indented continuation. The leading markers and whitespace are now removed before
  the comparison, and the same re-flow gives that finding at none of the 61 widths for
  any of those eight. A number is removed only as an ordered-list marker (one to nine
  digits, then `.` or `)`, then whitespace), so `1: `, `a. ` and `(1) ` are not, and
  each still gives it at 20 of the 61. **The same comparison was a
  `startswith`, so it also accepted a continuation that merely BEGINS with the
  remaining words**: a truncated head followed by a longer word on the next line
  passed the gate with exit 0, the shape of the B13 hole that a bare prefix rule had
  opened before. The remaining words must now be followed by a non-alphanumeric
  character or the end of the line, so punctuation, a possessive and a hyphenated
  compound still complete the name. Third-party names are still never accepted as
  wraps. Twenty-two new tests in `tests/test_check_affiliation_claims.py` (seventeen
  marked wraps end to end, the marker, leader, number and boundary rules directly, and
  the longer-word case end to end) all fail on the previous code except the number
  rule's guard, which passes on both and fails if that rule widens; eight mutants of
  the marker and boundary change and sixteen of the number and leader change are each
  killed. Run over the primary checkout's whole tree in `--all` mode, the previous and
  the new gate print byte-identical findings, so no finding in any current file moves
  in either direction; the tracked-tree gate stays at exit 0.
- **Two writers that record a caught exception's text no longer write a workstation
  path with it.** `scripts/audit_cv_leakage.py` stores the exception from its mode-35
  feature build in the `note` cell of that row, and `run_final_validation` stores the
  exception from its publication boundary in the `error` field of
  `results/freeze_status.json`, a tracked file. Both stored `str(exc)`. An `OSError`'s
  text quotes the path it failed on as the caller gave it, and a message built with an
  f-string carries whatever path was put into it, so either cell could hold an absolute
  path. The audit case is not hypothetical: regenerated from a clone, where the
  gitignored `data/self_similarity_cache.csv` is absent, the mode-35 row's `note` held
  `[Errno 2] No such file or directory: '<clone>/data/self_similarity_cache.csv'` with
  the clone's absolute location in place of `<clone>`. Both now record
  `src.provenance_paths.failure_note(exc)`: the exception's type, then its message with
  each path found in it reduced by `relative_source`, so a path inside the checkout keeps
  its repo-relative form and any other becomes `external:<name>`. An `OSError` that names
  its file is rebuilt from `strerror` and the reduced `filename` (and `filename2`); any
  other message has each path found in it reduced in place, a quoted one whole and a bare
  one up to the next space or quote. A path directly after a `:` is not found and stays
  as written (`key:/abs/dir/x.csv`, `file:///abs/dir/x.csv`; with a space,
  `key: /abs/dir/x.csv` is reduced), so that a URL's `//` is never read as a path.
  Because both writers call the helper inside an `except` block, it must not raise
  itself: `relative_source` now records a path that `os.path.realpath` cannot resolve as
  external instead of letting the `OSError` escape. On Windows `realpath` raised
  WinError 668 for a malformed UNC name (two backslashes and a `;`), which would have
  replaced the error being recorded and left `freeze_status.json` unwritten. The existing
  tests in `tests/test_writers_record_no_workstation_path.py` drove both writers' success
  paths only, which is how the failure paths went unchecked; thirteen new tests there
  drive each failure path, inside and outside the checkout, and check the helper on its
  own, including UNC paths in both separators, a path `realpath` cannot resolve, and
  messages that must come back unchanged (`n/a`, `3/4`, `~2/3`, `+/-`, a URL, an HLA
  allele pair). All thirteen fail on the previous code, and ten mutants of the helper
  and the two call sites are each killed. The tracked
  `results/cv_leakage_audit.csv` and `results/freeze_status.json` are not regenerated by
  this change.
- **PredIG's recombinant input now takes each peptide's protein context from the FASTA
  the peptide was cut from, so all eight antigens `config.yaml` runs get their real
  parent proteins.** `build_recombinant_table` looked parents up in `PROTEOME_FASTA`, a
  hand-written table naming two panels (`EBV_B95_8_panel8`, `HPV16_18_panel8`). For the
  other six (`HBV_ayw_panel4`, `HCV_1a_panel4`, `HIV1_HXB2_panel4`,
  `SARSCOV2_wuhan1_panel4`, `IAV_PR8_panel4`, `CMV_AD169_panel4`) every peptide fell
  through to `synthetic_protein_context`, the peptide padded with glycine, and once the
  recombinant input could be built at all, PredIG run under Docker scored that padding as
  if it were the parent protein, with nothing in the output saying so. Measured on the
  pipeline's own stage 2 output for all eight antigens: 68,224 of 94,573 unique peptides
  (72.1%), every peptide of those six antigens, got synthetic context; with this change,
  none does. `rule run_predig` now takes the FASTA as an input by reusing
  `rules.generate_peptides.input.fasta`, the same input function that cut the peptides,
  rather than restating its lookup, and passes it as `--proteome-fasta`. For the two
  panels the table already named, the table and `config.yaml` name the same file, and the
  recombinant input is byte-identical before and after. `build_recombinant_table` gains
  `proteome_fasta=`, searched first for that proteome's rows only, refused without the
  `proteome_id` it belongs to, and an error rather than a silent fall-through when the
  path is not a file; a peptide the file does not hold still falls back and is still
  counted. The external-validation path, which carries its own `proteome_id` column and
  passes no FASTA, is unchanged. A new test checks every antigen `config.yaml` runs: a
  Snakemake dry run hands `run_predig` exactly the FASTA `config.yaml` names, the file is
  tracked, and a peptide cut from it maps to a real protein. Eight mutants, each removing
  one part, all fail it. PredIG itself was not run against a real container here.
- **The simulated PredIG score now follows stage 2's binding columns instead of being
  noise around a constant.** `scripts/run_predig_wrapper.py` builds `bind_map` by
  matching the requested alleles against the binding CSV's columns, and it matched a
  column only when that column was named exactly like the allele or began with `HLA-`.
  `functions/stage2_mhc_binding_prediction.py` writes its per-allele presentation
  scores as WIDE columns named by its own `_allele_to_col` rule, which turns
  `HLA-A*02:01` into `bind_A0201`, so on the CSV `rule run_predig` actually passes no
  column ever matched. `bind_map` stayed empty, every `bind_val` kept its 0.5 default,
  and every simulated score was seeded noise around the constant 0.375 carrying no
  binding signal at all; the wrapper's own comment had recorded this as defect (2).
  Each requested allele is now resolved to stage 2's column name as well, and
  `bind_map` is keyed by the allele rather than by the column so that the lookup can
  find it. That one-line naming rule is COPIED rather than imported, because stage 2
  imports mhcflurry at module level (3.9 s and over 2,300 modules, torch among them,
  measured in the sestrav env), a heavy import for one string rule; a test pins the
  copy as agreeing with stage 2's own. A column named exactly like the allele still wins where
  one exists, and the nM-affinity conversion for values above 1.0 is unchanged. Blank
  cells are now dropped rather than mapped, because `min(1.0, nan)` returns 1.0 and an
  absent presentation score would otherwise have scored that row as the strongest
  possible binder. Behaviour change: simulated PredIG scores now vary with stage 2's
  `presentation_score` wherever the CSV carries one for the allele, where before they
  varied only with the seed; an allele the input has no binding values for is still
  noise around a constant. These rows are still SIMULATED and still carry
  `simulated=1`, because binding-derived noise is still not PredIG output. No
  simulated PredIG output is a tracked file, so no committed artifact changes.
- **PredIG's recombinant input now builds from the binding CSV `rule run_predig`
  actually passes it, so the default pipeline attempts real PredIG instead of always
  simulating.** `scripts/run_predig_wrapper.py` handed stage 2's
  `results/{proteome_id}_binding.csv` to `build_recombinant_table` as the peptide
  metadata file, and that function selected `peptide`, `proteome_id` and `virus` from
  it unconditionally. `functions/stage2_mhc_binding_prediction.py` writes neither of
  the last two, so the selection raised `KeyError`, the wrapper caught it as "failed
  to build recombinant input", and `predig_input_built` was False on every run. With
  Docker installed and working the wrapper still took the simulated branch, which the
  wrapper's own comment had recorded as defect (1) since the simulated flag landed.
  `build_recombinant_table` now reads only the metadata columns the CSV has and takes
  an optional `proteome_id` from its caller; a `proteome_id` column still wins where
  the CSV has one, so the external-validation route through the module's own `main()`
  is unchanged. The wrapper gained an optional `--proteome-id`, and `rule run_predig`
  passes `{wildcards.proteome_id:q}`, quoted like every other interpolation in
  `standardize_outputs.smk`. Behaviour change: with Docker installed the default
  pipeline now ATTEMPTS PredIG; with Docker absent, or called without the new flag on
  a stage-2 CSV, it still simulates and marks every row `simulated=1`, and the build
  failure is now a `ValueError` naming the missing column rather than a bare
  `KeyError`. The second defect that comment records, `hla_cols` never matching stage
  2's wide `bind_A0201`-style columns, is unchanged and still noted there.
- **`environment.yml` now pins conda `pip` to 26.2.1, the version
  `environments/requirements-pip-bootstrap.txt` pins, instead of 24.0.** The conda `pip`
  is the pip that `conda env create` uses to run the hash-checked `pip:` block, so it is
  the pip that installs `requirements.txt`. pip-audit 2.10.1 reports six advisories
  against 24.0 (PYSEC-2026-196, PYSEC-2026-1795, PYSEC-2026-1796, PYSEC-2026-2875,
  PYSEC-2026-2876 and PYSEC-2026-3721), fixed in releases from 25.3 to 26.2.
  `.github/dependabot.yml` configures no conda ecosystem, and Scorecard's vulnerability
  check on `main` listed one unrelated advisory while this pin was live, so neither
  reported them. A new test holds the conda pin equal to the bootstrap lock's single
  hash-locked `pip` pin, a `requirements*.txt` file that GitHub's dependency graph reads,
  so the conda path now moves when that file does. A dry-run conda solve of
  `environment.yml`'s conda dependencies with the new pin selects python 3.11.15 and
  pip 26.2.1 from conda-forge; a full `conda env create` was not run.
- **`.gitignore` now blocks the key, token and backup files its security block
  missed.** It already ignored `*.key`, `*.pem`, `*.p12`, `*.pfx`, `*.jks` and the four
  OpenSSH default key names, but a PuTTY key (`*.ppk`), an ASCII-armoured PGP export
  (`*.asc`), a binary keyring (`*.gpg`), cloud service-account and OAuth client JSON,
  a bare `token.txt`, editor directories (`.vscode/`, `.idea/`, whose launch
  configurations carry environment variables), backup, merge and swap leftovers
  (`*.bak`, `*.orig`, `*.rej`, `*.swp`, `*.swo`) and core dumps were all committable.
  The core-dump rule is `/core` plus `core.[0-9]*`, not the bare `core` a sweep
  proposed: a bare `core` also matches `src/core/`, which holds three tracked modules,
  and would have silently ignored every new file added there. Measured before adding:
  the set of tracked files the rules ignore is identical before and after (the same 10
  force-added files), so nothing tracked changes state. A new test checks 20 paths that
  must be ignored and 6 that must not, including `src/core/` sources, with
  `git check-ignore --no-index`.
- **`scripts/run_pandora_structures.py` no longer tells readers to install another
  vendor's package.** Its setup block said `pip install pandora pdb2sql mhctools`. On
  PyPI, `pandora` is CNES's stereo-matching framework ("Pandora is a stereo matching
  framework that helps emulate state of the art algorithms", pypi.org/project/pandora,
  read 2026-10-19), unrelated to peptide-MHC modelling, so the instruction installed
  third-party code and no PANDORA at all. The block now gives upstream's own routes from
  the X-lab-3D/PANDORA README (read the same day): MODELLER and muscle/blast from conda,
  then PANDORA as `csb-pandora` from the `csb-nijmegen` channel or from a clone with
  `pip install -e .`, and `pandora-fetch` for the template database in place of a
  `pandora.fetch_templates()` call that upstream does not document. **A known gap is
  disclosed rather than fixed:** the script imports a lowercase `pandora` package and
  calls `pandora.peptide.Peptide` and `.run()`, while upstream's package is `PANDORA` and
  its documented API is `from PANDORA import Target, Pandora, Database`, so as written the
  script cannot import upstream PANDORA. Porting it needs a MODELLER license to test and
  is not attempted here. A new test fails if any tracked file other than this changelog
  carries a pip install of the bare `pandora` name.
- **`scripts/check_secrets.py` now reads UTF-16 and UTF-32 files, which it used to pass
  unexamined.** Every file was read as UTF-8 only, and a UTF-16 file read that way is each
  ASCII character followed by a NUL byte, so neither the keyword patterns nor the
  vendor-format patterns could match anything in it. Measured on the scanner as it stood:
  a credential assignment and a GitHub token shape, each written as UTF-16 or UTF-32 in
  either byte order, with or without a byte-order mark, were all missed, and the tree scan
  printed `[SUCCESS]` over such a file. Windows PowerShell 5.1's `>` redirection and
  `Out-File` write UTF-16LE by default, so this is how such a file reaches a commit on a
  Windows workstation. Every gate that delegates to this scanner inherited the gap: the
  `Custom Secret Pattern Scan` job in `security.yml` and both passes of pre-push Check 6.
  A file whose UTF-8 reading contains a NUL byte is now also read as UTF-16 and UTF-32 in
  both byte orders, and a line flagged by any reading is reported once. The UTF-8 pass
  runs first and is unchanged, so nothing it caught can stop being caught, and a file with
  no NUL byte is read exactly as before. All four readings are tried rather than one chosen
  from a byte-order mark, because choosing one would let a file arranged to look like one
  encoding hide content that is readable in another. The live tree scan is unchanged
  (`[SUCCESS]`). The `pii_scan.yml` path scan is a separate workflow and is not changed
  here.
- **`scripts/check_secrets.py` now catches `pass` names, connection-string passwords,
  passwords on a command line, and R assignments.** Each shape below was planted with an
  18-character value that clears the length and entropy floors and was missed by the
  scanner at `e653f140`, while the plain `api_key = "<v>"` control was flagged: a `pass`
  name (`DB_PASS = "<v>"`, a JSON `"pass"` key, `db_pass: <v>` in YAML, `SMTP_PASS=<v>` in
  a `.env`); a `Password=` or `PWD=` element of an ADO.NET or ODBC connection string;
  `--password <v>` with a space (the `=` form was already caught), `mysql -p<v>`,
  `curl -u user:<v>` and `twine upload -p <v>`; and `api_key <- "<v>"` in R, which `.qmd`
  and `.md` files carry. Each is a separate pattern, so it is additive and goes through
  the same floors as the rest. What stays quiet is pinned too: placeholders and shell
  variables after a flag (`<PASSWORD_HERE>`, `"$DB_PASSWORD"`, `${{ secrets.X }}`), a bare
  `mysql -p`, which prompts, names that only contain the letters (`bypass_mode`,
  `passport_id`), a keyword argument (`connect(password=...)`), and an R comparison
  (`token < -1`). An unquoted lone `pass:` is deliberately not matched: measured first, it
  hit "pass: governance" in this file, stopped by the entropy floor at 2.92, and "Second
  pass: documentation" (3.24) would clear it, so it would turn the gate red on prose; the
  unquoted form needs a joined name such as `DB_PASS`, and a lone `pass` is caught when
  quoted. Over every file the tree scan reads, the new patterns flag nothing, and the
  scan stays `[SUCCESS]`. Multi-line values are not covered.
- **`pipeline.smk`'s `reference_proteome` fallback now names the FASTA that
  `scripts/fetch_human_proteome.py` actually writes.** The fallback was
  `data/proteomes/human_reference.fasta`, a path no script produces and no document
  mentions; it occurred in exactly two tracked files, `pipeline.smk` itself and the
  exemption comment in `tests/test_pipeline_defaults_exist_in_a_clone.py`. The fetch
  script's `DEFAULT_OUTPUT`, the regeneration recipe in `data/README.md` and the
  "download independently, do not commit" block in `.gitignore` all name
  `data/proteomes/human_uniprot_UP000005640.fasta` instead. So a reader who ran the
  documented download and then asked for `data/hard_decoys.csv` still got
  `MissingInputException` in rule `generate_hard_decoys`, naming a file they had never
  been told to create. `rule generate_hard_decoys` is not reached by the default target,
  so neither Snakemake dry-run leg could see this and the shipped
  `snakemake --dry-run --cores 1` was exit 0 throughout; `reference_proteome` is also a
  deliberate entry in that test's `KNOWN_UNTRACKED_DEFAULTS`, which exempts it from the
  tracked-file check because a 100 MB proteome is a download rather than a repository
  artifact. **That exemption was read as covering the name as well as the bytes, and it
  never did.** A new test pins the pipeline fallback to the fetch script's
  `DEFAULT_OUTPUT`, parsed from the source with `ast` rather than imported, so a test can
  never be one assignment away from reaching the network. No behaviour changes for anyone
  who sets `reference_proteome` in `config.yaml`; the shipped `config.yaml` does not set
  it, which is why the fallback was load-bearing.

### Changed
- **The locks move packaging to 26.4: from 26.3 in `requirements.txt`,
  `environments/requirements-api.txt` and `environments/requirements-demo.txt`, and from 26.2
  in `environments/requirements-ci-build.txt`, `environments/requirements-pip-audit.txt` and
  `environments/requirements-semgrep.txt`.** This is the bump of Dependabot's #855,
  recompiled with `tools/update_dependencies.py --target packaging` in every managed spec,
  because Dependabot's own `requirements.txt` pinned `cuda-toolkit` with extras, which pip
  refuses in a constraints file, and dropped the setuptools 84.2.1 pin that
  `requirements.in` carries. packaging is a transitive pin in all six locks, so no `.in`
  file changes, and each lock changes only in its packaging version and hashes.
  `environments/requirements.lock` and `environments/requirements-ci.txt` stay at 25.0,
  because snakemake-interface-common 1.23.0, pinned in both, declares `packaging<26.0`;
  `environments/requirements-ci-pytest-cov.txt` and the hand-curated
  `environments/requirements-ci-render.txt` pin 25.0 to match
  `environments/requirements-ci.txt`. `docs/sbom.json` and `docs/DEPENDENCY_LICENSES.md`
  report the production lock's packaging 25.0 and are unchanged.
- **The locks move fastapi from 0.163.2 to 0.165.0, starlette from 1.3.1 to 1.10.0, pyyaml
  to 6.0.4, threadpoolctl to 3.8.0, setuptools to 84.2.1, pytest to 9.2.0 and hypothesis to
  6.170.17, and `SECURITY.md`'s anyio risk acceptance (GHSA-g36m-r6gw-cj73) records a
  re-check for the new fastapi and starlette.** These are the bumps of Dependabot's
  python-minor-patch group in #853, recompiled with `tools/update_dependencies.py` in every
  spec that pins them, because Dependabot's own `requirements.txt` pinned `cuda-toolkit`
  with extras, which pip refuses in a constraints file, and dropped setuptools.
  `environments/requirements-ci-build.in` moves its setuptools with `requirements.in`'s, as
  `tests/test_release_build_uses_hashed_backend.py` requires, while the setuptools floors in
  `pyproject.toml` and `environments/requirements-lock.in` stay at 84.1.0, the
  GHSA-xmj3-9gf7-h52w fix. `environments/requirements-semgrep.txt` keeps starlette 1.3.1,
  which mcp and sse-starlette require in that tool lock. Both new releases admit anyio 4.14.2, which all five
  locks that pin anyio still pin, and neither wheel names `open_process` or `run_process`, so
  the acceptance, its triggers and its 2026-12-05 (UTC) re-review stand. `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` are regenerated for the new versions.
- **`tools/check_hash_pins.py` now rejects options that change where packages come from,
  instead of skipping every option line.** `--extra-index-url`, `--trusted-host`,
  `--find-links` / `-f`, and `--index-url` / `-i` naming anything but PyPI's default index
  (`https://pypi.org/simple`, with or without the trailing slash) now fail the `lint` job's
  hash-pin step. Lines are read the way pip reads them: its continuation joining, its rule
  that `#` opens a comment only after whitespace, its split between a requirement and its
  options, and its optparse table, so attached values (`-fURL`), abbreviations
  (`--extra=URL`), tabs and a second option on one line are all caught, and a byte-order
  mark is stripped as pip strips it; a test compares the verdicts with pip's own line
  parser. A line this table cannot parse, a PEP 263 coding declaration and a `${VAR}`
  reference, which pip would re-decode or expand at install time, fail closed. Hashes would
  still refuse a substituted artifact, but these manifests take their index from the
  install command, never from the file (the CPU torch lock is installed with
  `--index-url https://download.pytorch.org/whl/cpu` on the command line). Includes
  (`-r`, `-c`) are not followed; no hash-pinned manifest uses one. No current manifest
  carries any of these options, so the gate's verdict on the tree is unchanged. (Since
  2026-10-10 an include fails closed instead; see the entry under Security below.)
- **`data/iedb_negatives_v5.csv` is now the generator's own output rather than a post-hoc
  edit of it: 32,470 -> 32,506 rows.** Commit `58bbc15` had dropped the 1,888
  `assay_type == "biological activity"` rows by editing the finished file in place, after
  the intra-export dedup. `scripts/ingest_iedb_negatives.py` later gained that same
  exclusion as Filter 6, which runs *before* the dedup, so the committed artifact and the
  code path that claims to produce it had disagreed ever since. Re-running the generator
  closes that gap. Verified against the file it replaces as a strict order-preserving
  superset over all 23 fields: 0 rows removed and 0 modified, 36 added, every one carrying
  `label` 0, `virus` Unknown (29) or Self (7), and assay types ICS (28), SPR (3),
  ELISPOT (3), ELISA (1) and multimer/tetramer (1). Both operands are tracked blobs, so
  that comparison is re-derivable inside a clone.
  **Deliberately not propagated downstream, so no published figure moves here.**
  `data/iedb_negatives_v5_merged.csv` still contains all 32,470 of the superseded rows and
  none of the 36 new ones, and the shipped corpus `data/immunogenicity_dataset_v5.csv` is
  built from that merged file, so every downstream artifact and every RF mode-31 figure
  continues to describe exactly the corpus it always did. The lag is recorded in the new
  `downstream_status` block of `data/iedb_negatives_v5_provenance.json` and pinned by
  `tests/test_iedb_negatives_v5_composition_guard.py::test_downstream_merge_lag_is_pinned_not_silent`,
  which fails if the lag is closed or widened without the sidecar being updated with it.
- **`pyproject.toml` now bounds `scikit-learn` below 1.9 and `pulp` below 4.** The locks pin
  scikit-learn 1.8.0, but the core declaration was a bare floor, so `pip install .` resolved
  the newest release, 1.9.1 on 2026-10-11. In environments that differ only in
  scikit-learn (and narwhals, the new dependency 1.9 brings), scikit-learn 1.9.0 changes
  45 of 208 probed output values against 1.8.0, all of them RandomForest, and no XGBoost
  value moves; 1.9.1 matches 1.9.0. The bound keeps an unpinned install on the 1.8 series,
  whose only release on 2026-10-11, 1.8.0, is what the locks pin. scikit-learn 1.8.0
  publishes wheels for CPython 3.11 to 3.14 on Linux, macOS and Windows, but none for 3.15,
  which 1.9.1 does; on that date torch published no 3.15 wheel and no source distribution
  on PyPI, so on PyPI the bound blocks no 3.15 install that was otherwise possible, and the
  `pyproject.toml` comment says to revisit it once torch ships one. `pulp`, declared in the `dev`
  extra, gains `<4` as a guard against an untested next major release; 3.3.2 still
  resolves, as before. No lock changes: every lock already pins versions inside both
  bounds. The `artifact_integrity` docstring that quoted the old floor now quotes the range.
- **`pyproject.toml` raises six core floors: numpy to 2.0.0, four that numpy 2 forces up
  with it, and mhcflurry for a reason of its own.**
  numpy 1.24.0 -> 2.0.0, pandas 2.0.0 -> 2.2.2, scikit-learn 1.3.0 -> 1.5.0 (the `<1.9`
  bound stays), scipy 1.11.0 -> 1.13.0, matplotlib 3.8.0 -> 3.9.0 and mhcflurry 2.1.0 ->
  2.2.0. Four packaged modules reach `numpy._core.multiarray.scalar` when they load a
  PyTorch checkpoint, and on numpy 1.26.4 that lookup raises AttributeError. That release
  does ship `numpy/_core/`, but its `__init__.py` is a docstring-only stub importing none
  of its submodules, so the chain resolves only once something has imported
  `numpy._core.multiarray` by name, and measured on 1.26.4 neither `import numpy` nor
  `import torch` does. Which attribute is reported missing depends on the process:
  `numpy._core` itself in a bare one, and `.multiarray` once `numpy._core` but not its
  multiarray submodule has been imported, which is what `import torch` leaves behind.
  All four sites import torch before the lookup, so `.multiarray` is what fails there.
  The four do not fail alike, and the comment in `pyproject.toml` now says which:
  `src/baseline_comparison.py` lets the AttributeError out raw, its `except` naming only
  `FileNotFoundError`, `ValueError` and `KeyError`; `src/core/model_registry.py` and
  `src/verify/sestrav_evaluator.py` each list `AttributeError` in their own `except` tuple
  and convert it to a `RuntimeError` that refuses the checkpoint; and
  `functions/stage4_immunogenicity_scoring.py` swallows it in `except Exception: pass` and
  calls `torch.load` outside that block, so there the failed lookup raises nothing: the
  `add_safe_globals` registration is silently skipped and `torch.load` runs without it. So
  the old floor admitted a numpy on which those lookups fail unless some other import has
  happened to load that submodule first.
  pandas 2.2.1, scikit-learn 1.4.1.post1, scipy 1.12.0 and matplotlib 3.8.3 each cap numpy
  below 2.0 in their metadata, so none of them installs beside the new numpy floor. The
  pandas floor has a second reason, executed rather than read off metadata:
  `scripts/build_dataset_v4.py` passes `include_groups=False` to `groupby().apply()`, a
  parameter pandas added in 2.2.0; on 2.1.4 `apply()` has no such parameter, so the
  keyword reaches the applied lambda and raises TypeError. `scripts/` is not packaged, so
  that reason binds whoever runs the v4 build rather than an installed consumer.
  scikit-learn 1.5.0 is also the release that fixes CVE-2024-5206 (GHSA-jw8x-6495-233v), in
  `TfidfVectorizer`, which SESTRAV does not use. Every mhcflurry 2.1.x release requires
  TensorFlow and imports `pkg_resources` at module level, which setuptools has not shipped
  since 82.0.0 and which this repo is already past: `[build-system]` requires
  `setuptools>=83.0.0` and `requirements.in` pins 84.0.0, and the 83.0.0 and 84.0.0
  wheels carry no `pkg_resources` member. mhcflurry 2.2.0 requires torch instead. Two
  floors are sufficient rather than minimal: matplotlib 3.8.4 already drops the numpy cap,
  and for numpy 2 alone scikit-learn 1.4.2 would do. No lock changes: every requirements
  file and lock that pins these six already pins numpy 2.4.6, pandas 3.0.3, scikit-learn
  1.8.0, scipy 1.17.1, matplotlib 3.11.2 and mhcflurry 2.2.1. The new
  `tests/test_declared_floors_exclude_incompatible_releases.py` fails on the old floors and
  fails again if a floor is lowered far enough to admit numpy 1.26.4, pandas 2.2.1,
  scikit-learn 1.4.2, scipy 1.12.0, matplotlib 3.8.3, or either of the two mhcflurry
  releases it names, 2.1.0 and 2.1.5. Those two are sentinels and not a range: the 2.1.x
  series is 2.1.0, 2.1.1, 2.1.2, 2.1.4 and 2.1.5, with no 2.1.3, and a floor admitting
  only the releases between the sentinels, such as `>=2.1.2,<2.1.5`, still passes. Its
  numpy check applies only while packaged code still reaches `numpy._core`. In a Linux Python
  3.11 environment holding exactly numpy 2.0.0, pandas 2.2.2, scikit-learn 1.5.0, scipy
  1.13.0, matplotlib 3.9.0 and mhcflurry 2.2.0, with torch 2.13.0 on CPU, seven existing
  test files (model registry, evaluator, API, v4 dataset build, metrics, the predict
  command's freeze-mode forwarding, and the floor-versus-pin check) pass, 133 of 133. The
  scikit-learn bound's comment now says that 1.9.1, not 1.9.0, publishes CPython 3.15
  wheels, the `artifact_integrity` docstring quotes the new range, and the `packaging`
  comment's matplotlib evidence moves off 3.8.0, which the new floor no longer admits,
  onto 3.9.0 and the pinned 3.11.2, both of which declare `packaging>=20.0`
  unconditionally.
- **`pyproject.toml` raises the floors that admitted a release with a fixed advisory or
  with no wheel for a CI Python, plus jsonschema's.** Maintainer decision on 2026-10-12.
  Core: requests 2.31.0 -> 2.33.0, jsonschema 4.0.0 -> 4.18.0, biopython 1.80 -> 1.87 and
  PyYAML 6.0 -> 6.0.2. Extras: transformers 4.30.0 -> 5.10.1 (`gnn`), pytest 8.0.0 ->
  9.0.3 (`dev`), fastapi 0.100.0 -> 0.133.0 and pydantic 2.0.0 -> 2.8.0 (`dev`, `api`
  and `demo` alike), and streamlit 1.35.0 -> 1.54.0 (`demo`). `[build-system]`: wheel,
  unbounded until now, -> 0.46.2. Every new floor has a wheel for CPython 3.11, 3.12 and
  3.13 on Linux x86_64 and win_amd64 and clears every advisory OSV lists against a
  release its old floor admitted, read from OSV's structured ranges rather than its
  prose; each comment says which condition binds. The advisories: requests
  CVE-2024-35195, CVE-2024-47081 and CVE-2026-25645 (fixed 2.32.0, 2.32.4 and 2.33.0;
  2.32.0 and 2.32.1 are yanked); biopython CVE-2025-68463, whose PYSEC-2026-1221 record
  gives fixed 1.87 while GHSA-x3vf-39hj-gxr4 gives only last_affected 1.86, so neither
  covers 1.87; pytest CVE-2025-71176 (9.0.3); fastapi CVE-2024-24762 (0.109.1); pydantic
  CVE-2024-3772 (2.4.0); streamlit CVE-2024-42474, CVE-2026-10804 and CVE-2026-33682
  (1.37.0, 1.53.1 and 1.54.0); wheel CVE-2026-24049 (0.46.2) and CVE-2022-40898
  (0.38.1); and transformers, where 43 of the 54 OSV records matching a release 4.30.0
  admitted give a fixed release, the highest 5.10.0 (CVE-2026-9856), which PyPI has
  yanked, hence 5.10.1. The decision expected a written acceptance for transformers
  instead, on the understanding that its advisories have no fix; most do, so the two
  conditions set its floor. Nine transformers CVEs have no OSV record giving any fix,
  only a last_affected, all below 5.10.1: CVE-2025-14920, CVE-2025-14921,
  CVE-2025-14924, CVE-2025-14926, CVE-2025-14927, CVE-2025-14928, CVE-2025-14929,
  CVE-2025-14930 and CVE-2026-80047. They are accepted in writing in the `gnn` comment:
  by OSV's own text they concern Perceiver, Transformer-XL, megatron_gpt2 and GLM4 model
  parsing, X-CLIP checkpoint conversion, the SEW, SEW-D and HuBERT `convert_config`
  functions and `load_custom_generate`, while SESTRAV's two transformers call sites
  (`src/features.py` and `scripts/precompute_esm2_embeddings.py`) each load a
  facebook/esm2 model at a pinned commit through `AutoTokenizer` or `EsmTokenizer` and
  `EsmModel`, and neither passes `trust_remote_code`. The wheel condition binds PyYAML:
  6.0.2 is its first release with CPython 3.13 wheels. Measured on Linux with pip 26.2.1 and no C compiler, 6.0's sdist
  fails on 3.12 and 3.13 with `AttributeError: 'build_ext' object has no attribute
  'cython_sources'`, and 6.0.1's installs on 3.13 but without the libyaml extension. For
  biopython the wheel condition alone would need 1.85, and the same setup fails to build
  1.80 on 3.12 and 1.84 on 3.13. Three floors rise for further reasons. jsonschema: on
  CPython 3.14, which `requires-python` admits but no CI job runs, 4.0.1 and 4.17.3 each
  fail 15 of 27 tests in the three dataset-schema test files with `TypeError: unhashable
  type: 'dict'` inside `jsonschema.validate`, and 4.18.0 passes all 27; on 3.11 and 3.13
  all three pass. fastapi: its own advisory is fixed in 0.109.1, but each fastapi release
  declares a starlette range, every release from 0.100.0 to 0.132.1 caps starlette below
  1.0.0, and OSV lists CVE-2026-48710 (GHSA-86qp-5c8j-p5mr, fixed 1.0.1) against every
  starlette before 1.0.1, so installing any of those releases installs an affected
  starlette. 0.133.0, the next release, is the first since 0.100.0 whose metadata admits
  starlette 1.3.1, the lowest release clear of every OSV starlette record that gives a
  fix (the highest fix is 1.3.1, for CVE-2026-54283), and it requires pydantic>=2.7.0,
  which the pydantic floor meets. This admits a fixed starlette, not requires one: no
  fastapi release from 0.100.0 to 0.143.0 requires a starlette above 0.46.0, and
  declaring starlette in `api` and `demo` would fail the image-spec check in
  `tests/test_images_install_only_hashed_dependencies.py` (measured) until the api and
  demo image specs list it, which is a lock change and is not made here. The same range
  admits starlette on both sides of its 0.48.0 rename of the 422 status name, so
  `api/main.py` now answers 422 with the integer (see the `api/main.py` entry under
  Fixed below). pydantic: each
  release pins one pydantic-core exactly, and 2.8.0 is the first whose pin has CPython
  3.13 wheels; 2.4.0 and 2.7.4 each fail building pydantic-core from its sdist on 3.13 in
  the same setup. No lock changes: every requirements file and lock that pins these
  packages already pins at or above the new floor, and none pins transformers. The new
  `tests/test_declared_floors_cover_advisories_and_wheels.py` fails 19 of its 21 cases
  against the old floors and the `api/main.py` they shipped with, and reverting any one
  floor fails at least one case. Its releases are sentinels, not ranges:
  `requests>=2.31.0,!=2.31.0,!=2.32.3,!=2.32.5` passes every requests case while
  admitting the affected 2.32.2. Floor-version run, on Linux under CPython
  3.11, 3.12 and 3.13, with requests, jsonschema, biopython, PyYAML and pytest at exactly
  their new floors, torch 2.13.0 on CPU, everything else resolved normally, and the
  package installed editable from a build held at setuptools 83.0.0 and wheel 0.46.2:
  fifteen test files that exercise those packages or the floors pass 291 with 1 skipped
  (the opt-in live predictor query) on each Python. Adding fastapi 0.133.0, pydantic 2.8.0 and streamlit
  1.54.0 (starlette resolves to 1.7.0), seven API, demo and config test files pass 47 of
  47 and `tests/test_model_registry.py` 19 of 19 on each. Adding transformers 5.10.1 on
  3.11 and 3.13, three feature and ESM test files pass 54 of 54, including the real
  ESM-2 load in `tests/test_features.py`. The `packaging` comment's pytest evidence
  moves off 8.0.0, which the new floor no longer admits, onto 9.0.3 and the pinned 9.1.1,
  both of which declare `packaging>=22` unconditionally.
- **The semgrep tool lock moves to semgrep 1.179.0, and the pyjwt override it needed is
  retired.** semgrep 1.178.0 declared a pyjwt requirement admitting only 2.13.x, which is
  why the `semgrep` spec compiled through `environments/semgrep-overrides.txt` to reach pyjwt
  2.15.1. semgrep 1.179.0 itself requires `pyjwt[crypto]>=2.15.0,<3` (uv resolves it to
  2.15.1 with no override, and refuses a `pyjwt<2.15` constraint citing that
  requirement), which is the override's recorded exit condition. So the override file is
  deleted, `tools/update_dependencies.py` no longer passes `--overrides` for the spec, and
  both semgrep installs in `security.yml` drop `--no-deps`. Recompiled, the lock keeps all
  66 pins and all 841 hashes; only its header command and pyjwt's `# via` annotation
  change. A resolving install of it (no `--no-deps`) on Linux with Python 3.11 exits 0 and
  `pip check` is clean, while the same install of the previous lock, semgrep 1.178.0 with
  the overridden pyjwt, fails with ResolutionImpossible. Removing the override also
  removes its `<2.16` upper bound, so a future recompile may move pyjwt anywhere in
  semgrep's own `<3` range; the scan comparisons recorded when the override was adopted
  cover pyjwt 2.15.1 only. `tests/test_dependency_tooling.py` now fails if any spec
  compiles with an override, and a new test fails if the semgrep lock pins pyjwt below
  2.15.0 (pip-audit reports advisories against 2.13.0 and 2.14.0 and none against 2.15.0),
  keeping the floor half of the check the override's test used to make.
- **`scripts/check_doc_commit_refs.py` drops a branch that could never run, and tests now
  pin what actually keeps SHA-256 digests out.** The scan skipped any 64-character token as
  a digest, but its pattern matches 7 to 40 hex characters between boundary assertions, so a
  64-character run never reaches that line; the docstring credited the skip. It now credits
  the pattern: its `{7,40}` length cap refuses the whole run, and its boundary assertions
  refuse every shorter piece. A new test checks that hex runs of 41, 50, 64 and 128
  characters produce no candidate; removing either assertion, or widening the cap to
  `{7,64}`, fails it. A second checks an uppercase digest, whose leading and trailing digit
  runs only the assertions' refusal of capital letters keeps out; narrowing either
  assertion to `[0-9a-f]` fails it. No verdict changes: the gate exits 0 on the tree before
  and after.

### Fixed
- **`src/verify/sestrav_evaluator.py` now says when its GNN scored with untrained weights.**
  With no checkpoint, `run_evaluation_pipeline` evaluates an initialized structural GNN.
  Those are real model scores, not mock ones, so the report's `use_mock_fallback` is false,
  and nothing else in `validation_report.json` said the weights were random. A requested
  checkpoint that did not exist was reported the same way as one never asked for. The
  report's metadata now carries `checkpoint_status` ("loaded", "absent", "failed" or
  "not_attempted"), `checkpoint_requested`, `checkpoint_loaded` (both through
  `relative_source`: repo-relative inside the checkout, `external:<name>` outside it, so no
  workstation path is written) and `untrained_baseline`. The terminal
  report prints the status. What happens on a failed load is unchanged: it still warns and
  falls back to mock scores. `tests/test_sestrav_evaluator_checkpoint_status.py` covers each
  arm; all six of its tests fail on the previous code.
- **`models/v5/conformal_coverage_mode31.json` records a source digest that reproduces from
  the Git blob, and the digest gate now checks it.** Its `source_oof.sha256` was the digest of
  a CRLF working copy of `models/v5/rf_oof_predictions.csv`, which `.gitattributes` pins to
  LF, so no clone's blob matched it. The same digest pair was corrected for a sibling carrier
  under claims register D24-resid; this carrier was missed because
  `scripts/check_digest_portability.py` did not scan the coverage report. The recorded value
  is now the LF content's digest, and the report's own entry in
  `models/v5/model_artifact_checksums.json` follows the edit. `scripts/fit_conformal_calibrator.py`
  now hashes the source with CRLF read as LF and writes the report with LF line endings, so a
  run from a CRLF checkout records the same digests as one from a Linux clone. The gate's
  patterns now include `*conformal_coverage*.json`; before this change it would have called
  the old value WINDOWS_ONLY. No fitted number changes.
- **`api/main.py` answers an out-of-panel peptide with the integer 422 instead of
  `status.HTTP_422_UNPROCESSABLE_CONTENT`.** starlette added that name in 0.48.0, when it
  renamed `HTTP_422_UNPROCESSABLE_ENTITY`, and the declared fastapi floor admits starlette
  on both sides of the rename, so on an admitted starlette without the new name the
  handler raised AttributeError instead of answering 422. Measured on Linux under CPython
  3.13 with fastapi 0.133.0 and pydantic 2.8.0: with starlette 0.47.3, and again with
  0.40.0, `test_out_of_panel_peptide_returns_422_not_silent_zeros` fails with that
  AttributeError before this change and passes after it. starlette 0.48.0 renamed four
  status names, keeping the old four only as deprecated aliases that warn when read, and
  those eight spellings are the only `HTTP_` names not assigned in every starlette release
  from 0.40.0 to 1.7.0, read from `starlette/status.py` in each.
  `tests/test_declared_floors_cover_advisories_and_wheels.py` now fails if code under
  `api/` reads any of the eight.
- **`api/main.py` no longer reloads the MHCflurry presentation predictor on every `/score`
  request.** `_score_peptide` called `Class1PresentationPredictor.load()` for each request
  that passed the readiness check and the binding-panel lookup, although the module
  docstring promised models "loaded once at startup via ModelManager singleton (no
  per-request I/O)". Measured on one workstation with mhcflurry 2.2.1, the version
  `environments/requirements-api.txt` pins, a fresh load plus its first predict took 3.2 s,
  then about 1.1 s on each repeat, against 0.044 to 0.048 s for a predict on a reused
  predictor. The new `ModelManager.presentation_score` loads the predictor on the first
  call that needs it and reuses it. A failed import or load is not retried, just as a
  failed RF load is not: later calls re-raise the same message without touching the disk.
  That holds for a transient failure too, so **restart the server after installing
  MHCflurry or its model data by the verified route in `README.md` ("MHCflurry model
  data")**: until then `binding_score` stays null. An error raised by `predict()` itself,
  such as mhcflurry's `ValueError` for an allele it has no sequence for, is not cached:
  that request still returns 200 with `binding_score` null, and later requests score
  normally.
  A lock serializes the load and every `predict()`, because FastAPI runs sync routes on a
  thread pool and MHCflurry's `predict()` mutates the shared predictor, building each
  network on first use and rewriting its allele embedding for each call's alleles. An
  unavailable MHCflurry, not installed or installed without its model data (the container
  case, since `Dockerfile.api` never fetches the weights), still answers 200 with
  `binding_score: null` and logs the same INFO line on each request. The module docstring
  now says when each model loads and when a restart is needed.
  `tests/test_api_presentation_predictor.py` (new, 7 test cases) counts `load()` calls
  through a stand-in `mhcflurry` module: five fail on the previous code, each because
  `load()` ran once per request, and the two failure-path cases pass before and after.
  One case fails the load with an exception whose message is empty, so a cached failure
  is recognised by being set, not by its text. Eleven mutants of the new code each fail
  at least one API test.
- **`/health` now reports a cached MHCflurry presentation-predictor load failure instead
  of answering `healthy`.** `api/main.py` loads the predictor on the first `/score` that
  reaches it and never retries a failed import or load, so from that failure on, every
  `/score` that reaches it answers 200 with `binding_score` null until the server
  restarts. `/health` read only the
  RF model's state, so it answered `healthy` throughout, and only an INFO log line on each
  request said why `binding_score` was null. Once that load has failed, `/health` answers
  `status: degraded` with `model_loaded: true` and a `reason` naming the exception type
  (`RuntimeError` for missing model data, `ModuleNotFoundError` when MHCflurry is not
  installed) but not its message, which for missing model data quotes the local downloads
  path. The body keeps its three keys; none is added. Before the first such `/score` the
  load has not been attempted, so its state is unknown, not failed: `/health` still answers
  `healthy` then and does not load the predictor itself, and an error raised by
  `predict()`, which is not cached, leaves it `healthy` too. `/health` answers 200 in every
  case. **Open question for the owner, deliberately not decided here:** `/ready` reads only
  `model_loaded`, so it keeps answering 200, now with this degraded body. Answering 503 for
  a cached MHCflurry failure would change the readiness contract that
  `docker-compose.yml`'s api healthcheck gates the demo service on, and since
  `Dockerfile.api` never fetches MHCflurry's model data, an api container given the RF
  model through compose's `models/` mount would turn unready at its first `/score` that
  reaches the predictor. `tests/test_api_health_reports_presentation_failure.py` (new, 7
  test cases) drives `/health` and `/ready` through the ASGI app: four fail on the previous
  code, and the three that pin the unchanged cases pass before and after.
  `tests/test_api_readiness.py` now clears the cached failure before each case:
  `tests/test_api_main.py` scores through the real MHCflurry, and with MHCflurry pointed at
  an empty downloads directory the failure it cached made two of that file's exact-body
  assertions fail once `/health` reported it. Eight mutants of the change each fail at
  least one API test.
- **`sestrav info` now says when it could not check the MHCflurry pin, and `USAGE.md`'s
  expected output matches what it prints.** `sestrav info` reads `config.yaml` only from its
  installation root, never from the working directory, and that stays: a `config.yaml` in
  the working directory could otherwise switch `sestrav predict`'s `freeze_mode` off or
  change `sestrav validate`'s default feature mode and binding matrix. A non-editable
  install, which is what `README.md`'s and `USAGE.md`'s `pip install .` and the Docker image
  make, has no `config.yaml` there. After such an install `sestrav info` printed
  `config.yaml not found` and skipped the MHCflurry pin check without a word, while the
  unpinned `pip install .` had resolved a newer MHCflurry (2.3.14 when measured on
  2026-10-11) than the 2.2.1 that `config.yaml` pins. Found by running the documented
  commands from a clean clone. It now prints a warning that the pin was not verified and
  says how to check it by hand. The lookup is unchanged, and two new tests pin that a
  `config.yaml` in the working directory is never read, whether or not the installation
  root has one. `USAGE.md`'s quickstart output gains the `mhcflurry data` line, lists all
  eight antigen panels that `config.yaml` names instead of four, shows torch's version as a
  real wheel reports it, and says what changes after a non-editable install, including in
  the Docker image.
- **`sestrav validate` now says when its feature mode and binding matrix came from its own
  fallbacks rather than from `config.yaml`.** The same installation-root-only lookup feeds
  `validate`: `--feature-mode` and `--binding-matrix` win, otherwise the values come from
  `config.yaml`'s `feature_mode` (31) and `binding_matrix_path`. The two fallbacks are not the
  same shape, and the note says which applies: the binding matrix falls back to no matrix at
  all, while the feature mode falls back to 21 only where the KEY IS ABSENT - no
  `config.yaml`, PyYAML missing, an empty or comment-only file, or a file without the key -
  because 21 is the default of `validate`'s own `cfg.get`. A `feature_mode:` key that is
  PRESENT but null instead reaches `train_models` as the string `None` and is rejected there,
  since `None` is not in `RECOGNIZED_FEATURE_MODES`. After a non-editable `pip install .`, or
  in the Docker image, there is no `config.yaml` at that root, so the run printed `Feature
  mode: 21`, a line that reads exactly like a deliberate setting, and said nothing at all
  about the binding matrix. It now prints one extra line per setting whenever that key's
  lookup returned no value and no flag was given, naming the key, the installation-root-only
  lookup and the flag that sets it. Both notes name that lookup, because either can print
  alone: a `config.yaml` setting `feature_mode: 31` and no `binding_matrix_path` prints the
  binding-matrix note by itself. Each note keys on the lookup returning no value, not on the
  value equalling the fallback, so a `config.yaml` asking for mode 21 stays silent, as does an
  explicit flag; and each tests the config value with `is None` rather than for falsiness, so
  a config that genuinely sets an empty or zero value stays silent too. **Which feature modes
  need a binding matrix, stated exactly: every mode except 21.** `train_models` raises
  `--binding-matrix is required` for modes 10, 30, 31, 33, 35, 50, 51, 166, `30_esm` and
  `30_graph`, and 21 is the dispatch chain's final `else`, which builds its features with
  `include_binding=False`. The two `--binding-matrix` help strings for `validate` in
  `src/cli.py` said "required for mode 30+", which is wrong for mode 10, and now say "required
  for every feature mode except 21"; `src/train_classifier.py`'s own `--binding-matrix` help
  and `USAGE.md`'s `sestrav validate` table row carry that same phrase, so all four help and
  table carriers of the requirement read alike. That help had said "required for
  --feature-mode 30+", wrong for mode 10, and that row had said "Required for `--feature-mode
  30` or `31`", wrong for the other eight modes. No behaviour change: the values
  forwarded to `train_models`, the three lines already printed and the exit code are identical
  in every case, and the lookup is untouched, so a `config.yaml` in the working directory is
  still never read. **Open question, deliberately not decided here:** whether a null
  `feature_mode:` should fall to 21 like an absent key instead of failing in training is a
  behaviour change and needs an owner ruling; this entry only describes what happens today.
  `tests/test_cli_validate_default_source.py` (new, 28 test cases) covers the absent, empty,
  comment-only, key-missing, null-valued, falsy-valued and fully configured configs through
  both a stubbed and the real lookup, and this checkout's own `config.yaml`, where neither
  line appears. It also pins that both notes are printed before `train_models` is called and
  survive a trainer that raises, and asserts against the real `train_models` that the string
  `None` is rejected before any path is read or written. 21 of the 28 fail on the previous
  code; of the 7 that pass, 6 are the cases that must stay silent and the seventh exercises
  `train_models` rather than the CLI. It also pins that the notes print BELOW the three lines
  already there, which is what makes the feature note's "above" true, and pins both `validate`
  `--binding-matrix` help strings. Thirteen mutants of the note block were run on a scratch
  copy and each is killed: both conditions with `is None` weakened to a falsiness test, both
  with their flag half strengthened to `is None`, the whole block moved below the
  `train_models` call, and the six already covered - the feature note unconditional, its
  condition inverted, the binding-matrix note dropped, the feature note keyed on the literal
  21 instead of the lookup, the feature note ignoring an explicit flag, and the binding-matrix
  note ignoring the config lookup. The two added here are the whole block hoisted ABOVE those
  three lines, which the earlier ordering test let through, and both `validate`
  `--binding-matrix` help strings reverted to `mode 30+`.
  `tests/test_binding_matrix_requirement_wording.py` (new, 14 test cases) covers the other
  two carriers and their agreement with those two, and EXERCISES `train_models` once per
  recognised feature mode on a synthetic corpus instead of reading the dispatch as text:
  each of the ten raises fires with its own mode named, and mode 21 trains and writes
  its artifacts with no matrix at all. Three of its 14 cases fail against the previous
  `src/train_classifier.py` and `USAGE.md`, and the same three fail with only this entry's
  `src/cli.py` half applied.
- **`README.md` and the `_excluded_bloc_cv_metrics` docstring in `src/train_classifier.py`
  no longer call the out-of-panel `Orthopoxvirus vaccinia` negatives "trivially
  separable".** Both used the phrase to explain why AUC-ROC falls when that bloc is dropped
  from each validation fold. Within a fold, dropping only negatives lowers AUC-ROC exactly
  when the model ranked the dropped negatives below positives more often than the ones
  that remain, so the fall in the fold mean shows those rows were, on balance, easier than
  average to rank below positives, not that they separate almost perfectly. Both sites now
  say only that, and claims-register row D19, which had judged the phrase sound, carries a
  dated note saying so while its original text stays as the record. Wording only: no
  number changes. The same kind of claim had already failed once for the out-of-panel
  rows these belong to, when the manuscript called them trivially easy to calibrate and
  their own calibration row refuted it. They are genuine IEDB negatives, not decoys, so
  this is outside claims-register row D21.
- **Stage 4's binary `immunogenic` call now compares the RAW score with the threshold picked
  on the peptide-grouped OOF, so it runs at the operating point the threshold was chosen for.**
  `pick_operating_threshold` picks the threshold on the raw OOF score, but `_apply_thresholds`
  compared it with `calibrated_score` whenever a calibrator was applied, which is the default.
  With the deployed isotonic calibrator, `calibrated >= 0.325` is the same call as
  `raw >= ~0.248`: on the grouped v5 OOF (35,555 rows) it called 15,266 rows positive where
  the threshold's own selection called 10,552, at precision 0.414 against 0.510. The call now
  uses the raw score, and the calibrated score is still reported. The threshold is now the
  one picked on the grouped OOF: `config.yaml`'s `thresholds_path` names
  `models/v5/optimal_thresholds.json` (0.3291) instead of `models/optimal_thresholds.json`
  (0.325, picked on the pre-D15 ungrouped OOF; it stays tracked as a ledger source). Both
  describe the same model bytes. That key used to reach only `pipeline.py`: the Snakemake rule
  now forwards it, and `sestrav predict` uses it when `--model` is the configured model file,
  keeping the threshold beside any other model. Measured on the grouped v5 OOF, switching the
  threshold alone moves 241 raw-score calls. The ranking still sorts by the calibrated score,
  but now breaks a calibrated tie by the raw score before the peptide: the deployed
  calibrator's plateau around the threshold spans raw 0.3034 to 0.3304, so ranking it by
  peptide alone put 1,424 uncalled rows above the last called row on the grouped v5 OOF. With
  a monotone non-decreasing calibrator, which every stage-4 calibrator a repo script writes is
  (isotonic, increasing), the called rows are now always the top of the ranking.
- **`docs/model_evaluation_summary.md`'s rebuild command now runs as written.** Its reader
  disclosure said to rebuild a model with `python -m src.train_classifier --feature-mode <N>`,
  which exits 2 before training because `--data` and `--model-dir` are required. It now
  gives the complete mode-31 command, which exits 0 from a clone using only tracked inputs,
  with `models/local/` (gitignored) as the destination, and says that a second run into the
  same directory needs `--allow-overwrite` (without it the run exits 1 rather than replace
  what the first wrote). It no longer offers a command for mode 33, which also reads an
  antigen-processing score cache: no mode-33 rebuild has been checked from a clone.
- **The pipeline's ANN now trains what its rule asks for, and its CV keeps each peptide in one
  fold.** `pipeline.smk`'s `train_ann` rule, which the default `Results` target requires,
  passed config's `feature_mode` (31) and the binding matrix to `src/train_ann.py`, which
  builds only mode 21 or 50: every other mode fell through to the 21 sequence-only columns, so
  the run trained mode 21 under a mode-31 request and read no matrix. The rule now passes
  `--feature-mode 21` and no matrix, and `train_ann` refuses any mode but 21 and 50 before it
  creates anything. Its CV moves from a label-only `StratifiedKFold` to
  `src.ml_utils.PeptideGroupedKFold`, called as `src/train_gnn.py` calls it, because the v5
  corpus repeats peptides across alleles. The ANN's CV metrics reach only `logs/train_ann.log`
  and no tracked number comes from it. `docs/holdout_and_qc_policy.md` no longer lists it as
  ungrouped.
- **`scripts/check_panel_duplicates.py`'s delimiter docstring now matches the code, and its
  tab path is tested.** The docstring said a panel is read with `,` for `.csv` and a tab for
  everything else; the code reads a tab only for `.tsv` and `.txt` (any case) and `,` for
  everything else. The code is unchanged. Every existing test used a `.csv` panel, so the tab
  branch never ran under test; new tests check the detected delimiter per extension, and that
  a `.tsv` or `.txt` panel with a comma in a header name is read by tab and reports its one
  overlapping peptide. Read comma-first, that header splits into two columns, the one-column
  tab fallback never fires, and no `peptide` column is found. That fallback (a comma-first
  read that comes back as one column is re-read by tab) was untested too: a further test runs
  a comma-free tab-separated panel named `.dat`, and one with no extension, and checks that
  each reports its one overlapping peptide, which only the fallback makes possible.
- **`sestrav predict` now says when freeze mode is off only because config gave it no
  value.** `config.yaml` sets `freeze_mode: true`, but `sestrav predict` reads that file
  only from its installation root, never from the working directory, and a non-editable
  install (`pip install .`, or the Docker image) has none there. Without `--freeze-mode`
  or `--no-freeze-mode` the run then used freeze mode's default, off, and printed only
  `Freeze mode: False`, the same line a deliberate setting prints. It now adds a line
  saying that no `freeze_mode` value came from `config.yaml`, that freeze mode is off by
  default, and that `--freeze-mode` turns it on, whenever config supplied no value: no
  file at the installation root, PyYAML not installed, an empty file, or one without the
  key or with it null (a malformed `config.yaml` still raises, as before). A configured
  `false` and an explicit flag print no such line. Behaviour is unchanged, by the owner's
  choice.
- **The SESTRAV-VERIFY GNN evaluation harness was completely allele-blind whenever
  invoked from anywhere but the repo root.** `StructuralPeptideMHCDataset.__init__`
  (`src/verify/structural_gnn.py`) loaded its 34-residue MHC pocket-sequence table via
  `Path("src/verify/mhc_pseudo_sequences.json")` - CWD-relative. A CWD other than the repo
  root (an installed `sestrav` package invoked from anywhere else, verified against a real
  built-and-installed wheel run from an unrelated directory) made that path silently fail
  to resolve, `pseudo_seqs` default to `{}`, and every HLA allele fall through to an
  identical `"A"*34` all-alanine placeholder. `generate_canonical_groove_coords` never uses
  its own `allele_name` argument either, so this table was the ONLY source of allele signal
  anywhere in the graph - two peptide-allele pairs sharing a peptide produced byte-identical
  MHC pocket node features and edge attributes regardless of true allele identity, with no
  error, only a per-allele `logger.warning`.
  **Scope: `src/verify/structural_gnn.py` is the GNN evaluation/verification harness
  (`sestrav_evaluator.py`'s "SESTRAV-VERIFY" report, gating `promote_gnn.py`'s scorecard).
  It is the ONLY production importer of `StructuralPeptideMHCDataset` in the repository.
  The v2.3 production GNN path (`src/gnn/`, `GraphPredictorV2`, `GINEConv`) is a separate
  module tree with zero allele references and is NOT affected** - GNN promotion remains
  deferred (GPU-gated) and no certified result in the results ledger passes through this
  code path.
  Fix: the table is now resolved via a module-level `Path(__file__).resolve().parent /
  "mhc_pseudo_sequences.json"`, independent of CWD, and an absent or content-empty table
  (only the tracked file's own `_source` documentation key, or truly empty) now raises
  `FileNotFoundError`/`ValueError` at construction instead of silently defaulting - the
  existence check alone would not have caught a present-but-gutted file falling through the
  same placeholder path.
  A second, independent defect closed in the same change: the wheel built from this
  repository shipped **zero non-`.py` data files** (verified: 75 entries, none outside
  `.dist-info/` metadata) - `mhc_pseudo_sequences.json` was never packaged, so even a
  CWD-correct invocation of an installed package would still have hit the missing-file
  path. Added `[tool.setuptools.package-data]` (`"src.verify" = ["*.json"]`); a wheel
  rebuilt after this change carries both tracked JSON files, verified by unzipping it.
  A third, adjacent defect: `sestrav_evaluator.py`'s `evaluate_single_virus` already caught
  a `StructuralPeptideMHCDataset` construction failure and fell back to mock predictions,
  but did so silently - a per-virus exception left `run_evaluation_pipeline`'s top-level
  `metadata["use_mock_fallback"]` at `False` (computed once before the per-virus loop),
  so a report could read `use_mock_fallback: false` while some virus's scores were
  actually mock. Added a `used_mock_fallback` flag threaded through both `except` arms
  (main-cohort and breakout-mutant) into each virus's own result, and the pipeline now
  recomputes its top-level flag as an OR across every virus after the loop completes.
  Ten new or rewritten tests - seven added and three rewritten, across
  `test_structural_gnn.py` and `test_sestrav_evaluator_gnn.py`, with one obsolete test
  removed (`test_dataset_no_pseudo_seqs_file`, which pinned the silent-empty-table
  behaviour this change deliberately converts into a raise);
  every guard and every fallback-flag site was individually mutation-tested by reverting
  it in isolation and confirming its dedicated test fails, then restoring it and confirming
  the suite is green again. `ruff check`/`ruff format`/`mypy` clean on all touched files.
- **`src/train_gnn.py`'s v1 trainer now refuses a feature mode it does not build, so it can
  no longer leave a 21-column matrix where a v2 mode-31 run will load it.** v1 builds two
  feature sets, the 21 sequence-only columns and mode 50's expanded set, but any other mode
  fell through to the 21-column branch while the feature cache stayed keyed by the requested
  mode. `--architecture v1 --feature-mode 31 --binding-matrix M` therefore cached 21 columns
  under the exact name `train_gnn_v2` computes for mode 31 with the same corpus and matrix,
  and a later v2 run loaded them on a cache hit, since the cache check compares row counts
  only, and recorded `feature_mode=31`. `train_gnn` now raises for anything but 21 and 50
  before it reads, creates or caches anything, mirroring `train_gnn_v2`'s own guard. The CLI
  help, which offered "21 or 31" with no architecture and said only mode 31 needs
  `--binding-matrix`, now names which architecture builds each mode and that 31 and 50 both
  need the matrix. A feature cache already written this way is not detected: delete
  `physico_features_mode31_*` files under the configured `output_dir`'s `cache/` directory
  if a v1 run was ever given mode 31.
- **The standardized predictor outputs now say when a PRIME or PredIG score was simulated.**
  The default Snakemake target needs `results/{proteome_id}_standardized_outputs.csv`, so it
  runs `scripts/run_prime_wrapper.py` and `scripts/run_predig_wrapper.py`. When PRIME, or
  Docker for PredIG, is missing or fails, those wrappers write seeded noise and still exit 0
  (PRIME's is derived from the binding input, PredIG's is noise around a constant under the
  default pipeline), and `scripts/standardize_outputs.py` merged it with nothing to tell it
  from real tool output. Each simulated row now carries `simulated=1`, the standardized CSV gains
  `prime_simulated` and `predig_simulated` (1 on every row of a file its wrapper marked;
  appended, so the existing columns keep their positions), and all three scripts warn on
  stderr. A 0 means the file carries no simulation mark, not that the scores are known to be
  real: neither rule's input or command changed, so Snakemake will not rerun a predictor for
  this change alone, and a file written earlier reads 0 until
  `--forcerun run_prime run_predig`. Two pre-existing reasons the default target simulates
  PredIG even with Docker installed are recorded in that wrapper's comment, unfixed here.
  Whether to simulate at all is unchanged.
  `tests/test_competitor_scores_say_when_simulated.py` covers both wrappers, the merge, one
  tool simulated while the other is not, and unmarked output.
- **Installing the git hooks no longer modifies tracked files.** `CONTRIBUTING.md` step 2
  runs `bash scripts/hooks/install.sh`, which marks the four hooks executable. Three of
  them, `commit-msg`, `pre-commit` and `pre-push`, were tracked as non-executable, so on a
  file system that records file modes a fresh clone showed those three files as modified
  straight after setup, and nothing in the step said so. They are now tracked as
  executable, as `prepare-commit-msg` already was. File contents are unchanged, and
  `tests/test_hooks_install_script.py`'s account of why the installer's `chmod` matters
  now says the modes changed.
- **Stage 4 now flags every scored row whose peptide the conformal calibrator was calibrated
  on, in a new `in_calibration_set` column.** `predict_interval` is valid only for rows whose
  group (peptide) is absent from the calibration data and leaves that check to the caller;
  stage 4 passed every row unchecked, and its default panels are the training viruses. The
  calibration set is the training corpus's own OOF, 16,344 distinct peptides. Across the
  eight panels `config.yaml` lists, 4,176 of the 94,572 distinct peptides stage 1 generates
  (4.42%) are in it, up to 26% of SARS-CoV-2 9-mers, and 1,903 of them are positive-labelled
  there. The flag reads the loaded calibrator's own groups, so it always describes the
  calibrator that produced the interval. Intervals are unchanged; the flag says which ones
  their validity statement does not cover, and stage 4 prints the count.
- **The Snakemake scoring rule now forwards `calibration_path` and `mc_dropout`, which it
  read from `config.yaml` and dropped.** `rule score_immunogenicity` passed Stage 4 only
  `model_path`, `thresholds_path` and `freeze_mode`, so setting either of the other two was a
  silent no-op under Snakemake while `pipeline.py` honoured both: calibration fell back to a
  calibrator found beside the model, and `mc_dropout: true` produced no MC Dropout pass at
  all, though `docs/model_cards/ann_30feature.md` tells a reader to enable it by setting
  exactly that key. This is the defect `thresholds_path` had until it was fixed, and the
  mirror of `tests/test_pipeline_forwards_freeze_mode.py`, where `pipeline.py` was the side
  that dropped a key. Both defaults are unchanged (`mc_dropout: false`, and the shipped
  `calibration_path` names the file the fallback already resolved), so a default run scores
  as before, and a run that sets `calibration_path` now gets the calibrator it named.
  **`mc_dropout: true` still runs no MC Dropout pass with the shipped model**: Stage 4
  honours the flag only on the PyTorch branch, and `config.yaml`'s `model_path` is a
  `.joblib`, so the key also needs a `.pt` model. The flag is now wired rather than
  discarded; making the ANN model card's instruction work end to end on the shipped
  configuration is a separate question.
  `tests/test_snakemake_score_rule_forwards_config.py` pins every scoring key through the
  rule and the script.
- **`app/demo.py` no longer reloads the MHCflurry presentation predictor for every scored
  peptide.** `_get_binding_score` called `Class1PresentationPredictor.load()` on each call:
  measured on one workstation with mhcflurry 2.2.1, three calls took 3.5, 1.1 and 1.1 s,
  against under 0.05 s each on a reused predictor. One holder, kept by `st.cache_resource`
  and so shared by every session and rerun, now loads the predictor on first use and holds
  a lock around the load and every `predict()`, which mutates the shared predictor. A
  failed import or load is not retried, so **restart the demo after installing MHCflurry
  or its model data by the verified route in `README.md` ("MHCflurry model data")**; the
  demo's N/A warning now says so. `_get_binding_score` still returns `None` on any failure.
  All 7 cases of the new `tests/test_demo_presentation_predictor.py` fail on the previous
  code.
### Security
- **pre-push Check 6's pushed-range scan now reads every blob a push publishes: paths
  under the directory names the tree scan prunes, type changes, and content that only a
  merge commit introduced (security sweep finding SCR-02).** Check 6's second pass scans
  the blobs that the pushed commits introduce, so a value added and then removed inside
  one push is still caught after the checkout no longer holds it. Three kinds of pushed
  blob were never read. The pass imported `EXCLUDE_DIRS` from `scripts/check_secrets.py`
  and skipped every path carrying one of those directory names, so anything committed
  under `results/`, `build/`, `scratch/` or the other pruned names was invisible to it;
  the tree scan prunes those names only from its directory walk, where they hold untracked
  build output and virtualenvs, and then adds every tracked file back, while every blob in
  a pushed commit is published. It listed paths with `git diff-tree --diff-filter=AM`,
  which drops status `T`, so a symlink replaced by a regular file was not read. And
  `git diff-tree` lists no paths for a merge commit unless asked to, so a value written
  into a conflict resolution was not read, as the hook's own header said. Measured
  2026-10-25 in throwaway repositories, running the whole hook from the current `main`
  with every other python check stubbed to pass: a value added then removed under
  `results/`, `build/` or `scratch/`, introduced by a type change, written into a conflict
  resolution, or added only by a merge commit was pushed with "Pushed commit ranges
  contain no credential assignments.", while the same add-then-remove under `src/` was
  blocked. The pass now admits a path on `_is_scannable` alone, so `EXCLUDE_PATHS` still
  applies; lists paths with `--diff-filter=AMT`; and reads each commit with `-c`, which
  git-diff-tree(1) says "lists only files which were modified from all parents": for a
  merge, the blobs the merge itself created, and for any other commit it changes nothing.
  Check 1c already reads merges that way. `-m` was not used because it diffs a merge
  against each parent in turn, so merging `main` into a branch would re-read every path
  `main` changed. Over the 200 first-parent commits of `main` up to its 2026-10-25 tip
  (1,077 commits in all, 553 of them merges; on the 524 others `-c` changes no listing),
  the new pass hands 1,589 blobs to the scanner against 1,428 before, 157 of the extra
  reads from merge commits and 4 from `results/`, and flags nothing, as before. The new
  `tests/test_pre_push_range_scan_sees_excluded_dirs_type_changes_and_merges.py` drives
  the whole hook with the harness of
  `tests/test_pre_push_blob_scan_keeps_non_ascii_names.py` and pins all three, with an
  add-then-remove control under `src/` and negatives for a clean range through the pruned
  directories with a merge, a deletion in a plain commit and in a merge, and a merge of
  history the remote already holds. The hook change is a separate owner commit, because
  `scripts/hooks/` is an owner-only path.
- **The secret scan now flags five key-material names it could not reach: `ACCESS_KEY`,
  `SIGNING_KEY`, `ENCRYPTION_KEY`, `DECRYPTION_KEY` and `HMAC_KEY` (audit finding M4).**
  `scripts/check_secrets.py`, the secret scan CI runs in `security.yml`, matches
  `api_key` and `private_key` but no bare `key`. Measured at `5e72008d` with an
  18-character value that clears its floors: `ACCESS_KEY = "<value>"` in a `.py` file,
  `ACCESS_KEY=<value>` in a `.env` file and `SIGNING_KEY = "<value>"` all passed, while
  the `API_KEY` control was flagged. A general `*_KEY` rule is still refused: measured
  in the keyword list's own shape over the 733 tracked files the scan read at that
  commit, it flags ten lines, every one a lookup key such as `RATCHET_KEY`. The new rule
  is a closed list of names that hold a credential (`ACCESS_KEY` sometimes holds an AWS
  key ID, which the scan already flags by its format), and each produced zero findings
  on the same files. Four boundaries keep it narrow. No letter may run into the name, so
  `ASSIGNING_KEY` does not match. A `_`, `-` or camelCase `Key` must join it to KEY, so
  `user.signingkey` as this repository's docs write it, which git-config(1) defines as
  naming a key (a GPG key specifier, a key file's path or a public key), does not match;
  git's own camelCase spelling `user.signingKey` does, a known false positive that is
  reported, never passed. Nothing may follow KEY,
  so `ACCESS_KEY_ID` does not match. A value opening with `<`, `$`, `%` or `{` is a
  placeholder or a variable and is skipped. Values keep the existing length and entropy
  floors, and unquoted values are read only in the formats that already allow them. The
  pre-commit hook needs no matching change: its credential gate matches fixed token
  formats only, never a name and a value, and pre-push already runs this scanner. 50 of
  the 56 cases in the new `tests/test_check_secrets_keyword_names.py` fail on the
  previous scanner, each at an assertion that expects a finding; the other six assert
  that lookalike names and placeholder values stay clean.
- **filelock now pins 4.2.4 and setuptools 84.1.0, closing four advisories, and
  pyproject.toml's `[build-system]` floor rises to `setuptools>=84.1.0`.**
  filelock 3.32.0 (`requirements.txt`, `environments/requirements.lock`,
  `environments/requirements-api.txt`, `environments/requirements-demo.txt`) and 3.29.4
  (`environments/requirements-pip-audit.txt`) are affected by CVE-2026-112940
  (GHSA-v4x8-3wr5-3wq8, high), CVE-2026-112907 and CVE-2026-112913 (both low), all first
  patched in 4.2.1; uv resolves 4.2.4. No tracked file imports filelock: it arrives
  through torch in the four application locks and through cachecontrol in the pip-audit
  tool lock. The high advisory and CVE-2026-112913 concern filelock's SQLite-backed
  `ReadWriteLock`, which an installed torch 2.13.0 does not reference; its filelock
  imports take `FileLock`, `BaseFileLock` and `Timeout`. setuptools 84.0.0 is affected by
  GHSA-xmj3-9gf7-h52w (low), affected from 38.2.2: on Windows, a crafted wheel's
  `namespace_packages.txt` can make `Wheel.install_as_egg` write an `__init__.py` outside
  its destination. setuptools' v84.1.0 release note says that path is reached only by the
  deprecated `setup_requires` mechanism outside a PEP 517 frontend, and this repository has
  no `setup.py`, `setup.cfg` or `setup_requires`. The setuptools pin moves in
  `requirements.in` and the api, ci-build and demo specs, and the floor in
  `environments/requirements-lock.in` rises with `[build-system]`, which states the
  security minimum rather than the pin; CONTRIBUTING.md's setuptools-floor section and
  `tools/update_dependencies.py`'s `--help` epilog are updated to match. Both packages were
  recompiled one at a time with `tools/update_dependencies.py --target`, not taken from
  Dependabot's #806 and #807: only the moved pins and their hashes change, in the five
  lockfiles that carry each package, six distinct files in all. pip-audit finds no advisory
  in any of the six on either the PyPI or the OSV feed. `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` are regenerated by replaying the SBOM job on Linux, and
  filelock's version is their only change. filelock also stops diverging inside `security.yml`'s pip-audit job, which
  installs `environments/requirements-pip-audit.txt` and `environments/requirements.lock`
  together, so `tests/test_workflow_coinstall_pin_divergence.py`'s baseline shrinks to ten
  packages.
- **The release workflow's post-publish smoke test installs only hash-checked wheels.** Its
  `smoke` job ran `pip install "sestrav==${VERSION}" --index-url https://pypi.org/simple/`,
  which resolved the package and its whole dependency tree, torch included, from PyPI with no
  hashes; OpenSSF Scorecard's Pinned-Dependencies check reports that line as code-scanning
  alert #76. The job now checks out the tagged commit and installs the hash-pinned pip
  bootstrap, then `environments/requirements-api.txt`, then the published wheel pinned to the
  SHA-256 digest the build job recorded, so PyPI serving other bytes under that version fails
  the install. Every install passes `--require-hashes --no-deps --only-binary=:all:`, so
  nothing is resolved and nothing is built (an sdist build would fetch its build backend
  unhashed). `pip check` then confirms the lock satisfies the wheel's own requirements, and
  the import probes run from outside the checkout, so they import the installed wheel and not
  the source tree. The API image's lock is the closure because it is compiled for the job's
  Python 3.13 and pins every `[project].dependencies` entry: `environments/requirements.lock`
  is compiled for 3.11, which `tests/test_tool_locks_match_their_job_python.py` refuses for a
  3.13 job, and `requirements.txt` does not carry jsonschema. Read against
  `checks/raw/shell_download_validate.go` at Scorecard v5.6.0, the release the pinned
  scorecard-action v2.5.0 builds with, every pip command in the job is pinned; the score has
  not been re-measured. On Linux with CPython 3.13 the job's own commands, with a local index
  standing in for PyPI, installed all 78 pins of the lock and then the wheel, `pip check`
  reported no broken requirement, and a tampered wheel, an index serving only the sdist, and
  empty digests each failed the step. `tests/test_release_workflow_oidc_install_isolation.py`
  gains four tests that pin this shape and a unit test of the digest-flow helper one of them
  uses; the four, and the existing job-order test, fail against the previous workflow.
- **gitpython now pins 3.2.1, its first release patched for GHSA-83vg-56qc-22m7 /
  CVE-2026-114145 (high, published 2026-10-22).** The advisory affects gitpython 3.2.0 and
  earlier: per its title, GitPython validates a submodule's ".git" path only after cloning
  into it, and its proof of concept uses `Repo.create_submodule` to plant an executable git
  hook. `environments/requirements.lock` and `environments/requirements-ci.txt` move from
  3.2.0 to 3.2.1, and no other tracked lock pins gitpython. snakemake pulls it in, and the
  gitpython floor in `environments/requirements-lock.in` rises from 3.1.62 to 3.2.1, naming
  the advisory. No tracked Python file imports `git`, and nothing in the tracked tree calls
  `create_submodule`. snakemake 9.27.0, the locked release, uses GitPython to find a
  repository's top level, to resolve refs and read commits and files, and to clone and
  fetch hosting-provider sources as bare repositories; it contains no `create_submodule` or
  `Submodule` reference. The relock ran `tools/update_dependencies.py --target gitpython`
  with uv 0.12.0, after the same uv had recompiled the base's inputs, with no upgrade, to
  its locks unchanged: no other pin moved, and both new hashes are PyPI's published files
  for 3.2.1. `docs/sbom.json` and `docs/DEPENDENCY_LICENSES.md` are regenerated, and
  gitpython's version is their only change.
- **The secret scan now catches exported OpenPGP and PuTTY private keys (SCR-01).**
  Both passed every repository gate: an armored OpenPGP secret key ends its header in
  "PRIVATE KEY BLOCK" plus dashes, which the PEM rule cannot reach, and a PuTTY `.ppk`
  file has no PEM header at all. `scripts/check_secrets.py`, the only content scan CI
  runs, gains a pattern for each, and now opens `.asc`, `.ppk`, `.pem` and `.key`
  files, which it previously never read; no tracked file has any of those suffixes.
  The PGP pattern writes its closing dashes as `-{5}` so its own text, which the
  scanned pre-commit hook also carries, cannot match it, and a new test holds every
  credential pattern to that. The companion maintainer change adds the same two
  patterns to the hook's `CRED_PATTERNS` and blocks `.ppk` files by name.
- **The demo image reaches Pillow 13.0.0: its streamlit pin moves from 1.65.0 to 1.66.1,
  and SECURITY.md's risk acceptance for the demo's Pillow 12.3.0 is resolved.** streamlit
  1.66.1 declares `pillow<14,>=9.2.0`, where 1.65.0 and 1.66.0 declare `pillow<13`.
  `environments/requirements-demo.in` now pins `streamlit==1.66.1`, and
  `python tools/update_dependencies.py --target streamlit` recompiled
  `environments/requirements-demo.txt`: Pillow moves from 12.3.0 to 13.0.0 and streamlit
  from 1.65.0 to 1.66.1, and `httptools` and `toml` leave the lock, because streamlit 1.66
  requires neither and no other package in the lock did. No other pin moved, no other lock
  changed, and every new hash is one of PyPI's published files for its release. Every
  Pillow advisory the GitHub advisory database lists against 12.3.0 is first patched in
  13.0.0, and none lists a range containing 13.0.0 (queried 2026-10-22T20:37Z); pip-audit
  finds no known vulnerability in the new demo lock on the PyPI or the OSV feed
  (2026-10-22T20:38Z). The register entry is marked resolved and keeps its history. The
  demo's `IMAGE_LOCK_ALLOWED_DRIFT` entry, whose test fails once the entry is no longer
  needed, is removed, leaving the mapping empty, and so is the demo sentence on the
  `pillow` floor in `environments/requirements-lock.in`. `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` do not change: the SBOM job builds them from an environment
  holding `environments/requirements.lock` and its own tooling, and never installs the demo
  lock. **Retracted:** the entry below said that 1.66.0 was streamlit's newest release as
  of 2026-10-21 (UTC), and the register entry said that too; the register entry also said
  that the acceptance would last "until streamlit admits Pillow 13", that "A resolver that
  honours that metadata cannot select 13.0.0", and that `pip install ".[demo]"` resolves
  Pillow 12.x. streamlit 1.66.1, which admits Pillow 13, reached PyPI at
  2026-10-21T17:02Z; the resolver sentence held only for the pinned 1.65.0; and the
  `[demo]` extra declares `streamlit>=1.54.0` with no upper bound, so a fresh resolve can
  select streamlit 1.66.1 with Pillow 13.0.0.
- **certifi and pillow now pin their patched releases, after advisories published on
  2026-10-20.** certifi moves to 2026.10.19 in all seven locks that carry it:
  `requirements.txt`, `environments/requirements.lock` and the api, demo, ci, pip-audit and
  semgrep locks, from 2026.7.22 in the first four and 2026.5.20 in the last three. certifi
  releases before 2026.10.18 bundle the `emSign ECC Root CA - G3` root, and eight eMudhra
  intermediate CA certificates that chain to it have compromised private keys
  (GHSA-6q48-6c7w-9gw2 / PYSEC-2026-4320, critical, first patched in 2026.10.19).
  `requests` verifies HTTPS against certifi's bundle, and in the six fetch and ingest
  scripts that import `scripts/_ssl_fix.py`, on Windows hosts whose system certificate store
  fails to load, ssl's default contexts use it too. pillow moves from 12.3.0 to 13.0.0 in
  `requirements.txt`, `environments/requirements.lock` and
  `environments/requirements-api.txt`. Every Pillow advisory the GitHub advisory database
  lists against 12.3.0 is first patched in 13.0.0: as of 2026-10-22T01:11Z, 28 of them, 3
  critical (CVE-2026-112403, a heap buffer overflow in the JPEG decoder, among them), 16
  high and 9 medium by the database's grading. Nine arrived on 2026-10-20 and nineteen on
  2026-10-21, and the database has been taking in Pillow's repository advisories: Pillow's
  own 13.0.0 release notes, as tagged on 2026-10-16, list 38 security fixes citing 42 GHSA
  ids, of which Pillow had published 40 as repository advisories, 12 of those still outside
  the database at 01:11Z; the default branch has since added a medium entry and reads 39
  fixes and 43 ids. One more, GHSA-654x-cwwv-5j9c (medium), is fixed in 13.0.0 by
  python-pillow/Pillow@19f64946eb but affects the 12.3.0 the demo lock kept until the entry
  above; it
  needs `PILLOW_ALIGNMENT` set above 1 and an image exported to Arrow, and no tracked file
  sets that variable or imports Pillow. Pillow's advisory for it, which gained
  CVE-2026-114501 on 2026-10-21 (UTC), still lists 13.0.0 as vulnerable with no patched
  version, so a scanner reading it may flag 13.0.0 until Pillow corrects that.
  This change left the demo lock on pillow 12.3.0, because
  `environments/requirements-demo.in` pinned streamlit 1.65.0, which declares `pillow<13`.
  SECURITY.md's risk-acceptance register recorded why that was acceptable and what would
  re-open it, and `tests/test_images_install_only_hashed_dependencies.py` gained
  `IMAGE_LOCK_ALLOWED_DRIFT`, which let that one lock run pillow 12.3.0 exactly while
  `requirements.txt` differed and failed as soon as it no longer did; a new test,
  `test_allowed_image_drift_names_only_image_locks`, keeps its keys to locks an image
  installs. **Corrected 2026-10-22:** this entry said that 1.66.0, which also declares
  `pillow<13`, was streamlit's newest release as of 2026-10-21 (UTC). From 17:02Z that day
  it was not: streamlit 1.66.1, which declares `pillow<14`, reached PyPI then. The entry
  above moves the demo lock to pillow 13.0.0. certifi leaves `KNOWN_DIVERGENCES` in
  `tests/test_workflow_coinstall_pin_divergence.py` in all five co-install groups that
  listed it, because every lock now pins the same release, and that file's docstring now
  counts twelve diverging packages where it said fourteen.
  `environments/requirements-lock.in` gains `certifi>=2026.10.19` and `pillow>=13.0.0`
  floors, each naming the package that pulls it in. The relock ran
  `tools/update_dependencies.py --target certifi` and `--target pillow`: no other pin
  moved, no unchanged package's hash set changed, and every new hash is one of PyPI's
  published files for its release (2 of 2 for certifi, 83 of 83 for pillow). When this
  change was made, pip-audit over all 16 locks, against both OSV and PyPI, reported only the
  demo lock's pillow and the semgrep lock's mcp 1.29.0 (CVE-2026-59951), which this change
  does not touch. One instrument note: the feeds lag the source and each other. As of
  2026-10-22T01:11Z, PyPI's advisory feed, pip-audit's default source, lists 24 of the
  database's 28 against the demo lock's 12.3.0 and omits four, the critical
  CVE-2026-112403 among them, which OSV and the GitHub advisory database both carry.
  `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` are regenerated for the two new versions.
- **Every tracked hash-pinned lock can now be audited for published advisories, not only
  `environments/requirements.lock`.** CVE-2026-59951 was published on 2026-10-15 against
  `mcp` 1.29.0, already pinned in `environments/requirements-semgrep.txt`, and no CI job that
  can fail saw it: `tools/check_lockfile_advisories.py` judged the production lock alone,
  `.github/workflows/dependency-review.yml` judges only the versions a pull request changes,
  and the installed-set `pip-audit` sees only what its own runner installed. The new
  `tools/audit_all_locks.py` runs `pip-audit -r <lock> --no-deps --disable-pip -s osv` (no
  resolver, no install, no `--ignore-vuln`) over every manifest `tools/check_hash_pins.py` treats as
  hash-pinned, 16 on 2026-10-17, and judges each report with that gate's own policy. A report
  that skips a pinned package, or omits one, is a tooling failure (exit 2), never a pass, and a
  new test derives the lock population independently from git and fails if any tracked lock
  goes unaudited. Acceptances in `environments/accepted_advisories.toml` are now scoped per
  lock by an optional `lock` field; an entry without one still covers
  `environments/requirements.lock` only, as every entry did before, so accepting an advisory
  for one lock never covers the same pin in another. Package names now compare in PEP 503
  form, so a lock pin spelled with a dot or with extras can no longer read as out of scope;
  no tracked lock pins either form today. Run on 2026-10-17 over all 16 locks with
  pip-audit's default PyPI feed, it reported exactly one unaccepted finding, CVE-2026-59951 on
  `mcp` in the semgrep lock, and exited 1; accepting or fixing that finding is a separate
  decision, and no acceptance was added. It now audits against OSV (`-s osv`), because the
  default PyPI feed lacks advisories OSV carries: on 2026-10-23, over a scratch lock of 15
  older pins, OSV reported 131 distinct (package, version, id) findings and PyPI 127, the 4
  only OSV carried all against pillow 12.3.0, CVE-2026-112403 among them. The cost is that
  only the PyPI service marks a pinned name it cannot find as skipped; under OSV such a name
  reads as audited. Either service can list one advisory twice for a package, and a repeated
  row is now counted once. Run on 2026-10-23 over all 16 locks with OSV, it reports exactly
  two unaccepted findings, CVE-2026-59951 on `mcp` and CVE-2026-114603 on
  `opentelemetry-api`, both in the semgrep lock, with the other 15 locks clean (622 pins,
  none skipped or missing), and exits 1; the PyPI feed reported the same two that day. It
  runs as an advisory (`continue-on-error`) step in the `pip-audit` job of
  `.github/workflows/security.yml`, by owner ruling of 2026-10-17, to become blocking after
  one green week, and that job's installed-set audit and the JSON report its fail-closed gate
  reads move to `-s osv` too.
- **`tools/check_hash_pins.py` now fails closed on includes, editables and direct
  references, which it used to pass.** Each hands pip something the gate never inspects, and
  each exited 0: an `-r` / `-c` include was parsed and dropped, so a manifest whose included
  file carried `--extra-index-url` passed; an `-e` editable was skipped as an option line,
  although pip cannot hash-check one; and a `name @ URL` reference, a bare or `file:` URL, a
  VCS reference, a path or an archive filename passed because it carried a `--hash=`, while
  pip fetches it from that location rather than the index the install command names. A
  requirement must now be a plain `name[extras] specifier`, with an optional `;` marker,
  matched as an allowlist so a spelling not listed here fails closed too. A requirement
  whose whole text ends in one of pip's archive extensions also fails, because pip tests the
  whole string, not the project name: `numpy==2.4.6.tar.gz` installs a same-named local
  file, resolved from the directory pip runs in. pip also strips a trailing `[extras]` and
  then every kind of whitespace before testing, so `pkg-1.0-py3-none-any.whl[x]` is a file
  too; the gate strips the extras the same way, accepts only the ASCII space as whitespace
  in a requirement (a tab or a Unicode space there fails closed), and drops trailing dots
  and spaces, as Windows path handling drops them for pip. A requirement left empty in
  front of a `;` marker fails too. Two tests compare the verdict with pip 26.2.1's own
  requirement parser, one over a fixed list and one over generated cross products of names,
  extras, specifiers, archive suffixes and separators. Separately, the hash check now
  decodes a manifest the way the option check and pip do, so a UTF-16 or UTF-32 byte-order
  mark is read rather than raised as a traceback, and bytes that do not decode are reported
  as a clean failure. Found by the security review of the composed #727-#731 diff (its
  LOW-1). The 16 default manifests use none of these forms, so the gate's verdict on the
  tree is unchanged: rc 0 before and after. Fourteen mutants, each reverting one new
  rejection or check or dropping one archive extension, all make the tests fail.
- **`tools/update_dependencies.py` now resolves every lockfile against PyPI alone, so a
  developer's uv settings can no longer route a recompile through another index or
  change what it writes.** The tool named no index and passed its whole environment to
  uv. Measured on uv 0.12.0 by recompiling the `ci-ruff` lock through the tool with a
  dead index injected one route at a time, ten routes reached it, each exiting 2:
  `UV_DEFAULT_INDEX`, `UV_INDEX_URL`, `UV_EXTRA_INDEX_URL`, `UV_INDEX`, `UV_FIND_LINKS`,
  `UV_CONFIG_FILE`, a user-level `uv.toml`, a `UV_CONSTRAINT` file carrying an
  `--extra-index-url` or `--find-links` line, and a `UV_OVERRIDE` file carrying an
  `--extra-index-url` line. `UV_CUSTOM_COMPILE_COMMAND` rewrote the lock header, and
  `UV_EXCLUDE_NEWER` and `UV_WORKING_DIR` each made the run fail. uv now runs with every
  `UV_*` variable dropped except six that cannot change what it resolves
  (`UV_CACHE_DIR`, `UV_HTTP_TIMEOUT`, `UV_NATIVE_TLS`, `UV_NO_CACHE`, `UV_NO_PROGRESS`,
  `UV_SYSTEM_CERTS`), and with `UV_NO_CONFIG=1`, which stops it discovering a `uv.toml`.
  The list names what is kept rather than what is dropped because uv adds variables like
  these from release to release, and a drop-list would go stale; a test drops a `UV_*`
  name the tool has never heard of. The `--no-config` flag was not used because uv
  writes it into every lockfile header. The argv also gains
  `--default-index https://pypi.org/simple`, so a command printed by `--dry-run` and run
  by hand still names PyPI; that flag rather than `--index-url`, because `--index-url`
  outranks `UV_INDEX_URL` but not `UV_DEFAULT_INDEX`, while `--default-index` outranks
  both. uv leaves it out of the header, so no lockfile changes: the same recompile under
  all fourteen routes tried (the thirteen above and a `UV_BUILD_CONSTRAINT` file, which
  changed nothing on the old tool either) now exits 0 with the lock byte-identical, and
  `UV_CACHE_DIR` is still honoured. The repo has no `uv.toml` and no `[tool.uv]` table,
  and a test fails if one is added, since `UV_NO_CONFIG` would ignore it. Thirteen new
  tests; ten mutants, each removing one part, all make them fail.
- **32 provenance, run-metadata and report writers now record a caller-supplied path
  through one function, `src.provenance_paths.relative_source`, instead of as given or
  through a reduction that could keep a username.** The repo's privacy mandate forbids
  writing an absolute workstation path into any repo file, tracked or gitignored.
  `relative_source` first removes the whitespace around a value. It keeps an `http`,
  `https`, `ftp`, `ftps`, `s3` or `gs` URL whose host is a host name or a bracketed IP
  literal, with an optional numeric port, as its scheme, host and path, dropping any
  `user:password@`, query string and fragment; turns an absolute path inside the checkout
  into its repo-relative POSIX form, unless a second pass would not keep that form as it
  is; keeps any other relative path exactly as given, separators included; and reduces
  anything else that names a workstation location (a value holding a line break, a tab
  or another character that is not printable, an allowlisted URL whose host is empty or
  not of that form such as `https:///C:/x.csv`, an absolute path outside the checkout, a
  drive letter, drive-relative `C:x` included, a UNC or root-relative path, a `~` form, a
  `Users` or `home` component, a `file:` URI, any other URL scheme such as `smb://`, a
  relative path that escapes upwards, or an `external:` value) to `external:` plus at
  most its last component. The relative paths it keeps exclude one holding an `@`
  anywhere or a `:` before its first separator, which is reduced the same way: a
  scheme-less `user:pw@host:/data/x.csv`, the `<user>@fileserver:/srv/x.csv` that scp and
  rsync read as `[user@]host:path`, and `data/user:pw@host/x.csv` all record
  `external:x.csv`, and a plain `@` in a name, as in `data/a@b.csv`, records `external:`,
  because the text cannot tell it from a user at a host. A path component is judged
  without its own surrounding whitespace, so `data/ D:/x` names a drive. The last
  component is read from the text, never the filesystem, after any leading URL scheme
  is removed and up to the first `?` or `#`, and none is kept when a separator follows
  that mark. It is dropped when it cannot be a file's own name: `..`, the authority after
  a leading `//` (a URL's `user:password@host`, or a UNC server), a name holding `:` or
  `@` (a drive, a scheme, a `host:port`), a `~` form, a name that is not printable, or
  the entry directly under `Users` or `home`, which is a username. So
  `smb://user:pw@fileserver` records `external:` and
  `smb://fileserver/share/x.csv?token=abc` records `external:x.csv`.
  Every output is a fixed point. The writers and fields:
  `scripts/_dataset_utils.write_provenance`'s `sources`, each string or path-like entry of
  a list or tuple, or a single value (nine production callers under `scripts/`);
  `input_file` and `output_file` in `scripts/ingest_published_panels.py`,
  `scripts/ingest_lanl_hiv.py`, `scripts/download_lanl_hcv.py` and
  `scripts/ingest_iedb_negatives.py`, which also records `existing_dataset`;
  `output_file` in `scripts/build_dataset_v5.py`; `artifact` in
  `scripts/compute_d29_corpus_composition.py`, `scripts/compute_loo_binding_confound.py`
  and `scripts/compute_section33_decoy_binding_join.py`; `output_path`, `holdout_path` and
  the stub's `data_dir` in `scripts/extract_allele_aware_data.py`; inside
  `write_provenance_sidecar`'s `extra`, `mode31_oof` and `mode10_oof`
  (`scripts/compute_binding_only_comparison.py`), each input's `path`
  (`scripts/compute_binding_zerofill_attribution.py`), `training_data` and
  `binding_matrix` (`scripts/compute_mode51_allele_identity_discriminator.py`) and the
  `inputs` key (`scripts/compute_pooled_cv_metrics.py`, whose fallback for a file outside
  the checkout was its resolved absolute path), where the three scripts that recorded
  `Path.as_posix()` pass that string, so a relative input keeps its `/` on Windows;
  `oof_path` and `artifact` in
  `scripts/assess_calibration.py`, `dataset_path` and `artifact` in
  `scripts/audit_cv_leakage.py`, `source_dataset` in `scripts/build_binding_matrix_v5.py`,
  and `src/train_classifier.py`'s `training_data_path`, `antigen_processing_cache_path`
  and `self_similarity_cache_path`, each of which went through a
  repo-relative-or-bare-name expression that records a path inside the checkout under
  `Users/<user>/` with the username; they still pass the resolved path, so an inside file
  records the same repo-relative string as before unless a second pass would not keep
  it, and an outside one now records `external:<name>` where it recorded `<name>`;
  `dataset` and `binding_matrix` in the JSON of `scripts/run_loo_cross_virus_v4.py` and
  `scripts/run_loo_cross_virus_v5.py`; `binding_matrix_path` and `esm2_model_name` in
  `src/train_gnn.py`'s `build_gnn_run_config`, which `gnn_config.json` is written from;
  `model_path` in `src/h2_tier_a_evaluation.py`'s summary CSV and its three input lines
  in the summary Markdown; the three `inputs.*.path` values of
  `src/final_validation_report.py`'s `freeze_status.json` and the four "Core Outputs"
  lines of its report, which it builds from `--results-dir`; `predictions_file` in
  `scripts/evaluate_per_virus.py`'s and `scripts/benchmark_syfpeithi.py`'s JSON;
  `dataset` in `src/data_curation_qc.py`'s `dataset_qc.json`; `recovery_csv` and
  `negative_csv` in `src/external_validation_tier_b_recovery.py`'s summary;
  `peptide_list` in `src/prepare_external_validation_tier_b_inputs.py`'s manifest; and
  four Markdown reports: the audit summary and virus/label breakdown CSVs that
  `src/data_bias_audit.py`'s report names, the metrics and deltas CSVs in
  `src/gold_standard_sensitivity.py`'s, the ten path lines of
  `src/bias_skew_finalization.py`'s release summary, and the run directory in the section
  `src/external_validation_finalize.py` appends to its comparison report.
  `scripts/ingest_published_panels.py`, `scripts/ingest_lanl_hiv.py`,
  `scripts/download_lanl_hcv.py` and `scripts/benchmark_syfpeithi.py` now put the
  checkout on `sys.path` before their first `src` import, which the documented
  `python scripts/<name>.py` usage needs. No
  committed file changes, and regenerating one from the same inputs does not change a
  path it records because of this: relative paths are kept as given because some
  committed outputs record them with Windows separators (`data\raw\ctl_all.csv` in
  `data/lanl_hiv_v5_provenance.json`, `models\v5\...` in
  `results/per_virus_eval_v5_mode31.json`, `results\...` in
  `results/final_validation_report.md` and in the two "Output files" lines of
  `results/data_bias_audit.md`, the only tracked report into which one of the four
  Markdown writers wrote a path it now routes), and a test now checks that every
  committed value under 34 path-valued keys,
  every `sources` entry and every `inputs` key in the 59 tracked `*.json` files (139
  values in 37 of them) is a fixed point. **Not covered:** `src/artifact_integrity.py` is
  unchanged, so `write_provenance_sidecar`'s `artifact`, `model_provenance_fields`'
  `model_path` and `binding_matrix_provenance_fields`' `binding_matrix_path` still use the
  repo-relative-or-bare-name expression; measured on Windows from the checkout root, it
  keeps the username for an `external:`-prefixed drive path, a drive-relative
  `C:Users\<user>\...` path, `~<user>/...` and a bare `~<user>`, a relative
  `Users/<user>/...`, and a home directory itself (`C:\Users\<user>` or `/home/<user>`),
  and in one trainer sidecar an outside corpus now reads `external:<name>` while an
  outside binding matrix reads `<name>`. `write_provenance`'s `extra` and any structured
  `sources` entry are written as given, and so is the exception message in
  `freeze_status.json`'s `error`. `src/cli.py`'s Markdown validate and benchmark reports
  still record `--dataset` and `--predictions` as given, in their `**Dataset:**` and
  `**Predictions:**` lines, because a separate change edits that part of the file. A
  grep for path-named dictionary keys, which is not
  exhaustive, also finds these, not changed here: `source_oof` in
  `scripts/compute_pooled_honest_metric.py`, `source_model.path` and `source_oof.path` in
  `scripts/fit_conformal_calibrator.py`, `peptide_list_path` in
  `scripts/prepare_netmhcpan_inputs.py`, the validate report's `dataset` in `src/cli.py`,
  `base_input` and `oof_predictions` in `src/external_benchmark_comparison.py`, and
  `train_source` in `src/external_validation_fairness.py`. Tests:
  `tests/test_provenance_paths.py` holds a 37-row probe built at runtime from the real
  username and checkout, URL credential, query and missing-host cases, authority,
  credential, query and fragment reductions, whitespace and line-break cases, symlink or
  junction cases, the `write_provenance` cases, and eleven `@` and `host:` shapes with
  five relative paths kept as given;
  `tests/test_writers_record_no_workstation_path.py` runs each other writer, checks every
  string of each JSON it writes, keys included, and every line of the four Markdown
  reports above against a detector validated on 26 workstation shapes and 30 non-paths
  (`~2/3 of rows`, `~50/50` and `~1/4` among them), runs that detector over every string
  of every tracked `*.json` through a sweep that is itself tested on a throwaway
  repository, and checks the fixed points above. Six mutants, run on Windows, each make
  the tests fail: dropping from `relative_source` the authority rule, the `:` and `@`
  name rule, the query and fragment rule, the whitespace strip or the host requirement,
  and reverting the run directory line of `src/external_validation_finalize.py`.
- **`scripts/ingest_immunecode.py` now checks against the pin the same bytes it ingests.**
  `main()` loaded the MIRA archive by path and then hashed it by path again, in two
  separate reads, and the provenance sidecar recorded that second read as
  `archive_verified_against_pin`. A file replaced between the two reads was extracted and
  ingested while the sidecar named the pinned release. The archive is now read once:
  `_read_archive` returns its bytes and the verdict, the members are extracted from those
  same bytes in memory, the rows are read from the peptide-detail member of those bytes
  rather than from its extracted copy in the temporary directory, and `_load_csv` returns
  the verdict with the table, so `main()` no longer reads the file a second time.
  Extraction itself is unchanged, so its path-traversal refusal still applies. An
  auto-download whose archive no longer
  matches the pin by the time it is extracted is now refused; before, the auto-download
  route was recorded as verified without being checked again. A CSV input is still
  never verified. The test of the auto-download sidecar now pins its stub archive, as
  the real download only ever returns pinned bytes. `scripts/ingest_vdjdb.py` is left
  as it is: it extracts into the data directory and its caller reads the table back
  from there by path, so a matching change to its archive check would leave the same
  window one step later. Eight new tests: three replace the archive on disk the moment
  `zipfile` opens it, one replaces it straight after it is read, one rewrites the
  extracted CSV before the rows are read, one checks that the verdict covers every byte
  rather than a prefix, and two cover the auto-download. Eight mutants, each undoing one
  part, all make a test fail.
- **`tools/check_hash_pins.py`'s hash check now reads a manifest the way pip does, and a
  `--no-require-hashes` line fails closed.** The check that every requirement carries a
  hash had its own line reader, separate from the pip-faithful one the option check uses. It
  cut a comment at any `#`, where pip cuts only after whitespace, so `--pre \#` (to pip,
  `--pre` and an escaped `#`) ended in a backslash and folded the next requirement into an
  option line that was never checked. It also took any `--hash=` text for a hash, so
  `pkg -C--hash=x`, whose `--hash=` is a config setting's value, passed. And it accepted
  `--no-require-hashes`, after which one hashed requirement no longer makes pip demand
  hashes on the rest. A manifest of `--no-require-hashes`, `--pre \#`, `evilpkg` and a
  hashed `goodpkg` therefore exited 0, while pip 26.2.1 (`pip install --dry-run --no-index
  --find-links <wheels> -r <file>`) reported "Would install evilpkg-1.0 goodpkg-1.0", with
  evilpkg unpinned and unhashed. CI's installs were not exposed, since each passes
  `--require-hashes` and pip then refuses the file, but an install without it was. The hash
  check now uses the option check's reader and takes the hash from the parsed options, and a
  new test holds its verdict to pip's own reading over 2,744 generated three-line manifests,
  on 1,280 of which the old check disagreed with pip. Found by an independent review of
  #733. The 16 default manifests still pass: rc 0 before and after. Three mutants, one per
  change, all make the tests fail.
- **A CodeRabbit configuration, `.coderabbit.yaml`, turns off each path from that review app
  into commits, PR titles or PR descriptions that its configuration schema has a key for, and
  lands before the app is installed, so it never runs here on its defaults.** The summary it
  writes into the PR description (`reviews.high_level_summary`) is off, and the summary and
  title placeholders are set to sentinels: the schema says a description holding the default
  `@coderabbitai summary` still gets a summary with `high_level_summary` off, and a title
  holding the default `@coderabbitai` gets a generated title, which a merge commit here
  carries. All six finishing touches are off, including the five that default to on
  (`docstrings`, `unit_tests`, `autofix`, `fix_ci`, `resolve_merge_conflict`), which the
  schema and CodeRabbit's command reference say removes their checkboxes and commands.
  `request_changes_workflow` stays `false`, which per the command reference also stops
  `@coderabbitai approve` from approving. `allow_author_approval: false` stops a PR's author
  running that command or `@coderabbitai resolve` on their own PR; anyone else still can, and
  no key turns them off for everyone. `chat.allow_non_org_members: false` applies, per the
  schema, only to organization repositories, so it has no documented effect on this
  user-owned one. No key closes the rest: `@coderabbitai generate configuration` and
  `emit path instructions` open a pull request, and `autopilot` (write access required) and
  `local commit` can commit to a PR branch, so the file says never to merge a pull request
  or a commit the app makes. All of this is documented behaviour, not measured: the app is not
  installed. Its tools that duplicate CI or GitHub secret scanning are off; `shellcheck`,
  `actionlint` and `hadolint` stay on because no workflow runs them today. Path instructions
  carry this repository's review rules for Snakemake, `torch.load`, `load_verified_joblib`,
  workflows and the local hooks. Every key was checked against
  `coderabbit.ai/integrations/schema.v2.json` on 2026-10-14.
- **The `sestrav-require-verified-joblib-load` semgrep rule now catches a checksum opt-out
  that is not spelled as the literal `False`.** It matched `required_checksum=False`,
  `read_verified_bytes(..., required=False)` and a positional `False`, so a flag passed as
  a name or an expression (`required_checksum=strict`), as the third positional argument
  (`load_verified_joblib(path, None, strict)`), or inside an unpacked mapping
  (`**options`) passed the blocking scan while it can still be `False` at run time. The
  rule now flags any flag but the literal `True`, for both functions; a call that passes
  no flag stays clean, because the default is `True`, and `load_verified_joblib`'s own
  body stays exempt. `docs/threat_model.md`'s T2 row says so. Measured with semgrep
  1.179.0, CI's pin: the fixtures gain seven `ruleid:` and three `ok:` lines, and across
  every rule's fixtures `scripts/check_semgrep_rule_fixtures.py` now matches 23 findings
  to 23 `ruleid:` and 16 `ok:` annotations (16, 16 and 13 before); the previous rule
  reports 5 of this rule's 12 `ruleid:` lines, missing all seven new ones; and the
  blocking scan, `semgrep scan --config semgrep-rules/ --error`, reports 0
  findings over 241 files, so no existing caller is affected.
- **Three low-severity hardening items: the DCO job's checkout token, a dead review
  bypass, and the Docker build context.**
  - `dco.yml`'s checkout now sets `persist-credentials: false`, so the job token is no
    longer left configured for git in the checkout. It was the only one of the 29
    `actions/checkout` steps in `.github/workflows/` without it, and its one network call,
    a `git fetch` of the base branch, needs no token on this public repository: an
    anonymous fetch of `main` with no credential helper succeeds. A new test,
    `tests/test_workflow_checkouts_drop_credentials.py`, requires the setting on every
    checkout, with an explicit, justified allowlist for any that must push. This reverses
    the 2026-08-22 decision, recorded further down, to leave that one step at the default.
  - `pr-review-check.yml`'s `TRUSTED_BOTS` drops `renovate[bot]`, which skipped the required
    `Require human review` check for an author that has opened none of this repository's
    pull requests and has no configuration here. `dependabot[bot]` keeps its bypass, and
    `SECURITY.md` now describes one exempt bot, not two. The test that checks that
    paragraph now also fails when it names a bot the workflow no longer exempts.
  - `.dockerignore` now keeps `.env` and `.env.*` files and `*.pem` files out of the build
    context at any depth, along with the `.agents`, `.cursor` and `.codex` directories and
    the gitignored `.mcp.json`. No Dockerfile copies any of them; the change is about what
    is uploaded to the builder.
- **The ESM-2 t12 model now has a pinned Hugging Face Hub commit, and the v2.3 notebook
  loads it at that commit.** `scripts/precompute_esm2_embeddings.py` was already fail-closed
  for t12: `resolve_revision` accepts only a full 40-character lowercase commit SHA, and
  with no pin for the model it refused a t12 run before `transformers` was imported unless
  `--revision` was given. This adds the missing value, not a new refusal. `PINNED_REVISIONS`
  now maps `facebook/esm2_t12_35M_UR50D` to the upstream commit
  `6fbf070e65b0b7291e7bbcd451118c216cff79d8` (upstream Hub commit, not a commit of this repo).
  On 2026-10-12 the Hub's model API reported it as that repository's current commit, its
  revision endpoint resolved it, and the `config.json` at it gives `hidden_size` 480, the
  dimension the script's registry records for t12, and `num_hidden_layers` 12. The t30 and
  t33 variants stay unpinned and are still refused without `--revision`.
  `notebooks/SESTRAV_GNN_v23_canonical_retrain.ipynb`, which the entry below records as
  loading t12 with no revision, now imports `resolve_revision` from the script and passes
  its result to both `from_pretrained` calls, so it holds no copy of the pin. Its Step 4
  note no longer says the cell mirrors the script "exactly"; it names what the two share
  (the pinned commit, batches of 64 over the sorted unique peptides, the residue slice and
  the zero padding) and where they differ (the CUDA forward pass, and no incremental mode).
  The notebook was edited as JSON, checked with `nbformat.validate`, and not executed. In
  `tests/test_esm2_revision_pin.py`, the test that asserted the script holds no 40-hex
  constant now asserts the property it stood in for: the script imports the t6 pin and
  never holds its value, and every 40-hex constant it does hold is the pin of another
  model. It does not assert that the t6 value appears only once in the tree, which would be
  false: `tests/test_check_doc_commit_refs.py` also carries it, twice, as a fixture. The three
  tests that used t12 as their unpinned example now use t30, and two new tests read the
  notebook's code cells. Against main, 5 of the file's 23 tests fail (three on the t12 pin,
  two on the notebook); with the script change alone, the notebook's revision test still
  fails. Eight mutants (removing the t12 entry; pinning it to the t6 revision, to `main` or
  to a short SHA; copying the t6 pin into the script as a literal; dropping `revision=`
  from the notebook's model load; passing the literal `main` to its tokenizer load; taking
  `resolve_revision` from another module) all make the tests fail.
- **`scripts/precompute_esm2_embeddings.py` loads ESM-2 from a pinned Hugging Face Hub
  commit, not from whatever the model repository's `main` branch holds.** It loaded the
  tokenizer and weights with `from_pretrained(model_name)` and no `revision=`, and
  transformers defaults `revision` to the `main` branch, so a moved or compromised branch
  would change the embeddings with no error. The `# nosec B615` on those two calls said the
  model's identity "is enforced by hash in the lockfile", which was false: no tracked
  requirements or lock file mentions ESM-2 or the Hub, and `transformers` itself is in none
  of them. It is declared only in `pyproject.toml`'s `gnn` extra, as `transformers>=4.30.0`.
  - The script now passes the commit `src/features.py` already pinned for
    `facebook/esm2_t6_8M_UR50D`. That commit is now one constant, `_ESM_MODEL_REVISION`,
    used by both `src/features.py` calls and imported by the script, so the two cannot drift.
  - A Hub revision belongs to one model repository, and the script's other three models
    (`esm2_t12_35M_UR50D`, `esm2_t30_150M_UR50D` and `esm2_t33_650M_UR50D`) have no pinned
    commit here, so the script refuses them unless the new `--revision` option gives one. A
    revision that is not 40 lowercase hex characters, such as a branch, a tag or a short SHA,
    is refused for every model. This covers `facebook/esm2_t12_35M_UR50D`, the model
    `models/gnn/gnn_config.json` names, so rebuilding the GNN's embedding cache with this
    script now needs that model's commit stated.
  - All four `# nosec` comments in the script are removed: the two B615 ones, and two B614
    ones that suppressed nothing, since bandit's B614 check does not flag a `torch.load` that
    sets `weights_only=True` and never looks at `torch.save`. bandit 1.9.4 reports no issue on the
    file with or without `--ignore-nosec`. It does not read a revision passed by name, so the
    new tests check the value instead.
  - `tests/test_esm2_revision_pin.py` (17 tests) puts a fake `transformers` in
    `sys.modules` that records every `from_pretrained` call, so nothing is downloaded. On
    main all 17 fail; with only the shared constant added, 11 of the first 14 fail against
    the unchanged script. 21 mutants are each killed, among them a dropped `revision=` and a different
    literal commit at each of the four call sites, a copied hash in place of the import,
    and the t6 pin applied to another model.
  - Not changed: `notebooks/SESTRAV_GNN_v23_canonical_retrain.ipynb` still loads
    `facebook/esm2_t12_35M_UR50D` with no revision, and no commit of that model is pinned
    anywhere in this repository to pin it to.
- **`scripts/ingest_immunecode.py` now pins the ImmuneCODE MIRA archive at the URL its
  publisher lists, and refuses release 002.1 with the reason instead of a traceback.** The
  URL the script held answered HTTP 404 on 2026-10-12, so the auto-download could not run;
  the publisher's listing page links release 002.1 to
  `https://adaptivepublic.blob.core.windows.net/publishedproject-supplements/covid-2020/ImmuneCODE-MIRA-Release002.1.zip`,
  which is now the download URL, and that host joins the download allowlist. The archive
  was accepted if it merely opened with every member passing its CRC-32, and its transfer
  was unbounded; it is now read under a cap of the pinned size and must match the pinned
  sha256 `ad0b0476f6e2c07aaec9e38cdb7f79e16c2b14e01f2ea706a2b2d86cb4667d9f` and 3856733
  bytes, measured by streaming that URL (the server's `Content-MD5` matched, which shows
  only that the bytes arrived as served). An `--input` archive is hashed against the same
  pin, and the sidecar now names release 002.1 and its digest only for an input that
  matched; a CSV, or an archive that did not match, records `archive_verified_against_pin`
  false and no release, where `"release": "002.1"` used to be written for any input. The
  release itself cannot supply what the script writes: read from the archive, it has no
  `peptide-detail-cov2.csv`, its `peptide-detail-ci.csv` has no peptide column the script
  reads and no HLA column, and HLA appears only as each subject's genotype in
  `subject-metadata.csv`, which says which alleles a subject carries and not which one
  presented a peptide. On `main` an `--input` of the archive or of that CSV died with a
  `ValueError` traceback; now any table lacking a peptide or an HLA restriction column, the
  auto-download's included, is refused with an exit 1 message
  naming the missing columns, and, when the HLA column is the one missing, explaining the
  genotype layout. No pair is built from the genotypes. The download-failure text no longer
  suggests a manual `--input` of the same release as a way round, and says it is refused by
  either route. Separately, a damaged `--input` archive is now named as one whatever its
  filename (a truncated archive called `mira.dat` used to surface as a `UnicodeDecodeError`),
  `main()` reports that, and a member failing its CRC-32 during extraction, as a logged
  refusal with exit 1 rather than a traceback, and the two temporary directories no longer
  let a cleanup `PermissionError` on Windows replace the real failure. Twenty-one mutants
  across the three commits, each reverting one of these checks, all make the tests fail on
  Windows; two of them depend on Windows refusing to remove an open file.
- **The PII scan writes its diff outside the checkout, so a pull request that removes or
  fills an email placeholder no longer fails on the scan's own diff file.** `pii_scan.yml`'s
  `scan-leaks` job wrote the pull request's diff to `diff.txt` in the checkout, and its next
  step greps the whole checkout for the unfilled email placeholder. The diff carries removed
  lines as well as added ones, so a pull request that removed or filled a placeholder its
  base still carried failed that step on the diff file alone. An added mention is in the
  checkout itself and still fails, as it should. The diff now goes to
  `$RUNNER_TEMP/pii_scan_diff.txt`; with `RUNNER_TEMP` unset the step stops rather than
  writing it elsewhere. `tests/test_path_scan_exemption.py` adds two cases: the shipped diff
  step followed by the shipped placeholder step, on a pull request that fills the
  placeholder, must leave nothing in the checkout and pass (on main it left `diff.txt` and
  failed); and an unset `RUNNER_TEMP` must stop the step. The three tests that run the
  shipped step now pass a `RUNNER_TEMP`. Mutation-checked on a throwaway copy: a diff file
  inside the checkout and a dropped `:?` guard each fail at least one case.
- **`scripts/ingest_vdjdb.py` verifies the VDJdb archive it downloads, checks every redirect
  before following it, and replaces a damaged archive only with a verified one.** The latest
  release's `.zip` asset was downloaded with `urllib.request.urlretrieve`, with no timeout,
  no host check and no integrity check, straight to `vdjdb.zip`. An interrupted transfer left
  a partial `vdjdb.zip` behind, and later runs then skipped the download because that file
  existed and, finding no extracted `vdjdb.txt`, returned no input instead of fetching again.
  The asset URL must now be https, on the netloc `github.com` exactly, under this
  repository's release downloads, with no `..` segment, encoded or not, and no control,
  space or non-ASCII character. Every redirect target is checked before urllib requests it,
  and must pass the same check or be https on `objects.githubusercontent.com` or
  `release-assets.githubusercontent.com`, so an http or ftp hop, any other host, and
  user-content hosts such as `raw.githubusercontent.com` are refused. The transfer has a
  60-second socket timeout, stops once it exceeds the size the GitHub release API reports for
  the asset, streams to `vdjdb.zip.part`, is checked against the sha256 digest the API
  reports, is extracted, and only then takes the name `vdjdb.zip`; any failure removes the
  `.part` file. An asset without a 64-hex sha256 digest or a positive integer size is refused
  before it is downloaded. A `vdjdb.zip` already on disk that does not open as an archive, or
  has a member that fails its CRC-32 check, is kept until extraction of a verified download
  starts. If the fetch fails before then (no network, a refused URL, a transfer over the
  reported size, a digest mismatch), the archive is kept and any table already beside it is
  still used, as the previous code did. When extraction of the replacement starts, the
  damaged archive is removed before anything is written, because extraction writes into the
  same directory and may overwrite that table: an error then returns no table, an interrupt
  propagates, and no later run has the damaged archive to fall back on, including after a
  process killed outright mid-extraction or a failure to remove `vdjdb.zip.part`.
  Extraction counts as started before its zip-slip check, so a refusal there takes the same
  path though nothing was written. An intact
  `vdjdb.zip` is still reused with no network access, and is extracted again when neither
  `vdjdb.txt` nor `vdjdb_full.txt` is found; that extraction can now raise, for example on a
  member that would land outside the directory, where the previous code printed a warning
  and returned no input. A truncated `vdjdb.txt` beside an intact archive, which an
  interrupted re-extraction or an earlier version of this script could leave, is not
  detected. The digest arrives in the same API response as the URL, so a match shows the
  bytes are the asset that response describes, not that the release itself is trustworthy.
  Pinning a release and its digest would close that gap but would replace "latest" with a
  fixed version, so it is left as an open decision. `pyproject.toml`'s comment on the global
  ruff `S310` ignore said all URLs are HTTPS and scheme-validated. With that ignore lifted,
  `S310` flags 13 lines in 9 files: 5 have no runtime scheme check, and the check at one
  more, in `scripts/install_prime_wsl.py`, also admits `http://`. The comment now says not
  every site checks the scheme. `tests/test_ingest_vdjdb_fetch.py` adds 110 cases, 95 of which
  fail on the previous code; the refused-redirect cases run for each of 301, 302, 303, 307 and
  308. Of 55 mutants run against an earlier revision of this change and its 70 cases, each
  reverting one protection in place, 54 were killed; the survivor compares the digest with
  `startswith`, which is equivalent here because the expected digest is always exactly 64 hex
  characters. Three mutants re-run on this revision are each killed: the redirect check
  applied to 302 only, the damaged archive removed only after extraction, and the failure
  cleanup no longer removing a member extracted onto `vdjdb.zip`.
- **`scripts/ingest_vdjdb.py` now ingests ONE pinned VDJdb release, and only from bytes it
  verified against that pin.** The fetcher resolved `/releases/latest` and checked the
  download against the digest the same API response reported, so a new upstream release
  would have moved the URL, the digest and the size together and changed the corpus with no
  error. The endpoint now names tag `2026-06-03-ZENODO`, and the tag the API reports (a
  response with none is refused), the asset name `vdjdb-2026-06-03.zip`, its sha256
  `9ae7724ab2ce9fdb09b1fb82a90c7462f75269f14f669238f8c154a80239cfc1` and its size, 41017409
  bytes, must each equal a module-level literal before any byte is downloaded; all four were
  read from that tag's release endpoint on 2026-10-12, and the downloader is handed the
  literals rather than the API's values. Two older paths would still have let an unverified
  table through, and the entry above records the second as deliberate: a `vdjdb.zip` already
  on disk was reused if it merely opened with every member passing its CRC-32, and a failed
  fetch, no network included, fell back to a table beside a damaged archive. With a pin
  added, a refused pin took that same fallback, so a stale table was ingested at exit 0
  under a sidecar describing a fetch. An archive on disk is now compared with the pinned
  size and sha256 first and extracted again if it matches; one that does not is replaced by
  a verified download; and every refusal or failure is fatal, with no table already in the
  directory ingested in its place. The table is located through the verified archive's own
  member list, because the pinned archive keeps it at `vdjdb-2026-06-03/vdjdb.txt` and the
  old directory search returned a stale top-level `vdjdb.txt` first. That is safe only
  because extraction also refuses, before writing anything, an archive holding any member
  name zipfile would rewrite as it extracts: one with an empty, `.` or `..` segment, which
  zipfile drops on every platform, or with any of `:<>|"?*` or a segment ending in a dot or
  a space, which it rewrites on Windows; both kinds are refused on every platform. Without
  that, a pin-matching archive whose table member was `sub/../vdjdb.txt` was extracted to
  `sub/vdjdb.txt` while the path built from the name opened the stale top-level
  `vdjdb.txt`: `fetch_vdjdb` returned it on the cached and the download route alike, and
  `ingest_vdjdb` ingested it under a sidecar recording `archive_verified_against_pin` true.
  All 11 member names in the pinned archive pass the check. The sidecar records
  `archive_verified_against_pin` and names the pinned tag, asset, digest and endpoint only
  when the run verified the bytes; a local `--input` records false and None, and
  `fetched_latest_release` is retired. Extraction is bounded at 2 GiB of declared
  uncompressed size, summed over the member list before anything is written; the pinned
  archive declares 425,297,801 bytes across 11 members, and a test fails any bound below
  that figure, not merely one below the compressed size. A table yielding no rows, such as a
  `vdjdb.txt` holding only its header, which used to be written as an empty CSV with a
  `row_count` 0 sidecar at exit 0, is refused before either file is written. Twenty-one
  mutants across the first four commits, each reverting one of these checks, and eight
  that disable or narrow the member-name check all make the tests fail.
- **The runtime lock no longer installs pyjwt, cryptography, msgpack or pydantic-settings,
  which nothing in SESTRAV requires; pyjwt 2.14.0 was affected by GHSA-42vr-xj54-vc7v /
  CVE-2026-101918 (unauthenticated RecursionError DoS, fixed in 2.15.0).** Their only
  path into `environments/requirements.lock` was a security floor in
  `environments/requirements-lock.in`. A `name>=version` line there is a requirement,
  not a constraint, so each floor installed the package it was meant to hold at a
  patched release: every one of the four lock entries was annotated
  `# via -r environments/requirements-lock.in` and nothing else, and no tracked module
  imports any of them. The `Dockerfile` installs that lock, so the production image
  carried all four plus cffi, pycparser and python-dotenv beneath them. Recompiling with
  the four floors deleted (`uv pip compile`, the argv recorded in the lock's header)
  removes exactly those seven packages and changes no other pin; `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` were rebuilt using the `python-sbom` job's argv and
  lose the same seven, with no drift in the 140 that remain. Run against the rebuilt
  SBOM, the SBOM freshness gate reports the seven stale entries only as a notice and
  exits 0, so it would not have caught them. The new
  `tests/test_security_floors_have_a_dependent.py` fails on any floor, in any lockfile
  spec, whose package nothing but the spec requires; against the previous spec it names
  exactly these four.
- **Five workflows now give their jobs `contents: read` instead of `read-all`.** `ci.yml`,
  `fuzzing.yml`, `pii_scan.yml`, `security.yml` and `sestrav_verify_benchmarking.yml` set
  `permissions: read-all` at workflow level, which hands every read scope (`actions`,
  `checks`, `pull-requests`, `security-events` and the rest) to each job that declares no
  permissions of its own. Those jobs only check out the repository, set up Python or Quarto,
  and upload artifacts; none calls the API for any other scope of this repository, so the
  workflow-level block is now `contents: read`, with a comment saying why. The `security.yml`
  jobs that need more than that (`codeql`, `semgrep`) already declare their own permissions,
  which replace the workflow-level block, so they are unaffected. Every job in the five
  workflows also runs on `pull_request`, so the pull request carrying this change exercises
  each one under the narrowed token. `scorecard.yml` keeps its `read-all`: its only job
  declares its own permissions, so the workflow-level grant reaches nothing at runtime.
  zizmor 1.30.1 `--offline` reports no findings at any severity in the five files (was 3
  medium, `excessive-permissions`, in `ci.yml`, `pii_scan.yml` and `security.yml`; the other
  two were not flagged and are narrowed for consistency).
- **The monthly IEDB benchmark's `issues: write` token is held by one small job instead of
  the whole workflow.** `.github/workflows/iedb_benchmark.yml` granted `issues: write` at
  workflow level, so the steps that install the locked dependencies and this package and
  query IEDB all ran holding it, although only the final step, which files a regression
  alert, needs it. The workflow now grants `contents: read` alone; the benchmark job reports
  whether there was a regression and, when there was, uploads the regression message, and a
  new `alert` job, which runs only then, holds `issues: write`, checks nothing out and runs no
  shell step: it downloads the message and opens the issue as before. A new test,
  `tests/test_iedb_benchmark_permissions.py`, pins the split and the hand-offs between the
  two jobs: the output key the record step writes and the job output reads, the artifact
  name both jobs use, the upload's condition, the alert job's exact `if:`, and the file the
  issue step reads. The workflow runs only on its monthly schedule and on manual dispatch, so
  no pull request exercises it. Found as SX-U12 item 1 of the security review.
- **`keras` and `protobuf`, pinned as security fixes in `requirements.in` and
  `environments/requirements-ci.in`, are removed along with eight packages beneath them,
  because nothing in the closure of `requirements.in` or `environments/requirements-ci.in`
  requires either.** The same
  defect as the entry above in `==` form: a line in a `.in` spec is a requirement, so the
  pins were what installed them. mhcflurry 2.2.1 declares only torch among ML frameworks
  and imports neither package, no tracked module imports keras, protobuf or any of the
  eight, shap's only explainer is `TreeExplainer`, and every keras and protobuf entry in
  the three locks below named only a `.in` spec in its `# via`, never another package.
  (CI's semgrep tool lock does carry protobuf, as a dependency of opentelemetry-proto and
  googleapis-common-protos; that is outside these specs and untouched.) Recompiling
  `requirements.txt`, `environments/requirements-ci.txt` and `environments/requirements.lock`
  with their own header argv removes keras, protobuf, absl-py, h5py, markdown-it-py,
  mdurl, ml-dtypes, namex, optree and rich from all three (and numpy from
  `requirements-ci.txt`, which CI only ever installs beside `requirements.txt`) and
  changes no other pin. keras alone has carried six advisories, including arbitrary code
  execution through a `safe_mode` bypass, and it could not even be imported where it was
  installed: in the set CI installs, `import keras` raises
  `ModuleNotFoundError: No module named 'tensorflow'`, its default backend, which nothing
  installs. In a Linux full-suite run of that set, the lock change before its baseline edit
  failed exactly one test `origin/main` passes, a co-install divergence baseline whose
  `absl-py` entries no longer apply; with those four entries removed, as committed, that
  test passes. `docs/sbom.json` and `docs/DEPENDENCY_LICENSES.md` were rebuilt using the
  `python-sbom` job's argv and lose the same ten, with no drift in the 130 that remain.
- **The GNN retraining notebook loads its checkpoint with `weights_only=True`, and the
  `torch.load` guard now reads notebooks.** `notebooks/SESTRAV_GNN_v23_canonical_retrain.ipynb`
  called `torch.load` on `models/gnn/structural_gnn_v2.pth` without `weights_only`, which
  left the choice to the runtime: the notebook pins no torch version, and even the locked
  torch 2.13.0, which refuses a pickled object when `weights_only` is unset, fully unpickles
  it once `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1` is set; with `weights_only=True` passed, it
  refuses either way. The checkpoint is a plain `state_dict` (saved by `src/train_gnn.py` as
  `model_final.state_dict()`, and loaded with `weights_only=True` by
  `src/verify/promote_gnn.py`), so the pin changes nothing for the real file.
  `tests/test_torch_load_weights_only.py` scanned only tracked `.py` files and said so; it now
  also parses the code cells of every tracked notebook, with IPython magic lines read as
  `pass`, and fails on a cell that still does not parse, so an unparseable cell cannot hide a
  call. A second test fails unless that AST scan finds at least one `torch.load` call in a
  tracked notebook, so a scan that has gone blind fails instead of passing over nothing. Still
  out of reach, and said so in the test's docstring: the text of a magic line itself, so a
  `torch.load` inside `%time ...` or `!python -c "..."` is never seen. Found as SX-U11 item 8
  of the security review's low-severity batch.
- **`Dockerfile.api` and `Dockerfile.demo` install minimal hash-pinned locks, and all three
  images build the package without an unhashed build-backend download.** Both images used
  to finish with `pip install ".[api]"` / `pip install ".[demo]"`, which resolved the
  package's whole dependency tree, torch included, from PyPI at build time with no hashes;
  code-scanning alerts #83 and #84 flagged those lines and were dismissed on the rationale
  that a local-path install has no remote artifact to hash-pin, which was true of `.` and
  false of the dependencies. Each image now installs its own lock,
  `environments/requirements-api.txt` (77 pins) or `environments/requirements-demo.txt`
  (93 pins), compiled by `tools/update_dependencies.py` for the images' Python 3.13 from a
  spec naming exactly the core requirements and the image's extra, each at the version
  `requirements.txt` pins (jsonschema at the version `environments/requirements.lock`
  resolves, and streamlit, which neither carries, at its own pin), plus setuptools. A
  `requirements.in` pin change must be mirrored into both specs by hand, which the new test
  enforces. `requirements.txt` is uv's version preference
  for both (`SEEDED_SPECS`, compiled in a scratch copy so a failed or stubbed compile never
  touches the committed lock, and with any `--upgrade` flag applied to the preference list
  because uv would otherwise ignore those preferences), so every package they share with
  it, 73 and 77, is at the identical version, and neither image carries the 22 and 18
  `requirements.txt` packages it never declared (pytest, hypothesis, aiohttp,
  torch-geometric and others). The demo lock
  carries protobuf again, as a genuine streamlit dependency. `.dockerignore` now admits
  both locks to the build context. All three Dockerfiles install the package with
  `--no-deps --no-build-isolation`, so the build uses the locked setuptools; the production
  image's lock still had one sdist-only pin, connection-pool, whose isolated build fetched
  setuptools unhashed (closed by the next entry). Simulated on Linux and Python
  3.13 from each image's `.dockerignore`-filtered build context with its own pip commands
  (without `--user`, which pip refuses in a virtualenv; `docker.yml` has never run): every
  install exits 0, a wheels-only dry run of the API and demo locks exits 0, `pip check` is
  clean, every module the API and demo import lazily imports, the API serves `GET /health`
  (200, degraded because no model is baked in, as before), the demo serves Streamlit's
  health endpoint and an `AppTest` run of `app/demo.py` raises nothing, and the production
  image runs `sestrav --help`. pip-audit (PyPI and OSV) finds nothing in either new lock.
  `tests/test_images_install_only_hashed_dependencies.py` fails any Dockerfile `pip install`
  that is neither a `--require-hashes --no-deps` lock install nor a `--no-deps
  --no-build-isolation` install of `.` (the next entry adds a third shape, the build backend
  from the image's lock), any exec-form or heredoc pip RUN, any COPY source
  missing or excluded by `.dockerignore`, any declared requirement an image's lock does not
  pin, and any image spec or lock that drifts from `requirements.txt`. Against the previous
  Dockerfiles it names the production image's build isolation, both `.[extra]` installs, and
  the two images' missing dependency locks. `CONTRIBUTING.md` (a tier 2a row and a
  documented exception to rule 4), `ARCHITECTURE.md` and `docs/SCORECARD_REMEDIATION.md`
  describe the new locks.
- **No image downloads a build backend unhashed any more, including the production image's
  one sdist.** `environments/requirements.lock` pins connection-pool 0.0.3 (via snakemake),
  its only sdist: 0.0.3 is the latest release and was published with no wheel. pip built it
  in an isolated environment that fetched `setuptools>=40.8.0` from PyPI with no hash
  (measured: that build logs `Collecting setuptools>=40.8.0`). All three Dockerfiles now
  install setuptools first, from the image's own lock read as a constraints file
  (`pip install --require-hashes --no-deps -c <lock> setuptools`: pip takes the lock's
  version and enforces its hashes, and a copy of the lock with those hashes zeroed fails the
  install), then install the lock and the package with `--no-build-isolation`, so every
  build runs against that setuptools. The order is load-bearing: pip builds sdists before it
  installs anything, and a `--no-build-isolation` install with no setuptools present fails
  with `Cannot import 'setuptools.build_meta'` (measured). The API and demo locks carry no
  sdist today; their lock installs take the flag too, so an sdist that enters them later
  cannot fetch a build backend: it builds against the hash-checked setuptools, or fails the
  image build if it needs anything else to build. Simulated on Linux and
  Python 3.13 with each image's own pip commands, read from its Dockerfile, in a fresh venv
  holding neither setuptools nor wheel (without `--user` and `--no-cache-dir`;
  `docker.yml` has never run): every step exits 0, pip creates no isolated build
  environment, the production image builds connection-pool and the package from source and
  the other two build the package, `pip check` is clean in all three, and the production
  image runs `sestrav --help`.
  `tests/test_images_install_only_hashed_dependencies.py` now requires
  `--no-build-isolation` on every dependency-lock install other than the pip bootstrap, and
  exactly one `-c <the image's own lock> setuptools` install after the bootstrap and ahead of
  every install that can build. It also checks that the setuptools each image's lock pins
  satisfies `[build-system].requires`, which nothing else enforces at image build time once
  isolation is off (see the floor entry below), and it now reads a `pip install` with pip
  options before `install` (`pip --disable-pip-version-check install ...`), a form it could
  not see before. Each of these fails it: the previous production Dockerfile; the
  setuptools install moved after the lock install, before the bootstrap, taken from another
  image's lock, or without `--require-hashes`; the demo lock install without
  `--no-build-isolation`; a `[build-system]` floor above the locks' setuptools; and an
  unhashed install hidden behind a pip option. Scorecard's Pinned-Dependencies check treats
  the new install as pinned (`isUnpinnedPipInstall`, scorecard v5.5.0, returns pinned on
  `--require-hashes`) and still reports each image's local-package install. **Not covered
  here, and closed since by the CI entry below:** CI built the same connection-pool sdist
  in isolation, with the same unhashed setuptools fetch, wherever it installed
  `environments/requirements-ci.txt` or
  `environments/requirements.lock` - seven install steps across `ci.yml`, `fuzzing.yml`,
  `sestrav_verify_benchmarking.yml`, `security.yml` and `iedb_benchmark.yml`.
- **The release build no longer downloads its build backend unhashed.** `release.yml`'s
  `Build sdist and wheel` step installed only the `build` frontend from a hashed lock,
  `environments/requirements-ci-build.txt`, then ran `python -m build`, whose default is
  to create a throwaway environment and pip-install `[build-system].requires`
  (`setuptools>=83.0.0`, `wheel`) into it from PyPI with no hashes - measured on Python
  3.13, once for the sdist and once for the wheel. So the sdist and wheel this workflow
  attests and publishes were built by whatever setuptools and wheel PyPI served that day.
  The build lock now carries setuptools 84.0.0 (`requirements.in`'s pin, with the same
  hashes as `environments/requirements.lock`) and wheel 0.48.0 (both of PyPI's files),
  its spec compiled with the unsafe packages kept, and the step builds with
  `--no-isolation`, which uses them and still refuses to run if a `[build-system]`
  requirement is missing (measured: without wheel installed, `Unmet dependencies`).
  Built on Python 3.13 from the same tree both ways, the wheel and the sdist match member
  for member, the step creates no isolated environment, and the job's package-data check
  passes. `tests/test_release_build_uses_hashed_backend.py` reads the workflows' shell
  commands and fails a distribution build that is not `-m build` or `pyproject-build` (in
  any interpreter spelling) with `--no-isolation` and without `-x` or
  `--skip-dependency-check` (including an abbreviation of it), after a `--require-hashes`
  install of the build lock that is not `--dry-run`, `--target`, or a command whose
  failure the script tolerates; any other builder (`uv`, `hatch`, `poetry` or `flit build`,
  `pipx run build`, `pip wheel`, `setup.py sdist`/`bdist*`); a build lock missing a
  `[build-system]` requirement, unhashed or outside its specifier, or whose setuptools is
  not `requirements.in`'s pin; and a build-lock spec that drops the unsafe packages. It
  reads commands as text, so it does not follow which interpreter an install targets;
  `build`'s own dependency check backstops that. Twelve mutants fail it, among them `-x`,
  an isolated build behind a trailing `# --no-isolation` comment, `python3.13 -m build` and
  `uv build`. `CONTRIBUTING.md`'s reproducible-build recipe now builds the same way, on
  Linux in a fresh virtual environment (the build lock is compiled for Linux; on Windows
  `build` also wants `colorama`, which it does not pin), and its "byte-identical
  artifacts" is corrected: on one machine the wheel came out byte-identical across
  builds, while the sdist reproduces only its member contents, since setuptools takes
  entry timestamps from the file system and owner names from the build machine, and the
  gzip header carries the time of writing.
- **CI's lock installs no longer build anything against a setuptools downloaded unhashed.**
  `environments/requirements-ci.txt` and `environments/requirements.lock` pin
  connection-pool 0.0.3 (via snakemake) as an sdist only, so every job that installs them
  built it in pip's isolated environment, which downloads `setuptools>=40.8.0` from PyPI
  with no hash; `iedb_benchmark.yml`'s editable install of the package did the same with
  `[build-system].requires`. A census of every pin's hashed files against PyPI, across all
  16 hash-pinned lockfiles, found connection-pool the only pin whose locked hashes include
  no wheel installable on Linux x86_64 for CPython 3.11, 3.12 or 3.13, so those two locks
  are the only ones CI builds from. Each job that installs them now runs the hash-pinned
  pip bootstrap (`environments/requirements-pip-bootstrap.txt`) and then setuptools from
  `requirements.txt` or `requirements.lock` as a constraints file (version and hashes from
  the lock), both in steps that cannot fail silently, and installs the locks with
  `--no-build-isolation`: the `compat` and `test` jobs in `ci.yml`, `fuzzing.yml`,
  `sestrav_verify_benchmarking.yml`, the pip-audit and SBOM jobs in `security.yml` (whose
  lock installs stay `continue-on-error`, as before), and `iedb_benchmark.yml`, whose
  editable install takes the flag too. The order is measured: pip builds every sdist
  before it installs anything, and the runners' Python 3.11 ships setuptools 79.0.1
  (`security.yml`'s pip-audit log shows the lock install replacing it), below the 83.0.0
  that closes GHSA-h35f-9h28-mq5c, which a build without isolation would otherwise use.
  Taking hashes from a constraints file needs a recent pip: pip 24.0 and 25.0.1 refuse it
  (measured on uv-built CPython 3.11.16 and 3.12.14, whose bundled pips they are) and
  26.2.1 accepts it and rejects a tampered hash. The runners ship 26.2.1 today, but nothing
  pinned that; the bootstrap does. The four of those jobs that restore pip's cache also run
  `pip cache remove connection_pool` before the lock installs: setup-python falls back to
  the newest older cache for the same Python under a prefix key, and `main`'s test job
  logged exactly that, restoring another key's cache and then "Using cached
  connection_pool-0.0.3-py3-none-any.whl", a wheel built in isolation. Measured on pip
  26.2.1, the removal drops only that locally built wheel and keeps the download cache
  (`pip cache remove '*'` empties both), and the next install rebuilds it. Those jobs also
  list the bootstrap lock in `cache-dependency-path`, so their comments' "every file this
  job installs from" holds; that alone would not stop the reuse. `release.yml`'s two
  installs that resolve from PyPI on purpose, to behave like a user's (`pip install
  dist/*.whl` and `pip install sestrav==...`), are not covered. Nor was `singularity.def`,
  whose lock install built connection-pool in isolation; the Singularity entry below
  closes that.
  `tests/test_ci_builds_against_hashed_setuptools.py` fails any job that installs one of
  those locks, or the local package in any spelling, without `--no-build-isolation`,
  before the setuptools install, or (in a job that restores pip's cache) before
  `pip cache remove connection_pool`; a `pip wheel` or `pip download` of them; and a
  setuptools or bootstrap install that could fail silently (`--dry-run`,
  `continue-on-error`, `if:`, a custom `shell:`, `||`, `set +e`), that precedes the
  bootstrap, or that comes from a lock pinning no setuptools. Nine mutants fail it. It
  reads commands as text and cannot see wheel availability offline, so an sdist entering
  a tool lock later is not caught there.
- **The release's pre-publish gate runs in its own job, and the release checks the
  artifact it signs against digests the build job recorded.** `release.yml`'s gate
  installs the freshly built wheel with its dependencies resolved from PyPI - unhashed
  by design, since it proves `[project].dependencies` is enough for a user's install -
  then imports the package and runs its CLI. It ran inside the `build` job, after the
  build and before the upload, so third-party code ran as the same user on the same
  runner while `dist/` was still writable: a compromised dependency release could have
  altered the sdist and wheel that the `release` job then attests and publishes. The gate
  now runs, unchanged, in a new `verify` job (read-only permissions, no OIDC token) that
  downloads the artifact `build` already uploaded, and `release` needs both `build` and
  `verify`, so a failing gate still stops the release before anything is signed or
  published. Because an artifact is fetched by name and a later job in the run can
  replace one of the same name (upload-artifact's `overwrite`), `build` also records the
  sha256 of every file it uploads as a job output, which nothing after it can change, and
  `release` checks its download against those digests, and that no file was added, before
  attesting. The check was exercised on Linux under `bash -e` (GitHub's default for a
  `run` step) and under `-eo pipefail`, with both GNU coreutils 9.7 and uutils 0.8.0: an
  intact download passes, and a tampered wheel, an extra file and an empty digest list
  each fail it. `build` now runs only hash-pinned installs and
  repository code (`src.release_bundle` and the `src.artifact_integrity` it imports load
  only the standard library at module scope; `src/__init__.py` imports nothing).
  `tests/test_release_workflow_oidc_install_isolation.py` now requires `release`
  to need `verify` and carry no `if:`; every `pip install` in `build`, in any spelling or
  pipeline, to carry `--require-hashes`, with no other installer and only `actions/`
  steps; `verify` to be read-only and download the build's artifact before the gate; and
  the digest output, its coverage of every uploaded glob, and the check ahead of the
  attestation; and the gate, `verify` and the check can be neither skipped (`if:`) nor
  made non-fatal (`continue-on-error`, `||`, `set +e`). Eighteen mutants fail it. The
  smoke test's comment and `docs/releasing.md` now
  place the gate in `verify`. The artifact is kept for one day, so re-running `verify`
  alone after that fails at the download; re-run the workflow. `release.yml` runs only on
  version tags, so no pull request exercises these jobs; the restructure was checked by
  parsing the workflow and by those tests, not by a run. Not covered here, and closed
  since by the publish entry below: `publish` downloaded `dist-<tag>` by name with no
  digest check.
- **The Singularity image builds connection-pool against a hash-checked setuptools, and its
  `%post` opens with `set -e`.** `singularity.def` installed
  `environments/requirements.lock` in one `pip install --require-hashes`, so pip built the
  lock's sdist-only pin, connection-pool 0.0.3, in an isolated environment that resolves
  `setuptools>=40.8.0` from PyPI with no hash check: the gap the image and CI entries above
  closed for the Dockerfiles and CI. `%post` now runs the Dockerfile's first three installs:
  the hash-pinned pip bootstrap, setuptools from the lock used as a constraints file, then
  the lock with `--no-deps --no-build-isolation`. (The Dockerfile's fourth installs the
  package itself, which this image never installs: it runs `pipeline.py` from `/app`.) The
  Apptainer User Guide's "Definition Files" page (1.5, re-read 2026-10-08) says `%post`
  runs under `sh` or `bash` and that the build halts if any command fails, but not how: it
  names neither `set -e` nor `errexit`. So the section now opens with `set -e` rather than
  depend on how Apptainer starts the shell, and every command is on its own line: `-e`
  does not apply to a command that fails before the last one of an `a && b` list (under
  dash, Debian's `/bin/sh`, `dash -e -c 'false && true; echo continued'` prints
  `continued`), so the apt lines are split as well. The header no longer says the
  Dockerfile installs from pyproject; it now records that the Dockerfile installs this same
  3.11-compiled lock under 3.13, with `--no-deps`, as an exception to its own rule that
  moving this image to another Python means recompiling the lock first. The bootstrap
  lock's header and CONTRIBUTING rule 2 now list `singularity.def` among its installers.
  Simulated on Linux with CPython 3.11.16 under dash, from the venv's pip 24.0 and
  setuptools 79.0.1, with `%post`'s pip lines verbatim apart from `/app` and
  `--no-cache-dir`: exit 0, no isolated build environment, connection-pool built against
  setuptools 84.0.0, and `pip check` clean. The previous single install, run the same way,
  built it in one isolated environment whose setuptools came from the index unhashed
  (84.0.0 when measured, the lock's version, so the defect is the missing hash check, not
  the version served).
  `tests/test_images_install_only_hashed_dependencies.py` now reads `singularity.def` too,
  as a regression ratchet: it refuses the spellings listed here, the list is not exhaustive,
  and nothing in it runs `%post` or builds the image. It fails on a missing or late `set -e`;
  a `set` that turns errexit off (`+o errexit`, or a `+` flag group holding `e`, such as
  `+e`, `+eu` or `+ex`, read with the line's quotes and backslashes removed), or a `set`
  followed by a `$` expansion (`set $X`, `set${IFS}+e`); a backtick or a `<<` anywhere in a
  `%post` command; and, outside quotes and `$(...)` substitutions, a `%post` command inside
  an AND-OR list, a pipeline or a `;` list, negated with `!`, run in the background with `&`
  (or `&>`, which dash reads as one), run as an `if`, `elif`, `while` or `until` condition,
  the words `exit`, `return`, `exec`, `trap` or `eval`, or a `.` or `source` command. Those
  words are also read with their quotes and backslashes removed, so `e\xit 0`, `tr\ap`,
  `ex\ec`, `\. ./f`, `"." ./f` and `sour\ce ./f` count as the words themselves. Lines are
  joined the way `sh` joins them: only a backslash that ends the line continues it, so a
  blank line, trailing spaces or a comment line after a backslash do not hide the next
  command, which is read on its own line. A command word that is a `$` expansion
  (`P=pip` then `$P install x`) and a `#` comment that starts inside a command are refused
  too, because these checks cannot read what the first runs or where a continuation
  ends. The carry-on behaviour of the first group was measured under dash with `-e` (and,
  for `source`, which dash lacks, under bash); `false; true` stops, and `;` is refused so
  that each command stands on its own line, where the tests read it. A failure hidden inside
  quotes or `$(...)`, such as `sh -c "pip install x || true"` or `export X="$(false)"`, is
  not caught. It also fails a `pip install` of a shape the Dockerfile checks do not permit
  (a hashed `--no-deps` lock install, the backend from a lock used as constraints, or the
  package itself with `--no-deps --no-build-isolation`), including `python -mpip install`,
  the three installs missing or out of order, a `pip install` outside `%post`, any
  installer the release workflow's test already lists (`pipx`, `uvx`, `uv pip`, `uv tool`,
  `uv run`, `uv add`, `uv sync`, `conda install`, `easy_install`, `pip wheel`,
  `pip download`) on any uncommented line, and an installed file that `%files` does not
  copy to `/app`. The evidence is two tables: 72 inline `%post` cases, and 23 spellings
  applied to the shipped `singularity.def`, each asserted to be refused. They include the
  apt lines re-joined with `&&`, `set +eu` and `set '+e'`, a `!` prefix, a trailing `&`,
  `exit 0`, `trap 'exit 0' EXIT`, a file run with `.` or `source`, and the spellings that
  review found passing an earlier version of these checks. No CI job builds the image, so
  this is checked by those tests and the simulation above, not by an Apptainer build.
- **The PyPI publish job checks the distributions against the build job's digests
  before uploading them, and the tests refuse 64 listed spellings that disarm such a
  check.** `publish` downloads `dist-<tag>`, a second artifact
  that the `release` job uploads, by name, and handed it straight to
  `pypa/gh-action-pypi-publish`, so the digest check that the pre-publish-gate entry
  above added to `release` did not cover what reaches PyPI. `publish` now also needs
  `build` and, after the download, checks the sdist and wheel against the `dist/` lines
  of the digests `build` recorded, and that no file was added, before the upload step;
  `docs/releasing.md` lists the step. Exercised on Linux under `bash -e` and
  `-eo pipefail`, with both GNU coreutils 9.7 and uutils 0.8.0: an intact download
  passes, and a tampered wheel, an extra file, a missing sdist, an empty digest list and
  a digest list with no `dist/` lines each fail it.
  `tests/test_release_workflow_oidc_install_isolation.py` now requires `publish` to need
  `build` and `release`, and reads both checks, `release`'s existing one and the new one,
  through one helper, `digest_check_problems`. It is a regression ratchet: it refuses the
  spellings listed below, the list is not exhaustive, no other disarming is shown to be
  refused, and nothing in it runs the workflow. The helper refuses a check whose
  `EXPECTED` is not `needs.build.outputs.artifact-sha256`; that can be skipped or ignored
  (`if:`, `continue-on-error`), or that guards a step that can (`if: always()` there runs
  the attestation or the upload after a failed check); that sets its own
  `working-directory` or any `env` but `EXPECTED`; that runs under a job or workflow `env`
  (which could set `BASH_ENV`, `PATH` or `RUNNER_TEMP`) or any
  `defaults.run.working-directory`; that sets a `shell:` key (on the check, or in a job's
  or the workflow's `defaults.run`) other than exactly `bash -e {0}` or
  `bash --noprofile --norc -eo pipefail {0}`, the two spellings GitHub documents for
  errexit on (`release.yml` sets none); that sits in a job with `continue-on-error`,
  `container`, `services` or `strategy` (neither job sets one); whose guarded step has a
  `with:` other than the workflow's own (the attestation's `subject-path`, and no input for
  the PyPI upload); that is not the step immediately before the step it guards; whose
  script expands anything but `$EXPECTED` and `$RUNNER_TEMP` outside single quotes (no
  other `$`, no backtick); or whose script holds any line but these, each a plain
  pipeline (so no `exit`, `set +e`, `set +o errexit`, `trap`, `||` or `;`, with `#` read
  as an ordinary character, not a comment) that writes, if at all, only to
  `"$RUNNER_TEMP/<name>"` with a plain file name (no `/`, so no `..`): `test -n "$EXPECTED"`
  or `test -s` of such a file, and no other `test`; `sha256sum --check --strict -` fed by
  exactly `printf '%s\n' "$EXPECTED"`, with no stage between (`release`), or
  `sha256sum --check --strict` alone, on a file made from `EXPECTED`'s lines and not
  rewritten since (`publish`); the names of every digest that check read, made by
  `awk '{print $2}' | sort` with nothing filtered out; `find` of exactly the directories
  the job downloads into (`dist` and `dist_release_bundle` in `release`, `dist` in
  `publish`) and then `-type f`, with no glob and no further path, `| sort`; and, last, a
  `diff` of those two lists. `grep` may only filter with the one `-E` pattern `publish`
  uses, `awk` may only run `{print $2}`, `sort` takes no argument, and `diff` takes no
  option. Lines are joined as `sh` joins them, only where a backslash is the last
  character of the line, so a blank line or spaces after a backslash start a new command.
  A symlink planted in `$RUNNER_TEMP` is out of scope: no allowed command makes one. The
  test file lists 64 distinct spellings, 55 applied to both jobs and 9 to one job alone
  (119 cases), and each case is shown to be refused. Reviews found spellings that passed
  earlier versions of the helper, among them a `grep -v` between `printf` and `sha256sum`,
  `diff -I.`, a `sort -o` into `dist/` after the `diff`, a `#` that `shlex` read as a
  comment while bash does not, a write through `"$RUNNER_TEMP/../"`, `BASH_ENV` in an `env`,
  a backslash and a blank line before `e''xit 0`, `bash -e +e {0}` as a `shell:`, a `find`
  narrowed to globs beside a decoy `test -n "find dist -type f"`, and a `with:` pointed
  elsewhere on the guarded step; each is a case now. Before the first version of the
  helper, inserting `exit 0` or `set +o errexit` ahead of the `release` check's first
  command left its tests passing; both are cases now. Not covered: the other steps of
  these jobs, the download steps' own `with:`, and the pip-install scan of the `build`
  job, which still joins a backslash followed by spaces to the next line. A job that sets
  `id-token: write` in its own `permissions:` and downloads an artifact must be one the
  helper reads; a token inherited from workflow-level `permissions:` is not looked for.
  `release.yml` runs only on version tags, so no pull request runs these jobs.
- **The install docs give the hash-verified MHCflurry route and a hashed snakemake install,
  and the security and test texts below now say what their checks actually cover.** Text and
  comments only: no gate, workflow step, pattern or test logic changes. README, USAGE,
  CONTRIBUTING and `docs/data_registry.md` told readers to run a bare
  `mhcflurry-downloads fetch`, which `sestrav`'s own missing-data hint warns against: it
  unpacks about 135 MB with no integrity check, and a tampered archive can write outside
  the target directory. They now give the two-step route that hint names
  (`scripts/fetch_verified_mhcflurry.py` with the URL and sha256 pinned in `config.yaml`,
  then `mhcflurry-downloads fetch ... --already-downloaded-dir`), say to run the second
  step only after the first succeeds, because on a mismatch the fetcher exits 1 but leaves
  the downloaded file in place, and scope their Python 3.13 notes to the second step,
  since the fetcher imports no mhcflurry. README's venv recipe followed its hashed install
  with an unpinned `pip install snakemake`; it now runs the commands of the
  `Install dependencies` step of CI's `test` and `compat` jobs, which take snakemake and
  its closure hashed from `environments/requirements-ci.txt` and build connection-pool
  against a hash-checked setuptools. CONTRIBUTING's dependency rule 3 said every install
  path is hash-verified; the developer installs (`pip install .`, `pip install -e
  ".[dev]"` and the extras), `environment.yml`'s conda packages and `release.yml`'s two
  installs that resolve dependencies from PyPI on purpose are not, and the rule now says
  so. `SECURITY.md`'s secret-scan row said `.env`, `.cfg` and `.ini` were never opened and
  tracked `pytest.ini` was not scanned, which stopped being true at `89112f3f`; it now
  lists what the scanner opens and parses, measured with the script's own helpers. Its
  PII row said both `pii_scan.yml` jobs ran over the tracked tree, but the diff job checks
  added lines only for workstation paths (its placeholder grep is the one whole-checkout
  read, and the row now names it) and the published-refs job reads the published `main`,
  `release/*` and tags, not a pull request's head. `pii_scan.yml` called v2.0.2 and v2.0.3 "legacy
  unreleased tags"; both back published GitHub Releases. The docstring of
  `tests/test_torch_load_weights_only.py` claimed every tracked Python file and now names
  what it does not parse (notebooks, Snakemake and Quarto files, aliased calls), and
  `tests/test_check_lockfile_freshness.py` said "all 10 pairs" while the gate maps 12, so
  that docstring now states the invariant instead of a count.
- **The verified MHCflurry fetcher checks the archive's sha256 before giving it its final
  name, and its download has a timeout.** `scripts/fetch_verified_mhcflurry.py --url`
  downloaded to a `.part` file, renamed it to the archive's final name, and only then
  compared the digest. A mismatch therefore exited 1 with the unverified archive already
  sitting under the name that step two, `mhcflurry-downloads fetch
  --already-downloaded-dir`, reads from that directory. `download_archive()` now takes the
  expected digest, hashes the `.part` file, and renames only a match; any failure,
  including a mismatch, deletes the `.part`, so the run leaves nothing behind. `urlopen` now
  gets `timeout=60`, which bounds the connect, the TLS handshake and each socket read
  rather than the whole transfer, so a server that stops responding can no longer hang an
  image build indefinitely; a DNS lookup, and a server that keeps sending a trickle of
  data, are not bounded by it. The command line is unchanged. `singularity.def` was
  already protected by `set -e`, which stops before step two; the exposure was the manual
  two-step route that the CLI's model-data hint gives.
  `tests/test_fetch_verified_mhcflurry.py` adds the cases, including one that pins the
  ORDER (the digest is checked on the `.part` while the final name does not yet exist)
  and one that interrupts a download with `KeyboardInterrupt`. Checked on a throwaway
  copy: each of eight mutants fails at least one of them (renaming before verifying;
  renaming, verifying the final file and deleting it on a mismatch; keeping the `.part`
  on failure; cleaning up on `Exception` only; dropping the timeout; dropping the digest
  lowercasing in either mode; and a no-op digest check). Not covered: an unverified
  archive left in that directory by an earlier run of the old script is not removed.
  README, USAGE, CONTRIBUTING and `docs/data_registry.md`, which the entry above taught to
  warn that a mismatch leaves the download in place, now say the fetcher deletes it and
  that an archive from an earlier run stays, so step two still waits for step one.
- **`scripts/ingest_immunecode.py` checks every redirect of the ImmuneCODE MIRA download
  before following it, gives it a socket timeout, and refuses a damaged archive before
  giving it its name.** With no `--input`, the script fetched `MIRA_DOWNLOAD_URL`
  with `urllib.request.urlretrieve`, which sets no timeout and follows a redirect to any
  http, https or ftp location, straight to the archive's final name, and then checked only
  `zipfile.is_zipfile`. An archive with a damaged member passed that check, and extracting
  it raised `zipfile.BadZipFile` out of `main()` as a traceback instead of the script's
  download error. The start URL, and every redirect target before urllib requests it, must
  now be https on the netloc `clients.adaptivebiotech.com` exactly, with no control, space
  or non-ASCII character, so an http or ftp hop, a port, userinfo, a look-alike and any
  other host are refused; the refusal message names which of the two rules failed and
  drops the query string. The transfer has a 60-second socket timeout, which bounds the
  connect and each read rather than the whole transfer. It streams to
  `immuneCODE-MIRA-release002.1.zip.part` and takes the final name only once that opens as
  a ZIP archive whose every member passes its CRC-32 check (`ZipFile.testzip`). Any
  failure, a `KeyboardInterrupt` included, removes the `.part` file; that removal is best
  effort, so an error from it (a Windows sharing violation, for example) does not replace
  the failure itself. A refused download, a network error during the transfer (such as a
  timeout or a reset connection) or a damaged archive makes `main()` return 1 with the
  reason logged; a `KeyboardInterrupt` still propagates. If another process still holds the
  `.part` file open when the run ends, the temporary directory's own cleanup raises
  `PermissionError` out of `main()`; that is not changed. As before, the download goes into
  a `tempfile.TemporaryDirectory` that `_load_csv` removes when the run ends. The new tests check, for a successful run and for
  four failed ones, that `main()` downloads into a directory under tempfile's root that no
  longer exists when it returns, and that nothing is left in that root. No sha256 is
  pinned: the file name carries a release number, but no tracked file records the
  archive's digest and computing one needs the archive itself, so the check catches an
  archive whose members or directory were cut short or damaged in transit, not a
  substituted one. Pinning a digest is left as an open decision. The host's redirect
  behaviour was not observed; if it redirects to another host, the download fails closed
  naming the refused URL, and `--input` remains the route. Not changed: a damaged ZIP given
  with `--input` still raises `zipfile.BadZipFile` out of `main()`. (The provenance
  sidecar's path is the next entry.) `tests/test_ingest_immunecode_fetch.py` adds 49 cases that open no
  socket, serving redirects with each of 301, 302, 303, 307 and 308; 39 of them fail on the
  previous code. Of 23 mutants run against an earlier revision of this change and its 48
  cases, each breaking one protection or the refusal reason in place, all 23 were killed.
  Three re-run on this revision are each killed: the `.part` cleanup removed, run on an
  `Exception` only, or replacing the download's failure with its own error.
- **`scripts/ingest_immunecode.py`'s provenance sidecar records no absolute path.** Its
  `sources` field held the raw source path: with no `--input`, the downloaded archive inside
  a temporary directory that is gone by the end of the run, a path that on Windows carries
  the user's home directory; and an `--input` exactly as typed, an absolute one verbatim.
  The auto-download is now recorded by its download URL, as `scripts/fetch_iedb_tcell.py`
  records its API base. An `--input` is resolved, then recorded by its repo-relative POSIX
  path when it lies inside the checkout, else by its basename alone prefixed `external:`.
  Every other sidecar field, and the sidecar's location, are unchanged.
  `tests/test_ingest_immunecode_provenance.py` adds 12 tests that open no socket; on
  Windows 11 of them fail on the previous script.
- **No tracked file offers the unverified `mhcflurry-downloads fetch models_class1_presentation`
  any more.** Four
  places still offered `mhcflurry-downloads fetch models_class1_presentation` on its own,
  which unpacks the archive with no integrity check: both of
  `scripts/generate_hard_decoys.py`'s messages (the error printed when the presentation
  model will not load, and its `--help` prerequisites), the comment above
  `mhcflurry_model_version` in `config.yaml`, and a commented cell of
  `notebooks/SESTRAV_Colab_Pipeline.py`. Each now gives the verified two-step route, the
  script's two messages from one shared constant. `docs/reproducibility.md` told readers to
  "fetch the model data under Python 3.11 or 3.12"; it now names the route and scopes
  that limit to its second step, since the fetcher imports no mhcflurry.
  `tests/test_no_bare_mhcflurry_fetch_advice.py` fails on any tracked command that names
  `models_class1_presentation` without `--already-downloaded-dir` (backslash continuations
  joined; `tests/` and this file exempt); on main it named exactly those four lines. It also
  fails if the walk finds fewer than three verified-route commands, so it cannot pass on an
  empty scan. It is a ratchet over that spelling, not a proof: it does not see a command
  assembled from variables or split across string literals, the argument-less
  `mhcflurry-downloads fetch` (every current mention of that form is a warning against it),
  or `python -m mhcflurry.downloads_command fetch`.
- **A1: the release workflow now attaches its SLSA build-provenance attestation as a
  release asset, closing the reason OpenSSF Scorecard's Signed-Releases check scores 0.**
  Live-measured 2026-08-26 (Scorecard v5.5.0, `ossf/scorecard@c395761`, repo commit
  `fce43b5`): score 0,
  reason verbatim "Project has not signed or included provenance with any releases." The
  attest step (`actions/attest-build-provenance`) already runs and already signs real
  build artifacts - both `v2.0.3` and `v2.0.2` wheel digests resolve to a stored
  attestation via `gh attestation verify` today. **But at the time either release was cut,
  its `subject-path` covered only `dist/*.tar.gz,dist/*.whl`** (`git show
  v2.0.2:.github/workflows/release.yml` / `v2.0.3:` same path, both pinned to
  `actions/attest-build-provenance@a2bbfa25` v4.1.0); the third glob
  (`dist_release_bundle/*.zip`) was added later by `f7f915e` (2026-08-13), two months
  after `v2.0.3`. Neither existing release's attestation covers a results-bundle asset,
  because neither release has one. Separately, and this is the actual defect: Scorecard's
  `releasesHaveProvenance` probe reads **release assets only**, by name suffix
  (`probes/releasesHaveProvenance/impl.go` at the pinned revision: `provenanceExtensions =
  []string{".intoto.jsonl"}`, matched with `strings.HasSuffix(asset.Name, suffix)`, content
  never inspected), and neither release's assets include one - the attestation has always
  existed only in GitHub's attestations store, never as a downloadable release file.
  Fix: the attest step now exposes `id: attest`; a new step copies
  `steps.attest.outputs.bundle-path` to `dist/sestrav-<version>.intoto.jsonl` guarded by
  `test -s` (empty or missing aborts the step under `set -e`, before any partial file is
  written) - reproduced by hand against three cases (a real bundle, an empty file, an
  unset variable) during review, not by an automated test in this repository, since the
  step only runs on an actual tag push; and `gh release create`'s asset list picks up the
  new file. The checksum-manifest step was moved to run after this one so
  `dist/SHA256SUMS.txt` covers it alongside the wheel and sdist, rather than being
  generated before the file exists. **One bundle file covers every subject** - confirmed
  in `actions/attest`'s own bundled `dist/index.js` at the pinned SHA (not its README):
  `subjectFromInputs()` collects all matched files into one array before a single
  `createAttestation()` call, and `bundle-path` names that one file.
  **This closes only the workflow half, and it does not retroactively touch either
  existing release.** Re-derived from `checks/evaluation/signed_releases.go` at the same
  pinned revision: `uniqueReleaseTags` accumulates every release regardless of provenance
  outcome, so the score is `floor(sum(releaseMap.values()) / total_unique_releases)`. The
  next tag cut under this fixed workflow scores `floor(10/3) = 3` over the two existing
  releases plus itself - not `floor(10/2) = 5`, since `on: push: tags: v*` cannot
  re-trigger this workflow on an already-existing tag to backfill either one. Reaching a
  materially higher score needs one of two separate, NOT-performed-here actions: a manual
  out-of-band `gh release upload` of a freshly generated `.intoto.jsonl` onto each existing
  release (this is genuinely possible today, unlike a workflow re-run - it is simply a
  different action than the one this change makes), or enough further tagged releases
  under the fixed workflow that the 5-release lookback window becomes dominated by
  provenanced ones.
- **A path-scoped guard blocks Dependabot from ever editing
  `environments/requirements-ci-render.txt` again (A5).** That file is tier 4
  (`CONTRIBUTING.md`'s dependency-tier table): hand-maintained via `pip download` + `pip hash`,
  with no `.in` source, so `tools/check_lockfile_freshness.py` cannot see it - it only walks
  `LOCKFILE_PAIRS`, which this file is deliberately not part of. `.github/dependabot.yml`'s
  `ignore:` list is the only lever Dependabot itself offers, and it is keyed by **package name**,
  so it can only ever be reactive: it protects a transitive dependency once someone has already
  been bitten by Dependabot reaching it and named it. Three names (`fastjsonschema`, `nbformat`,
  `pygments`) reached this file in a single 2026-08-24 cycle despite two direct entries
  (`ipykernel`, `nbclient`) and one earlier transitive one (`platformdirs`) already on that list -
  a name-keyed guard cannot protect a target reached transitively by a name it has not seen yet.
  A new step in `.github/workflows/dependency-lockfile-check.yml` blocks the actor from touching
  this path at all, independent of which package moved: if the PR author is `dependabot[bot]`
  and the diff touches `environments/requirements-ci-render.txt`, the check fails with a message
  pointing at the correct fix (add the package name to the ignore list, then update the file by
  hand in a separate PR). Uses `pull_request.user.login`, not `github.actor`, for the same
  reliability reason `pr-review-check.yml` already documents for its own bot allowlist.
- **`persist-credentials: false` added to 19 `actions/checkout` steps across 12 workflow
  files.** The repository has **21** checkout steps across **14** files (`security.yml` holds
  6 and `ci.yml` 3, which is why the file count and the step count differ). `scorecard.yml`
  already carried the setting, so **20 of the 21 are now explicit** and exactly one is left at
  the default. Verified individually per step, not assumed: each was checked for a
  post-checkout `git push`/`git fetch`/git-credential need before being changed, and a sweep
  for `git (push|fetch|pull|clone|ls-remote|submodule|tag|commit|remote)` across every
  workflow returns exactly one credential-needing call. That call is the deliberate exception:
  `dco.yml`'s `check_dco` job runs `git fetch origin "$BASE_REF"` after checkout and is a
  required status check, so it keeps the default. **Corrected 2026-10-09:** that fetch needs
  no credential, because the repository is public (an anonymous fetch of `main` with no
  credential helper succeeds), so `dco.yml` now sets the option too and all 29 checkout
  steps are explicit; see the newer `### Security` entry. Operations on already-fetched local refs
  (`git diff`, `git log` in `pii_scan.yml` and `doc_commit_refs.yml`) are unaffected, because
  the setting removes the stored credential rather than any ref. Closes the `GITHUB_TOKEN`
  exposure window flagged alongside SEC-14/F1, which was `.github/workflows/release.yml`'s
  **then-unpinned** build tooling. **Corrected:** this sentence used to say `94f20cc` fixed
  that half and the step had installed the build backend with `--require-hashes` ever
  since. `94f20cc` hash-pinned the `build` frontend only; the backend it installs,
  setuptools and wheel, was still downloaded unhashed into `build`'s isolated environment
  until the release-build entry above. The token no longer sits in `.git/config`
  while third-party or unpinned code runs in the same job, for every workflow that never
  needed it there.
- **The build-system setuptools floor no longer permits a version this repo documents as
  vulnerable (SEC-14).** `pyproject.toml`'s `[build-system].requires` allowed
  `setuptools>=61.0.0`, while `requirements.in:21` pins `84.0.0` and records that
  **83.0.0 closes GHSA-h35f-9h28-mq5c** (a MANIFEST.in exclusion bypass in sdist via
  Unicode NFC/NFD normalization collision on macOS APFS/HFS+). A PEP 517 build isolates
  its backend and resolves it from that floor rather than from the lockfiles, so the two
  statements disagreed about the same package. Raised to `>=83.0.0`, which states the
  security requirement rather than tracking the pin, so the floor does not need editing
  every time the pin moves. Cannot break a resolve: both `requirements.txt` and
  `environments/requirements.lock` already resolve `setuptools==84.0.0`.
  `>=83.0.0` rather than `>=84.0.0` because the floor should state the security
  requirement - the advisory's patched version - rather than track a pin it would then
  have to follow on every bump.
  **A draft of this entry justified that choice with a false mechanism, and the
  retraction is the useful part.** It claimed `>=84.0.0` "would have refused, breaking
  local builds" because the development machine carries setuptools 83.0.0. That is
  wrong: PEP 517 builds are ISOLATED, so pip provisions the backend into a fresh
  environment and the ambient setuptools is never consulted. Measured both directions -
  a probe package pinned `>=84.0.0` builds cleanly under an ambient 83.0.0, and under
  the floor actually shipped here pip resolves and installs `setuptools-84.0.0` into the
  isolated environment regardless. The ambient version is irrelevant to both, so the
  claim was not merely a wrong prediction about `>=84.0.0`; it mis-described the shipped
  behaviour too. **The entry contradicted its own preceding sentence**, which states the
  isolation mechanism correctly.
  The verification cited for it was also measuring the wrong thing: calling
  `setuptools.build_meta.prepare_metadata_for_build_wheel` directly executes the backend
  in the AMBIENT environment and bypasses isolation entirely, so it never exercised the
  floor. Replaced with a check that does: `pip wheel . --no-deps` builds `sestrav`
  successfully and its isolated environment installs `setuptools-84.0.0`. Nothing in this
  repository disables build isolation (no `--no-build-isolation`, no
  `PIP_NO_BUILD_ISOLATION`) or redirects what it resolves (no `PIP_CONSTRAINT` - which
  constrains resolution *inside* isolation rather than switching it off), so no build
  path evades the floor. **That last sentence stopped being true with the image-lock,
  CI and release-build entries above:** all three Dockerfiles now build with
  `--no-build-isolation`, as does `iedb_benchmark.yml`'s editable install (CI entry
  above), and so does `release.yml`, with `build --no-isolation`. `build` still checks
  `[build-system].requires` against its environment and refuses a setuptools below this
  floor; pip, in the images and in iedb's install, neither installs nor checks it
  (measured on pip 26.2.1, the
  images' bootstrap: a package requiring `setuptools>=99` and `wheel` installs under
  setuptools 84.0.0 with no `wheel`, and only `--check-build-dependencies` makes it fail).
  Those builds use the locks' setuptools 84.0.0, so the floor is still met, but by the
  pin rather than by pip: `tests/test_images_install_only_hashed_dependencies.py` checks
  that the setuptools each image's lock pins satisfies `[build-system].requires`, and
  separately `tests/test_dependency_floors_match_pins.py` holds `requirements.in`'s pin to
  this floor and `tests/test_dependency_tooling.py` holds
  `environments/requirements-lock.in`'s own `setuptools>=84.0.0` to the advisory's 83.0.0.
  `tools/check_lockfile_freshness.py --check` and `tools/check_hash_pins.py` both stay
  green (10 lockfile pairs fresh, 13 manifests hash-pinned).
- **`load_verified_joblib` unpickles the bytes it verified, and requires a checksum by
  default.** It hashed the artifact by path, compared library versions against the
  provenance sidecar, then called `joblib.load(path)`, which opened the file again, so a
  file replaced after the hash and before that second open was deserialized unchecked. A
  test that swaps the file inside the version check, which runs in that window, loaded the
  swapped object on `main`. The file is now read once, by a new `read_verified_bytes`
  that hashes the buffer it returns, and `joblib.load` reads that same buffer, at the cost
  of one in-memory copy of the file during the load. This closes the window between
  hashing and unpickling the artifact. It does not cover the manifest or the sidecar,
  which are separate files read by path, nor torch checkpoints: where their checksum is
  verified, `torch.load` still reopens the path afterwards. `required_checksum` now
  defaults to `True`, which all 15 calls in `src/`, `functions/`, `scripts/` and `app/`
  already passed, so a call that omits it raises when the manifest
  or its entry is missing; `required_checksum=False` still loads such an artifact and logs
  the skip. A manifest entry that is not a mapping now raises `ArtifactIntegrityError`
  instead of `AttributeError`. `read_verified_bytes(..., required=False)` is the same
  opt-out under the new function's parameter name, so the blocking semgrep rule
  `sestrav-require-verified-joblib-load`, which flagged only `joblib.load(...)` and
  `load_verified_joblib(..., required_checksum=False)`, now flags it too, in both the
  keyword and the positional spelling, with fixtures in `semgrep-rules/sestrav-custom.py`
  for the two positives, for `required=True` and for a call inside a body the rule exempts
  by name. `verify_artifact_checksum(..., required=False)` stays uncovered on purpose:
  `src/baseline_comparison.py` passes it legitimately, so a pattern for it would fire on
  code that is correct. `docs/threat_model.md`'s T2 credited `ModelRegistry`'s
  expected-feature check, which runs after deserialization; it now names this loader and
  both opt-out spellings the rule flags, and what they leave uncovered. Tests:
  `tests/test_load_verified_joblib_reads_once.py`; seven mutants, each undoing one part of
  the fix, all make the tests fail. The swap test accepts a refusal only when the error
  names the failed checksum, so a loader that raised `ArtifactIntegrityError` for an
  unrelated reason would fail it instead of passing it vacuously.
- **`torch.load(...)` weights_only=True now enforced by test, not just by manual audit**
  (`tests/test_torch_load_weights_only.py`, SEC-13). A prior sweep found every runtime call
  site already pinned `weights_only=True`; that was a one-off finding with no standing check
  behind it. The AST-based test walks every tracked `.py` file and fails on any `torch.load`
  call that does not pin `weights_only=True`, converting a documented mitigation for T2
  (`docs/threat_model.md`) into an enforced one. Mutation-verified.
  **The test ships with an EMPTY allowlist, and the correction that emptied it is the
  point.** It was first written listing the two dev-only checkpoint tools the original
  sweep had accepted (`scripts/inspect_checkpoint.py`, `scripts/resave_checkpoint.py`).
  Both are gitignored by bare basename in `.gitignore`, so they never appear in
  `git ls-files` and the enforcement scan could never reach them: the entries were inert.
  Worse, the guard policing the allowlist validated entries with `Path.is_file()`, which
  is true in a dev working tree and false in a fresh `actions/checkout` that materialises
  only HEAD - so the suite passed locally and would have failed the required
  `test (3.13)` job. The guard now decides membership from the same `git ls-files` set
  the enforcement scan uses, so the two environments cannot silently disagree again. All
  8 tracked `torch.load` call sites pin `weights_only=True`, so nothing needs exempting.
  A third test was added because an empty allowlist makes that guard vacuous: it asserts
  the scan actually covers a non-empty file set, so a git failure or a renamed import
  cannot report "no violations" while inspecting nothing.
- **The encoding rule is now enforced in CI, not only by a local hook**
  (`tests/test_encoding_ascii_output.py`, ENC-1). `.claude/rules/encoding.md` was enforced
  solely by `scripts/hooks/pre-commit` Gate 3 - a *local* hook that does not run on a fresh
  clone, in CI, or for anyone who has not installed it - and nothing under
  `.github/workflows/` checked encoding at all. Gate 3 also scans for U+2014 only, while
  rule 2 bans a whole class. **Six tests**, all mutation-verified:
  (1) non-ASCII inside `print()`/logging calls, over every tracked `.py`;
  (2) non-ASCII in any non-docstring string literal, which catches text that reaches a stream
  *indirectly* - `promote_gnn.py` built its gate messages as `GateResult` fields and emitted
  them from a `logger.info` many lines away, which no scan of the logging call could see;
  (3) a guard keeping `NON_ASCII_LITERAL_ALLOWLIST` honest; (4) module docstrings routed into
  `argparse`, which prints them on `--help`; (5) an anti-vacuity floor; and (6) nine
  typographic characters - the **eight** rules 1-2 enumerate, plus U+2011 NON-BREAKING HYPHEN,
  which the rule does not name - across every tracked file carrying one of ten text suffixes.
  **The residual risk is stated rather than implied:** test (2) is exempted file-wide for
  three modules (`app/demo.py` and the two `external_validation_*_finalize.py`), and while
  their current non-ASCII is browser/PDF text or utf-8-pinned report bodies, both finalize
  modules *do* also `print()`, so a future literal there could reach a terminal uncaught. Each
  entry carries its measured reason in the test.
  The banned characters are built with `chr()`, not written out and not spelled as `\uXXXX`
  escapes: an escape hides the character from the raw-text scan while `ast.Constant` resolves
  it straight back, so the escape version passed only because the file was still untracked and
  would have failed on its own source the moment it was committed.
- **`SECURITY.md`'s CI gate map corrected against the live ruleset and workflow files,
  not the prior draft.** Three inaccuracies fixed: (1) Dependency Review's severity was
  stated as `fail-on-severity: high`, the workflow is `moderate`; (2) Bandit and
  Dependency Review were labeled "Blocking" although neither is a required status check
  on `Protect Main Branch` (ruleset `16846770`) or its `CodeQL`-only code-scanning rule -
  both still fail their own CI job on a finding, which is a different guarantee than
  gating the merge button, and the doc conflated the two; (3) "Advisory findings never
  turn CI red" contradicted the document's own later description of pip-audit's
  fail-closed step. All three verified live via `gh api` against the actual ruleset
  before the text was rewritten.

  **Superseded 2026-09-09; recorded here 2026-09-13.** The required-status-check half
  of (2) no longer holds for Bandit. Ruleset version `49212955`, applied
  2026-09-09T20:31:45-04:00, added `Bandit Security Scan` and `CodeQL Static Analysis`
  to the required contexts, taking the count from five to seven. The entry above was
  true when written: the version then in force, `47339826`, carried neither. Bandit now
  does hold the merge button.

  The rest of (2) still stands, and the distinction matters. Bandit remains absent from
  the code-scanning rule, which is still `CodeQL`-only, so Bandit gates as a required
  STATUS CHECK and not through code scanning. Dependency Review is required by neither
  mechanism. Re-measure both rather than quoting this, with
  `gh api repos/Gavin-Borges/SESTRAV/rulesets/16846770/history`.

  Note the four-day gap between the ruleset change and this note. Every carrier in the
  tree dates the promotion to the day the DOCS were corrected, 2026-09-12 or 09-13; the
  ruleset version history above is the only record of when it actually happened, and
  until now no tracked file stated it.
- **Log forging closed in the scoring API (CWE-117, CodeQL `py/log-injection` alert
  #79, `api/main.py`).** `api/main.py` is the project's only HTTP entrypoint, and its
  two exception handlers interpolated request-derived values straight into a log
  record whose format is one line per record, so a CR or LF in a field could append a
  fabricated second line to an audit trail. **Reported honestly: this was NOT
  exploitable.** Both fields carry anchored Pydantic patterns, and pydantic 2.13.4
  compiles them with the Rust regex engine, which rejected every CR/LF payload tested.
  But that protection was incidental rather than designed, and it is engine-dependent:
  the identical anchored pattern under Python's own `re.match` ACCEPTS a trailing
  newline (`re.fullmatch` does not), so widening `_ALLELE_PATTERN` to admit HLA-C or
  three-field alleles - a routine change that would not look like re-opening a
  log-forging hole - would have made it live. A `_sanitize_for_log()` helper now
  strips CRLF, bare LF and bare CR and truncates to bound one record, and both sinks
  use lazy `%s` args. `exc` is sanitized alongside the two named fields because it is
  raised from the caller's own peptide and allele and can echo them back verbatim
  (`PeptideNotInPanelError(sequence)` is the in-repo proof); sanitizing only the named
  fields would have cleared the alert while leaving the channel open. Seven tests
  (`tests/test_api_log_injection.py`), all mutation-verified, including an AST guard
  that fails if any request-derived value reaches a log record unsanitized.
  **Why the alert appeared now on code unchanged since 2026-06-13:** commit `1b74c9f`
  enabled the `security-extended` query suite 55 minutes earlier (committed 03:17:17Z),
  and the alert was raised by that suite's FIRST run on `main` - alert #79's `created_at`
  is 04:12:35Z, the same timestamp as the first 50-rule analysis, so the lag from landing
  was zero. The rule count on `main` went from 43 to 50 in that step. The alert is that
  hardening working, not a regression.
- **`.github/workflows/security.yml`'s SEC-3 comment corrected: it claimed CodeQL "is
  advisory here rather than a merge blocker" and that is false.** Verified live:
  ruleset `16846770` carries a `code_scanning` rule naming `CodeQL` with
  `security_alerts_threshold: all`. CodeQL blocks on alerts a pull request introduces.
  The comment stated the opposite while justifying a trade that depends on it, and it
  contradicted the corrected `SECURITY.md` gate map in this same change set.
  **Its twin 190 lines below was corrected in the same pass**, because fixing one and
  leaving the other is how this class survives: the `Fail on unaccepted lockfile
  advisories` step claimed "this is the step that is supposed to block a merge". It
  cannot - `pip-audit` is not one of the ruleset's required status checks (four at the
  time of that pass, five since `Cited lines still hold their content` was added later the
  same day; the count is corrected here rather than left to contradict the entry below), so a red
  job there does not gate the merge button, exactly as the corrected pip-audit row in
  `SECURITY.md`'s CI gate map says. The comment now states what the step really does: it
  fails the job closed, which is a visible signal, not a merge gate.
- **`tools/apply_protection.sh` disabled: running it would have blocked every merge.**
  It looked up the ruleset by the name `"Protect main"`, but the live ruleset is
  `"Protect Main Branch"`, so the lookup missed, the method fell through to `POST`, and
  it would have CREATED A SECOND ruleset rather than updating the existing one. That
  new ruleset required a status check context `"SESTRAV CI / test (3.13)"` which
  nothing reports - verified against PR #283's head, where the four real contexts all
  report under app `15368` and no `SESTRAV CI / ` prefix exists anywhere. Rulesets are
  additive, so the result would have been a merge button pending forever, not a
  security downgrade; recorded that way deliberately rather than as the scarier claim.
  Two further divergences found while verifying: the bypass actor was written as
  `actor_type: "User"` where live is `RepositoryRole` id 5, and `require_linear_history`
  would have started rejecting the merge commits this repo actually uses. The script is
  now inert (banner plus `exit 1`) and carries the fully verified live payload as an
  inert reference block, machine-diffed against a live `gh api` GET: **6/6 writable
  top-level keys and 34/34 leaf fields, zero missing, zero extra, zero value
  mismatches** (read-only fields - `id`, `node_id`, `_links`, `created_at`,
  `updated_at`, `source`, `source_type`, `current_user_can_bypass` - are excluded as
  not writable). An earlier draft said "14/14 fields machine-diffed". **14 is a real
  number - it is the live GET's top-level key count, 6 writable plus the 8 read-only
  fields listed above - but it counts fields ACCOUNTED FOR, not fields diffed, and the
  8 read-only ones were excluded rather than compared.** The two quantities are
  different and the draft did not say which it meant. Recorded because the first
  attempt to fix this went too far in the other direction, calling 14 "invented"; it
  is not invented, it is mislabelled, and 6 + 8 = 14 is checkable in one command.
  **Reconciling it into a working applier was rejected, and the reason matters:** a
  ruleset update is a full-replace `PUT`, and the live `pull_request` rule carries
  `require_extra_approval_for_unattributed_changes`, a field absent from the documented
  write schema. Omitting it may silently reset a live protection and sending it may be
  rejected - and telling those apart requires making the very write that could break it.
  One field outside the documented schema also proves a GET can carry fields a
  hand-built payload would drop, so the GitHub UI is now recorded as the source of truth.
- **The semgrep tool lock moves pyjwt from 2.13.0 to 2.15.1, closing the twelve
  Dependabot advisories (one critical, five high) raised against
  `environments/requirements-semgrep.txt`, and the eleven of them on which OpenSSF
  Scorecard's Vulnerabilities check (code-scanning alert 15) scored 0.** A thirteenth,
  GHSA-gvp8-978c-rx2q (pyjwt 2.11.0 to 2.13.0), was published on 2026-09-30 before this
  merged and closed with them. semgrep 1.166.0
  through 1.178.0 (1.177.0 pinned when this landed; 1.178.0, the latest on 2026-09-30,
  since, compiled with the same override and re-measured to identical scans) declare
  `pyjwt[crypto]~=2.13.0`, so no available semgrep upgrade reaches a patched pyjwt, a floor
  would make the spec unsatisfiable, and a hand-edited pin had already failed both semgrep
  jobs at install time; the only other route, downgrading semgrep to 1.156.0 or earlier,
  was rejected. The `semgrep` spec now compiles with a uv override file,
  `environments/semgrep-overrides.txt`, that lifts pyjwt and nothing else, bounded to the
  measured `2.15` series, and both semgrep installs in `security.yml` pass `--no-deps`,
  since a resolving install of a lock that contradicts semgrep's own metadata fails with
  ResolutionImpossible (measured: exit 1 without the flag, 0 with it). Measured before
  adopting it, semgrep 1.177.0 on Linux and Python 3.11 against the same tree under pyjwt
  2.13.0 and 2.15.1, the latter installed from the committed lock: the blocking
  custom-rules scan returned 0 results and 0 errors over the same 189 files under both, and
  the advisory `p/python` scan returned the same 3 SARIF results, all suppressed in source
  by `nosemgrep`, with the same 154 rules loaded. Every `semgrep scan` imports pyjwt,
  because semgrep's CLI loads its `mcp` command eagerly, so pyjwt's import-time
  initialisation runs on every scan; after import, a tracer wrapping pyjwt's public
  functions, methods and module-level aliases logged 0 calls through both scans under both
  versions, while logging encode, decode and get_unverified_header in a control run. The
  retired-override guard in `tests/test_dependency_tooling.py` now names this as its single
  permitted exception, and new tests fail if the override names anything but pyjwt, if the
  lock pins a pyjwt its override does not admit (a recompile that does not pass the
  override walks it back to 2.13.0, which Dependabot's grouped `/environments` updates
  are expected to do), or if any `pip install` of the lock in `.github/`, a
  `Dockerfile*`, the `Makefile` or a `scripts/`/`tools/` shell script lacks its own
  `--no-deps`, with backslash continuations joined, comments ignored and chained commands
  split. `CONTRIBUTING.md` and `ARCHITECTURE.md`, which said no tier compiles with an
  override, now name this one.
- **Seven tool lockfiles are now compiled for the Python of the CI jobs that install
  them.** `tools/update_dependencies.py` compiled `ci-build`, `ci-mypy`, `ci-pytest-cov`
  and `ci-ruff` for 3.11 while their jobs run 3.13, `pip-audit` and `semgrep` for 3.12 and
  `security` for 3.13 while their jobs run 3.11. `uv pip compile --python-version`
  resolves for that interpreter only, so such a lock can carry a package the job's
  Python never needs or miss one it does. Recompiled for each job's Python, six locks
  change only their header and `requirements-ci-pytest-cov.txt` drops `tomli`, which
  Python 3.13 does not need. Each was then installed with its CI job's own flags on that
  job's Python in a fresh Linux venv, and each tool installed and reported its version. The new
  `tests/test_tool_locks_match_their_job_python.py` parses every workflow, finds the jobs
  that install each managed lock, and fails when the lock's compile target is not their
  Python; the runtime and `ci` locks, which a Python matrix installs by design, must
  target one of the matrix versions. Against the previous tool settings it fails exactly
  these seven.

- **`tools/check_dismissal_justifications.py` no longer forwards its bearer token across
  an HTTP redirect, and no longer accepts a response served from any host but
  `https://api.github.com`.** The `GITHUB_TOKEN` / `GH_TOKEN` route set `Authorization` as
  an ordinary request header, which urllib's redirect handler copies into the follow-up
  request for whatever host the `Location` names. A test replaying the gate's own request
  through urllib's real redirect handler, against two loopback servers on different ports,
  showed the token arriving at the second one. It is now an unredirected header: the first
  hop still carries it and the second does not. The existing guard refused any URL but
  `https://api.github.com` before the first request, but urllib still followed a redirect
  and the tool parsed whatever came back, so a redirect to another host answering `200 []`
  would have read as a clean census of zero alerts. The URL the response was finally served
  from is now held to the same scheme and host, and anything else exits 2 (could not run).
  One consequence: a same-host redirect, such as GitHub's 301 for a renamed repository, is
  also followed without the token, so the follow-up request is unauthenticated and any
  error it draws exits 2. The advisory workflow passes `--repo "${GITHUB_REPOSITORY}"`, the
  canonical name, so it does not depend on such a redirect.
### Added
- **All seven custom semgrep rules now prove in CI that they still fire, and
  `.semgrepignore`'s scope is pinned.** The fixture files that exercise
  `semgrep-rules/sestrav-recurring.yml` are listed in `.semgrepignore`, so the blocking
  `Semgrep Custom Rules (blocking)` job never scanned them and stayed green whether or not a
  rule still matched anything; the three security rules in `semgrep-rules/sestrav-custom.yml`
  (unsafe `pickle.load`, raw `joblib.load`, `shell=True`) had no fixture at all. A new
  fixture, `semgrep-rules/sestrav-custom.py`, gives each of those three positive and negative
  lines, with constant inputs only, never imported or executed. A new step runs
  `scripts/check_semgrep_rule_fixtures.py`, which names the fixtures explicitly (bypassing
  `.semgrepignore`) and fails unless semgrep reports exactly the lines their `# ruleid:`
  annotations name and none of their `# ok:` lines, and every rule semgrep ran against the
  fixtures (its `--time` rule list) has a `# ruleid:` fixture. It also fails, as could not
  run, when semgrep skips a rule or reports an error. The step runs even when the blocking
  scan fails. A rule in a language no fixture uses never runs there, so
  `tests/test_check_semgrep_rule_fixtures.py`, which runs in the required `test (3.13)` job,
  parses every rule file under `semgrep-rules/`, at any depth, and fails on a duplicate rule
  id or on a rule with no `# ruleid:` line. The `.sh` fixture now carries commented-out
  copies of three bad lines, so the comment exclusion those rules share is tested too. A new
  test, `tests/test_semgrepignore_scope.py`, fails if `.semgrepignore` hides anything but
  `tests/` and annotated fixtures, or if a second, nested `.semgrepignore` appears, since
  semgrep honours those as well. Raised as LOW-2 and LOW-3 by the security review of the
  composed #727-#731 diff. The new step does not block a merge by itself: `Semgrep Custom
  Rules (blocking)` is not one of the ruleset's required contexts.
- **`.mailmap`, correcting the recorded authorship of nineteen commits without rewriting any of
  them.** Nineteen commits made between 2026-08-16 and 2026-08-17 carry the author and committer
  identity `Test <test@example.com>`, left by a git identity that was misconfigured for that
  two-day window. The work is substantive - it includes feature-mode 10, the `n_jobs` parallelism
  adoption, two Semgrep suppression repairs and the `matplotlib` packaging fix - and the
  repository is public, so a placeholder identity is what a reader currently sees against it.
  **The mapping is evidenced rather than assumed:** every one of the nineteen is GPG-signed and
  every signature verifies as good against the maintainer's key, so the signature establishes
  authorship while the author field records only the misconfiguration.
  **`.mailmap` rather than a history rewrite, deliberately:** the tracked documentation carries
  **190** commit citations at `710de46` that the required `Cited commits resolve` check verifies on
  every pull request, and rewriting history to repair a display string would invalidate every one
  of them.
  **The invariant, which is what a reader should hold on to: the mapping folds exactly 19 commits
  into the maintainer's total, wherever it is measured.** Absolute totals are quoted only against
  an immutable SHA, because they grow with the history: applied to `36e3d8d` - this branch's
  merge-base, and `origin/main`'s tip when the mapping was written - it moves the maintainer from
  **792** to **811**. The one genuine external contributor is **not** remapped (4 commits,
  unchanged).
  **AMBIGUITY CORRECTED IN-BRANCH 2026-08-24.** This entry originally read *"now reports 811
  commits for the maintainer where it reported 792"*. **Both figures are correct**, and they are
  the right pair to quote - `origin/main` is the published history the mapping exists to fix - but
  the sentence never said **which history it measured**, so a reader who ran the stated command on
  this branch would get a larger number - the branch carries maintainer commits of its own - and
  reasonably conclude the entry was wrong. The frame is now named.
  **This correction then went stale twice inside its own pull request, which settles the design
  question rather than embarrassing it.** A draft quoted the branch tip as `809 -> 828`; rebasing
  onto a main that had advanced by two commits made it `810 -> 829` before review. The same rebase
  rewrote every SHA on the branch, orphaning four `710de46` citations - **caught by the
  `Cited commits resolve` gate, which is precisely the invalidation this entry cites as the reason
  not to rewrite history** - and shifted the mapped total at that commit by one more. **A count
  anchored to a moving ref cannot be kept true by being careful.** Hence the invariant above, and
  hence absolute totals bound only to `36e3d8d`, which is a permanent ancestor of `main` and cannot
  shift under a rebase.
  **A first attempt at this correction over-corrected, and that is the part worth keeping.** It
  asserted that `811` "describes no state this repository has ever been in" and that both figures
  were wrong - reasoning that `792` was a stale merge-base baseline and `792 + 19` was therefore
  arithmetic on it. **That was itself false**, and it was false in the direction that made the
  original author look worse. `git shortlog -sne 36e3d8d` returns exactly 811 with this `.mailmap`
  present. **The retraction was drafted before its own instrument was tested**, which is the same
  error one layer up.
  **The instrument is the durable finding here, and it is easy to get wrong:** `git shortlog`
  **always** applies the mailmap, and `-c log.mailmap=false` does **not** turn it off - both
  spellings returned the mapped figure, differing from the unmapped one by exactly 19 at every SHA,
  which is what exposed it. The reliable unmapped instrument is
  `git log --no-use-mailmap --format='%ae' <sha>`, which resolves `36e3d8d` to 792 maintainer plus
  19 `test@example.com` rather than a single mapped 811. An earlier measurement appeared to
  disable the mapping only because it ran from a branch that had no `.mailmap` in its working tree
  at all - git reads that file from the **worktree**, not from the commit being logged, so the
  same command silently means two different things depending on what is checked out.
  **The `189` above was a genuine off-by-one:** it was measured immediately before `710de46` was
  written, and the act of writing that entry added the 190th citation. Confirmed at 190 by running
  `scripts/check_doc_commit_refs.py` against a detached worktree pinned to `710de46`. Counts are
  now stated with the SHA they were measured at, because both of these figures grow with the
  history and a floating count goes stale by construction.
  **Why no gate caught it, which is the durable part:** the DCO check verifies that a
  `Signed-off-by:` trailer matches the commit author. These commits are signed off by
  `Test <test@example.com>` *and* authored by `Test <test@example.com>`, so they are internally
  consistent and DCO passes. Nothing asserts that the author is a person who exists.
  **Consistency and correctness are different properties, and only the first was being checked.**
- **Feature mode 10, the binding-only ablation arm (`2e8e75a`, 2026-08-16).** Recorded here
  retrospectively: it shipped without an entry announcing it, and appears in this file only
  incidentally, inside a later D29 entry that lists `FEATURE_COLUMNS_10` among the production
  feature-set constants and so presupposes a mode the changelog never introduced.
  SESTRAV's design thesis is that
  physicochemistry adds value beyond MHC binding alone, but Table 1 measured that increment in
  only one direction (mode 21 physico-only -> mode 31 physico+binding). No arm measured the
  converse. Adds `FEATURE_COLUMNS_10` (the ten existing `BINDING_ALLELE_COLUMNS`, no
  physicochemistry and no `peptide_length`) and `prepare_features_10`, wired into
  `train_classifier.py`'s dispatch and `--feature-mode` choices and into
  `scripts/batch_experiment_runner.py`'s `VALID_FEATURE_MODES`, following the same pattern as
  every other mode so it runs through the identical peptide-grouped CV path and is directly
  comparable. The commit adds the arm only; it reports no measured number.
- **Seven runtime dependencies that the packaged code has always imported but never declared.**
  An AST audit of every module-scope import across the three packaged trees (`sestrav/`, `src/`,
  `functions/`) found `biopython`, `mhcflurry`, `PyYAML`, `scipy`, `xgboost`, `openpyxl` and
  `networkx` imported but absent from `[project].dependencies`. Two of them are reached by
  `sestrav predict`, the flagship command: `src/cli.py`'s `cmd_predict` imports all four
  `functions/stage*.py` modules, of which stage 1 imports biopython and stage 2 imports mhcflurry.
  A `pip install sestrav` would therefore have failed at stage 1 on a clean environment. The gap
  was in the metadata a PyPI consumer resolves, not in CI - all seven are already pinned in
  `environments/requirements.lock`, which is why no test ever caught it.
- **An eighth undeclared dependency in the same class, found 2026-08-16 while re-verifying the
  fix above: `matplotlib`.** It was declared, but only in the `demo` extra, which the 2026-08-14
  audit did not distinguish from `[project].dependencies` - a package present anywhere in
  `pyproject.toml` passed it, even in the wrong scope. `functions/stage4_immunogenicity_scoring.py`
  imports it at module scope and `score_immunogenicity()` unconditionally writes two PNGs on every
  call, so `sestrav predict` reaches it on every run, not just when plotting is wanted. Moved to
  `[project].dependencies`; a new regression test
  (`tests/test_predict_path_dependencies_declared.py`) statically checks every module-scope import
  reachable from the CLI's four subcommands against the declared core dependency set, and the
  release workflow's pre-publish and post-publish smoke tests now import all four
  `functions/stage*.py` modules (previously only stage 1) so this class cannot recur silently
  before a tag is cut.
- **A `CITATION.cff` consistency gate on the release workflow.** Nothing in CI, the tests, the
  scripts or the integrity harness referenced that file, which is how the W6 "phantom release"
  arose: `CITATION.cff` advertised a version and date for which no tag existed. The tag job now
  fails unless `CITATION.cff`'s `version` matches the tag and its `date-released` is a real ISO
  date that is not in the future. Both `pyproject.toml` and `CITATION.cff` are now reported
  together, so a mismatched release surfaces every offending field in one run rather than one
  per attempt.

### Fixed
- **`query_netchop`, `query_tapreg` and `get_predictor_dataframe` raise
  `PredictorUnavailableError` when `mock_fallback=False` and the live server returns no score
  for any peptide, instead of returning mock scores.** Three return sites, NetChop's failed
  submission, NetChop's exhausted polling and TAPreg's exhausted retries (including the UCM
  VPN restriction page), emitted generated mock scores although the caller had asked for live
  ones, so a request for live predictions could not tell an outage from a result. The error
  chains the last network exception as its cause, and the VPN page gets its own message. A
  partial answer is still returned, not raised: peptides a server omits come back empty, or
  NaN in the data frame. `mock_fallback=True` is unchanged: it skips the network entirely,
  as before, and the docstrings now say so instead of "if the query fails". The default
  values are unchanged, but `query_netchop`'s default is `mock_fallback=False`, so **a bare
  `query_netchop(peptides)` call now raises on an outage where it used to return mock
  scores**; `query_tapreg` and `get_predictor_dataframe` default to `True`. The only
  production caller, `scripts/precompute_antigen_processing.py`, passes `True` to both
  queries, and its comment no longer says the live paths fall back to mock scores. Eleven
  tests that asserted or relied on the silent fallback now expect the error; three new tests
  drive `get_predictor_dataframe` with both servers down, with only TAPreg down, and with a
  partial answer, and four more pin, at the query level, a partial answer from each server,
  the VPN error's cause, and that a submission error is not chained onto a later polling
  failure.
- **`immunogenicity_score` had no range check between a model's `predict_proba` output and
  everything downstream that treats it as a `[0, 1]` probability - calibration, thresholding,
  the ranked CSV, and (once promoted) `api/main.py`'s response model (LRF-1).** A model loaded
  with a ranking objective returns raw margins outside `[0, 1]` instead of a probability, and
  nothing caught it: `models/xgb_50feature_integrated.joblib` is an `XGBClassifier` with
  `objective='rank:pairwise'`, and in `results/local_test_sweep_2026-08-21/merged_leaderboard.csv`
  a mode-50 sweep records `mean_score` between **-4.38 and -4.20** across 40 rows (5 seeds x 8
  panels), against rf+mode50's normal 0.686 to 0.702. That run was still recorded as a success,
  and the mechanism is checkable in tracked code rather than only in that ledger:
  `scripts/batch_experiment_runner.py` sets `status = "SUCCESS"` on the existence of a ranked CSV
  alone, with no check on the values inside it - the exact silent-wrong-value shape this entry
  closes.
  **Fails loudly instead**, at the single point every scoring branch in
  `functions/stage4_immunogenicity_scoring.py` converges (before calibration, before the ranked
  CSV is written): out-of-range **and non-finite** values raise `RuntimeError` naming the model
  path and the observed range, rather than propagating a value nothing downstream can distinguish
  from a genuine low-confidence score. `scripts/batch_experiment_runner.py` already catches and
  records `status=FAILED: RuntimeError` with the message in `notes` for any pipeline exception
  (its `except Exception` is broad, and `pipeline.py`'s `run_pipeline` carries no `try` of its own,
  so the error propagates), so this needed no caller-side change to turn the false `SUCCESS` into
  an honest `FAILED`.
  **Not a copy-paste of `api/main.py`'s guard**: that is a Pydantic `Field(ge=0.0, le=1.0)` on an
  **API response model**, not on this array write, so the *bound* transfers but the mechanism does
  not - the stage-4 write needed its own check. (The API does its own scoring and never imports
  `score_immunogenicity`, so the two enforce the same bound on separate paths.)
  **`NaN` is covered deliberately, and finding that it was not is why this guard is `~isfinite`
  rather than a bare pair of comparisons.** `(x < 0) | (x > 1)` is `False` for `NaN`, so the first
  version of this check passed a `NaN` score straight through to ranking - as undetectable
  downstream as the negative margin the entry exists to stop, and reachable on the PyTorch branch,
  where `_load_pytorch_model` divides by `scaler_scale + 1e-10` with no finiteness check.
  The PyTorch path is otherwise bounded by construction (`_load_pytorch_model` applies a sigmoid,
  which cannot leave `[0, 1]` for finite input); regression tests confirm the joblib path now
  raises on negative margins, on values above 1, and on `NaN`, and that exact `0.0` and `1.0`
  remain acceptable.
- **Sixteen provenance digests were recorded from the Windows working tree instead of the
  committed blob, so they FAILed on files that were correct (D7).** With `core.autocrlf=true`
  a CSV or JSON artifact is CRLF on disk and LF in git, so a digest taken from the working
  tree is reproducible on exactly one machine. The provenance check compared that value
  against a blob every clone and every CI run computes differently, and reported a mismatch
  for artifacts whose content had never drifted. Fixed by pinning `text eol=lf` on all 16 in
  `.gitattributes` - which makes LF canonical on every platform - and re-recording each digest
  from the blob. A follow-up pass re-recorded the **15** `size_bytes` fields the first pass
  left at their CRLF values; pinning `eol=lf` is what promoted those from wrong-on-Linux to
  wrong-everywhere, so the two commits are one fix in two halves. (15, not 16, because the
  sixteenth sidecar carries no `size_bytes` field.) Every value recomputed via
  `git cat-file -s` and `git show | sha256sum` rather than copied from a report. The 17
  `.joblib` entries in the same manifests are gitignored, absent from HEAD, and deliberately
  untouched. **Measured effect on the integrity harness: 18 FAIL to 2.**
- **The Zenodo DOI manifest recorded a checksum for a file that had since been corrected, so
  the deposition would have failed its own verification (B3).** `docs/zenodo_manifest_v5.json`
  holds a second-order digest - a hash of a provenance sidecar, not of a dataset - and commit
  `9a94852` re-materialised that sidecar under a new `eol=lf` pin, changing its digest.
  **The mechanism is more specific than "it was missed", and an earlier draft of this entry got
  it wrong: `9a94852` DID update this manifest, in the same change - it just wrote the wrong
  value.** The digest it recorded,
  `93417a8c5f98da2430cb033c0cbb9c52cae2750469810d3eaae144cc2dcb7329`, is a real hash of a real
  prior state - the sidecar's content one revision earlier, at `ef7f532`. The sidecar's actual
  hash at that point was
  `c1fbf4ca6a63d39067922984431a140866899d7db19938376f7122cc50b48b3d`.
  **The fix was off by one revision**, which is exactly why it survived review: a plausible
  sha256 that verifies against nothing is indistinguishable from a correct one without
  recomputing it. (Digests are written in full here rather than abbreviated. An abbreviated
  hash is indistinguishable from a short commit SHA, and the required `Cited commits resolve`
  gate reads one as the other - a draft of this very entry failed on exactly that.)
  Traced rather than patched: `data/immunogenicity_dataset_v5.csv` is byte-identical across
  `ef7f532..9a94852`, so no dataset moved and no result is affected. All three manifest
  entries now verify against their committed blobs.
  **`docs/zenodo_deposition.md` carried the same wrong digest and is corrected in the same
  pass**, at two sites - a table row and, more seriously, an executable `sha256sum -c` block a
  maintainer is instructed to run before upload. Its other two digests were re-checked and were
  already correct. **Known coverage gap, left open deliberately and recorded here rather than
  silently closed:** the integrity harness reads no sidecar glob that would have caught either
  file, so nothing would have flagged them. Widening those globs is a separate change.
- **`SECURITY.md` and `docs/SCORECARD_REMEDIATION.md` both understated the branch protection
  by one required status check.** Both listed **four**; the `Protect Main Branch` ruleset
  requires **five**, the fifth being `Cited lines still hold their content`. (The ruleset id is
  recorded in both documents and is deliberately not repeated here: it is an eight-digit
  decimal that is also valid hex, so quoting it beside the word "commits" makes the
  `Cited commits resolve` gate read it as a dead short SHA. That is a false positive, but the
  gate is required, so the citation is written to avoid it rather than to argue with it.)
  Both were accurate when written and were invalidated
  a little over two hours later, when that check was added on 2026-08-22T19:14:42-04:00
  (2h06m after the commit that wrote them, 2h27m after it was authored - stated both ways
  because "about two hours" quietly rounds toward the shorter, more flattering window). The
  `SCORECARD_REMEDIATION.md` instance is the more serious of the two because that section
  states its own provenance as "every field below read from the live API", so the list was
  making a claim about how it was produced that had stopped being true. Both re-read from the
  live ruleset API on 2026-08-24 and corrected, and both now record the date they were read.
  **Note the direction: this correction makes SESTRAV look *better* protected, not worse** -
  an unusual direction for this repository's defects, and worth recording for that reason
  alone. **Two tempting explanations for it were tested and both are false, so neither is
  offered here.** (a) "It survived because errors in the flattering direction get caught
  quickly": refuted by the fuzzing.yml claim corrected in this same change set, which is
  maximally flattering and stood for **82 days**. (b) "`SECURITY.md` committing to a *count*
  is what made it checkable": refuted because `docs/SCORECARD_REMEDIATION.md` carries no count
  at all - it is a bare bullet list - and was caught in the same pass. Both lists *enumerate*
  the contexts, and enumeration is what a live API call refutes; the count was incidental.
  **What actually found it was re-reading the live ruleset instead of the document.** That is
  the only lesson this entry supports.

- **The pre-Amendment-7 leave-one-out cross-virus figures are no longer tracked (B1).**
  `results/loo_cross_virus_v5.{csv,json}` carried per-virus numbers that
  `docs/claims_register.md` D11 retracts as inflated by `allele_matched_nonbinder` decoys, and
  the CSV additionally held a bare `0.9368` in its HIV-1 `issr_25` cell - a token the retracted
  list already covers. They were force-tracked by two `!` negations in `.gitignore`, which are
  removed with them. **Verified before deletion, not after:** no tracked file cites either
  path. Every live consumer reads the surviving `_clean` variants, which are different files
  and are untouched; the certified leave-one-out mean of `0.463` recomputes exactly from
  `results/loo_cross_virus_v5_clean.csv` over its 9 rows.

- **`.github/workflows/fuzzing.yml` claimed to satisfy an OSSF Scorecard check that it does
  not, and the first attempt to retract that claim introduced a different false one.** The
  header asserted "This satisfies the Scorecard Fuzzing check". Measured live at the repo
  commit Scorecard actually analysed: Fuzzing scores **0**, reason "project is not fuzzed".
  **The retraction's replacement then asserted Scorecard has "no Python detector, so this
  suite cannot register no matter how it is written". Both halves are false.**
  `languageFuzzSpecs` in `checks/raw/fuzzing.go`, read at `ossf/scorecard` `c395761` - the
  exact revision behind the measured score - does map Python, to `PythonAtheris` on
  `import atheris`, and the map carries 15 language keys, so an enumeration of four marked
  "only" was wrong twice over. What Scorecard actually lacks is a detector for Hypothesis or
  any property-based Python library: narrower, and different. **Note the direction: the false
  version was the one that excused the repository**, converting a fixable gap into an
  unfixable one. It was caught and retracted before this branch was ever pushed.
  `docs/SCORECARD_REMEDIATION.md` is reconciled against the corrected reading in the same
  pass: three rows that credited an untracked and explicitly disabled automation script, or a
  scanner-version upgrade that changes which version runs rather than what the check measures,
  are corrected, and the legend is rewritten - it had defined the empty box as "requires
  manual GitHub UI action", which is not true of every row that uses it. **An earlier draft of
  this entry said "true of none of the four rows", and that overstated in the opposite
  direction: it IS true of row 4**, whose entire remaining gap is three live ruleset fields
  (`bypass_actors`, `required_approving_review_count`, `require_last_push_approval`) that are
  edited in the GitHub UI, and partly true of row 5. The replacement legend therefore says
  "not always a GitHub UI action" rather than denying the category - the narrowest wording the
  rows support. Every score,
  reason string and Warn detail quoted in the final document was re-verified against
  `api.securityscorecards.dev`. Two freshly added `file:line` citations were replaced with
  symbol citations after the repository's own citation gate rejected them.

- **`scripts/check_repo_status.py` crashed on a default Windows console, and the same latent
  defect sat in six other files (ENC-1).** Reproduced directly rather than inferred: under
  `PYTHONIOENCODING=cp1252` the script died at its first status line with
  `UnicodeEncodeError: 'charmap' codec can't encode character U+2713 (CHECK MARK)` and exited 1 - it was
  unusable on the platform its maintainer runs it on. An AST census of every tracked `.py`
  file found **26 runtime-emitted non-ASCII call sites across 7 files** - 13 of them in
  `check_repo_status.py` alone - by character: U+00B1 (9), U+2717 (7), U+2713 (6), U+00D7 (3),
  U+2264 (1). All 26 now use the ASCII forms the encoding rule
  itself names (`+/-`, `x`, `<=`, `[+]`, `[x]`); `[+]`/`[x]` match the `[!]` marker
  `check_repo_status.py` already used, so column alignment is unchanged, and `+/-` is already
  the form `src/ablation_study.py` and `src/gnn_benchmark.py` use.
  **Two further files were fixed under classes the emit-site scan cannot see, and they are
  the reason two of the new tests exist.** `src/verify/promote_gnn.py` had zero emitting call
  sites but seven U+00D7 occurrences, four of them built as `GateResult` `value`/`threshold`
  fields and printed by the scorecard's `logger.info` many lines later. And
  `scripts/precompute_self_similarity.py` carried U+00D7 in its **module docstring**, which it
  passes to `argparse` as `epilog=__doc__` - `PYTHONIOENCODING=ascii python
  scripts/precompute_self_similarity.py --help` died in `argparse._print_message` with
  UnicodeEncodeError and exit 1, the same signature as fa91670. It survived a cp1252 console
  only because cp1252 happens to map U+00D7; it is the single such case among the 27 tracked
  modules that route `__doc__` into argparse. **Nine files changed in total** - the seven
  carrying emit sites, plus these two.
  **A severity correction worth recording, because it inverts the intuition:** a prior
  register entry scoped this to U+00D7 and judged it "strictly less dangerous than an
  em-dash". Measured across four codecs, U+2713/U+2717/U+2264 fail to encode under `ascii`,
  `cp1252` **and** `latin-1`, while the *banned* U+2014 survives `cp1252`. The characters the
  rule never named were the more dangerous ones, and they sat in the highest-traffic file.
- **The manuscript called its own work "pan-allele" and the tree does not support it (claims
  register D29), a defect installed by D28's own correction one day earlier.** D28 re-narrowed the
  contribution claim onto the conjunction of a completed leave-one-out cycle with "pan-allele
  coverage", moving the paper's entire remaining differentiation onto the weaker conjunct. No
  production feature mode contains an allele-identity column (the production feature-set
  constants in `src/features.py` - `TRAIN_FEATURE_COLUMNS` for mode 21, `FEATURE_COLUMNS_10`,
  `FEATURE_COLUMNS_30`, `FEATURE_COLUMNS_31`, `FEATURE_COLUMNS_33`, `FEATURE_COLUMNS_35` and
  `FEATURE_COLUMNS_50`, plus the two variants `FEATURE_COLUMNS_30_ESM` and
  `FEATURE_COLUMNS_30_GRAPH`, which extend `FEATURE_COLUMNS_30` with embedding columns only:
  mode 21 is physicochemistry and length with no binding columns at all,
  mode 10 is the ten binding
  columns alone, modes 30/31/33/35 pair physicochemistry with those same ten, and mode 50 uses
  an expanded physicochemical set - what they share is not one column list but the absence of
  any allele identifier), and `hla_allele` never enters a production feature vector. It does
  reach two non-production sets - the mode-51 contact weights and the mode-166 pocket features -
  neither of which backs a published number; see claims register D29 and D30.
  The paper had already said so about itself in Section 3.2, "no allele-identity column enters the
  31-feature vector" (a sentence this pass also had to sharpen: it read "allele-specific", which is
  checkably wrong because mode 31 does carry ten per-allele binding columns, as Section 2.2 states),
  and its own population-genetics result calls the panel biased toward European
  reference populations and "motivating future expansion". Meanwhile `docs/paper.md` Section 1
  ("NetMHCpan 4.1 [4] and related pan-allele tools") used "pan-allele" in the strict
  allele-generalizing sense for NetMHCpan, as does reference 11's
  MHCflurry title, so one word was carrying two meanings in one document. The Abstract, Section 1, Section 4.1 and the front matter
  now make **no allele-coverage claim at all**: they state instead that binding features are
  computed against a ten-allele HLA class I panel and that no allele-identity feature enters the
  model. The `README.md` capability table row that scored SESTRAV against NetMHCpan, PRIME and
  pVACtools on this axis is now marked negative, with the reason in the cell. **No metric, artifact or bound claim
  changes**; the LOO and Tier A headlines both come from allele-blind modes and are unaffected.
  - **The first replacement text was itself rejected, which is why the wording is shaped this way.**
    It read "a nine-pathogen leave-one-virus-out benchmark **over** a ten-allele HLA class I binding
    panel", putting the corrected phrase in the same grammatical slot the wrong word had occupied
    and so still asserting a coverage scope. A `claims-auditor` NO-GO caught it before commit. A
    draft contrast against "the single allele of [1]" was removed for the same reason: [1] is an
    allele-specific model and this one is allele-blind, so the two are not comparable on that axis.
  - **Section 2.1's ten-allele sentence was separately wrong.** "Coverage was restricted to ten HLA
    class I alleles" was worded and positioned as a restriction on the corpus, when it scopes only
    the binding-feature panel. Re-scoped, with the consequence stated: records on non-panel alleles
    are retained and are scored from their peptide alone. The precise corpus counts behind this
    reproduce exactly from the tracked `data/immunogenicity_dataset_v5.csv` and are recorded in
    D29; what they lack is a provenance-generating script, not a tracked source, so they are kept
    out of the manuscript until one exists.
- **The PyPI publish path could not have succeeded, and had never once run.** The publish job was
  gated on a repository variable set one day after the only tagged release, so it was `skipped`
  on v2.0.3 and has never executed. Three independent defects were found in it:
  - `dist/SHA256SUMS.txt` was shipped to the publish job alongside the distributions, and
    `gh-action-pypi-publish` runs `twine upload dist/*` unfiltered. twine raises
    `InvalidDistribution` on any extension outside `.whl`/`.tar.gz`/`.zip`, so the upload would
    have failed. The artifact handoff now carries distributions only; the checksum manifest is
    still attached to the GitHub Release, which reads it from the build job's own `dist/`.
  - The post-upload smoke test used `pip install --no-deps` and then imported `sestrav` and
    `functions.stage1_peptide_generation`. Neither import can resolve without dependencies, so
    the step could only ever have failed. `--no-deps` is removed, and the step now retries, since
    a fresh upload can lag the CDN and a failure at that point is unfixable by re-running.
  - Most consequentially, verification happened only *after* `gh-action-pypi-publish`. PyPI
    permanently refuses a re-upload of the same version, so any failure there would have burned
    the version number and left a broken release published. A PRE-PUBLISH GATE now installs the
    freshly built wheel with its dependencies into a clean virtualenv, asserts the installed
    version matches the tag, and exercises the imports and the console script - all before the
    provenance attestation and the GitHub Release, while a bad build is still recoverable.
- **The Docker image installed a third of the package.** The build stage copied `src/` alone,
  though `pyproject.toml` declares `packages.find` over `sestrav*`, `src*` and `functions*`, and
  setuptools can only find what is in the build context. `sestrav --help` still worked, because
  the console script is `src.cli:main`, which is why the image's smoke test would not have caught
  it - but `import sestrav` failed outright and `sestrav predict` died at stage 1. `functions/`
  and `sestrav/` are now copied. Note that `docker.yml` fires on the same `v*.*.*` tag as the
  release workflow and has never run either, so this would have reddened the first release
  alongside PyPI.
- **A true-positive comparator in `docs/paper.md` Section 3.3 was computed on a contaminated
  base.** The "0.705 median presentation score for true positives (n=7,037)" is taken over all
  label-1 rows carrying a binding-matrix entry, including 606 quarantined rows, while the 3,112
  allele-matched non-binder decoys it is compared against are entirely active. Like-for-like on
  active rows the figure is 0.712 over n=6,431; the quarantined rows sit at median 0.618 and drag
  the published value down, making the contrast look larger than it is. Both figures and both
  bases are now stated. Also disclosed in the same passage: the 218 in-matrix decoys are a
  selected rather than random subsample, because the binding matrix predates every decoy file and
  was never rebuilt.
- **A binding-matrix coverage asymmetry is now disclosed, and explicitly not offered as a
  mechanism.** 2,894 of the 3,112 decoys (93.0% of active rows) have no binding-matrix entry and
  receive an all-zero binding-feature vector, against 0 of 22,467 `tested_negative` and 0 of 1,963
  `iedb_api` active rows. Recorded as a gap in matrix coverage rather than in measured affinity,
  since the decoys were selected on a presentation-score threshold at generation.
  - A "the model learns the all-zero block means negative" account was investigated and **does not
    hold**, so the manuscript states the asymmetry as a constraint on future explanations rather
    than as the explanation. 1,624 active positives carry the same signature, and on the
    leave-one-virus-out training pool it is associated with the positive class in five of the six
    decoy-bearing folds, including DENV, EBV and IAV, the three highest published LOO AUC-ROC
    values that D11 retracted.
  - **Those five folds are not independent, and the manuscript now says so.** All 1,624 are HIV-1
    peptides, so the five are one virus's rows appearing in every training pool but their own, and
    the sole dissenting fold is HIV-1 itself, where the association vanishes only because holding
    HIV-1 out removes every zero-vector positive from training. HIV-1 is also the second-largest
    of the affected decoy populations (693 of 753) and the paper's anti-predictive outlier, so it
    is not a neutral control.
  - **Measured against inflation rather than against published value, the dissent is sharper still.**
    Inflation is published minus corrected LOO AUC-ROC across the two tracked LOO artifacts: DENV
    +0.497, **HIV-1 +0.474**, EBV +0.328, IAV +0.297. HIV-1 carries the second-largest inflation of
    any virus, so the two largest inflations sit on opposite sides of the zero-vector signature.
    Claims register D21 remains PARTIAL and the mechanism remains uncharacterised.
- **The Tier A paired-bootstrap lower bound was emphasised to a precision the procedure does not
  resolve.** `scripts/compute_tier_a_paired_bootstrap.py` creates a single `default_rng(SEED)` and
  threads it through both `paired_bootstrap` calls with BigMHC first, so the recorded bound is
  conditional on call order. Across 24 measured configurations (12 seeds x 2 call orders) the bound
  spans at least 0.0012 to 0.0032 - a range wider than the 0.0018 margin by which it clears zero -
  with p between 0.0308 and 0.0442, so no conclusion changes. The span is itself seed-set dependent
  and must not be quoted as a fixed property; an earlier narrower measurement in this entry (0.0012
  to 0.0026) was superseded within the same session by a wider sweep.
  `docs/paper.md` Section 3.5 and the register's D15-b row now describe the
  bound instead of emphasising a single digit. The earlier `[Unreleased]` entry recording the
  original disclosure is left intact as the record of what was published at the time.
- **A false statement about what `src/h2_tier_a_evaluation.py` does, in two tracked files.**
  `docs/paper.md` Section 3.5 and `docs/claims_register.md` both described the outstanding
  substring-aware re-run as something that module "already does for its own corpus". It does not:
  its EXACT/SUBSTRING OVERLAP CHECK inside `run_h2_tier_a` filters the train pool against the
  16-peptide gold-standard holdout, and its splitter is an ungrouped `StratifiedKFold`, so it never
  groups near-duplicates across folds. The clause is withdrawn from both files. "Has not been
  performed" is correct and is retained, now stating that such a re-run would move the point
  estimate itself and not merely the interval.
- **Five drifted line-number citations in the claims register's D22 and D17 rows**, all
  re-anchored to symbols per the repository's standing ban on `file.py:NNN` citations.
  `src/h2_tier_a_evaluation.py:202-209` was cited twice in D22 and once in D17 as where the
  substring-containment check runs, but that range now holds the output guard, data load and
  gold-standard mask setup; the check itself moved to the EXACT/SUBSTRING OVERLAP CHECK inside
  `run_h2_tier_a`. `src/h2_tier_a_evaluation.py:393-398` was cited as the v3 zero-duplicate argument
  but now points at provenance-sidecar writes; that argument lives in `run_h2_tier_a`'s report
  template and in the module's CLI-defaults comment. The fifth, in the same D22 cell, was
  `scripts/audit_cv_leakage.py:305-377` for `_tier_a_ab`, which actually spans 305-382, so line 377
  landed mid-dict-literal. These citations were invisible to CI because `docs/claims_register.md`
  sits in `check_doc_line_citations.py`'s `EXEMPT_CITING_FILES`, which exempts 63 further citations
  from the liveness gate - the size of the rot surface no gate is watching.
- **`docs/paper.md` cited its references out of first-appearance order, which Vancouver style
  requires (claims register D25's own deferred note, "Fix that before submission").** D25 and D27
  appended three new references to the end of an already-drafted list instead of renumbering, so
  the Abstract cited [25] and [26] before [1] ever appeared. All 27 references and all 42 in-text
  citation tokens were renumbered into strict first-appearance order in a single atomic pass.
  - Verified by reconstruction rather than by spot check: applying the derived permutation to the
    pre-renumber body reproduces the post-renumber body with a zero-line diff, which proves no
    prose changed, no citation was dropped, added or remapped inconsistently, and no
    number-to-source binding was touched. First-appearance order in the result is exactly 1..27.
  - Three lookalike non-citation brackets - a `[0, 1]` normalized range and two confidence
    intervals - were confirmed byte-identical, and the reference entries themselves were reordered,
    not rewritten.
  - Cross-document pointers that cited the old numbering by value were swept in the same pass
    (`docs/claims_register.md` D25/D27, and this file). Where a pointer had to survive future
    renumbering it now names the papers instead of their numbers.
- **The manuscript's central novelty claim was false, and so was a checkable claim about a
  competitor (claims register D25).** The Abstract asserted, unhedged, that no published
  immunogenicity predictor had reported a systematic leave-one-pathogen-out benchmark on
  assay-confirmed negatives. One published falsifier and one near-miss, both verified
  by reading the primary sources: **Bravi et al. (eLife 2023)** satisfies all four
  conjuncts - MHC class I,
  leave-one-organism-out with per-fold retraining, strictly assay-confirmed IEDB negatives,
  mean AUC 0.68 - and the **TRAP study (Genome Med 2023)** reported explicit
  non-SARS-CoV-2 and non-vaccinia splits, its gap being that each holds out a single
  pathogen rather than completing a leave-one-out cycle - which makes it a near-miss, not a
  second falsifier.
    - *Corrected 2026-08-18 (claims register D28): the "unassayed thymic self ligands
      among its negatives" characterisation this entry originally carried is RETRACTED.
      Those splits drew both classes from assay-confirmed IEDB records; the unassayed
      thymic ligands belong to that study's separate self-antigen dataset.*
  - **The durable lesson is the search method, not the claim.** Both works use different
    vocabulary ("leave-one-organism-out", "cross-species manner"), so a phrase search on this
    project's own coined term returned nothing. A negative claim searched only by its author's
    phrasing reads as engineered to survive, and must be searched by concept.
  - **The headline finding is also preempted.** Buckley et al. (2022) benchmarked nine published
    models on a compiled panel of assay-confirmed SARS-CoV-2 CD8+ T-cell epitopes and found none
    beat random appreciably, so the mean LOO AUC-ROC of 0.463 generalises that result rather than
    discovering it. The distinct contribution is methodological: the quantified test-partition
    contamination effect.
    - *Corrected 2026-08-14 (claims register D27): this entry said "eight models on SARS-CoV-2
      megapool peptides". Both were checkably wrong against the primary source - the paper states
      "we evaluated the performance of nine models", and "megapool" appears once, used informally
      by the authors for their own compiled IEDB/VIPR dataset, not as an assay methodology. D27
      corrected `docs/paper.md` and `docs/claims_register.md` on 2026-08-13 but did not sweep this
      file.*
  - **A false statement about BigMHC, corrected in the same pass.** Section 1 said its
    "training data composition was not fully disclosed". BigMHC discloses it explicitly
    (1,580 positive / 5,293 negative, with the train/validation split, public Mendeley data
    and a public GitHub repository). Replaced with the accurate criticism: its immunogenicity
    training set is predominantly neoepitopes, 5,279 of 6,873 examples.
  - All three novelty loci now describe the prior art and cite it (Bravi et al., Lee et al./TRAP,
    and Buckley et al. 2022 - added as references [25]-[27], renumbered to [1], [2] and [10] by the
    2026-08-14 first-appearance pass; named here rather than numbered so the pointer cannot rot again)
    rather than
    asserting a vacuum, since a negative literature claim can be falsified but never proven.
- **`docs/paper.md` Section 3.2 reported a calibration ECE pair that was stale, cited to a file
  that did not contain it, and explained by a mechanism its own data refutes (claims register
  D24).** The section claimed the isotonic layer improves global ECE "from about 0.028 to about
  0.003" and that per-virus ECE improves for 8 of the 9 target viruses.
  - **The pair was stale, and it was stale because nothing was bound to it.** It was computed
    2026-07-11/12 against the pre-D15 out-of-fold scores. `30f1b76` ("re-baseline every certified
    v5 number") regenerated `models/v5/rf_oof_predictions_mode31.csv` under the peptide-grouped
    splitter and never reached this pair, because no integrity-manifest claim pointed at it.
    Recomputed against the current artifact: raw pooled ECE is **0.060, not 0.028**, and per-virus
    ECE improves for **1 of 9 (HBV only), not 8 of 9**.
  - **The cited source never contained the numbers.** `_local/staging/calibration_assessment.csv`
    is gitignored, so no reader could open it, and it holds only nine per-virus rows with no
    pooled row. The previously planned remedy - promote that CSV - would therefore not have made
    the pair reproducible, and is retracted.
  - **The first replacement draft was itself wrong.** It attributed the low pooled ECE to the
    out-of-panel rows being "trivially easy to calibrate". Two independent adversarial audits
    caught it: those rows have `ece_cal` **0.140**. The real mechanism is **cancellation** - in
    every score bin the target viruses are under-confident and the out-of-panel rows
    over-confident, so the pooled 0.005 lands *below* both components (0.235 and 0.140) instead of
    between them.
  - **A fourth claim in the same paragraph was false and is corrected.** Isotonic calibration is
    monotone *non-decreasing*, so it creates ties (10,119 distinct raw scores collapse to 274) and
    is not AUC-preserving: pooled AUC-ROC moves 0.8136 to 0.8107. The manuscript's AUC-ROC values
    are unaffected because they are computed on raw scores, which is now what the text says.
  - **Remediation.** New `scripts/assess_calibration.py` cross-fits the calibration layer over
    peptide-grouped folds and writes tracked `results/calibration_assessment_v5_mode31.csv` with a
    provenance sidecar (`.gitignore` negations added so both actually ship). Five values are bound
    in the integrity manifest, including the `off_panel` row that makes the cancellation argument
    checkable. Section 3.2 now reports calibration as a limitation rather than a benefit.
  - **Not fixed here:** `models/isotonic_calibrator.joblib` (2026-07-12, untracked) is still
    fitted on the retired score distribution. Refitting changes deployed scoring behaviour and is
    tracked as a separate decision.
- **The integrity harness's citation check passed any `_local/` citation unconditionally while
  still counting it as verified, and could not see data-file citations at all.** Its PASS line read
  "622 prose citation(s) checked, all resolve to tracked files", which was false for five of them.
  Two independent holes: the `_local/` guard passed such citations in *any* document, and the
  citation regex matched only `.md`/`.py` targets, so `docs/paper.md`'s citation of a gitignored
  `.csv` (the D24 defect above) was invisible for a second, unrelated reason. Fixing only the first
  would not have caught D24. The `_local/` allowance is now scoped to provenance ledgers
  (`docs/claims_register.md`, `docs/data_registry.md`, `CHANGELOG.md`) and fails closed everywhere
  else; the regex is widened for `_local/` targets only, so the `data/*.csv` artifact references
  the repo has already ruled false positives do not flood the check; and the PASS line now reports
  resolved, pair-exempted and ledger-allowed counts separately. Adversarial selftest coverage went
  from 35 to 42 cases, mutation-tested so each probe is proven to catch the specific regression it
  claims to.
- **The Tier A external benchmark (0.828) was disclosed as peptide-leakage-exposed for four days on
  a mechanism that does not apply to it. Ruled on and corrected across ~24 sites (claims register
  D22).** D15 established real exact-duplicate CV leakage on the **v5** corpus and, by a code trace
  through `src/prepare_external_validation_inputs.py`, extended that finding to the Tier A arm.
  D16 had separately established that the Tier A figures come from a 2026-05 run against the
  720-row root `immunogenicity_dataset.csv` at `69e0e5c`. Both could not be right: that corpus has
  **720 rows and 720 unique peptides**, so an ungrouped splitter is already peptide-disjoint on it
  and grouping is a mathematical no-op - the same argument the repo already accepts for the v3
  corpus at `src/h2_tier_a_evaluation.py` and in D17.
  - **The provenance was traced, not assumed.** `results/external_validation_input.csv` and
    `results/table3_tier_a_metrics.csv` were each committed exactly once (`f360b90` 2026-05-23,
    `f5153152` 2026-06-21) and never regenerated. The `rf_oof_score` column that actually feeds the
    benchmark matches the small zero-duplicate corpus by scored population (704 = 720 minus the 16
    `GOLD_STANDARD_EPITOPES`, exactly), by holdout-exclusion pattern, and by `n_estimators`
    fingerprint (704/704 values are multiples of 1/200, versus 671/988 for the larger
    duplicate-bearing OOF file sitting in the same commit's tree).
  - **D15's own cited evidence for residual Tier A exposure measures a different question.**
    The "-0.0176 AUC-PR" figure came from `scripts/audit_cv_leakage.py`'s `_tier_a_ab`, which trains
    a **fresh model on the current v5 corpus** and re-scores a 414-peptide subset; it never reads
    the certified `rf_oof_score` column. Its docstring claimed otherwise and has been corrected
    (docstring only, no logic changed).
  - **A different, previously undisclosed leakage channel was found and is now disclosed instead.**
    Zero *exact* duplicates does not mean zero *near* duplicates. An all-pairs substring-containment
    scan of the 704-peptide pool - the same containment test `src/h2_tier_a_evaluation.py` already
    applies to its own corpus - found **185 overlapping pairs across 226 distinct peptides, 32.1%
    of the pool**, at length differences of 1-3 residues and 77.8% same-label concordance,
    consistent with the same epitope tested at different registration boundaries. **This is
    disclosed as a real risk of unmeasured effect, not as proven leakage**: the historical fold
    assignment is unrecoverable, so whether it moved the reported 0.828 cannot be established.
    **0.828 is not void and is not corrected** - unlike the D17 all-zeros case.
  - Corrected at `README.md`, `ARCHITECTURE.md`, `USAGE.md`, `docs/paper.md` (abstract, Section 2.4,
    Section 3.5, front-matter status), `docs/model_cards/rf_30feature.md`,
    `docs/model_cards/rf_31feature_integrated.md`, `docs/claims_register.md` (D22 plus D15's own
    addendum and two Section 2 disclosure rows), `docs/proposals/2026_feature_upgrade_roadmap.md`,
    and the two generator scripts `src/external_validation_fairness.py` /
    `src/external_validation_finalize.py`, which would otherwise have re-emitted the retracted
    claim into artifacts on their next run. **This supersedes the earlier `[Unreleased]` note
    describing that code-trace as "the chain D15 uses to establish the Tier A leakage exposure".**
    The ANN and XGB 30-feature cards are a deliberate exception - their language describes the
    v3-era corpus, which D22 does not cover.
- **`docs/paper.md` asserted that `allele_matched_nonbinder` decoys were "selected for low MHC
  binding affinity". They are selected for HIGH affinity (claims register D21).** The sole tracked
  generator, `scripts/generate_hard_decoys.py`, keeps only peptides scoring
  `>= PRESENTATION_THRESHOLD` (0.5) and names the retained set `strong`; `--negative-origin` is a
  cosmetic label with no effect on that filter. Measured directly: of the 218 such peptides carrying
  a score in `models/peptide_binding_matrix_v5.csv`, the median max-per-allele presentation score is
  **0.761** (range 0.503-0.982) - *higher* than the 0.705 median for true positives (n=7,037). Both
  occurrences corrected; the replacement causal mechanism for the associated LOO AUC-ROC inflation
  is deliberately **not** asserted, because the low-affinity story is now empirically excluded and
  no verified alternative exists.
- **Two tracked artifacts disagree on the `protein` annotation for an identical row set (claims
  register D20 - root cause located and the generator fixed 2026-08-12, see the entry below; tracked
  artifacts NOT regenerated, so the disagreement below is still observable in the committed tree).**
  For the 693 HIV-1 `allele_matched_nonbinder` rows,
  `data/immunogenicity_dataset_v5.csv` records `ViralProteome_HXB2` while
  `models/v5/rf_oof_predictions_mode31.csv` records `SYNTH_<peptide>`; the OOF export carries the
  same placeholder for 22,456 `tested_negative` and 7,655 `label=1` rows. Found when an audit and
  the author each queried a different artifact and both got real, reproducible, disagreeing answers.
  The manuscript no longer asserts source-protein provenance for these rows.
- **`docs/results_report.qmd` presented RETRACTED metrics as current results under a false
  "Leakage-Proof" attestation (claims register D23).** The tracked, CI-rendered 2026-06-08 report
  asserted `[x] Leakage-Proof CV splits: Implemented Leave-One-Protein-Out (LOPO) cross-validation to
  isolate proteins`. False four ways: LOPO is not the splitter that produced its artifact (5-fold
  `MultiStratifiedKFold`); that splitter is the *ungrouped* one D15 retracts; LOPO could not isolate
  proteins anyway, because it groups on the `protein` column `train_models()` overwrites with
  `SYNTH_<peptide>` for 97.9% of rows (D20), collapsing it to leave-one-*peptide*-out; and the run is
  31-feature, not the "30-feature" it claims. Its Section 2 renders `models/training_results.csv`
  live, which holds the D15-retracted AUC-ROC 0.9429 / AUC-PR 0.8312. **The durable finding is a gate
  limit:** the source contained no retracted literal - the numbers are read from a CSV at render time
  and exist only in rendered output - so no text-scanning gate could catch it, the same shape as
  D17's `freeze_status.json` reaching run manifests through a generation step. **Severity bounded:**
  CI renders but does not upload, deploy or publish (only the `.qmd` is tracked), so nothing reached a
  public URL. Remediated by annotation, not rewriting: the document keeps its three numbered claims
  verbatim and gains a four-point DO-NOT-CITE banner. The retracted-token sweep's glob was widened to
  `docs/**/*.qmd`, which closes the `.qmd` gap but **not** the generated-output class.
- **D20's root cause located and the generator fixed** (supersedes the "root cause not located; no
  generator fixed" status this entry carried until 2026-08-12). `load_all_proteins()`
  (`src/train_classifier.py`) hardcodes a FASTA list that is a **second source of truth alongside
  `config.yaml`'s `proteome_files` map, and the two silently diverged**: the list named only the 4
  EBV/HPV files, so peptides from the other target viruses could not resolve to a real parent
  protein even though `config.yaml` registered their proteomes and `src/naming.py` carried their
  canonical IDs. The 7 missing FASTAs are now read (78 -> 103 protein sequences), which resolves all
  693/693 HIV-1 `ViralProteome_HXB2` rows (HIV-1 has 3,269 active rows in total, of which 2,006
  resolve post-fix - the 693 figure is that one decoy subset, not the virus), and
  `tests/test_train_classifier.py::test_config_proteomes_are_all_loaded`
  FAILs if `config.yaml` ever registers a proteome the list omits. **Scope stated honestly: this is
  not the explanation for the 97.9% placeholder rate** - 21,432 of those rows are
  `Orthopoxvirus vaccinia`, which has no proteome FASTA in the repository, so 77.7% of active rows
  still resolve to `SYNTH_` after the fix. Resolution on the population the mapper actually sees
  rises 2.24% -> 22.32% (798 -> 7,945 of 35,597 rows). **No tracked artifact is regenerated**, so the
  two-artifact disagreement remains observable in the committed tree; regeneration changes no CERTIFIED
  metric (the column feeds no feature and no splitter) but is NOT change-free: it takes
  `training_subgroup_metrics.csv`'s protein dimension from 31,656 to 22,592 rows and its computable
  protein subgroups from 28 to 208. An open owner decision. Also disclosed: the
  fix introduces 9 cross-virus mis-attributions by substring homology (on the 35,597 active rows the
  mapper processes), and changes `--lopo` fold count 15,738 -> 11,111. See D20 for the full enumeration, including two tracked
  `models/allele_aware/` exports and three `training_subgroup_metrics.csv` files an earlier sweep
  missed.
- Six further `docs/paper.md` defects closed, each contradicted by a tracked artifact: the
  feature-importance split (stated 63.5/33.9/2.6, actual **55.8/41.7/2.5**, overstating binding
  dominance by 7.7 points); an HIV-1 out-of-fold claim whose two figures reproduced nothing and
  whose ranking **inverts** against assay-confirmed negatives, contradicting the paper's own
  Section 3 six hundred lines away; a quarantine example citing "three HLA-B*27 EBV rows carrying
  contradictory IEDB records" that does not exist in the shipped data (EBV's real 31 quarantined
  rows are 27 `HLA class I` + 4 `HLA-B57`, and "contradictory IEDB records" is not a mechanism
  anywhere in the codebase); two stated ranges that excluded their own extremes (class imbalance
  "0.6:1 to 1.8:1" omitting HIV-1's **3.3:1**; decoy gap "0.03 to 0.23" omitting DENV's **0.37**,
  reported two sentences later); and a methods claim that DeLong's paired test was used, when
  `src/statistical_bootstrap.py`'s own docstring states paired bootstrap (N=10,000) was chosen
  **instead of** DeLong precisely because DeLong's normality and independence assumptions are
  violated here.
- **The retracted-token sweep never scanned 19 of the 45 markdown files under `docs/`, including
  all five model cards and the Phase 0 roadmap.** `live_doc_globs` used `docs/*.md`, and
  `pathlib.glob` does not cross a path separator, so everything in `docs/model_cards/`,
  `docs/proposals/`, `docs/architecture/`, `docs/data/`, `docs/pipeline/`, `docs/external_testing/`
  and `docs/outreach/` was invisible while the harness reported PASS on every token. Widened to
  `docs/**/*.md`.
  - **`docs/paper.md` was separately whitelisted out entirely, on a false premise.** Its exemption
    read "SUPERSEDED preprint - banner-flagged, body frozen". The file carries no SUPERSEDED banner,
    its front matter reads `status: manuscript draft` with `last_updated: 2026-08-10`, and both D18
    item (3) and D19 landed corrections in it at `96ab220`. (D17 did **not** touch it - an earlier
    draft of this entry said it did, and that claim was retracted after checking
    `git log -- docs/paper.md`.)
  - **The gap was measured, not asserted, and it was not theoretical.** Under the exemption the
    three D11 LOO tokens - `0.870`, `0.824`, `0.784` - each reported **"0 occurrence(s)" PASS**,
    because their only live occurrences sit in that one file. The harness was certifying a vacuous
    check. With `paper.md` scanned they report 2/1/1 occurrences and still PASS, all in genuine
    retraction context. Verified by A/B against the real sweep, then the probe was reverted and the
    file re-checked by sha256.
  - Widening the glob immediately surfaced **seven live citations of the void R10 = 0.9494**
    (D17); narrowing the false-PASS marker below surfaced **three more**, ten in total. A
    subsequent hand sweep of the same two documents found **seven live citations of the
    D15-retracted within-virus mean 0.751**. **The harness could not have found those seven, and
    that is a finding in itself:** `0.751` has no `[[token]]` in `retracted.toml`, and neither
    does any other member of the D15-retracted family (`0.712`, `0.8312`, `0.9429`). An earlier
    draft of this entry credited the glob widening with surfacing them; that is mechanically
    impossible and is retracted. All ten-plus-seven sit in two **gitignored, untracked** planning
    documents - LinkedIn "About" copy, a proposed article title, a draft manuscript abstract, and
    interview talking points. **No tracked reader-facing document carried either number as
    a live claim.** Two tracked *code* comments did name a retracted figure as "certified", and
    both are corrected here: `tests/test_entry_point_help_smoke.py` (0.9494, void per D17) and
    `scripts/audit_cv_leakage.py` (0.751 and 0.712, retracted by D15). An earlier draft of this
    entry conceded only the first, which made the sentence false as written. All corrected
    locally; the null-result narrative is unaffected, since the corrected R10 = 1.0588 still fails
    the R10 >= 2.0 gate.
    - Worth recording: the first correction pass caught only 3 of the 10 R10 sites and none of the
      0.751 sites, and then **asserted in a banner that the file had been corrected** - a false
      all-clear on exactly the axis it was not. The adversarial audit found the remainder. A
      partial fix advertised as complete is worse than no fix.
  - **A real false-PASS marker was found and narrowed: `"not report"` -> `"do not report"`.** The
    old form matched innocuous prose - "a benchmark **not report**ed by any published MHC-I
    predictor" - and was single-handedly rescuing three of those live void-R10 citations, so the
    harness printed "all in retraction context" over a genuine leak.
  - `"amendment"` and `"inflat"` were briefly added to `markers` to guard a hypothetical false-FAIL,
    then **reverted** once measured: zero occurrences anywhere depended on either, so they were
    pure gate relaxation buying nothing. The asymmetry is the lesson - a false FAIL is loud and
    self-correcting, a false PASS is silent. Speculative markers are not worth their cost.
- **D19's "two live code docstrings" follow-up is closed, and its enumeration was incomplete.**
  Both named sites were corrected (`scripts/compute_pooled_honest_metric.py`'s docstring and inline
  comment; `src/train_classifier.py`'s `_excluded_bloc_cv_metrics` docstring). **The D19
  enumeration was incomplete, and a repo-wide sweep found two classes, not one.**
  - **Class 1 - wording (the vaccinia bloc called a decoy), ten sites:**
    `scripts/audit_cv_leakage.py` `_vaccinia_ablation`; four in
    `docs/proposals/2026_feature_upgrade_roadmap.md`; **`README.md`'s per-virus footnote** - the
    front door - which read "the trivially separable vaccinia decoys" while attached to the
    *current* certified 0.733 / 0.670; `README.md`'s 0.9368 retraction note;
    `docs/model_evaluation_summary.md`; `docs/validation_summary.md`; and
    `docs/model_cards/rf_31feature_integrated.md`.
  - **Class 2 - substance: self-proteome decoys asserted to be inside the SCORED pool.** This is
    D19's root claim rather than its wording tail, and it sits on the most-read surfaces.
    `ARCHITECTURE.md` described the 35,597-row active set as "central-tolerance self-binder plus
    IEDB viral negatives" and explained the certified 0.658 as caused by "the hard decoys";
    `README.md` billed Paradigm 2 as a "hard-decoy generalization set" including
    "central-tolerance decoys"; and `docs/model_cards/rf_31feature_integrated.md` said the negative
    class behind the certified 0.8137 / 0.6058 is "dominated by central-tolerance self-peptides",
    citing 8,811 all-negative `Self` rows. **All 8,811 are quarantined and zero reach the active
    pool**, verified by the same crosstab D19 used. The corpus-construction and LOO-training
    statements that legitimately DO include the 5,000 decoys were left alone, exactly as D19 ruled.
  - **Class 3 - a withdrawn argument.** `docs/proposals/2026_feature_upgrade_roadmap.md` Section
    4.6 rejected `feature_mode=35` partly on a "structural reason": that `generate_hard_decoys.py`
    builds most hard negatives from the human self-proteome, so an is-this-human feature would
    predict "negative" by construction. **Withdrawn** - `scripts/audit_cv_leakage.py` scores on
    `_load_active()`, which drops every quarantined row, so *zero* self-proteome decoys sit in the
    frame that produced the cited 0.6055. The null result stands on its own evidence; the
    explanation offered for it did not. That section's ablation citation was corrected in the same
    pass: it read "ungrouped ... -0.0002" and is now the peptide-grouped 0.6085 -> 0.6069 =
    **-0.0016** (`models/v5/training_results_ablation.csv`, regenerated under `PeptideGroupedKFold`
    at `30f1b76`).
  - **Ten is the wording-class count; no cross-class total is certified**, deliberately. Three
    successive counts (five, then seven, then ten) were each wrong, every time because the sweep
    was scoped to the sites a prior report named instead of being run repo-wide. **The durable finding is that no mechanical gate covers either
    class:** the harness matches retracted *numbers*, and neither "decoy" nor a false claim about
    what a pool contains is a number. Compositional claims should be bound to a crosstab the way
    figures are bound to CSV cells.
  - Left alone deliberately: `scripts/generate_hard_decoys.py` and the `prepare_features_35`
    docstring's "hard decoys" both refer to the genuine self-proteome decoy set, which **is**
    synthetic. Only the *Orthopoxvirus vaccinia* bloc was ever mislabelled.
- **A stale internal comment in `tests/test_entry_point_help_smoke.py` named R10 = 0.9494 as the
  "certified" result.** It is void (D17); README certifies 1.0588. Corrected. `tests/` is outside
  `live_doc_globs`, which is why the sweep never saw it.

- **`results/h2_tier_a_summary.md` now states WHY its ungrouped splitter is harmless**, closing the
  item the prior session plan called "the largest remaining honesty gap". That framing turned out to
  overstate it: `src/h2_tier_a_evaluation.py` already emitted the splitter name into the artifact, so
  D15's disclosure duty was met. What was missing was the justification - a reader could not tell a
  benign ungrouped splitter from a D15-class defect. The generator now emits, alongside the splitter
  line, that the v3 corpus is **1,004 rows over 1,004 unique peptides** (verified directly, not
  carried over from D17), so no peptide can straddle a fold boundary and a grouped re-run is a no-op.
  Written at the generator rather than into the artifact so the two cannot drift apart.
  **Regenerating produced a 6-line diff and zero numeric change** - both H2 CSVs are bit-identical,
  which independently re-confirms the D17 corrected values reproduce.
  - **That 6-line insertion immediately broke a live citation, and the incident is worth recording:**
    it shifted the R10 row in the generated summary from line 17 to line 23, and
    `docs/Wet_Lab_Protocol_v1.md` cited `results/h2_tier_a_summary.md:17` for its powering prior -
    so a reader following it landed on the integrated-arm ISSR@10 instead of the ratio, **in a
    pre-registration document**. Caught before commit and fixed by de-line-numbering the citation
    (it now names the "Enrichment ratios" anchor, with a note that generated files shift whenever
    the template changes). This is the **tenth** instance of line-citation rot handled here, and it
    was created by the same commit that fixes the other nine - which is the strongest available
    argument that prose discipline is not sufficient and a mechanical, symbol-anchored gate is
    needed. Generated artifacts are the sharpest case: their line numbers move whenever a generator
    template changes, so they should never be cited by line at all.
- **Two rotten `src/train_classifier.py` line citations re-anchored by symbol, across nine sites in
  seven tracked files.** Both were correct when written and drifted silently as the file grew; this
  is the failure mode recorded in the prior entry as having recurred three times.
  - `:781-786` (cited for the `rf_oof_predictions*.csv` writes) - the real writes were at
    **941/946** *as of this commit*. **They moved again in the very next commit** - `42de845` is
    a direct child of this one (`git rev-list --parents` confirms the single parent) and made a net
    +3 change upstream of them (four lines added, one removed), putting the writes at 944/949 and
    `gs_mask` at 678. That is exactly the recurrence this entry predicts, one commit later.
    **Every citing site outside this changelog is now symbol-anchored with no line number**; the
    numbers retained here are historical record, not citations.
    - Worth recording how the count above was first got wrong: an earlier draft said "three commits
      later", read off `git log --oneline`, which is date-ordered and interleaved two dependabot
      merges that are **not ancestors** of `42de845`. Commit distance is an ancestry question and
      needs an ancestry-aware instrument (`git rev-list --count A..B`). Same shape as the
      `resave_checkpoint.py` error in this same pass: an instrument that could not answer the
      question it was asked.
    This one is **load-bearing**: it is the code-traced provenance chain D15 uses to establish the
    Tier A leakage exposure, so a reader following it landed on unrelated sample-weight code. Five
    citing sites, not the two previously recorded: `docs/claims_register.md` (D15 **and** the
    Section 2 Tier A row), `docs/proposals/2026_feature_upgrade_roadmap.md`,
    `scripts/audit_cv_leakage.py`, and `CHANGELOG.md`.
  - `:555` (cited for the `GOLD_STANDARD_EPITOPES` exclusion) - the real `gs_mask` line was
    **675** *as of this commit*, and moved to 678 at `42de845`. Now symbol-anchored.
    Four citing sites: `docs/holdout_and_qc_policy.md`, both RF model cards, and `CHANGELOG.md`.
  - Each now names the **symbol** as well as the line, so the next drift is detectable by reading
    rather than silent. A mechanical gate for this class is still worth building: note that a naive
    exists-plus-EOF checker finds **none** of these, because every rotten citation still points at a
    real file and a line that exists - the rot is semantic, so the check must be symbol-anchored.
- **`config.yaml`'s `thresholds_path` was dead config - nothing read it.** The key was declared on
  `SestravConfig` (`src/core/config.py`) and set in `config.yaml`, and `SestravConfig.load()`
  populated it correctly, but no consumer ever asked for it:
  `functions/stage4_immunogenicity_scoring.py` located `optimal_thresholds.json` purely by
  convention from the model's directory. **Repointing `thresholds_path` was therefore a silent
  no-op, while repointing `model_path` silently moved the operating point with it** - the opposite
  of what the two keys look like they do.
  - Added `_resolve_thresholds_path(model_dir, thresholds_path=None)`, mirroring the preference
    order the adjacent `_resolve_calibrator_path` has always used: an explicit config path when it
    exists, else the model-directory copy. Threaded through `score_immunogenicity` and passed from
    `pipeline.py` exactly as `calibration_path` already was. `src/cli.py` passes neither and so
    keeps the model-dir fallback unchanged.
  - **No behavior change, asserted rather than assumed:** under the live config both the old
    convention and the new resolver return `models/optimal_thresholds.json`, so no score, threshold,
    or shortlist moves. Four unit tests pin the resolver, including that a configured-but-missing
    path does not mask the model-dir copy, and that an explicit path actually drives the cut.
  - **Deliberately NOT changed** (each a separate, owner-visible decision): `_apply_thresholds`
    still silently no-ops when no thresholds file is found, including under `freeze_mode`; and the
    shipped root file still carries the leakage-era `overall_f1: 0.7316` alongside
    `min_subgroup_f1: 0.0`, despite "maximize minimum subgroup F1" being its stated primary
    objective. Regenerating the root operating point remains out of scope here.

### Disclosed, not fixed
- **`results/freeze_status.json` is a tracked freeze-governance artifact that still carries the
  VOID H2 ratios and the placeholder input hash.** It records `h2.r10 = 0.9493670886075949`,
  `h2.r25 = 1.0207514198339884`, and `inputs.binding_matrix_path.sha256 = c7bb5ea1...` - the
  all-zeros placeholder D17 identified as the root cause, superseded by `78aa3db8...`.
  - **Scoped precisely:** its `h2.status` already reads `"NOT SUPPORTED"`, which matches the
    corrected decision, so the recorded *conclusion* is not wrong - only the two ratios and the
    hash. Its `"valid": true` is **not** a scientific certification either:
    `src/final_validation_report.py` hardcodes `"valid": True` on the success path (`"valid": False` only in the
    exception handler), so it means "the generator run completed". An earlier draft of this entry
    called it "certifying a void result as valid"; that over-read the field and is retracted.
  - It is written by the same `src/final_validation_report.py` as
    `results/final_validation_report.md`; because D17's remediation hand-patched that report rather
    than re-running the generator (a deliberate choice, to avoid disturbing unrelated certified
    artifacts the same script writes), this JSON was never updated and the omission was never
    disclosed until now.
  - **It evades the retracted-token sweep twice over:** `live_doc_globs` matches only `.md`, so no
    `.json` artifact is ever scanned; and the value is stored at full precision, so the 4-decimal
    token `0.9494` would not match as a substring even if it were.
  - Deliberately **not** hand-edited: `results/` artifacts are script-generated and the standing
    rule is regenerate-or-annotate, never hand-patch. Regeneration also rewrites
    `gold_standard_validation.csv` and `baseline_comparison.csv`, so it is not a drive-by edit.
    **Owner decision required:** regenerate, or annotate the file as historical.

### Changed
- **Four minor/patch dependency bumps, hand-rolled rather than merged from Dependabot**
  (`hypothesis` 6.165.9 -> 6.165.10, `pygments` 2.20.0 -> 2.21.0, `fastjsonschema` 2.22.1 ->
  2.22.2, `nbformat` 5.11.0 -> 5.11.1). Dependabot proposed exactly these four across two PRs,
  **#285** and **#287**, and both were closed unmerged.
  - **#287 was a security regression.** Its compiled `requirements.txt` silently dropped the
    `setuptools==84.0.0` entry entirely - including the `# via -r requirements.in` /
    `# via torch` trace showing two consumers - while leaving `requirements.in` untouched and
    still implying setuptools is required. That pin is what closes **GHSA-h35f-9h28-mq5c** per
    `requirements.in:15-21`. Root `requirements.txt` is installed `--no-deps --require-hashes`
    in four workflows, so under `--no-deps` **the file IS the install set** and the advisory fix
    genuinely would not have been installed. **The hash-pin gate could not have caught this:**
    deleting a requirement removes its `--hash=` lines with it, so a pin gate sees a
    fully-hashed file and nothing wrong. `tools/check_lockfile_freshness.py` is what caught it.
  - **#285 was a wrong-working-directory artifact.** Its `environments/requirements-ci.txt`
    rewrote 5 provenance comments from `# via -r environments/requirements-ci.in` to
    `# via -r requirements-ci.in`, which is what `pip-compile` emits when run from inside
    `environments/` instead of the repo root. Neither PR regenerated
    `environments/requirements.lock`, which shares the `hypothesis` pin and would have gone
    stale against the file they did change.
  - **The replacement regenerates all ten managed lockfiles through
    `tools/update_dependencies.py`**, from the repo root, keeping `setuptools==84.0.0`.
    `environments/requirements-ci-render.txt` is tier 4 (hand-maintained, no `.in` source) and
    was edited per its own header recipe rather than compiled.
  - **Every hash was verified against the live PyPI JSON API rather than trusted from the
    Dependabot diff** - all six changed digests across the three tier-4 packages resolve to a
    real published artifact of the stated version (one wheel and one sdist each).
- **Classical-ML training now fits across all available cores** (`RandomForestClassifier(n_jobs=-1)`,
  `XGBClassifier(nthread=-1)`) across the five training and evaluation modules, replacing the
  previous hardcoded single-threaded defaults. **No reported number changes.** Scoring is pinned back
  to a single thread by a new `pin_serial_scoring()` helper before every `predict_proba` and before
  the final model `dump` - Random Forest's threaded prediction accumulates per-tree votes in
  nondeterministic completion order and floating-point addition is not associative, and `n_jobs` is
  pickled with the forest, so an unpinned artifact would score nondeterministically for every
  downstream consumer. Fitting is invariant to thread count given a fixed `random_state`.
  - **The bit-identity property is bound as a test, not asserted in a docstring**
    (`tests/test_ml_utils.py`): parallel-fit-plus-pinned-score is verified byte-equal to a fully
    serial run, pinned scoring is verified reproducible across repeated runs, and XGBoost's
    thread-count invariance is verified rather than assumed. An end-to-end run agreed with the
    single-core run of the same configuration to four decimal places on every reported metric.
    - **Corrected 2026-08-17:** this entry quoted that agreement as `auc_roc=0.8093 / auc_pr=0.5987`.
      The pair was unbound (gitignored `models/local/`) and disagreed with the certified ledger, which
      records RF 0.8137 / 0.6058 and XGB 0.8093 / 0.5597 in
      `models/v5/training_results_mode31.csv` - `0.5987` matches neither estimator. The number is
      withdrawn; the property it illustrated is carried by the test, which is where it belongs.
  - **Documentation re-synchronised in the same change.** `docs/paper.md` Section 2.3 and
    `README.md`'s training-cost paragraph both stated the old single-threaded defaults and were
    false the moment the code changed; README's canonical training figure was **re-measured**
    (54 s single-core -> **15 s** on 16 physical / 32 logical cores) rather than left stale, honouring
    that paragraph's own "re-measure if either default changes" trigger.
- **CORRECTED: `docs/paper.md` attributed the pooled figure's inflation to self-proteome hard
  decoys; the pooled background contains none** (`docs/claims_register.md` **D19**). No reported
  number changes - only the stated explanation for one.
  - **Verified false.** All 5,000 `self_proteome_decoy` rows in `data/immunogenicity_dataset_v5.csv`
    carry `is_quarantined = True` (crosstab, zero exceptions). `_filter_quarantined`
    (`src/train_classifier.py`) drops them right after the corpus read in `train_models`, and no
    unfiltered re-read occurs before the `training_results_mode{N}.csv` write - so both the OOF
    frame and the cited results file are computed on the filtered pool.
    `models/v5/rf_oof_predictions_mode31.csv` contains **zero** such rows.
  - **What actually dominates the pooled negative background:** of 27,534 negatives, **21,432
    (77.8%) are *Orthopoxvirus vaccinia*** - outside the nine-virus target panel, carried under
    `negative_origin = tested_negative` - and **3,112 (11.3%) are `allele_matched_nonbinder`**.
    Only **1,851** are same-pathogen `iedb_api` negatives (the 1,956 `iedb_api` rows include 105
    RSV); across the nine target viruses the real-negative pool is **2,201**.
  - **The vaccinia rows are NOT decoys, and an intermediate draft of this entry wrongly called
    them one.** They are genuine IEDB tier-1 assay records (21,432/21,432 `database_source = IEDB`;
    21,425 ELISPOT + 7 multimer), and `results/per_virus_eval_v5_mode31.csv` reports them as
    `n_neg_real = 21432, n_neg_decoy = 0`. They are *out-of-panel*, not synthetic - which is a
    different and weaker claim than the one being retracted, and the honest one. The error was
    inherited from `scripts/compute_pooled_honest_metric.py`'s docstring and
    `src/train_classifier.py`'s comments, both of which call this a "hard-decoy panel". **Both
    were corrected on 2026-08-10** - see the D19 closure entry above; this sentence described them
    as a deferred follow-up and that is no longer true.
  - **The allele-matched non-binders do not explain the pooled-vs-per-virus gap** and the
    manuscript no longer claims they do. They sit on both sides of the comparison and are a far
    larger share of most per-virus negative sets (Table 3b: 0.988 DENV, 0.920 HIV-1) than of the
    pooled background (0.113), so if anything they inflate the per-virus side more. Only the
    vaccinia term is both unique to the pooled side and measured.
  - **The inflation was already measured, in the very file the paper cites.** Re-slicing the same
    out-of-fold predictions without vaccinia gives AUC-ROC **0.670** (`rf_cv_mean_no_vaccinia`)
    against 0.814 pooled. The manuscript now quotes that instead of asserting inflation
    unquantified. AUC-PR moves the *other* way on the re-slice (0.606 -> 0.733) purely because
    dropping 78% of the negatives raises the base rate - a prevalence effect, flagged in the text
    so it is not misread as better discrimination.
  - **Two carry-caveats preserved:** the re-slice re-partitions existing predictions rather than
    refitting, so it is **not** the corpus-refit counterpart in `results/cv_leakage_audit.csv`
    (0.7693 / 0.7427); and the paper's own Methods already stated the correct composition
    elsewhere, so the document previously contradicted itself.
  - This is a D12-class error inverted - attributing decoy inflation to an absent decoy category
    while the categories actually present went unnamed, despite
    `scripts/compute_pooled_honest_metric.py`'s docstring already naming them.
  - **Three sites corrected, and five deliberately left alone.** A sweep found the same wording in
    a Discussion paragraph that also cites the pooled 0.81 figure, so three sites were corrected,
    not two. The manuscript's other self-proteome statements (LOO training set, corpus
    construction, dedup priority) are **correct**: `scripts/run_loo_cross_virus_v5.py` separates
    `source_type == "Self"` rows *before* the quarantine filter and applies that filter to viral
    rows only - "Self-proteome decoys are quarantined by design ... but are always included in
    training regardless of quarantine status". LOO training genuinely includes all 5,000. Only the
    `train_classifier.py` pooled path drops them, so the defect is scoped to the pooled figure.
- **`docs/paper.md` now carries the D18 mock-antigen-processing disclosure, closing D18 item (3)**
  - the last surface where mode-33 numbers were presented with no mock qualifier. It was scheduled
  for the manuscript submission pass; it is closed here instead because D19 required editing the
  same Results section, and leaving a known disclosure gap in a paragraph being touched anyway
  would have been indefensible. The D18 register row has been updated to say CLOSED rather than
  STILL OPEN, so the register and this changelog agree.
  The manuscript contained zero occurrences of "mock", "NetChop", or "TAPreg" before this change.
  Added: a bold-lead caveat after Table 1 in the paper's established house style (matching the D15
  precedents in the same section), a `MOCK features - see below` marker on Table 1's mode-33 row,
  and an amended Methods 2.5, which had justified excluding mode-33 from LOO on cache-*availability*
  grounds. That rationale is retained as the original reason - the mock status was established later
  and is now stated as an additional, after-the-fact ground, not retrofitted as the decisive one.
  The YAML front matter's blanket "all reported numbers are current and claims-audited" was
  reconciled: it now names **three** qualifications (Tier A, D18, D19) as an explicitly open list
  ("at least these three"), scopes the currency claim to the v5 cross-validation figures, and
  discloses that the Section 3.2 calibration ECE pair binds to a gitignored path and is therefore
  not reader-reproducible pending promotion to a tracked artifact.
- **The `feature_mode=33` code surfaces now disclose that the antigen-processing features are MOCK**
  (`docs/claims_register.md` **D18**, items (1) and (2), previously recorded there as open).
  - `src/features.py`: the `FEATURE_COLUMNS_33` comment no longer describes the features as
    "orthogonal ... (NetChop 3.1, TAPreg)"; it now states they are mock, not reproducible, and
    circular as evidence for proteasomal cleavage preference. `load_antigen_processing_cache`'s
    docstring carries the same warning.
  - `src/train_classifier.py`: **the `--feature-mode` `--help` text no longer reads
    "33 (31+NetChop+TAPreg)"** - the string a user sees now names the scores as MOCK and cites D18.
    The `--antigen-processing-cache` help, the printed `mode_label`, and `prepare_features_33`'s
    docstring were given the same disclosure.
  - **The "deterministic" mischaracterization is corrected** at all four
    `scripts/precompute_antigen_processing.py` sites and in `docs/limitations_statement_v1.md`.
    The mocks are stable *within* one process but differ *between* processes, because the
    generators use `hash()`, which CPython salts per process; re-running the script therefore does
    not reproduce the shipped `data/antigen_processing_cache.csv`. Empirically confirmed: three
    processes scoring `SIINFEKL` gave netchop means 0.43625 / 0.42000 / 0.42750. Those specific
    figures are single draws and will not themselves reproduce; the disagreement, not the values,
    is the evidence. The reproducible statement is analytic, not sampled: for `SIINFEKL` the
    generator's netchop mean has exact support `[0.36875, 0.45875]` on a `0.00125` lattice, and
    every value quoted in D18 lies inside it.
  - **Deliberately NOT changed:** `src/features.py`'s ESM-2 fallback also says "deterministic mock
    vector", and that claim is accurate - it seeds `numpy.random.default_rng` from a
    `hashlib.sha256` digest, which is stable across processes. Different generator, different
    guarantee; the correction is scoped to the antigen-processing mock only.
  - **Two further surfaces found by the adversarial pass on this very diff, in the retraction
    ledger itself** (`docs/claims_register.md` Section 3, Biological Accuracy Claims - both dated
    `2026-06-18`, both still listed as *approved corrective language*, neither carrying a mock
    note). Both are now amended in place under disclosure rather than silently edited:
    - The MHCflurry row asserted "NetChop 3.1 and TAPreg features provide **orthogonal**,
      tool-independent processing signals" - verbatim the clause D18 retracts, and verbatim the
      word this same commit removed from `src/features.py`. Retracted; first sentence retained.
    - The Rock & Goldberg 1999 row asserted "**Predicted via NetChop 3.1** (Nielsen et al. 2005)".
      The pipeline does not predict via NetChop 3.1. Retracted and replaced with language that
      also names the circularity.
    - Both rows' `Location` pointers (`docs/paper.md` Section 2.2; `docs/feature_glossary.md`) were
      already orphaned - neither file still contains the clause - and are now marked historical.
  - `docs/model_cards/rf_33feature_integrated.md`'s cache note called the values "high-fidelity
    mock scores calibrated to literature ranges"; that overstates a hand-coded rule plus `hash()`
    jitter and carried no non-reproducibility note. Corrected, and the pre-existing non-ASCII
    `U+2248` / `U+00A7` characters on that line replaced per `.claude/rules/encoding.md`.
  - `docs/proposals/2026_feature_upgrade_roadmap.md`'s D18 note still read "Code surfaces still
    present the features as real" in the present tense - the doc D18 names as its own remedy
    tracker. Updated, while keeping the distinction that **disclosure is not repair**: the mock
    still feeds `data/antigen_processing_cache.csv` and the actual fix remains Phase 1 step 8.
  - `scripts/batch_experiment_runner.py`'s mode-33 comment given the same note.
  - **A citation this commit invalidated itself:** D18 cited
    `scripts/precompute_antigen_processing.py:139,148` for the `mock_fallback=True` call sites, but
    this commit's own edits shifted them to 144/153. Re-anchored by symbol as well as line.
  - **KNOWN, PRE-EXISTING, NOT FIXED HERE - two `file.py:NNN` citations into
    `src/train_classifier.py` were already wrong before this commit** and are shifted further by
    it. Recorded rather than silently carried: (a) `docs/holdout_and_qc_policy.md:20` cites `:555`
    for the `GOLD_STANDARD_EPITOPES` exclusion; the real site is the `gs_mask = ...isin(...)` line
    (671 before this commit, 675 after). (b) `docs/claims_register.md` D15,
    `docs/proposals/2026_feature_upgrade_roadmap.md:227`, `scripts/audit_cv_leakage.py:307`, and an
    earlier `CHANGELOG.md` entry all cite `:781-786` for where `rf_oof_predictions*.csv` is
    written; the real writes are at 934/939 before this commit, 941/946 after. **(b) is
    load-bearing** - it is the code-traced provenance chain D15 uses to establish the Tier A
    leakage exposure, so a reader following it lands on unrelated code. Left for a dedicated pass
    rather than widened into this one. **This is the third instance of the same failure mode**
    (line-number citations rotting as files change), so the fix worth making is systemic: anchor
    by symbol, and add a CI check that resolves `file.py:NNN` citations in tracked docs the way
    `scripts/check_doc_commit_refs.py` already resolves commit SHAs.
  - Item (3) of D18 remains open, and is **understated in the original row**: `docs/paper.md`
    carries **three** mode-33 surfaces with no mock note (ablation prose, the Table 1 row, and the
    imputation-coverage sentence), not one. Note that exposure is a *missing disclosure, not a
    false attribution* - `docs/paper.md` never names NetChop or TAPreg. Deferred to the manuscript
    submission pass. No model, feature value, metric, or test-assertion changes anywhere in this
    entry; verified by an AST comparison showing all **four** touched `.py` files
    (`src/features.py`, `src/train_classifier.py`, `scripts/precompute_antigen_processing.py`,
    `scripts/batch_experiment_runner.py`) differ from their prior state only in
    comment/docstring/string-literal text.
- **RETRACTED: the H2 Tier A primary-hypothesis result R10 = 0.9494 is VOID** (`docs/claims_register.md`
  **D17**). The binding-only arm of that comparison was computed against an **all-zeros binding
  matrix**, so the denominator was a constant, not a baseline.
  - Three independent signatures of a constant score vector in `results/h2_tier_a_fold_metrics.csv`:
    for `method == binding_only_max`, `auc_roc` is **exactly 0.5000 with std 0.0 in all five folds and every subgroup that has both classes**; `auc_pr`
    equals the fold base rate exactly (146/192, 146/191); `ndcg_10` equals `auc_pr` to within
    floating-point rounding.
  - Root cause is `f360b90`, which introduced the placeholder. `37d1d67` (2026-06-18) is the FIX,
    and states it in its own message: "peptide_binding_matrix_v3.csv was an all-zeros placeholder
    since commit f360b90." The H2 artifact was generated against the placeholder.
  - **The integrated arm was degraded by the same file** - `prepare_features_30` sources 10 of its
    30 features from it, so the "integrated model" ran with 10 dead features.
  - **Corrected by controlled re-run** (identical script, data, model and seed; only the matrix
    differs): binding-only AUC-ROC **0.6636** / ISSR@10 **0.8947**; integrated AUC-ROC **0.7563** /
    ISSR@10 **0.9474**; **R10 = 1.0588** (95% CI [0.9778, 1.1220], sign-flip p = 0.1875);
    **R25 = 1.0331**. Verification control: re-running against the `f360b90` matrix reproduces the
    pre-regeneration `results/h2_tier_a_summary.csv` **byte-for-byte**, establishing the matrix as
    the sole cause.
  - **The H2 decision is UNCHANGED: NOT SUPPORTED.** Note the correction moves R10 *upward* past
    1.0 - the void artifact reported a lower ratio than a valid measurement does.
  - **Not a D15 leakage defect.** The v3 corpus is 1,004 rows / 1,004 unique peptides, so
    `StratifiedKFold` is already peptide-disjoint on it and a grouped re-run would be a no-op.
  - `docs/Wet_Lab_Protocol_v1.md` pre-registered 0.9494 as its powering prior and is marked
    **do not run, submit, or cite until re-derived**. A separate error corrected in the same pass:
    three of this repo's own annotations had conflated the H2 computational gate (R10 >= 2.0) with
    that protocol's Primary criterion, which pre-commits **no fixed multiple** and instead requires
    R10 > 1.0 with a bootstrap CI lower bound above 1.0. The corrected figure passes the first and
    fails the second (0.9778), so the disclosed null stands - on the protocol's own terms.
  - **Regenerated 2026-08-10:** `results/h2_tier_a_*` and `results/final_validation_report.md` now
    carry the corrected values, reproducing the figures above byte-for-byte. The corrected R10 is
    bound in the local claims manifest against `results/h2_tier_a_summary.csv`.
- **DISCLOSED: the `feature_mode=33` antigen-processing features are MOCK, not NetChop 3.1 / TAPreg
  output** (`docs/claims_register.md` **D18**). `scripts/precompute_antigen_processing.py` calls both
  predictors with `mock_fallback=True`, which short-circuits before any network call.
  - **The values are not reproducible**: the generators use `hash()`, which CPython salts per
    process and the original seed was never recorded, so the shipped
    `data/antigen_processing_cache.csv` cannot be reproduced.
  - **Two biological inferences retracted.** `netchop_score` ranking first was cited as "confirming
    independent proteasomal processing signal" and as consistent with Rock & Goldberg 1999. The
    generator **already assumes** hydrophobic/basic C-terminal cleavage preference, so its
    importance cannot be evidence *for* that mechanism - the inference is circular. Same error
    class as D13. Corroboration: under the v5 peptide-grouped splitter, mode 33 exceeds mode 31 by
    **+0.0027 AUC-PR** (0.6085 vs 0.6058).
  - **"Best v3 model" and "recommended for production" designations withdrawn** across
    `docs/data_registry.md` AD-9 (a LOCKED row, amended under disclosure rather than silently
    edited), `docs/model_evaluation_summary.md`, and both the 31- and 33-feature model cards.
    **`mode_31` remains the canonical production track.**
  - Disclosure was partial, not absent - `docs/limitations_statement_v1.md` and the 33-card's cache
    note named the mock - but seven further tracked surfaces presented it as real, including
    `README.md` and `ARCHITECTURE.md`, and the 33-card's own feature schema cited Nielsen 2005 and
    Peters 2003 for values neither tool produced. All are now corrected.
  - Still open: `docs/limitations_statement_v1.md` and `scripts/precompute_antigen_processing.py`
    describe the mock as "deterministic", which the per-process salting refutes.
- **BREAKING (reported metrics): peptide-level CV leakage remediated and every certified v5
  number re-baselined** (`docs/claims_register.md` D15, Phase 0 of
  `docs/proposals/2026_feature_upgrade_roadmap.md`). The leakage disclosed in the audit below
  is now closed at the source rather than only documented.
  - `src/ml_utils.py` gains **`PeptideGroupedKFold`**, a sibling of `MultiStratifiedKFold`
    sharing its composite stratification key (label|origin|supertype|length) but holding every
    row of a given peptide in exactly one fold. A separate class rather than a `groups=` kwarg,
    because `StratifiedKFold` raises on sparse strata while `StratifiedGroupKFold` only warns -
    one `min_stratum_size` knob cannot mean the same thing for both.
  - **`_bin_origin` now recognizes `iedb_api` as a real negative**, matching
    `scripts/build_dataset_v5.py` and `scripts/analyze_hiv1_binding_bias.py`. `src/ml_utils.py`
    was the only site that did not. This was the root cause of the silent label-only
    stratification fallback firing on *every* v5 split: it moved the rarest composite stratum
    from 2 rows to 6. Fixing it is metric-neutral (ungrouped AUC-PR 0.8347 -> 0.8343, inside
    fold noise), which is how it was verified in isolation before anything else landed.
  - The single global `min_stratum_size` pre-check is replaced by an explicit **coarsening
    ladder** (label|origin|supertype|length -> ... -> label) that records the rung actually used
    as `.stratification_components_` and prints it, and **raises** rather than degrading further
    if even label-only stratification is too sparse. Degradation is no longer silent.
  - `MultiStratifiedKFold(shuffle=False)` no longer raises (`random_state` was forwarded to
    sklearn unconditionally).
  - `src/train_classifier.py` gains `--cv-group-by {none,peptide}` (**default `peptide`**) and
    `--no-fold-impute`, threaded through `train_models`/`_cross_validate` as keyword-only
    parameters. The **Python API defaults to legacy behavior** (`cv_group_by=None`,
    `fold_impute=False`) so `src/cli.py`, `src/bias_skew_finalization.py`,
    `scripts/regenerate_shareout_pngs.py` and the Colab notebook are unchanged; the **CLI
    defaults to honest**, because the CLI is what produces certified artifacts.
  - **The shipped model artifact and its operating point both changed, and both were also
    stale before this run.** `models/v5/model_artifact_checksums.json` and
    `models/v5/optimal_thresholds.json` were last written by `58bbc15` (2026-06-26), i.e. against
    the *earlier, smaller* v5 build - not the 35,597-row corpus shipped since `d3972f7`
    (2026-07-05). Regenerating them here corrects that drift as well as reflecting the grouped
    splitter. `rf_31feature_integrated.joblib` moves sha256 `a5cec4c7...` -> `e2acd332...` and
    62,716,233 -> 128,089,513 bytes (the size roughly doubles because the 2026-06-26 manifest
    described a model trained on the pre-merge corpus, so this is a corpus-driven change, not a
    hyperparameter one; `n_estimators` is 200 in both). **The v5 operating-point ledger moves materially, and
    a THIRD copy is stale:** `models/v5/optimal_thresholds.json` goes from `threshold` 0.25
    (precision 0.730 / recall 0.846 / F1 0.784) to **0.329 (precision 0.516 / recall 0.664 /
    F1 0.581)**. That F1 drop is the expected consequence of picking an operating point on honest,
    non-leaked out-of-fold predictions - the earlier one was tuned on leakage-inflated scores.
    **This is NOT the file production reads.** `config.yaml:86` (`thresholds_path`) points at
    `models/optimal_thresholds.json`, and `functions/stage4_immunogenicity_scoring.py` resolves
    `optimal_thresholds.json` under the configured model dir - i.e. the root copy, which this run
    did not regenerate and which sits at a third value again (`threshold` 0.325 / F1 0.732).
    **Production scoring is therefore still on a pre-remediation operating point.** Regenerating
    the root copy is deliberately left as a separate, owner-visible step rather than folded into
    this re-baseline, because it changes shortlist sizes for every downstream consumer.
  - **Antigen-processing median imputation moved inside the fold** for feature modes 33/35
    (`src/features.py` `load_antigen_processing_cache(..., impute=False)` plus
    `antigen_processing_cache_medians()`). The whole-cache median leaked held-out peptides into
    the training features. Modes 21/30/31/50/166 are provably unaffected - mode-31 OOF scores
    are bit-identical across the flag (max abs diff 0.0). The final full-pool refit still uses
    whole-cache medians, since the full pool is that model's own training set, so the shipped
    `.joblib` is unchanged by this repair.
  - **Certified ledgers regenerated** under the grouped splitter. `models/v5/training_results_mode31.csv`:
    RF **AUC-ROC 0.9429 -> 0.8137**, **AUC-PR 0.8312 -> 0.6058** (XGB 0.9096 -> 0.8093,
    0.7672 -> 0.5597). `models/v5/training_results_ablation.csv` retrained across modes
    21/31/33/35 (AUC-PR 0.8158 -> 0.5047, 0.8312 -> 0.6058, 0.8313 -> 0.6085, 0.8311 -> 0.6069).
    `results/per_virus_eval_v5_mode31.csv` mean AUC-ROC **0.751 -> 0.658**.
    `results/pooled_honest_same_pathogen.csv` **0.712 -> 0.6015** ROC / 0.917 -> 0.8711 PR.
    `results/loo_binding_confound_decomposition.csv` regenerated (R1/R2/transfer-gap means
    0.751/0.654/0.191 -> 0.658/0.551/0.088); its `loo_cross_virus` column is unchanged at 0.463,
    confirming that column was never exposed to this defect.
  - **New `*_no_vaccinia` columns** on the training-results ledgers: an OOF re-slice with the
    `Orthopoxvirus vaccinia` bloc (77.8% of active negatives) dropped from validation, at zero
    extra model fits. Mode-31 RF AUC-PR 0.7328 / AUC-ROC 0.6702. **This is not the same quantity
    as a corpus refit without vaccinia** (`results/cv_leakage_audit.csv`,
    `peptide_grouped_splitter_no_vaccinia`, AUC-PR 0.7693 / AUC-ROC 0.7427) - the re-slice scores
    the shipped model on target-virus rows, the refit answers how much of the headline the bloc
    accounts for. Both move the same way (AUC-PR up, AUC-ROC down) but by different magnitudes,
    so they are not interchangeable. AUC-PR rises partly mechanically, since dropping vaccinia
    lifts the validation base rate from 0.226 to 0.568; AUC-ROC falls because the vaccinia decoys
    were trivially separable and removing them leaves a harder negative set (AUC-ROC is
    prevalence-invariant, so the base rate does not explain that fall).
  - **Tier A deliberately not re-run.** Only 414 of its 704 peptides resolve to an active v5
    row, so a grouped re-run would score a smaller, non-comparable field rather than correct
    this one. `results/table3_tier_a_metrics.csv` (0.828) stands as a labeled 2026-05 /
    30-feature / unweighted / 200-tree historical figure (D16), and
    `scripts/verify_tier_a_provenance.py` still reproduces its certified cells.
  - `scripts/audit_cv_leakage.py` gains `production_splitter_repaired` and
    `production_grouped_splitter` arms that use the real `src.ml_utils` classes with full
    composite-key arguments. The two original D15-anchor arms are **unchanged in code and still
    reproduce 0.8347 / 0.6092 to 4 decimal places**; the repaired arms measure 0.8343 / 0.6079,
    so the 0.0004-0.0014 deltas are demonstrably noise against the 0.0065-0.0229 fold standard
    deviations. (The anchor arms are not bit-frozen: `_fold_overlap` passes the full composite-key
    arguments, so the `_bin_origin` fix above shifted its per-fold overlap percentages, and the
    reported overall peptide overlap moves 71.02% -> 71.05%. The AUC cells move only in the 7th
    decimal.)
- **GNN promotion Gate 1 re-anchored from AUC-PR >= 0.85 to >= 0.65** under a peptide-grouped
  splitter (`src/verify/promote_gnn.py` `GATE1_AUC_PR_MIN`, mirrored in `ROADMAP.md` and
  `docs/architecture/gnn_models.md`). The 0.85 threshold was set against the now-retracted
  ungrouped RF baseline of 0.8312; against the certified 0.6058 it was unreachable rather than
  ambitious. The `ROADMAP.md` gate list also previously omitted Gate 5 entirely and stated
  Gate 2 as `< 0.02` where the code enforces `<= 0.02`; both corrected against the code.
  The **pathogen-expansion gate** in `ROADMAP.md` is likewise re-anchored from `AUC-PR >= 0.80`
  to `>= 0.65`, and both gates now state the splitter explicitly.
- Public metric disclosures updated to the re-baselined figures with their retracted
  predecessors named: `README.md`, `docs/paper.md` (Sections 2.4, 3.2-3.5, Tables 1/2/2b/3/3b),
  `docs/model_evaluation_summary.md`, `docs/validation_summary.md`, `ARCHITECTURE.md`,
  `USAGE.md`, `docs/data_registry.md`, `figures/captions.md`, and the live
  `/model-info` (`api/main.py`) and Streamlit (`app/demo.py`) contamination disclosures.
  `docs/model_cards/ann_30feature.md` and `xgb_30feature.md` gain the D15 disclosure they
  previously lacked entirely (their v3-era numbers are labeled as not re-measured).
  `ARCHITECTURE.md`'s description of the Tier A figure as "v3-era" is corrected to the
  720-row root corpus at `69e0e5c` per D16's second correction.

### Added
- **Peptide-level cross-validation leakage audit** (`scripts/audit_cv_leakage.py`, output
  `results/cv_leakage_audit.csv` with a provenance sidecar recording the dataset SHA-256,
  seed, and estimator count). `src/train_classifier.py` cross-validates with
  `MultiStratifiedKFold` (`src/ml_utils.py`), which accepts a `peptides=` argument but uses
  it only to bin length for stratification - never as a fold group. The v5 corpus is
  deduplicated on `(peptide, hla_allele)` rather than on peptide, and every
  `feature_mode=31` feature is a pure function of the peptide string, so rows sharing a
  peptide are feature-identical and land on opposite sides of a fold boundary: **71.0% of
  held-out test rows have their exact peptide present in that fold's training set** (as first
  measured; the same figure reads 71.1% after the Phase 0 `_bin_origin` fix changed fold
  composition - see the Changed entry above). Holding
  the RF configuration fixed at production's own settings (`n_estimators=200`,
  `random_state=42`, `class_weight=balanced`) and changing only the splitter moves AUC-PR
  from 0.8347 to 0.6092 (+0.2255, +37.0%). The production-splitter arm reproduces the
  certified ledger cell (`models/v5/training_results_mode31.csv`, AUC-PR 0.8312) to within
  0.0035, so the gap is attributable to leakage rather than to a modeling difference.
  Recorded as `docs/claims_register.md` D15.
- **`docs/proposals/2026_feature_upgrade_roadmap.md`** - ranks seven 2026-era feature-schema
  upgrades against the leakage-corrected baseline, and proposes a Phase 0 that repairs the
  evaluation harness (peptide-grouped splitter, fold-disjointness test, in-fold imputation)
  before any feature work is measured. The honest feature-mode deltas span -0.0037 to +0.0096,
  roughly 23x smaller than the leakage inflation itself.

### Fixed
- **Tier A measured under both splitters.** [**SUPERSEDED IN PART - read the two corrections
  below this bullet's original text before citing anything in it.** Its original heading said
  Tier A's "real defect is reproducibility, not leakage"; that framing, and the v3-generation
  detail in this bullet, were retracted by later commits recorded further down this same section.
  The current account: 0.828 is a **2026-05, 30-feature, unweighted, 200-tree** measurement whose
  provenance IS established - the defect is a wrong label, not irreproducibility. The corpus was
  the 720-row root `immunogenicity_dataset.csv` at `69e0e5c` (recoverable from history, not
  tracked at HEAD), **not** `data/immunogenicity_dataset_v3.csv`; and it used
  `prepare_features_30` with `n_estimators=200`, **not** `prepare_features_31` with 500. The
  v5-coverage figures below were also mispaired and are corrected in the second note. Original
  text retained for the record:]
  The SESTRAV arm of the Tier A external benchmark is the `rf_oof_score` column, which traces
  to the same ungrouped OOF output as everything else (`src/train_classifier.py` (the `rf_oof_predictions*.csv` writes in `train_models`) ->
  `src/prepare_external_validation_inputs.py:100` -> `scripts/run_tier_a_benchmarks.py:269`),
  so Tier A was never an independent held-out field. Measured on the 414 field peptides
  resolvable to an active (non-quarantined) v5 row, changing only the splitter moves AUC-PR
  0.8932 -> 0.8756 (-0.0176),
  AUC-ROC 0.5924 -> 0.5680, ISSR@10 1.0000 -> 0.9024 - an order of magnitude milder than the
  CV metrics above. Two limits are recorded: that subset is not representative of the certified
  n=704 field (positive rate 0.838 vs 0.696), so only the within-subset delta is interpretable;
  and those 414 are the maximally-exposed peptides, so the delta reads closer to an upper bound.
  Recorded as `docs/claims_register.md` **D16**: the certified 0.828 is a **v3-era** measurement
  presented as the canonical v5 `mode_31` result. The number is sound for what it is; its label is
  wrong. All 704 field peptides resolve against the tracked `data/immunogenicity_dataset_v3.csv`,
  while only 414 exist in v5 and 236 exist in neither v4 nor v5. Re-running from tracked v3 inputs
  (`prepare_features_31`, 5-fold `StratifiedKFold`, RF 500 estimators) recovers 704/704 coverage
  and matches the certified ISSR@10 (0.8429) exactly, with AUC-ROC within 0.004 and AUC-PR within
  0.009; mean deviation from the stored column is 0.084 against v3 versus 0.371 against v5,
  confirming the generation. **The v5 mode-31 model has never been evaluated on the full Tier A
  field and cannot be** - 290 of its peptides are absent from v5 - so re-running Tier A under v5
  yields a different, smaller (n=414) field whose numbers are not comparable to the published
  ones. That is a replacement, not a refresh.
  [**Second correction (2026-08-09), on the v5-coverage figures in the paragraph above.** It read
  "only 414 exist in v5 and 236 exist in neither v4 nor v5" - arithmetically impossible, since
  704 - 414 = 290, not 236; the pairing silently required 54 v4-only peptides and there are zero.
  The two figures measure different things. Measured directly: **468** of the 704 exist somewhere
  in v5 and **236** exist in neither v4 nor v5 (none are v4-only); only **414** resolve to an
  **active, non-quarantined** v5 row, the other **54** appearing solely in quarantined rows. So
  236 + 54 = **290** unscoreable, and n=414 remains the correct evaluable field size - the
  conclusion of the paragraph stands, only its justification was misstated.]
- **Whole-repo coverage re-measured: 47.88%, not the published 34.37%.** `ROADMAP.md`,
  `docs/security_compliance.md`, and `docs/claims_register.md` all carried "34.37%
  (branch-inclusive, measured 2026-06-22) - a hair under the floor" against a `fail_under=35`
  gate. Both halves were wrong: the number by 13.5 points, and the characterization in the
  opposite direction (the gate reports "Required test coverage of 35.0% reached"). All three
  locations updated with an explicit supersedes note.
- **Wet-lab pre-registration retargeted to the production model and its success bar grounded.**
  `docs/Wet_Lab_Protocol_v1.md` was written against the GNN - a deferred, GPU-gated research
  track never promoted through `src/verify/promote_gnn.py` - so it could not have been run
  against the system that exists; it now targets the RF mode-31 production scorer. Its
  pre-committed `R10 >= 2.0` success criterion exceeded SESTRAV's own certified computational
  analog of that ratio (0.9494, a null) by more than 2x; the criterion is now `R10 > 1.0` with
  a bootstrap CI lower bound above 1.0, the disclosed prior stated up front, and the expected
  null pre-registered as a publishable result. Peptide selection moved from absolute probability
  thresholds to rank, since the model emits a triage score rather than a calibrated probability.
  Added an explicit status banner: not funded, not IRB-approved, not scheduled.
- **The two metrics cited as the leakage-honest corrective are themselves inflated.**
  `results/per_virus_eval_v5_mode31.csv` (per-virus mean AUC-ROC 0.751) and
  `results/pooled_honest_same_pathogen.csv` (Def A pooled AUC-ROC 0.712) have been cited as
  the honest antidote to the retracted pooled 0.9368/0.7678 (`docs/claims_register.md` D12).
  Both are computed downstream of `models/v5/rf_oof_predictions_mode31.csv`, which the same
  `MultiStratifiedKFold` path writes - not an independent splitter, as had been assumed.
  Measured under a matched peptide-grouped splitter: the per-virus mean falls to
  0.6587 +/- 0.0908 (+0.0925, +14.0% inflation) and the pooled honest figure to 0.5989
  (+0.1135, +19.0%). Both production-splitter reproductions match their certified values
  almost exactly, validating the measurement. The LOO cross-virus table
  (`results/loo_cross_virus_v5_clean.csv`) is confirmed genuinely unaffected: it trains a
  fresh model per held-out virus with explicit virus-level partitioning and never uses
  `MultiStratifiedKFold`. No published number is changed here - this records the finding and
  its scope; the re-baseline itself is a separate, owner-sequenced decision.
- **False held-out-cohort claim removed from the served API and demo.** `api/main.py`'s
  `/model-card` endpoint and `app/demo.py`'s disclosure expander both claimed SESTRAV "is
  evaluated on a held-out independent validation cohort (SARS-CoV-2 and Influenza A) ... with
  no overlap with the training set" - inside the field literally named
  `contamination_disclosure`. Both are trained viruses in v5 (SARS-CoV-2 n_pos 2473, IAV
  n_pos 342, `results/per_virus_eval_v5_mode31.csv`); stranded v4-era copy that survived the
  v5 migration and contradicted `api/main.py`'s own correct training-set description three
  lines above it. Replaced with the true v5 posture and the D15 splitter disclosure.
- **16-peptide holdout scope corrected, not "Tier A/B quarantine."** `GOLD_STANDARD_EPITOPES`
  (`src/iedb_data_loader.py:24`) excludes exactly 16 peptides from training
  (`src/train_classifier.py` (the `gs_mask` gold-standard exclusion in `train_models`)); `docs/holdout_and_qc_policy.md`, both RF model cards, and
  `docs/paper.md` all overstated this as "Tier A and Tier B Gold Standard validation peptides
  ... strictly excluded" / "permanently quarantined." 414 of the 704 Tier A peptides are
  present in the v5 training corpus (D16). This is the root cause of D16's "the SESTRAV Tier A
  arm was never independent"; corrected at all four locations, which also supplies the
  replacement language the "conservative" framing fixes below depend on.
- **RETRACTED SHAP 60/40 split removed from `ARCHITECTURE.md`.** `ARCHITECTURE.md:179-181`
  still restated the pre-D13 "roughly 60% MHC binding / 40% TCR-contact" figure verbatim,
  contradicting `README.md:157` ("Retracted") and the register itself. Replaced with an
  explicit RETRACTED note citing D13 and the all-zero `bind_*` SHAP columns.
- **QC policy amended to require peptide grouping.** `docs/holdout_and_qc_policy.md` mandated
  "strict stratified 5-fold cross-validation" - the exact splitter D15 indicts - as binding
  policy. New certified runs must now group by peptide; documented as a hard prerequisite for
  any future re-baseline (H6).
- **Hardcoded baseline printout corrected to read its cited source.**
  `scripts/compute_ann_baseline_summary.py:194` printed a literal `RF AUC-ROC 0.7268 AUC-PR
  0.8317` attributed to `training_results.csv`, which actually holds 0.9429/0.8312. Now reads
  the RF row from `--results-file` at call time, with an explicit D15 caveat printed alongside.
- **Test-count claim corrected.** `docs/security_compliance.md:21` said "200+ tests" against
  an actual, much higher floor (1,200 elsewhere, 1809 current); now states "More than 1,200
  pytest test cases" with a dated correction note.
- **`results/pooled_honest_same_pathogen.csv` tracked.** Cited by D15, its Section-4 row, this
  CHANGELOG, and the roadmap as the binding source for the 0.712 honest pooled same-pathogen
  figure, but gitignored - a reader could not open the evidence for a number the claims
  register asserts. Same defect class `ad65a21` closed for `External_Validation_Sign_Off.md`
  hours earlier, reintroduced by the same day's own D15 edit. Un-ignored (277 bytes, one row,
  regenerates from `scripts/compute_pooled_honest_metric.py`).
- **D16 corrected a second time: 0.828 is 30-feature, unweighted, 200 trees - not 500.**
  `results/external_validation_input.csv`'s only commit (`f360b90`, 2026-05-23) predates
  `feature_mode=31`'s introduction (`27cdc61`, 2026-06-18) by 26 days, so 0.828 cannot be a
  mode-31 measurement; it belongs to the 30-feature track. All 704 stored `rf_oof_score`
  values are exact multiples of 1/200 (704/704, vs 362/704 for 1/500), fingerprinting
  `n_estimators=200` and refuting the 500 the first D16 pass asserted. Root cause of the
  original mislabel identified: the 31-feature v3 weighted CV mean (0.8275628) sits 0.0002
  from this 30-feature field metric (0.8277666) by coincidence; treating that coincidence as
  agreement licensed collapsing two different measurements into one headline. `README.md`,
  `USAGE.md`, and both RF model cards' "conservative by construction"/"strictly out-of-fold"
  framing withdrawn (not softened) at this point - D15 shows the leakage runs toward SESTRAV,
  so the framing was backwards. `README.md`'s "self-proteome Gate 1 AUC-PR 0.8897" also
  corrected here: not a self-proteome metric (no such artifact exists; "Gate 1" is a GNN
  promotion threshold), and not the current corpus (which reports 0.8312).
- **The 0.828/0.8897 relabel propagated from footnotes to the public headline.** The corrections
  immediately above landed as fine-print footnotes without updating the text three lines above
  them: `README.md`'s top comparison table (:30) and Tier A table (:105) still read
  "full_31/mode_31" for the 30-feature figure; `ARCHITECTURE.md:164-165` asserted "canonical
  full_31 AUC-PR 0.828 (OOF)" with no D15/D16 disclosure at all; `docs/model_evaluation_summary.md`
  and `docs/validation_summary.md` still stated "Self-proteome Gate 1 AUC-PR 0.8897" as live
  fact; `docs/data_registry.md`'s v5 Build Log was missing the row for the `d3972f7` rebuild
  (2026-07-05) that produced the shipped 51,185/35,597-row corpus entirely (H7). All propagated
  to match the corrected internal record. Separately, `docs/model_evaluation_summary.md:76-80`
  had called the 0.8276-vs-0.828 coincidence a "reconciliation" - the documented root cause of
  the original mislabel - and is now corrected to state plainly that they are not the same
  measurement (H2). `rf_31feature_integrated.md`'s 500-vs-200-estimators mismatch against the
  tracked `src/train_classifier.py` (H3) is flagged rather than resolved, pending archaeological
  confirmation of which generation "500" ever described.
- **"Conservative by construction" / "strictly out-of-fold" framing retired from `docs/paper.md`**
  (Abstract, Section 2.4 Evaluation Methodology, Section 3.5 Table 4 caption and narrative) -
  the 7 locations in this file the register had flagged as still carrying the withdrawn framing
  after `README.md`/`USAGE.md`/the model cards were already fixed. Section 3.5's SESTRAV row
  relabeled per D16 to match the front-door fix above. The paired-bootstrap paragraph now
  discloses that both significance tests were computed on the leakage-inflated OOF arm and that
  the binding-only result (p=0.04) clears zero by only 0.0018 within a 0.069-wide CI, so should
  be treated as unconfirmed pending a peptide-grouped re-run.
- **A leakage-explained gap misread as biology, retracted.** `docs/paper.md` Section 3.4 stated
  the pooled model (AUC-ROC 0.943) exceeding most per-virus values "indicat[es] that cross-viral
  training provides complementary discriminatory signal." Pooled AUC-PR is +37.0%
  leakage-inflated versus the per-virus mean's +14.0% (D15); the gap is substantially explained
  by that differential inflation rather than by validated cross-viral signal. Inference
  retracted explicitly, not deleted silently.
- **`rf_33feature_integrated.md` given the D15 leakage disclosure the other two RF model cards
  already carried** - it was the only one with zero corrective language despite reporting the
  same stratified-but-ungrouped 5-fold OOF metric. Scoped honestly: only mode-31's
  splitter-leakage delta has been directly measured (+0.2255 AUC-PR, `results/cv_leakage_audit.csv`);
  mode-33's own delta has not. Same 500-vs-200-estimators flag added as `rf_31feature_integrated.md`.
- **`docs/claims_register.md` D12 marked superseded-in-part by D15.** D12's own "honest"
  corrective figures (per-virus mean 0.751, pooled same-pathogen 0.712) are themselves
  peptide-leakage-inflated - D15 measures them at 0.6587 and 0.5989 under a peptide-grouped
  splitter - but D12 carried no cross-reference to that fact. Added the same SUPERSEDED banner
  pattern already used on Section 2's D15-affected rows.
- **"Honest" disambiguated at four locations that used it for a decoy-corrected figure without
  flagging it is not also leakage-corrected.** README.md, `docs/model_evaluation_summary.md`,
  `docs/validation_summary.md`, and `docs/model_cards/rf_31feature_integrated.md` all stated
  "the honest pooled same-pathogen ROC is 0.712" (or the 0.751 per-virus mean) with no leakage
  caveat nearby. Added "(decoy-corrected)" qualifiers and the D15 peptide-grouped reproduction
  values at all four.
- **`CITATION.cff`'s abstract described "Version 2" GNN work as "graph neural network
  benchmarks (GCN, GAT, bipartite peptide-allele)."** Per D1 the actual v2.3 GNN research track
  is GINEConv+ESM-2 (`GraphPredictorV2`); GCN/GAT/bipartite are a real but separate historical
  benchmark. Citation metadata now names the shipped architecture and scopes the older
  benchmark as retained-for-reference.
- **README's citation of `results/external_benchmark_comparison.md` corrected to match its
  actual content.** README described it as methodology for the certified 5-tool Tier A
  comparison; it is dated 2026-05-22, compares only SESTRAV against one binding-only baseline,
  and itself carries the pre-D16 "31-feat" mislabel. Both citing locations now describe it as
  historical reference, not a citable source for the current comparison.
- **Wet-lab protocol's disclosed prior traced to a different model generation than the one
  under test.** `docs/Wet_Lab_Protocol_v1.md`'s R10 success criterion is grounded in a 0.9494
  prior from the Tier A family, whose SESTRAV arm (D16) is a 30-feature, 200-tree, 2026-05
  measurement - not the production mode-31 model the protocol's own Objective and Section 2
  target for the physical assay. Added an addendum disclosing the mismatch; not resolved, since
  no mode-31-substrate R10 exists without a grouped-splitter re-run (D15).
- **README's comparison table claimed "pip-installable"; the package is not yet on PyPI**
  (`ROADMAP.md`: "Installation is from source today"), and README's own Quick Start already said
  so. Table cell corrected.
- **Stale "v4" reference in README's Paradigm 1/2 framing corrected to "v5"** - the
  generalization-set corpus moved to v5 well before this sentence was last touched; Paradigm 2
  is explicitly labeled v5 two sections below it.
- **An arithmetically impossible coverage claim in the certified claims register, corrected.**
  `docs/claims_register.md` D16 stated "Only 414 of the 704 peptides exist in v5 and 236 exist in
  neither v4 nor v5" - both cannot hold, since 704 - 414 = 290, not 236, and the pairing silently
  required 54 v4-only peptides where there are **zero**. The figures measure different things and
  had been conflated. Measured directly, and matching what `scripts/verify_tier_a_provenance.py`
  has printed all along: **468** exist somewhere in v5; **236** exist in neither v4 nor v5;
  **414** resolve to an **active, non-quarantined** v5 row; the other **54** appear only in
  quarantined rows; so **290** cannot be scored by the v5 model. Only the register and the
  script's docstring were wrong. n=414 remains the correct evaluable field size, so every
  downstream conclusion is unchanged. The "exists in v5" versus "resolves to an active v5 row"
  distinction was propagated to `docs/paper.md`, the feature-upgrade roadmap, D15's Tier A subset
  wording, and this file.
- **Two claims-register rows still asserted retired numbers as live fact.** The D3 (GNN promotion
  gates) row cited the D12-retracted 0.7678 without retraction framing, asserted a "Gate 1
  self-proteome 0.8897" that does not exist (Gate 1 is a GNN promotion threshold,
  `src/verify/promote_gnn.py:8`; no self-proteome artifact exists in this repository), and
  miscomputed both of its differences (0.85 - 0.7678 = 0.082, not 0.12; 0.85 is 0.04 *below*
  0.8897, not above). The Section 4 row attributed 0.8897 to "commit e6aafe2" - `git log --
  models/v5/training_results.csv` returns only `58bbc15` and `7656b8f`, and `e6aafe2` touched a
  different path whose values at that commit are the D12-retracted 0.7678/0.9368. Both rewritten.
  D15's row also still carried the retracted D16-v2 text ("a v3-era result ... reproduces from
  tracked v3 inputs at 704/704"), superseded by `dd5a356` but missed there at the time.
- **The withdrawn "conservative out-of-fold" framing survived in two tracked source files**, which
  the B3 pass never reached because its enumeration listed only markdown.
  `src/external_validation_fairness.py` emitted "SESTRAV RF uses 5-fold out-of-fold predictions
  (conservative)" into a report section headed "## Mandatory Disclosure", and
  `src/external_validation_finalize.py` emitted "SESTRAV RF uses conservative OOF scoring" into
  every MCDA verdict block - the same defect class as the API/demo `contamination_disclosure`
  (fixed earlier) and the hardcoded baseline print (H8). Both now state the D15-accurate
  direction: the arm is optimistic, not conservative.
- **`docs/model_cards/rf_30feature.md` compared 0.864 against 0.828** - the 31-feature ablation
  mean (n=1,004) against this model's Tier A *field* metric (n=704). The like-for-like counterpart
  is 0.825 (`combined_30`, same ablation table), as `docs/claims_register.md` D8 already stated.
  This is the card D16 singles out as correct all along, so the mispairing was unusually likely to
  be trusted. Its "Metrics on v3 dataset" heading was also stale: the corpus is the 720-row root
  `immunogenicity_dataset.csv` at `69e0e5c`, not the 1,004-row v3 dataset.
- **`README.md`'s Track Definitions bound the 21-feature row to 0.772**, which is `physico_20`'s
  ablation value; `sestrav_21` is **0.784**. All six rows re-checked against their source.
- **`ARCHITECTURE.md` and `USAGE.md` quoted the per-virus mean 0.751 with no splitter
  disclosure**, which D15 makes mandatory wherever that figure appears. Both now record that it
  reproduces at 0.6587 under a peptide-grouped splitter (+0.0925, +14.0%).
- **This CHANGELOG's own D16 bullet, and a released `[2.0.x]` entry, still asserted retracted
  accounts** (respectively the v3-corpus/500-estimator first draft, and "Self-proteome Gate 1
  AUC-PR 0.8897 is unaffected"). Both marked superseded in place with the corrected account rather
  than rewritten, since released entries record what was reported at the time.

---

> **Everything below this line was staged as `## [2.1.0] - 2026-08-07` and has been folded back
> into `[Unreleased]` (2026-08-10).** No `v2.1.0` tag was ever pushed, and `CITATION.cff`'s
> `date-released: 2026-08-07` predated the D15/D16 disclosure, so releasing it would have
> shipped a version that structurally could not disclose findings already public on `main`.
> The version identifier is back at `2.0.3` across `pyproject.toml`, `CITATION.cff`, `README.md`,
> `USAGE.md`, and `api/main.py`. These entries are unreleased, not retracted - subsection
> headings therefore repeat within `[Unreleased]`, and the block above this divider is the
> Phase 0 work of 2026-08-10.

### Security
- **PredIG Docker image pinned off the mutable `:latest` tag**
  (`scripts/run_predig_wrapper.py`). This wrapper was the last of four PredIG call sites
  still pulling `bsceapm/predig:latest`; it now uses the same content digest already pinned
  in `scripts/run_predig_batched.py`, `scripts/run_external_tier_a.ps1`, and
  `scripts/run_external_tier_b.ps1`, so all four resolve to one validated image instead of
  whatever `:latest` happens to point at on a given day.
- **Dependabot cooldown window added** (`.github/dependabot.yml`): `cooldown.default-days: 7`
  on all three `package-ecosystem` blocks (`pip` root, `pip` `/environments`,
  `github-actions`). Newly published versions were previously eligible for a bump with zero
  waiting period, which narrows the window in which a compromised release could be proposed
  before the advisory databases catch it. Closes semgrep `dependabot-missing-cooldown`.

- **`LICENSE` now detected as MIT by GitHub instead of "Other".** The copyright block
  spanned two lines, but only the first began with `Copyright`; GitHub's `licensee`
  detector strips copyright lines before template matching, so the second line
  (the five author names) was treated as license BODY text and pushed the file below
  the similarity threshold for the MIT template. The author line is now its own
  `Copyright (c) 2026` line - the idiomatic multi-holder form. No legal substance
  changed: the grant, conditions, and warranty disclaimer are byte-identical.
- **Dead citations in tracked docs re-pointed at targets a reader can actually open.**
  Seven reader-facing references pointed at paths that are not in the repository.
  `README.md`'s certified-headline footnote and `USAGE.md:178` cited the gitignored
  `docs/external_testing/External_Validation_Sign_Off.md`; both now cite the tracked
  `results/external_benchmark_comparison.md` for methodology plus
  `results/table3_tier_a_metrics.csv` and `docs/claims_register.md` for the certified
  metrics and their scope boundaries, and
  `docs/claims_register.md` gained an explicit note that the sign-off file is an internal
  artifact named for provenance completeness, not a document a reader can open. Two
  typo-class defects fixed in the claims register itself: `docs/model_cards/rf_31feature.md
  (pending)` -> `docs/model_cards/rf_31feature_integrated.md`, and `docs/naming.py` ->
  `src/naming.py`. `docs/model_evaluation_summary.md`'s provenance note cited
  `docs/nn_gnn_project2_sync_matrix.md`, which has never existed; it now cites the tracked
  `docs/nn_gnn_optional_module_guide.md`. `docs/model_cards/rf_30feature.md` told the reader
  to "See `results/scoring_error_audit.md`", a generated artifact that is not tracked; it now
  names the generator, `scripts/scoring_error_audit.py`. `docs/architecture/gnn_alphafold_debate.md`
  proposed `src/generate_structural_cache.py`; that script was never created under that name,
  and the design record now points at what was actually built,
  `scripts/run_pandora_structures.py` (PANDORA/MODELLER rather than AlphaFold).
- **Contributor-facing instruction to run a script that does not exist, removed.**
  `.github/ISSUE_TEMPLATE/data_contribution.md` instructed data contributors to run
  `python scripts/check_overlap.py`, which is absent repo-wide (`git ls-files '*overlap*'`
  returns nothing), against `data/immunogenicity_dataset_v3.csv`, two dataset generations
  stale. Replaced with a plain request to state known overlap against the current v5 dataset,
  noting that maintainers re-run a full overlap and contamination check before any merge, so
  an approximate answer does not block a submission.
- **Tier-1 `results/` silent-overwrite guard closed for LOO cross-virus benchmarks**
  (`scripts/run_loo_cross_virus_v4.py`, `scripts/run_loo_cross_virus_v5.py`).
  `--output-json`/`--output-csv` are now required with no default at both the
  CLI and Python-API layers (`run_loo()`'s two output parameters are
  keyword-only with no default), guarded via `src/artifact_guard.py` before
  any work starts. Closes Tier-1 enumeration items #4 and #5.
- **Tier-1 `results/` silent-overwrite guard closed for the last 4 enumeration items**
  (`scripts/compute_loo_binding_confound.py`, `scripts/compute_tier_a_paired_bootstrap.py`,
  `scripts/eval_tsnadb_crossdomain.py`, `scripts/run_tier_a_benchmarks.py`), none of which
  had a CLI at all before - a bare invocation always silently rewrote a git-tracked
  artifact. Each script now takes an optional `--output` flag (or
  `--scores-output`/`--metrics-output` for `run_tier_a_benchmarks.py`, which writes two
  independent tracked artifacts) with no default: omitting it prints results without
  writing anything, matching `scripts/evaluate_per_virus.py`'s existing convention, rather
  than erroring or guessing a destination. `eval_tsnadb_crossdomain.py`'s undisclosed
  second write site (`data/tsnadb_crossdomain_binding.csv`) was confirmed gitignored and
  left unguarded deliberately, out of scope for the tracked-artifact defect class. Closes
  the Tier-1 enumeration completely: 15 of 15 modules now guarded.
- **`docs/model_evaluation_summary.md`'s Pipeline Gold-Standard Recovery table corrected**
  to match its own cited source, `results/baseline_comparison.csv` (Combined row): RF
  4/15 top-10% / 7/15 top-25% / 34.7% mean rank (was stale at 6/15 / 8/15 / 27.1%);
  XGBoost 1/15 / 3/15 / 52.4% (was 2/15 / 6/15 / 35.6%); ANN (MLP) 4/15 / 6/15 / 47.3%
  (was 0/15 / 3/15 / 36.0%). The Binding-only baseline row already matched and is
  unchanged. This drift was disclosed but not fixed in the 2026-07-31 `results/` guard
  batch; the source CSV itself was already current, so this is a transcription
  correction only, not a new pipeline run. Logged as `docs/claims_register.md` D14.
- **`results/v1_v2_quality_comparison.md` given the same "SUPERSEDED HISTORICAL
  SNAPSHOT... DO NOT CITE" disclosure banner already carried by its sibling file**,
  `results/multi_run_stability_report.md` - both are the same 2026-04-24/25 v1/v2
  diagnostic era, but only one had been banner-ed; this one was missed. No content
  below the banner changed.

### Changed
- **Consolidated the last 6 bespoke `results/`/`models/` overwrite guards onto
  the shared `src/artifact_guard.py` template** (`src/train_classifier.py`,
  `src/train_gnn.py`, `src/ann_benchmark.py`, `src/gnn_benchmark.py`,
  `src/ablation_study.py`, `scripts/compute_ann_baseline_summary.py`).
  `guard_planned_paths()` gained `noun`, `trailing`, and `single_path`
  parameters (each defaulting to reproducing the exact prior message) to
  cover message shapes the shared template didn't previously support.
  `single_path=True` now raises `ValueError` if a caller passes more than
  one planned path, and the module docstring's stale module count is
  corrected. All 19 modules using this pattern now delegate to one
  implementation instead of 13 delegating and 6 carrying their own copy.

### Security
- **Fail-closed freshness gate for the committed SBOM artifacts**
  (`tools/check_sbom_freshness.py`, wired into the `python-sbom` job in
  `.github/workflows/security.yml`). `docs/sbom.json` and
  `docs/DEPENDENCY_LICENSES.md` are `pip-licenses` output committed into the repo, but
  CI only ever uploaded freshly generated copies as a 90-day artifact and never
  compared them against what was committed, so the committed pair drifted unnoticed:
  last generated 2026-06-26, and **46 of the 124 packages they share with
  `environments/requirements.lock` disagreed with it**. Four disagreed in the
  security-relevant direction, advertising `torch 2.12.0`, `cryptography 48.0.0`,
  `gitpython 3.1.46` and `aiohttp 3.13.5` when the repo already pinned `2.13.0`,
  `50.0.0`, `3.1.57` and `3.14.3` - so the artifacts understated the project's own
  posture, which is worse than publishing none, because downstream tooling parses them
  as authoritative. The new steps compare the just-generated artifacts against the
  committed ones and fail the job on **either** a version disagreement **or** a package
  the generated set contains that the committed artifact omits. That second direction
  matters: an earlier revision of this tool compared only the package intersection, which
  meant deleting a row outright from `docs/sbom.json` passed as "in sync" - confirmed by
  deleting the `torch`, `cryptography`, `gitpython` and `aiohttp` rows and watching it
  exit 0. Silent deletion is the strongest form of the understates-its-own-posture
  failure this gate exists to prevent, so it now fails. The reverse direction (committed
  but not regenerated) stays a notice, because the lockfile install in that job is
  `continue-on-error` and platform-specific wheels (CUDA and similar) legitimately fail
  on a GitHub runner. Only the `Version` field is compared: license strings can be
  reformatted between `pip-licenses` releases, and more importantly PyPI versions are
  immutable, so a genuine relicensing ships with a version bump that trips the version
  check anyway and the mandated wholesale-file fix refreshes the license column with it.
  The gate is placed after the artifact upload, which retains `if: always()`, so the
  regenerated files stay downloadable on a failing run - that download is the documented
  fix path, and the failure message states it explicitly rather than inviting anyone to
  hand-edit individual rows. The two artifact checks are separate steps because GitHub
  runs `run:` blocks under `bash -e`, so chaining them would skip the second whenever the
  first failed. 24 unit tests (`tests/test_check_sbom_freshness.py`) drive the
  parse/compare logic from fixtures, since `pip-licenses` cannot install the
  Linux-compiled production lockfile on a Windows dev box (`nvidia-cufile` ships no
  Windows wheel); the tool was additionally validated end-to-end against the real
  committed `docs/sbom.json` and `docs/DEPENDENCY_LICENSES.md`, reproducing the 46-row
  drift and flagging all four security-relevant packages, and against a deliberately
  tampered copy with those four rows deleted.
  Generation now passes `--ignore-packages pip-licenses prettytable wcwidth pip wheel`,
  excluding the SBOM tooling and the runner's own bootstrap - none of which is in
  `environments/requirements.lock` (which does pin `setuptools`, deliberately kept).
  Without that, the mandated fix path would bake the SBOM tooling into the production
  SBOM, over-reporting the dependency set: the exact mirror of the under-reporting this
  gate exists to catch.
  **This gate is expected to fail on its first run** until the regenerated artifacts are
  downloaded and committed once. That correction will also **shrink** the committed
  artifacts, which currently carry 214 packages captured in a local dev environment,
  down to the runner-installable production set - an expected drop, not tampering.
  Afterwards it stays green until the audited dependency set changes; usually a lockfile
  bump, but a runner image refresh can also move a preinstalled package and turn it red
  with the lockfile untouched. Every such failure is resolved by the same
  regenerate-and-commit path.

- **`torch` upgraded `2.12.0` -> `2.13.0`** to close CVE-2025-3000 / GHSA-rrmf-rvhw-rf47 /
  PYSEC-2025-194 (low, CVSS v3 5.3): memory corruption in `torch.jit.script`, affecting
  `<= 2.12.1`, first patched in `2.13.0` (published 2026-07-08). This **replaces a standing
  risk acceptance with an actual fix.** The prior entry in `SECURITY.md` rested on two
  claims - that SESTRAV never calls `torch.jit.script` (still true) and that no upstream
  patch existed (false since 2026-07-08). Its own re-review trigger was "publication of a
  patched release"; that trigger fired and went unnoticed for four weeks because nothing
  re-evaluates the register on a schedule.
  Pinned at `2.13.0` in `requirements.in`, `requirements.txt`,
  `environments/requirements.lock` and `environments/requirements-ci-torch-cpu.txt`, and
  floored at `>=2.13.0` in `pyproject.toml`. **The `pyproject.toml` floor is not
  redundant:** the lockfiles only govern hash-pinned installs, so without it a plain
  `pip install -e .` or any downstream consumer could still resolve into the affected
  range. Both compiled lockfiles moved exactly three pins, all torch-transitive: `torch`,
  `cuda-toolkit` `13.0.2` -> `13.0.3.0`, `triton` `3.7.0` -> `3.7.1`.
- **`pip-audit` suppressions removed.** The `--ignore-vuln PYSEC-2025-194` /
  `GHSA-rrmf-rvhw-rf47` flags are deleted from all three `pip-audit` invocations in
  `.github/workflows/security.yml`, so the advisory is reported again if it ever
  reappears rather than being permanently muted. That suppression list is now empty.
- **`overrides.txt` retired.** torch `2.12.0` declared a `setuptools<82` build-metadata cap
  that collided with this repo's `setuptools>=83.0.0` security floor (GHSA-h35f-9h28-mq5c)
  and made both application specs unsatisfiable for any resolver, forcing every recompile
  through a `uv` override file. torch `2.13.0` declares `setuptools>=77.0.3`, meeting the
  override's own documented exit condition, so the file is deleted and both specs now
  compile unaided. **The `setuptools` floor itself is unchanged** - it was the security
  constraint, not the workaround. `tests/test_dependency_tooling.py` now asserts both
  halves of the retirement so the workaround cannot quietly return and mask a genuine
  resolution conflict.

### Fixed
- **`docs/security_compliance.md`'s pip-audit table no longer asserts resolved advisories
  are open.** Correcting the `torch` row surfaced the same defect on two others: `aiohttp`
  read "tolerable risk ... will upgrade when mhcflurry releases a compatible version" and
  `pyjwt` read "tolerable risk - transitive dependency", when
  `environments/requirements.lock` already pins `aiohttp==3.14.3` and `pyjwt==2.13.0`,
  satisfying the `>=3.14.1` and `>=2.13.0` fixes recorded in the table's own Fix column.
  Both re-annotated RESOLVED, with the original disposition retained as the record of what
  was believed at the time of the run. The observed-version column is left untouched
  throughout: **a version number ageing is harmless, a false status assertion is not.**
- **Five documents contradicted the torch upgrade and were corrected.**
  `docs/security_compliance.md` (linked from `README.md` as the compliance front door) and
  `docs/SCORECARD_REMEDIATION.md` both still asserted "no upstream patch"; the latter also
  rated the advisory *critical* in its summary table where GitHub rates it *low*, and gave
  the affected range as `<= 2.12.0` rather than `<= 2.12.1`. `SECURITY.md` was rewritten
  from a risk acceptance to a resolution. `docs/threat_model.md` (linked from `README.md`
  as the governance and assurance evidence) listed CVE-2025-3000 under "Residual risks
  (accepted)" as a live example of an advisory with "no available patch"; the example is
  now the `mcp` SDK transport advisories, which are genuinely still accepted.
  `.github/workflows/security.yml` justified auditing the installed set rather than
  `pip-audit -r environments/requirements.lock` on the grounds that the direct form dies
  with `ResolutionImpossible` from the setuptools/torch conflict - a reason the upgrade
  eliminated. The installed-set form is kept deliberately, for the reason that is still
  true.
  **Three of these five were found only by successive pre-push claims audits**, not by the
  initial sweep. Separately, and worth recording on its own: three of the five were
  falsified by the very first commit of this branch (the upgrade itself invalidated their
  status assertions), and this file then developed two *internal* self-contradictions
  because writing a changelog entry about the upgrade falsified pre-existing text
  elsewhere in the same file. Correcting one document repeatedly invalidated another,
  across four successive audit rounds.

### Documentation
- **`docs/DEPENDENCY_LICENSES.md` labelled as stale rather than partially patched.** It
  carried `torch 2.12.0`, but the file turned out to be broadly stale: generated by
  `pip-licenses` against an installed environment, last regenerated 2026-06-26, not derived
  from the lockfiles, with **46 of its 124 lockfile-matched rows** now disagreeing with
  `environments/requirements.lock`. It names `torch 2.12.0`, `cryptography 48.0.0`,
  `gitpython 3.1.46` and `aiohttp 3.13.5` where the repo pins `2.13.0`, `50.0.0`,
  `3.1.57` and `3.14.3` - all four older versions carrying advisories already closed, so
  the table *understates* the project's posture. Updating only the torch row would have
  manufactured the appearance of freshness across the other 45, so the version column is
  left untouched and a provenance banner added instead. `docs/sbom.json` is co-generated
  by the same tool and stale in the same way, but being JSON cannot carry such a banner;
  it is disclosed in the licenses banner. Regenerating both was disclosed here as
  unscheduled at the time this entry was written; **the gating half is now implemented in
  this same release** - see the fail-closed freshness gate under Security above. The
  one-time regeneration of the committed artifacts remains outstanding.
- **Recorded a standing lesson in `SECURITY.md`:** a risk acceptance with no scheduled
  re-review is a claim that decays silently. Treat an advisory's `firstPatchedVersion`
  field as the authoritative test of whether a patch exists, not prose in a checked-in
  document.
- **Noted the Dependabot lockfile blind spot** in `.github/workflows/security.yml`:
  GitHub's dependency graph, which Dependabot reads, does not parse
  `environments/requirements.lock`, so a resolved-but-vulnerable pin that exists only in
  that lock raises no alert. That job is currently the only thing that sees such a pin.
  (This entry first said Dependabot parses `.in` sources and never compiled `.txt`
  artifacts. Measured 2026-09-30 with the GraphQL `dependencyGraphManifests` query, it
  parses every `requirements*.txt` lock and exactly one `.in` file,
  `environments/requirements-lock.in`; the blind spot is the `.lock` file alone.)

- **Fail-closed advisory gate added for the production lockfile**
  (`tools/check_lockfile_advisories.py`, `environments/accepted_advisories.toml`),
  retiring pip-audit's `--ignore-vuln` CLI flags as a suppression mechanism in
  `.github/workflows/security.yml`. Two structural gaps compounded to let
  CVE-2025-3000 sit patched-but-unnoticed for four weeks after torch 2.13.0 shipped:
  Dependabot never sees `environments/requirements.lock`, which GitHub's dependency
  graph does not parse (of the 130 Dependabot alerts still listable on 2026-09-30, zero
  carry a `manifest_path` ending in `.lock`), and every pip-audit step in CI was `continue-on-error` with permanent
  `--ignore-vuln` flags applied *before* any report was written - invisible to any
  tool that reads pip-audit's own output, including one meant to notice when a
  suppressed finding gets fixed upstream. The new step consumes the same
  `pip-audit --format json` report the tooling-assert step already produces
  (now generated unfiltered), fails the job on any finding not explicitly listed
  in `environments/accepted_advisories.toml`, and emits a `::notice::` when an
  accepted advisory no longer appears in the audit - the fixed-but-forgotten
  direction of the same problem. **Scoped to packages this repo actually pins**
  in `environments/requirements.lock`, not everything an audited venv contains:
  a real `pip-audit` run against a live dev environment (not just a fixture)
  surfaced findings on `pip` and `mcp`, neither of which is a lockfile pin -
  `pip` is whatever the CI runner's Python bootstrap ships, `mcp` lives only in
  `environments/requirements-semgrep.txt`, a separate CI/dev-only manifest this
  job never audits. Gating on either would have blocked every PR on a finding
  with no pin here to bump. Out-of-scope findings are reported as `::notice::`
  for visibility and never require an acceptance entry, matching Dependabot's
  own scope (it never alerts on a package absent from a tracked manifest). 28
  new unit tests (`tests/test_check_lockfile_advisories.py`), since pip-audit
  cannot run against `environments/requirements.lock` on Windows (it is
  Linux-compiled; `nvidia-cufile` has no Windows wheel), so the gate is
  exercised against fixture reports rather than a live audit; schema
  assumptions were independently verified against a real `pip-audit --format
  json` report before being locked into fixtures. Built against a branch point
  before PR #205 (torch 2.13.0) had merged, so it was briefly seeded with a
  temporary allowlist entry for `PYSEC-2025-194` / torch; rebased onto main
  after that PR merged, and the now-unnecessary entry was removed before this
  branch was pushed rather than left for the tool's own stale-acceptance
  notice to catch later.

- **`cryptography` floored at `>=50.0.0`** to close GHSA-g6cj-pr64-35w5 / CVE-2026-69247
  (high, CVSS 8.2): `pkcs7_decrypt_der` / `_pem` / `_smime` reported the outcome of decrypting
  a `RecipientInfo`'s `encryptedKey` in distinguishable ways, one of which disclosed the exact
  recovered length, giving an attacker a Bleichenbacher oracle against the content-encryption
  key. Affects `>=44.0.0,<50.0.0`; the repo was resolved at `49.0.0`.
  `environments/requirements-lock.in` already carried a `cryptography>=48.0.1` floor for the
  earlier GHSA-537c-gmf6-5ccf, so the floor was raised in place and both affected lockfiles
  recompiled: `environments/requirements.lock` (where `cryptography` is a direct security
  override) and `environments/requirements-semgrep.txt` (where it arrives via `pyjwt[crypto]`).
  **Both source specs are floored, so neither lockfile can be walked back by a later
  recompile.** The two arrive at `50.0.0` by different routes and each needed its own
  constraint: `environments/requirements.lock` compiles from
  `environments/requirements-lock.in`, where `cryptography` was already an explicit security
  override and the existing floor was raised in place. `environments/requirements-semgrep.txt`
  compiles from `environments/requirements-semgrep.in`, which previously declared nothing but
  the `semgrep` pin - `cryptography` arrived transitively via `pyjwt[crypto]` and resolved to
  `50.0.0` only because that is currently latest, not because anything required it. A matching
  `cryptography>=50.0.0` override (with its own exit condition) was therefore added there too,
  which is why that file's `# via` trailer now names the spec alongside `pyjwt`. Without it the
  remediation would have held by coincidence rather than by constraint.
  **Both recompiles were verified surgical rather than assumed:** each file changed exactly one
  pin (`cryptography 49.0.0 -> 50.0.0`), with package count, total hash-line count and
  per-package hash uniqueness identical before and after - the check that catches the
  in-place-compile hash-duplication defect this repo hit once before (a recompile that silently
  doubled 262 hash lines across 21 packages).
  **Scope note - this is a defence-in-depth floor, not an exploitable-path fix.** The vulnerable
  API is unreachable from SESTRAV: `cryptography` is never imported by tracked source (the only
  tracked `.py` occurrence is a synthetic fixture string in
  `tests/test_check_lockfile_freshness.py`), and there are zero `pkcs7` / `EnvelopedData` /
  S-MIME call sites repo-wide. Exploitation additionally requires a service that auto-decrypts
  untrusted `EnvelopedData`, which SESTRAV does not provide.
  **Disclosed, not fixed here:** GitHub raised this as Dependabot alert #107 against
  `environments/requirements-semgrep.txt` only. It did **not** raise an alert for
  `environments/requirements.lock`, which pinned the same vulnerable `49.0.0` - Dependabot
  tracks `environments/requirements-lock.in` (the source spec) rather than the compiled
  `.lock` artifact, so a vulnerable *resolved* pin in that file is invisible to alerting
  whenever the `.in` floor permits it. This branch closes the instance; the alerting blind
  spot itself remains open.
  `docs/security_compliance.md`'s pip-audit table records the resolution on its
  `cryptography` row. That table is a dated snapshot of a 2026-06-18 run and its other
  rows still quote that run's versions. Those version numbers are **deliberately left as
  the historical record** - correcting a past run's observed versions is a separate
  editorial decision from recording a remediation. (Superseded on 2026-08-05: the
  *disposition* text on the remaining three rows was found to be a different case
  entirely. A version number ageing is harmless; a row asserting "tolerable risk, will
  upgrade later" when the upgrade has already shipped is a false status claim. All three
  were re-annotated RESOLVED at that point. See the torch entry at the top of this
  section.)

### Added
- **`src/artifact_guard.py` - one shared overwrite guard, and one contract the four
  `results/`-family entry points must satisfy.** The `FileExistsError` guard that closed the
  `models/` and `results/` silent-overwrite defect class had been copy-pasted into ten modules.
  This change extracts and unifies **four** of them - the `results/` family:
  `scripts/run_analysis.py`, `src/final_validation_report.py`, `src/bias_skew_finalization.py`
  and `src/h2_tier_a_evaluation.py`. The duplicated implementation was cheap; the *divergent
  per-module tests written against it* were not. During the `--results-dir` repair a dedicated
  16-test file passed in full against a live regression it existed to catch, because its
  assertions searched all of stderr for a flag name the guard's own error message also contains.
  Extraction is what makes a single generic, parametrized contract test possible, so a guarded
  module cannot quietly be held to a weaker standard than its siblings.
  **This is a behaviour-preserving refactor, and that was verified rather than asserted:** each
  module's `FileExistsError` message, planned-path enumeration, empty-directory silence,
  partial-collision behaviour and `allow_overwrite` disarm were captured before and after the
  change and diffed byte-for-byte (15 captured behaviours across the three importable modules,
  identical). `scripts/run_analysis.py` cannot be imported on the dev machine at all (its
  `src/shap_analysis.py` import hard-crashes the interpreter via `shap`), so its message was
  instead reproduced from the shared helper using its exact arguments and compared against the
  pre-refactor literal recovered from git at `227ed6c` - full collision, partial collision and
  empty-directory cases all match. Each module keeps its own `planned_*_paths()` and thin
  `_guard_*_dir()` wrapper, so every existing per-module test still runs unchanged and is itself
  evidence the behaviour did not move. Enumeration deliberately stays per-module: it is the part
  that requires reading that specific module's writes, including derived filenames and delegate
  writes, and the part most likely to drift.
  `tests/test_artifact_guard_contract.py` adds 23 cases - 6 parametrized checks across the 3
  registered modules (planned paths stay under the output directory, planned paths are unique,
  silence on an empty directory, *every* planned artifact individually triggers the guard rather
  than only the first, `allow_overwrite` disarms a full collision, and the message names the flag,
  the escape hatch, the API hint and every colliding file), plus 5 covering the shared helper
  directly (name joining, directories sharing an artifact name are not treated as overwrites,
  sorted collision listing, and the optional detail clause both present and absent).
  An 11-mutation battery confirms the tests are load-bearing: dead escape hatch, guard inspecting
  only the first planned path, guard never raising, unsorted listing, dropped detail clause,
  dropped flag name, dropped API hint, a same-prefix API hint, under-reported artifact count, a
  module dropping a planned artifact, and a module's guard becoming defined-but-inert.
  **11 of 11 detected.** Full suite
  1451 passed, 0 failed, 0 errors, 2 skipped under the standing local exclusion, from 1453
  collected (reconciling as 1430 + 23). *(These are the figures measured for this change.
  The torch 2.13.0 entry at the top of this section subsequently adds a net +1 test, so
  they no longer describe the current suite. Left as the record of this run rather than
  recomputed, since the two runs use different exclusion sets and the newer figure was
  measured under the pre-push gate, not this one.)*
  **Scope note - this does not put every guarded entry point under the contract.** Six further
  modules carry their own copy of this guard and are deliberately left outside both the shared
  helper and `tests/test_artifact_guard_contract.py`, so the coverage claim above is four of ten,
  not ten of ten. Four are the same three-piece pattern and could be folded in later:
  `src/train_classifier.py`, `src/train_gnn.py`, `src/ann_benchmark.py` and
  `src/gnn_benchmark.py`. Two are single-path variants whose message has a different shape
  entirely (no collision count, no listing): `src/ablation_study.py` and
  `scripts/compute_ann_baseline_summary.py`. Extraction was not attempted for any of the six here
  because the template would first need to grow: `src/ann_benchmark.py` and `src/ablation_study.py`
  both add a "(for example `models/scratch/<run-name>`)" clause the current message cannot express,
  and folding the single-path variants in would change their user-facing text, which would no
  longer be a behaviour-preserving refactor. Each remains individually tested by its own
  per-module file; what they do not yet get is the uniform contract.

### Removed
- **`requirements-ann.txt` and `requirements-gnn.txt` retired** - both were broken installs and
  almost entirely redundant. Each began with `-r requirements.txt`, which is fully hash-pinned,
  and then added unhashed pins; pip turns on `--require-hashes` automatically as soon as any
  requirement carries a hash, so `pip install -r requirements-ann.txt` failed with "Hashes are
  required in --require-hashes mode" - the same defect class as the README install command
  repaired in #177. The pins they added were redundant anyway: `torch` and
  `torch-geometric` are both already pinned and hashed in `requirements.txt`, leaving only
  `transformers`, which `pyproject.toml`'s existing `[gnn]` extra already declares. Callers now
  point at the two paths that work: the base install for `src/ann_benchmark.py` and
  `src/verify/sestrav_evaluator.py` (which need only what `requirements.txt` already pins -
  note the evaluator's non-mock scoring path also uses `torch_geometric`, which the base
  install supplies), and `pip install ".[gnn]"` for
  `src/gnn_benchmark.py` (which needs `torch_geometric`) - the command README already
  recommended for the GNN track. Updated `README.md`, `docs/nn_gnn_optional_module_guide.md`,
  3 messages in `src/gnn_benchmark.py`, and 1 in `src/verify/sestrav_evaluator.py`.

### Changed
- **Training runs can no longer silently overwrite published artifacts** (breaking CLI change):
  `src/train_classifier.py` defaulted `--model-dir` (and `train_models(model_dir=...)`) to the
  production `models/` directory, which is how the v5 retrain overwrote
  `models/training_results_mode31.csv` and `models/rf_oof_predictions_mode31.csv` in place and
  left v4 metrics quoted against v5 files. `--model-dir` is now required with no default on
  `python -m src.train_classifier`, `sestrav validate`, and `python -m
  src.bias_skew_finalization` (all three retrain and write the same tracked release-artifact set
  through `train_models`), and `train_models` aborts before training (`FileExistsError`, listing
  the offending paths) if any artifact it would write already exists, unless
  `--allow-overwrite` / `allow_overwrite=True` is passed. The checksum manifest is exempt from
  the guard because it is upserted, not replaced. Callers that used to train into `models/` now
  target their own directories: `scripts/regenerate_shareout_pngs.py` retrains into
  `models/shareout_20260426_retrain/`, and `notebooks/SESTRAV_Colab_Pipeline.py` trains into
  `models/scratch/colab_v3_mode30/` (a Colab run clones this repository, so the tracked mode-30
  artifacts are already on disk and the old `models/` target would now abort on the guard; the
  notebook's `train_ann` and `run_ablation` cells were retargeted alongside it so they keep
  writing into the same scratch directory rather than back into `models/`). The `sestrav --help`
  usage example and every documented invocation of these three commands now include
  `--model-dir`. Per-mode artifact filenames and all training math are unchanged.
- **`src/ann_benchmark.py` closes the same silent-overwrite trap** (breaking CLI change): this
  was the fourth entry point of the class above and was explicitly scoped out of that change.
  `--model-dir` defaulted to `models`, so a run that omitted the flag rewrote the tracked
  `models/training_results.csv` in place, adding `ann_cv_mean`/`ann_cv_std` columns
  to a published release artifact. `--model-dir` is now required with no default, `train_ann`
  takes `allow_overwrite`, and a run aborts with `FileExistsError` before any training work if it
  would replace an artifact already on disk. Two files are deliberately exempt from the guard:
  the checksum manifest (upserted) and `training_results.csv`, which this step *merges into*
  rather than replaces - the `train_classifier` step of the same run writes it moments earlier,
  so guarding it would make every legitimate RF-then-ANN run into one directory fail. The
  required flag, not the guard, is what removes the accidental path to `models/`.
  `src/bias_skew_finalization.py` now threads its `allow_overwrite` through to the ANN step, the
  three usage examples in the module docstring carry `--model-dir`, and the two docs that named
  `models/` as the ANN output destination (`docs/nn_gnn_optional_module_guide.md`,
  `docs/model_evaluation_summary.md`) now describe the destination as whatever `--model-dir` is
  pointed at. `src/train_ann.py` is a separate entry point and is correctly untouched: its
  `models/ann` default contains no tracked artifacts. The two instances this entry previously
  listed as still open - `src/train_gnn.py` and `src/gnn_benchmark.py` - are now closed as well;
  see the following entry. Training math is unchanged.
- **The GNN entry points close the same trap for the two widest `models/` writers** (breaking
  CLI change):
  `src/train_gnn.py` defaulted `--model-dir` to `models/gnn` and `src/gnn_benchmark.py` defaulted
  `--output-dir` to `models`, so a run that omitted the flag overwrote tracked release artifacts.
  This was the widest instance of the family: a default `python -m src.train_gnn` run (v2
  architecture, mean pooling) rewrote **four** tracked files - `models/gnn/gnn_config.json`,
  `models/gnn/gnn_config_mean.json`, `models/gnn_oof_predictions.csv` and
  `models/gnn_oof_predictions_mean.csv` - and `python -m src.gnn_benchmark` rewrote
  `models/gnn_sequence_benchmark.csv` and `models/gnn_bipartite_benchmark.csv`.
  Both flags are now required with no default, both entry points take `--allow-overwrite`, and
  both abort with `FileExistsError` before any training or benchmarking work.
  **The GNN guard is deliberately wider than its output directory:** `train_gnn` writes the OOF
  predictions into the *parent* of `--model-dir`, so a guard scoped to `--model-dir` alone would
  have missed the two tracked `gnn_oof_predictions*.csv` files entirely. Pointing `--model-dir`
  at a scratch directory redirects those writes too. The guard is also pooling-aware: only a
  mean-pooling run writes the untagged canonical copies, so an `--pooling attention` experiment
  is not blocked by canonical artifacts sitting alongside it. `pipeline.smk`'s `train_gnn` rule
  passes `--allow-overwrite` explicitly, because that rule *is* the reproduction path for those
  published artifacts - regenerating them there is the intent, not an accident. Training math,
  architectures and artifact filenames are unchanged.
- **`scripts/compute_ann_baseline_summary.py` and `src/ablation_study.py` close two further
  instances of the same trap** (breaking CLI change): `--output-summary` defaulted to the tracked
  `models/ann_cv_summary.csv` and `--results-file` defaulted to the tracked
  `models/training_results.csv` (merged into on every default run); `--output-dir` defaulted to
  `models`, threatening `models/ablation_study_results.csv` (currently untracked, unlike the
  other six instances in this line - see below). `--output-summary` and `--output-dir` are now
  required with no default and gain `--allow-overwrite` plus a `FileExistsError` guard that runs
  before any work. `--results-file` is different from every other flag in this family: it is a
  merge target, not a fresh artifact, so it is NOT guarded with `FileExistsError` (same exemption
  reasoning as `ann_benchmark.py`'s `training_results.csv`) - instead it simply lost its dangerous
  default. It is now optional with no default at all: omitting it skips the merge outright, so a
  bare invocation can no longer touch `models/training_results.csv` by accident. `run_ablation()`
  also lost its `output_dir="models"` Python-API default, matching every other function in this
  line (`train_ann`, `train_gnn`, `train_gnn_v2` all require it too) - the notebook and CLI
  callers already passed an explicit path, so nothing breaks. Severity note: unlike the other six
  entry points in this line, `models/ablation_study_results.csv` is not currently a tracked file,
  so this specific instance could not have silently corrupted a published artifact the way the
  other six could have - it is closed anyway for consistency of the defect class and because
  nothing prevents the file from being tracked later.
- **The same silent-overwrite trap also existed for `results/`, not just `models/`, and is now
  closed for `scripts/run_analysis.py` and `src/final_validation_report.py`** (breaking CLI
  change): `--results-dir` defaulted to `results` on both, with no guard. This is a
  higher-severity instance than any single one in the `models/` line above:
  `results/h2_tier_a_summary.md` is the source behind the certified R10 = 0.9494 H2 Tier A null
  result published in `README.md`, not just a training artifact. `--results-dir` is now required
  with no default on both, and both gain `--allow-overwrite` plus a `FileExistsError` guard
  that runs before any work. `run_analysis.py`'s guard covers all 9 files a run writes,
  including the 7 delegated through `src/shap_analysis.py`'s `run_shap_analysis` (not just its
  own 2 direct CSVs). `final_validation_report.py`'s guard covers all 10 atomically-published
  files, including the 3 mode/version-tagged aliases `canonical_output_filename` produces - the
  guard and the real publish step now draw from one shared `planned_validation_paths()` helper
  so they cannot drift apart. `src/bias_skew_finalization.py` is fixed alongside them: it called
  `run_final_validation()` but also, redundantly, computed and wrote `baseline_comparison.csv`
  itself one step earlier - once `final_validation_report.py` gained a guard, that redundant
  pre-write would have made even a first-ever run into an empty directory trip the guard, since
  the file would always already exist by the time `run_final_validation`'s guard checked for it.
  The redundant write is removed (nothing downstream depended on it existing early) rather than
  forcing `allow_overwrite=True` unconditionally on that call site, which would have silently
  disabled the guard for all 10 of `run_final_validation`'s files. `allow_overwrite` now threads
  through normally, matching the existing `train_models`/`train_ann` pattern in the same
  function. **`run_bias_skew_finalization`'s own `--results-dir` is a further, larger instance
  of this same defect (writes or delegates 8 more files: `immunogenicity_provenance.csv`,
  `data_bias_audit_summary.csv`, `data_bias_audit.md`, `data_bias_audit_summary_virus_label_counts.csv`,
  `gold_standard_sensitivity.csv`, `gold_standard_sensitivity.md`,
  `gold_standard_sensitivity_deltas.csv`, `release_readiness_summary.md`) and was left open at
  the time** - not fixed in this entry, since each delegate needed the same enumerate-every-write
  rigor this entry used before a guard could be built correctly. Now closed - see the following
  entry.
- **`run_bias_skew_finalization`'s own `--results-dir` closes the last disclosed instance of the
  `results/` line** (breaking CLI change): flagged but deliberately not fixed in the entry above,
  pending a per-delegate write enumeration. That enumeration is now done by reading
  `src/data_bias_audit.py`'s `refresh_dataset`/`write_audit_reports` and
  `src/gold_standard_sensitivity.py`'s `run_gold_standard_sensitivity` in full, and the originally
  logged 8-file list is confirmed exactly correct, no 9th file and no false entry:
  `immunogenicity_provenance.csv` (`refresh_dataset`), `data_bias_audit_summary.csv` and
  `data_bias_audit.md` (`write_audit_reports`), the derived
  `data_bias_audit_summary_virus_label_counts.csv` (`write_audit_reports`,
  `output_csv.replace(".csv", "_virus_label_counts.csv")`), `gold_standard_sensitivity.csv` and
  `gold_standard_sensitivity.md` (`run_gold_standard_sensitivity`), the derived
  `gold_standard_sensitivity_deltas.csv` (`run_gold_standard_sensitivity`,
  `output_csv.replace(".csv", "_deltas.csv")`), and `release_readiness_summary.md`, written
  directly at the end of `run_bias_skew_finalization` itself. `--results-dir` is now required
  with no default at both the CLI and `run_bias_skew_finalization(results_dir=...)` layers (moved
  ahead of the already-defaulted `data_csv` parameter in the signature, since Python does not
  allow a no-default parameter after a defaulted one; every existing caller already passed it by
  keyword, so nothing breaks), gains `--allow-overwrite`, and a new `planned_bias_skew_paths()` +
  `_guard_results_dir()` pair raises `FileExistsError` listing every colliding file before any
  work starts - the guard call is the literal first statement of the function, ahead of even
  `os.makedirs`. No write-before-guard collision was found this time (unlike the
  `baseline_comparison.csv` case above): the guard is the first statement in the function, so
  nothing in `run_bias_skew_finalization` writes any of these 8 files before the guard checks for
  them, and none of the 8 filenames overlap with `run_final_validation`'s own, separately-guarded
  10-file list. Tests in `tests/test_bias_skew_finalization_results_guard.py` cover planned-path
  enumeration, guard-pass-on-empty-dir, guard-refuses-on-an-existing-file (one case per delegate),
  allow-overwrite disarming the guard, a monkeypatched wiring test proving the guard is actually
  called by the real `run_bias_skew_finalization` (not just defined), and a CLI-level check that
  `--results-dir` has no default. No `pipeline.smk` rule invokes
  `src.bias_skew_finalization` (checked directly), so no Snakemake rule needed an
  `--allow-overwrite` addition.
  **Scope note - this does not close the `results/` defect class.** It closes the last instance
  *previously disclosed in this changelog*, which is a narrower claim than it may read as. An
  independent sweep at this commit finds 36 further `default="results..."` call sites across 25
  tracked `.py` files under `src/` and `scripts/`. At least six overwrite git-tracked artifacts on
  a bare invocation, with no required flag, no `FileExistsError` guard and no `--allow-overwrite`:
  `src/h2_tier_a_evaluation.py` (`--output-dir`, writing `h2_tier_a_summary.md`,
  `h2_tier_a_summary.csv` and `h2_tier_a_fold_metrics.csv` - the same certified R10 = 0.9494
  source this line cites above as its own justification, and so the most severe instance now
  known); `src/data_bias_audit.py` and `src/gold_standard_sensitivity.py`, whose own `__main__`
  CLIs default 7 of the 8 filenames guarded above straight back into `results/` (every one except
  `release_readiness_summary.md`), leaving them reachable unguarded through the siblings; `src/calibration_analysis.py`
  (`results/calibration_metrics.csv`); `src/shap_analysis.py` (`shap_values_{tag}.csv`, i.e. the
  tracked `results/shap_values_rf.csv`); `scripts/compute_population_coverage.py`
  (`results/population_coverage_v5.json`); and `src/external_validation_cross_virus.py`
  (`results/external_validation_cross_virus.csv`, since closed - see the Tier-1 #2/#3/#9 entry
  below). These were disclosed here, not fixed at the time: each needed the same per-file write
  enumeration this entry used before a guard could be built correctly, and that list was not
  assumed exhaustive.
- **`src/h2_tier_a_evaluation.py` closes the most severe instance disclosed in the entry above**
  (breaking CLI change): `--output-dir` defaulted to `results`, with no guard, so a bare
  `python -m src.h2_tier_a_evaluation` run rewrote `h2_tier_a_summary.md` in place - the source
  behind the certified R10 = 0.9494 H2 Tier A null result published in `README.md`. `--output-dir`
  is now required with no default at both the CLI and `run_h2_tier_a(output_dir=...)` layers, gains
  `--allow-overwrite`, and a new `planned_h2_tier_a_paths()` + `_guard_output_dir()` pair raises
  `FileExistsError` listing every colliding file before any work starts. All three writes
  (`h2_tier_a_fold_metrics.csv`, `h2_tier_a_summary.csv`, `h2_tier_a_summary.md`) are direct, with
  no derived filenames and no delegate writes - `evaluate_subgroups` was checked and returns
  DataFrames without touching disk. `src/final_validation_report.py` already calls
  `run_h2_tier_a` with these same three filenames guarded a second time, and stays compatible only
  because it passes a `tempfile.mkdtemp()` directory rather than `results/` itself, so this new
  guard finds nothing there; a test locks that property down since it is load-bearing and
  non-obvious. Tests: `tests/test_h2_tier_a_results_guard.py` adds 15 cases (planned-path
  enumeration, guard-pass-on-empty-dir, a per-file parametrized clobber check, a wiring test
  proving the guard is called by `run_h2_tier_a` and not merely defined, an
  allow-overwrite-passthrough test, the `final_validation_report` temp-dir interaction lock, and 3
  CLI-level checks anchored on argparse's required-arguments line rather than a bare stderr
  substring - the guard's own error message names `--output-dir` and would otherwise satisfy that
  check while a regression was live). `tests/test_entry_point_help_smoke.py` registers this module
  into the existing `OUTPUT_DIR_REQUIRED_ENTRY_POINTS` list, adding 4 more cases across the file's
  existing parametrized checks. Full suite 1428 passed, 0 failed, 0 errors, 2 skipped, from 1430
  collected under this box's standing local exclusion of
  `tests/test_run_analysis_results_guard.py` (7 tests; a
  deterministic Windows `shap`-import crash on this machine, reproduced on 4 separate attempts
  including with `KMP_DUPLICATE_LIB_OK=TRUE` set - not a regression from this change: it reproduces
  byte-identically on `main` (`d136942`) too, with the same `0xc06d007f` / `scipy.linalg.inv` /
  `shap/plots/colors/_colorconv.py` signature), the collected figure reconciling as this box's
  1411-collected baseline + 15 (new guard file) + 4 (smoke file). **CI confirms the unexcluded
  totals and that the crash is
  local to this machine:** `test (3.13)` on `ubuntu-latest` collected 1437 (1428 passed, 9 skipped,
  0 failed), reconciling exactly as `main`'s 1418 + 19 on both the total and the passed count, which
  places the 7 otherwise-uncollectable tests among CI's passes rather than its skips. The 9-vs-2
  skip difference is unrelated to this change: a fresh checkout has no gitignored `data/` or
  `models/` fixtures, so 7 more data-dependent tests skip there than in a populated local tree,
  reproduced identically in a `main` worktree. **Scope note, unchanged from the entry above:**
  `src/data_bias_audit.py`, `src/gold_standard_sensitivity.py`, `src/calibration_analysis.py`,
  `src/shap_analysis.py`, `scripts/compute_population_coverage.py`, and (at the time of this entry)
  `src/external_validation_cross_virus.py` remained open instances of the same defect class.
  `src/external_validation_cross_virus.py` is since closed - see the Tier-1 #2/#3/#9 entry below.
- **`src/data_bias_audit.py` and `src/gold_standard_sensitivity.py` close step 8 of the
  `results/` silent-overwrite defect-class line** (breaking CLI change): per the Tier-1
  enumeration in `_local/notes/results-dir-tier1-enumeration-2026-07-30.md` (15 modules, ~26
  tracked artifacts, `src/h2_tier_a_evaluation.py` above closed item #1), this closes item #8,
  bringing the closed count to **2 of 15**. `src/data_bias_audit.py` protects exactly **one**
  git-tracked artifact: `results/data_bias_audit.md` (un-ignored at `.gitignore:259`); its other
  writes (`immunogenicity_provenance.csv`, `data_bias_audit_summary.csv`, and the derived
  `data_bias_audit_summary_virus_label_counts.csv`) are untracked. `src/gold_standard_sensitivity.py`
  protects **zero** tracked files - `gold_standard_sensitivity.*` is untracked, unlike the
  similarly-named, tracked `gold_standard_validation.csv` written by a different module (a Tier 2
  entry in the enumeration, not Tier 1) - and is closed here for consistency with the rest of the
  defect-class family and CHANGELOG-disclosure closure, not to protect a published result.
  `--provenance-csv`, `--audit-csv` and `--audit-md` on `data_bias_audit.py`, and `--output-csv`
  and `--output-md` on `gold_standard_sensitivity.py`, are now required with no default (all five
  previously defaulted into `results/`); both modules gain `--allow-overwrite`.
  `data_bias_audit.py`'s `--output-csv` (the `data/immunogenicity_dataset_v4.csv` dataset path)
  and `gold_standard_sensitivity.py`'s `--results-dir` (a read-only input, only ever joined with
  `{prefix}_ranked.csv` and read) are both deliberately untouched by this fix.
  Neither module fit `src/artifact_guard.py`'s existing template as-is: neither has a single
  output directory - both take independent file-path flags rather than one
  `--output-dir`/`--results-dir` - so the shared `"under '{output_dir}'"` /
  `"Point {flag} at a fresh directory"` message clauses would have been actively wrong advice.
  `guard_planned_paths` gained optional `scope`/`remedy` keyword parameters so these two callers
  can substitute accurate clauses (`scope="among this run's planned artifacts"` and a remedy
  naming the actual flags to redirect) while every existing caller's message stays byte-identical
  when the new parameters are omitted - verified directly, not assumed: the four existing callers'
  `FileExistsError` messages (`scripts/run_analysis.py`, reproduced via the shared helper with its
  exact arguments since it still cannot be imported on this machine; `src/final_validation_report.py`;
  `src/bias_skew_finalization.py`; `src/h2_tier_a_evaluation.py`) were captured across
  full-collision, partial-collision, empty-location and `allow_overwrite`-disarm cases both before
  and after this change and diffed identical.
  Three hazards drove the design, all handled. **Hazard A**: `data_bias_audit`'s `output_csv` (the
  `data/` dataset path) exists on disk right now, is gitignored, is `refresh_dataset`'s declared
  rewrite target, and is read back intra-run by `write_audit_reports` moments later - guarding it
  would abort every run unconditionally, so `planned_data_bias_audit_paths` never includes it
  (same exemption shape as the earlier `training_results.csv` merge-target precedent), locked down
  by a dedicated regression test. **Hazard B**: `src/bias_skew_finalization.py` is the only caller
  of either module and, unlike the `h2_tier_a`/`final_validation_report` interaction, passes the
  real `results_dir` rather than a `tempfile.mkdtemp()` sandbox; `allow_overwrite` was already
  threaded to `train_models`, `train_ann` and `run_final_validation` but not to `refresh_dataset`
  (`:120`), `write_audit_reports` (`:126`) or `run_gold_standard_sensitivity` (`:169`), which would
  have let a legitimate `--allow-overwrite` rerun do expensive training, let `run_final_validation`
  overwrite its 10 files, and only then abort - partial and destructive. All three call sites now
  forward `allow_overwrite` explicitly. **Hazard C**: each guarded function checks only its own
  writes - `refresh_dataset`'s guard covers only `provenance_csv`, `write_audit_reports`'s guard
  covers only its own 3 files - so a union guard cannot make the second call in a pipeline abort
  because the first call already wrote its own file moments earlier in the same run.
  Guards sit at the public function, matching `run_h2_tier_a`/`run_bias_skew_finalization`
  precedent: `refresh_dataset`, `write_audit_reports` and `run_gold_standard_sensitivity` each
  gained an `allow_overwrite: bool = False` parameter and guard themselves as their first
  statement. `data_bias_audit.py`'s `__main__` also gets a defense-in-depth preflight guard
  (`_guard_data_bias_audit_cli`, the union of all 4 tracked-risk paths) placed above the
  `refresh_dataset` call, so a blocked run fails before paying the cost of parsing every IEDB xlsx
  file rather than after. `run_gold_standard_sensitivity`'s call in
  `src/bias_skew_finalization.py:169` stays positional and unreordered; `allow_overwrite` was appended
  as a trailing keyword argument.
  Tests: `tests/test_data_bias_audit_guard.py` (31 cases) and
  `tests/test_gold_standard_sensitivity_guard.py` (16 cases) cover planned-path enumeration
  (including the derived-filename behaviour, built with the identical `.replace()` expression the
  writer uses, not `os.path.splitext`), guard silence on an empty/nonexistent location, a per-file
  parametrized clobber check, a wiring test proving each guard is actually called by its real
  function and not merely defined, `allow_overwrite` disarming and threading through each
  function, a Hazard-A regression test, and CLI-level checks anchored on argparse's `the following
  arguments are required:` line rather than a bare stderr substring (the guard's own message also
  names these flags, which is exactly what let a prior regression in this line pass a naive
  substring check while live). `tests/test_bias_skew_finalization_results_guard.py` gained 3
  threading tests locking down Hazard B across all three call sites. Both new modules are
  registered in `tests/test_entry_point_help_smoke.py`'s `REQUIRED_OUTPUT_FLAGS` /
  `ALL_ENTRY_POINTS` via a new `MULTI_FLAG_REQUIRED_ENTRY_POINTS` list, since each carries multiple
  required flags rather than the one uniform flag name the existing lists assume.
  A 12-mutation battery (`_local/mutations/step8_data_bias_audit_gold_standard_sensitivity.json`,
  gitignored, local dev tool) targeting this diff specifically - guard-never-called for each of the
  three delegate functions, Hazard A reintroduced, Hazard B dropped from each of the three
  `bias_skew_finalization.py` call sites, Hazard C reintroduced in both directions, both
  derived-filename drops, and the `__main__` preflight guard dropped entirely - confirms the tests
  are load-bearing. **12 of 12 detected.**
  Full suite 1515 passed, 0 failed, 0 errors, 2 skipped under the standing local exclusion of
  `tests/test_run_analysis_results_guard.py`, from 1517 collected, reconciling exactly as the
  pre-branch baseline (1451 passed / 1453 collected) + 64 new cases (14 in
  `tests/test_entry_point_help_smoke.py`, 31 in `tests/test_data_bias_audit_guard.py`, 16 in
  `tests/test_gold_standard_sensitivity_guard.py`, 3 in
  `tests/test_bias_skew_finalization_results_guard.py`).
- **`src/external_benchmark_comparison.py`, `src/prepare_external_validation_inputs.py` and
  `src/external_validation_cross_virus.py` close Tier-1 items #2, #3 and #9 of the `results/`
  silent-overwrite defect-class line** (breaking CLI change): per the Tier-1 enumeration in
  `_local/notes/results-dir-tier1-enumeration-2026-07-30.md` (15 modules; `h2_tier_a_evaluation.py`
  closed item #1 and `data_bias_audit.py`/`gold_standard_sensitivity.py` closed item #8 above), this
  closes items #2, #3 and #9, bringing the closed count to **5 of 15**.
  `src/prepare_external_validation_inputs.py` was already required with no default going into this
  branch (its config-indirection fallback `cfg.get("output_dir", "results")` was removed entirely
  and `run_prepare()` extracted from the old inline `main()`); this branch closes the remaining two.
  `src/external_benchmark_comparison.py`'s `--results-dir` defaulted to `results`, so a bare
  `python -m src.external_benchmark_comparison` run could silently rewrite up to 6 tracked
  comparison artifacts in place, including `external_benchmark_comparison.md` - the report backing
  the head-to-head metric table published in `README.md`. `--results-dir` is now required with no
  default at both the CLI and `run_comparison(results_dir=...)` layers; `results_dir` moved to the
  front of the signature, ahead of the already-defaulted `predig_path`/`prime_path` parameters,
  since Python does not allow a no-default parameter after a defaulted one - the only caller
  (this module's own `main()`) already passed everything by keyword, so nothing breaks. A new
  `planned_external_benchmark_paths()` + `_guard_results_dir()` pair raises `FileExistsError`
  listing every colliding file before any work starts; the guard's message discloses that
  `external_benchmark_comparison.md` is also independently appended to (not overwritten) by
  `external_validation_finalize.py`, a separate write path this guard does not cover.
  `src/external_validation_cross_virus.py`'s `--output` defaulted to
  `results/external_validation_cross_virus.csv`, threatening the single tracked cross-virus
  transfer table. `--output` is now required with no default at both the CLI and
  `run_cross_virus(output_path=...)` layers; unlike the `--results-dir`-shaped guards elsewhere in
  this line, `--output` names a file, not a directory, so `planned_cross_virus_paths()` and
  `_guard_output_path()` use the `scope`/`remedy` override on `guard_planned_paths()` (same shape as
  `src/data_bias_audit.py`'s single-file guards) so the message does not claim a directory-shaped
  destination that does not exist. The only other caller of `run_cross_virus` in the repo,
  `src/external_validation_finalize.py` (`:611-623`), already passes `output_path` explicitly as a
  positional argument, so removing the default does not break it - reconfirmed by grep before this
  change, not just assumed from the prior disclosure, and locked down by a dedicated regression
  test. `README.md`'s `external_benchmark_comparison` example command gained the now-required
  `--results-dir results`, matching its `prepare_external_validation_inputs` neighbor on the
  preceding line.
  Tests: `tests/test_prepare_external_validation_inputs_results_guard.py` (16 cases),
  `tests/test_external_benchmark_comparison_results_guard.py` (19 cases) and
  `tests/test_external_validation_cross_virus_results_guard.py` (15 cases) each cover planned-path
  enumeration, guard-pass-on-empty-location, a per-file parametrized clobber check, a wiring test
  proving the guard is actually called by the real `run_*` function before any read happens (rather
  than merely defined - each guard is the literal first statement, so a bogus/nonexistent input
  path deterministically distinguishes `FileExistsError` from the guard against a
  `FileNotFoundError` the real work would raise instead), an allow-overwrite-passthrough test, a
  Python-level `TypeError`-on-missing-argument test, and CLI-level checks anchored on argparse's
  required-arguments line rather than a bare stderr substring - the guard's own error message names
  the flag too and would give a false pass on a substring check while a regression was live.
  `tests/test_entry_point_help_smoke.py` registers all three: `prepare_external_validation_inputs`
  and `external_benchmark_comparison` join `RESULTS_DIR_REQUIRED_ENTRY_POINTS` (12 new parametrized
  cases across the file's existing checks), and `external_validation_cross_virus` gets a new
  `OUTPUT_REQUIRED_ENTRY_POINTS` list for its `--output` flag, wired into `REQUIRED_OUTPUT_FLAGS`
  and `ALL_ENTRY_POINTS` the same way the existing lists are (49 -> 61 collected cases in this file).
  **Scope note - this does not close the `results/` defect class.** Per the Tier-1 enumeration doc,
  `src/calibration_analysis.py`, `src/shap_analysis.py` and `scripts/compute_population_coverage.py`
  remain open instances and are explicitly out of scope for this branch. The two locations above
  that previously listed `src/external_validation_cross_virus.py` as still open are now stale and
  superseded by this entry - it is closed as of here. Three bare, flagless invocations of
  `python -m src.external_benchmark_comparison` and `python -m src.external_validation_cross_virus`
  survive in prose inside `docs/external_testing/SESTRAV_External_Validation_PRIME_PredIG_Plan.md`
  (historical planning narrative, not a runnable script or CI step); disclosed here rather than
  edited, since rewriting a planning-document's prose is a different kind of change than closing a
  guard gap.
  Full suite 1577 passed, 0 failed, 0 errors, 2 skipped under the standing local exclusion of
  `tests/test_run_analysis_results_guard.py` (7 tests), from 1579 collected, reconciling exactly as
  the pre-branch baseline (1515 passed / 1517 collected) + 62 new cases (16 in
  `tests/test_prepare_external_validation_inputs_results_guard.py`, 19 in
  `tests/test_external_benchmark_comparison_results_guard.py`, 15 in
  `tests/test_external_validation_cross_virus_results_guard.py`, 12 in
  `tests/test_entry_point_help_smoke.py`). `ruff check .` and `mypy src/` are clean on every
  changed and added file.
- **`src/calibration_analysis.py`, `scripts/compute_population_coverage.py`,
  `src/shap_analysis.py` and `src/baseline_comparison.py` close Tier-1 items #7, #11, #10 and #6
  of the `results/` silent-overwrite defect-class line** (breaking CLI change): per the Tier-1
  enumeration in `_local/notes/results-dir-tier1-enumeration-2026-07-30.md` (15 modules; items #1,
  #8, #2, #3 and #9 closed in the entries above), this closes four more, bringing the closed count
  to **9 of 15**. Together the four modules make 12 planned writes, of which **4 are git-tracked**:
  `results/calibration_metrics.csv`, `results/population_coverage_v5.json`,
  `results/shap_values_rf.csv` and `results/baseline_comparison.csv`. **All four are cited in
  tracked documents**, so every one of them sits behind something a reader can see:

  - `results/population_coverage_v5.json` is the source of the panel-coverage prose and table in
    `docs/paper.md:216-233` (EUR 0.919, AFR 0.621, AMR 0.813, EAS 0.742, SAS 0.847, global mean
    0.789 - all six match the artifact exactly). A bare `python scripts/compute_population_coverage.py`
    on `main` silently rewrote the file behind a manuscript table.
  - `results/baseline_comparison.csv` is the source of the "Pipeline Gold-Standard Recovery" table
    in `docs/model_evaluation_summary.md` (**anchor de-line-cited 2026-08-27**: it read lines
    169-174, which now resolve to that file's "GNN Benchmark Results (Exploratory)" table and not
    to this one. The section heading replaces the line range because a heading does not rot),
    whose row labels ("RF (SESTRAV)", "ANN (MLP)",
    "Binding-only baseline") are emitted by `src/baseline_comparison.py` and by no other module in
    the repo. It is also summarized at `README.md:90` and named by path in
    `results/final_validation_report.md:5`.
  - `results/calibration_metrics.csv` is the source of the **v1** Brier column of the table at
    `results/v1_v2_quality_comparison.md:33-35` (Brier 0.096, Trivial 0.131, BSS 0.265 match the CSV
    exactly). The same table's **v2** column does not match the current artifact, and neither does
    `results/multi_run_stability_report.md:147-148` - see the drift disclosure below.
  - `results/shap_values_rf.csv` is cited by name at `README.md:162` as the supporting evidence for
    the 60/40 SHAP attribution split published at `README.md:157-158` - but see below: the artifact
    does not reproduce that split.

  **This count was wrong three times before it was right, and the sequence is recorded rather than
  quietly fixed.** Successive drafts of this entry said none of the four backed a published number,
  then two, then three. Each figure was written from a partial sweep and revised only where the
  previous round had looked. The correct answer, reached by tracing every artifact's citations
  rather than by adjusting the previous count, is four.

  **Two pre-existing drift/binding defects surfaced while tracing those citations. Neither is
  introduced or repaired by this branch**, and both are disclosed here rather than silently patched,
  because correcting a published number is a separate change that needs its own evidence trail:

  - **`README.md`'s 60/40 SHAP attribution split is unbound.** `README.md:162` names
    `results/shap_values_rf.csv` as its evidence, but all ten `bind_*` columns in that artifact are
    identically `0.0` across all 2000 rows - a 0/100 binding-to-physicochemical attribution, not
    60/40 - and the file carries 2000 rows against the README's stated 720 samples at `README.md:156`.
    The other cited source, `results/external_benchmark_comparison.md`, contains no SHAP methodology
    at all. The same figure appears again at `README.md:92`. So the guard added here protects a file
    that a public claim points at while not actually supporting it.
  - **Three tracked reports carry numbers their source artifacts no longer produce.**
    `results/v1_v2_quality_comparison.md:33,35` publishes v2 Brier 0.170 / BSS 0.198 against the
    current CSV's 0.199 / 0.059; `results/multi_run_stability_report.md:147-148` mirrors the same
    mismatch; and the "Pipeline Gold-Standard Recovery" table in
    `docs/model_evaluation_summary.md` published RF 6/15, 8/15, 27.1% against
    the current `baseline_comparison.csv`'s 4, 7, 34.65% (XGBoost and ANN rows likewise). This is
    ledger-independent drift of exactly the kind an unguarded regeneration produces, which is the
    argument for the guards in this entry, not against them.

    **Forward correction, 2026-08-27 (the record is annotated, not rewritten).** The third of those
    three has since closed: the "Pipeline Gold-Standard Recovery" table in
    `docs/model_evaluation_summary.md` now reads RF 4/15, 7/15, 34.7% and matches the Combined rows
    of `results/baseline_comparison.csv` exactly, as do its XGBoost, ANN and binding-only rows.
    Both line anchors this entry aimed into that file were also stale - they read lines 169-174 and
    172-174, which now resolve to the GNN benchmark table - and both have been de-line-cited to the
    section heading. The other two reports named above are NOT re-checked by this note.

  What remains true, and is the honest severity comparison: **none of the four carries a
  certified-ledger headline metric** the way `h2_tier_a_summary.md` carries the certified
  R10 = 0.9494 result (item #1) - verified against the ledger rather than assumed. This batch is
  closer to defect-class completeness and OpenSSF posture than to a claim-integrity repair of item
  #1's severity, but it is not free of claim-integrity exposure, and an earlier draft that described
  it as such was wrong.
  These were queued as "the mechanical sub-class (a) remainder," and that framing turned out to be
  only partly right: all four do use an argparse default rather than a module-level constant, but
  they have four different internal shapes and two needed a documented deviation from the template.
  `src/calibration_analysis.py` is the clean case: `--output-dir` is now required with no default
  at both the CLI and the `run_calibration_analysis(output_dir=...)` layers, and
  `planned_calibration_paths()` enumerates all 3 writes
  (`calibration_reliability_diagram.png`, `calibration_score_distribution.png`,
  `calibration_metrics.csv`), guarded ahead of `os.makedirs`.
  `scripts/compute_population_coverage.py`'s `--output` names a **file**, not a directory, so like
  `src/external_validation_cross_virus.py` (item #9) it uses the `scope`/`remedy` override on
  `guard_planned_paths()` rather than claiming a directory-shaped destination. The load-bearing
  subtlety: this module resolves a relative `--output` against `PROJECT_ROOT`, not the working
  directory, so the guard runs on the **resolved** path. Guarding `args.output` directly would have
  checked the wrong location on any relative invocation and silently passed while a collision
  existed; a dedicated regression test plants a collision under a monkeypatched `PROJECT_ROOT`,
  changes directory elsewhere, and asserts the planted absolute path appears in the message.
  `src/shap_analysis.py` is the derived-filename case this line has been bitten by twice before.
  Three of its four filename templates are f-string interpolated over a model-tag loop, so
  `planned_shap_paths()` enumerates **7** paths, not 4: `shap_values_{tag}.csv`,
  `shap_summary_{tag}.png` and `shap_bar_{tag}.png` each expand over `rf` and `xgb`, plus
  `shap_waterfall_top_gs.png`, which is written not by `run_shap_analysis` itself but by its
  `_shap_gold_standard_waterfall` delegate and is included for that reason. The tag loop was
  refactored to iterate the same `SHAP_MODEL_TAGS` constant the enumeration reads, so the two
  cannot drift apart. **`--results-dir` on this module is an input flag and was deliberately left
  optional**: it is where the feature CSVs are read from, and making it required would have been a
  regression dressed as a fix. Only `--output-dir` is the output. The tracked
  `results/shareout_20260426/` copies of three of these PNGs live in a frozen share-out directory
  this script never writes to and are correctly **not** enumerated.
  `src/baseline_comparison.py` needed the widest deviation, and it is disclosed rather than hidden.
  Its `--results-dir` is the one **dual-purpose** flag in this line: the run reads its
  `{prefix}_features.csv` inputs out of the same directory it writes `baseline_comparison.csv`
  into. The family's standard remedy clause, "point the flag at a fresh directory," is therefore
  actively wrong advice here, since a fresh directory has no inputs to read and produces a
  different failure; the guard carries a custom remedy saying so explicitly, and a test asserts the
  wrong advice is **absent** from the message. Second, this module has no public function that
  writes: `compare_methods()` returns a DataFrame and the write happens inline under `__main__`. The
  guard is therefore placed in `__main__`, after the pre-existing directory validation and before
  `compare_methods()` is called, so it still aborts ahead of the expensive work. The consequence,
  stated plainly: **this module gets a CLI-level guard only, with no Python-API-level
  `allow_overwrite` parameter**, because it has no Python-level write API to attach one to, and the
  guard message says so rather than advertising an escape hatch that does not exist. Note also that
  `src/baseline_comparison.py` is **named in this changelog as an instance for the first time
  here** - unlike items #7, #10 and #11 it appears in none of the earlier disclosure sweeps or
  scope notes. It was, however, already enumerated as item #6 in
  `_local/notes/results-dir-tier1-enumeration-2026-07-30.md`, the same internal document this
  entry cites for its numbering, so it was known and tracked, just never surfaced publicly. The
  reason it escaped the changelog sweeps is **not** a difference in spelling: its pre-change flag
  name and `default="results"` were identical to `src/shap_analysis.py`'s, which those sweeps did
  catch (the two differ only in help text - "pipeline output CSVs" versus "pipeline feature CSVs").
  It is that the sweeps read `--results-dir` as an input-directory flag, which for this module it
  also genuinely is; the write is the second, less visible half of a dual-purpose flag.
  **Two breaking Python-API signature reorders, called out because they fail silently rather than
  loudly.** `run_shap_analysis(results_dir, model_dir=, output_dir=, ...)` became
  `(results_dir, output_dir, model_dir=, ...)`, and
  `run_calibration_analysis(v2_oof_path, v1_oof_path=, output_dir=, ...)` became
  `(v2_oof_path, output_dir, v1_oof_path=, ...)`. Python does not permit a no-default parameter
  after a defaulted one, so making `output_dir` required forced it forward. Any **positional**
  third-argument caller therefore now binds a different parameter instead of raising. Every caller
  in this repo was converted to keyword form and the conversion is locked by source-reading tests,
  so nothing in-tree breaks, but an external caller could. `scripts/run_analysis.py` additionally
  threads `allow_overwrite` through to `run_shap_analysis`, which it previously did not: without
  that, an `--allow-overwrite` rerun would have completed the gold-standard and baseline stages,
  written both CSVs, and only then aborted on the SHAP guard, leaving partial and destructive
  output. `scripts/regenerate_shareout_pngs.py` passes `allow_overwrite=True` to both
  `run_shap_analysis` and `run_calibration_analysis` deliberately, with an inline comment:
  regenerating exactly those artifacts is that script's declared purpose, so it *is* their
  reproduction path, and without the flag its guard would abort every run after the first.
  Tests: `tests/test_shap_analysis_results_guard.py` (25 cases),
  `tests/test_baseline_comparison_results_guard.py` (17),
  `tests/test_calibration_analysis_results_guard.py` (17) and
  `tests/test_compute_population_coverage_results_guard.py` (15) each cover planned-path
  enumeration, guard-pass-on-empty-location, a per-file parametrized clobber check, and a wiring
  test proving the guard is actually called by the real entry point before any work starts rather
  than merely defined. As in the entries above, the CLI required-flag checks are anchored on
  argparse's own required-arguments line rather than a bare stderr substring, since the guard's
  error message names the flag too and would give a false pass while a regression was live.
  `tests/test_entry_point_help_smoke.py` registers all four (61 -> 77 collected cases in that
  file): `src.calibration_analysis` and `src.shap_analysis` join `OUTPUT_DIR_REQUIRED_ENTRY_POINTS`,
  `src.baseline_comparison` joins `RESULTS_DIR_REQUIRED_ENTRY_POINTS`, and
  `scripts.compute_population_coverage` joins `OUTPUT_REQUIRED_ENTRY_POINTS`.
  **Scope note - this does not close the `results/` defect class.** Six Tier-1 instances remain
  (#4 `scripts/run_loo_cross_virus_v5.py`, #5 `scripts/run_loo_cross_virus_v4.py`,
  #12 `compute_loo_binding_confound.py`, #13 `compute_tier_a_paired_bootstrap.py`,
  #14 `eval_tsnadb_crossdomain.py`, #15 `run_tier_a_benchmarks.py`). **Four of those six**, not all
  six, are the genuinely wider sub-class (b) repair where no output flag exists at all and one must
  be introduced: #12, #13 and #14 do not import `argparse`, and #15 parses only `--smoke` while its
  output path is an inline literal. The remaining two are closer to this batch than a first reading
  of the enumeration suggests: `scripts/run_loo_cross_virus_v5.py:256-257` and
  `scripts/run_loo_cross_virus_v4.py:187-188` already expose `--output-json` and `--output-csv`,
  with the module-level constants supplying only their defaults, so they are the same
  `required=True`-plus-guard shape this batch just applied. An earlier draft of this entry
  described all six as flagless and therefore overstated the remaining work; corrected here after
  reading each of the six rather than inheriting the enumeration's summary column.
  **Three scope notes above are stale as of here and superseded by this entry**, each listing
  `src/calibration_analysis.py`, `src/shap_analysis.py` and `scripts/compute_population_coverage.py`
  as remaining open instances: the one closing the `src/bias_skew_finalization.py` entry, the one
  in the `src/h2_tier_a_evaluation.py` entry, and the one in the item #2/#3/#9 entry. The first two
  are explicitly maintained for supersession and already carry corrections for
  `src/external_validation_cross_virus.py`. An earlier draft of this paragraph named only two of
  the three; the third was found by a full re-sweep of this file rather than by re-checking the
  locations already known.
  Full suite on this branch: **1669 collected, 1663 passed, 4 failed, 0 errors, 2 skipped** under
  the standing local exclusion of `tests/test_run_analysis_results_guard.py`. The 4 failures are
  all four `src.shap_analysis` cases in `tests/test_entry_point_help_smoke.py` and are a property
  of this Windows development machine, not of this branch: importing the real `shap` library
  hard-crashes the interpreter there (`Windows fatal exception: code 0xc06d007f`, raised inside
  `scipy.linalg.inv` from `shap/plots/colors/_colorconv.py` at import time). Because those cases
  spawn a subprocess the crash is contained and they fail rather than taking the run down; the
  guard-side coverage for that module lives in `tests/test_shap_analysis_results_guard.py`, which
  stubs the import out and passes everywhere. **CI on `ubuntu-latest` is the designated authority
  for those 4** - `.github/workflows/ci.yml` runs the suite with no `--ignore`, so it exercises
  both them and the locally excluded file. Stated as the designated authority rather than a
  completed check: at the time of writing this entry no CI run exists for this branch yet, so CI
  green for those 4 is an expectation, not a measurement. The crash itself is confirmed
  pre-existing - `python -m src.shap_analysis --help` returns 127 on an unmodified `main` checkout
  as well as on this branch.
  The count reconciles exactly against a freshly measured baseline: `main` at `2850bab` collects
  1579 under the same exclusion, plus 74 new cases across the four new files, plus 16 in
  `tests/test_entry_point_help_smoke.py` (4 new entry points x 4 parametrized checks each), equals
  1669. **Two corrections to earlier entries in this file, both measured rather than assumed:** the
  1453 collected figure stated in the `src/artifact_guard.py` entry above is stale (the current
  `main` baseline is 1579), and the standing exclusion has been described as skipping "7 tests" -
  in fact, without the exclusion pytest does not report failures at all, it dies during collection
  and **zero** tests run. The same crash reproduces identically on an unmodified `main` checkout,
  verified this session in a throwaway worktree rather than inferred. `ruff check .` and
  `mypy src/` are clean; `bandit` is clean on `src/`, `scripts/` and `tests/`.
- **Pooled same-pathogen AUC-ROC 0.9368 retracted (2026-07-11)**: The pooled within-virus
  "same-pathogen AUC-ROC 0.9368" reported for the e6aafe2 build was decoy-inflated - it only
  reproduces when synthetic / cross-pathogen decoys (incl. the vaccinia panel) are mixed in as
  if they were same-pathogen negatives - and is RETRACTED. Same-pathogen discrimination is now
  reported per-virus (within-CV mean AUC-ROC 0.751; `results/per_virus_eval_v5_mode31.csv`).
  The honest pooled same-pathogen ROC on real IEDB negatives is 0.712 (pooled AUC-PR is
  base-rate-inflated and not a headline). Self-proteome Gate 1 AUC-PR 0.8897 is unaffected.
  The historical e6aafe2 entry below is left intact as the record of what was reported then;
  see `docs/claims_register.md` D12.
  **[Superseded 2026-08-09: the sentence "Self-proteome Gate 1 AUC-PR 0.8897 is unaffected" is
  withdrawn. There is no self-proteome evaluation artifact in this repository and "Gate 1" is a
  GNN promotion threshold (`src/verify/promote_gnn.py:8`), not an RF metric; 0.8897 is the pooled
  CV `auc_pr` of the 2026-06-26 `58bbc15` build, superseded by 0.8312 on the current corpus, and
  both are peptide-leakage-inflated (D15). The bare "AUC-PR 0.7678 ... / 0.8897 self-proteome
  Gate 1" restatement further down this released section carries the same two defects; it is
  annotated here rather than rewritten, because released entries are the record of what was
  reported at the time. See `docs/claims_register.md` D3, D12, D15, D16.]**
- **Per-virus within-CV metrics regenerated (session 70, 2026-07-10)**: The committed
  `results/per_virus_eval_v5_mode31.{csv,json}` lagged the current 35,597-row v5 dataset and
  were regenerated. New within-CV AUC-ROC: CMV 0.819, DENV 0.859, EBV 0.790, HBV 0.708,
  HCV 0.575, HIV-1 0.894, HPV 0.561, IAV 0.856, SARS-CoV-2 0.699 (mean 0.751). HPV within-CV
  (0.561) now falls below the 0.58 Amendment-6 threshold. Leave-one-virus-out (LOO) figures are
  unchanged (mean 0.463; `results/loo_cross_virus_v5_clean.csv`). The earlier Amendment-6
  within-CV values (HPV 0.598, EBV 0.667) recorded below remain the accurate record for the
  e6aafe2 snapshot at which they were achieved.
- **v5 feature ablation added** (`models/v5/ablation/`, `models/v5/training_results_ablation.csv`):
  RF modes 21/31/33/35. Binding scores (mode 21->31) add +0.008 AUC-ROC / +0.015 AUC-PR; modes
  33 and 35 add nothing measurable. Confirms mode-31 as the production configuration.

### Added
- **Dependency-update tooling** (`tools/update_dependencies.py`): CLI wrapper around
  `uv pip compile` that encodes the per-lockfile conventions (interpreter version,
  `--generate-hashes`, `--no-emit-index-url`, pip-compile's unsafe-package handling)
  for all 10 `.in`-sourced manifests. Defaults to `--python-platform linux`
  so a lockfile compiled on a Windows workstation matches the Ubuntu CI runners.
  Supports `--target <pkg>` (single-package bump), `--ci-env <name>` and `--all`.
- **Hash-pin CI gate** (`tools/check_hash_pins.py`, wired into the `lint` job): fails the
  build if any requirement in `requirements.txt` or `environments/requirements-ci-*.txt`
  is missing a `--hash=`, instead of waiting for a `pip --require-hashes` install to
  discover it. Skips comments, `-r`/`-c` includes and option lines, and joins backslash
  continuations so multi-line pip-compile entries are evaluated as one requirement.
- **v5 dataset (31,999 active rows / 46,386 total)**: Rebuilt from merged IEDB API negatives
  pipeline. Key numbers: 36,689 IEDB viral negatives, 4,219 net-new experimentally confirmed
  non-immunogenic peptides added via `scripts/merge_iedb_api_negatives.py` (bridges Pipeline A
  IEDB REST API downloads to Pipeline B v5 schema). Provenance sidecar:
  `data/immunogenicity_dataset_v5_provenance.json`. 17 singleton viruses quarantined (<50 rows
  or <10 real negatives).
- **v5 RF model (mode-31 canonical)**: Retrained on v5 dataset. Evaluation results:
  AUC-PR 0.7678 within-virus (harder same-pathogen discrimination context) / AUC-PR 0.8897
  self-proteome Gate 1 (viral epitopes vs. self-peptide background; Gate 1 threshold protocol) /
  AUC-ROC 0.9368. Per-virus Amendment 6 thresholds met: HPV >= 0.58 (achieved 0.598), EBV >= 0.57
  (achieved 0.667 post-quarantine). OOF predictions: `models/rf_oof_predictions.csv`,
  `models/rf_oof_predictions_mode31.csv`.
- **B*27 EBV conflict quarantine**: 3 rows (FRKAQIQGL x2, RRARSLSAERY) transferred to
  `data/holding/conflicts_v5_preaudit.csv`. These share sequences with label=1 rows for
  other B*27 subtypes; the allele-subtype-specific conflict is documented in claims_register
  Section 5 (ES1). EBV within-virus AUC-ROC: 0.553 (FAIL) -> 0.656 (PASS, beats 0.57 threshold).
- **`scripts/merge_iedb_api_negatives.py`**: New pipeline bridge connecting IEDB REST API
  negative downloads (`data/iedb/*.csv`) to the v5 build schema.
- **ESM-2 embedding cache**: 27,376 peptides pre-computed for GNN v5 training
  (`data/esm2_cache_v5/`). GNN t12 baseline training pending GPU availability.
  **NOTE (2026-08-15, S10b): this row's own count and path are both stale.** The cache that was
  actually built and used is `data/esm2_embeddings_t12_v5.pt` (2026-07-05, gitignored/regenerable
  like the rest of `data/`, not a directory), keyed to **30,687** peptides - verified zero misses
  against all 30,687 unique peptides in the shipped `data/immunogenicity_dataset_v5.csv`
  (`STATE.md`, 2026-08-13 session). 27,376 traces to this same 2026-07-04 entry, a pre-shipped-corpus
  snapshot, and should not be restated. GNN v5 training on this cache **completed 2026-08-13**, not
  "pending" - see `STATE.md`'s "Session 2026-08-13 (continuation)" entry for the (null) result:
  Gate 1 (pooled AUC-PR, peptide-grouped) 0.6458 vs threshold 0.65, FAIL by 0.0042; Gate 2 FAIL;
  Gates 3-5 PASS; a real +0.0402 AUC-PR delta over the RF mode-31 baseline nonetheless (95% CI
  [0.0286, 0.0520], excludes zero).
- **`scripts/download_tcr3d_structures.py`**: Downloads TCR3d 2.0 TSV, applies 4 quality
  filters, downloads ~100 PDB files from RCSB with retry/backoff logic.
- **`scripts/update_contact_weights.py`**: Patches `ALLELE_CONTACT_WEIGHTS` and
  `POPULATION_AVG_CONTACT_WEIGHTS` in `src/features.py` from TCR3d-derived contact frequency
  matrices with `--dry-run` support.

### Changed
- **PyPI publish migrated to OIDC Trusted Publishers**: removed `twine` and the
  `PYPI_API_TOKEN` secret from `release.yml`; replaced with
  `pypa/gh-action-pypi-publish@release/v1` using short-lived GitHub OIDC tokens.
  No static credential is stored anywhere. The `pypi` GitHub environment is
  protected by required-reviewer approval before any upload proceeds.
  Deleted orphaned `environments/requirements-ci-twine.{in,txt}`.
- **`pyproject.toml`**: removed personal email from author metadata; name retained.
- **Library coverage gate raised** `90 -> 95` in `.coveragerc.library`. Verified
  library-scope coverage is **98.91% combined** (~99% statement / ~98% branch;
  measured 2026-06-22), comfortably clearing the new gate and the OpenSSF Gold
  targets. Synced the stale `fail_under` references in `docs/security_compliance.md`,
  `ROADMAP.md`, and the `ci.yml` step comment to the authoritative config value.

### Added
- **HBV/HCV proteome ingestion path** (issue #78): `scripts/fetch_viral_proteomes.py`
  downloads 8 UniProt sequences (HBV panel4: HBcAg P03147, HBx P03165, HBsAg-S P03138,
  HBpol P03157; HCV panel4: Core P26664, NS3 O92972, NS5A O92975, NS5B O92976) with
  HTTP retry logic and writes provenance JSON. `src/naming.py` exposes canonical IDs and
  short aliases; `config.yaml` wires `antigens` + `proteome_files` for both panels.
  Snakemake dry-run passes end-to-end. Suite: **524 tests, 2 skipped, 0 failures**.
- **`docs/antigen_accessions.md`**: sections 3 (HBV) and 4 (HCV) added with full
  UniProt accession table, strain notes, and provenance file references.

### Fixed
- **Lockfile freshness gate reported phantom failures on developer machines**
  (`tools/check_lockfile_freshness.py`): `discover_unmapped_in_files` walked the filesystem
  with a hand-maintained directory denylist that omitted `.claude/`, so every gitignored
  agent worktree - each a full copy of the repo - contributed its 10 `requirements*.in`
  files as unmapped-file errors. Locally this meant 30 phantom errors and exit 1 on a clean
  tree, while CI passed because a fresh checkout has no such copies, so a fail-closed gate
  was green in the one place it ran and unusable everywhere else. Discovery is now scoped to
  git-tracked files (`git ls-files`), matching what the gate is actually about: a lockfile
  pair can only drift in a commit, and an untracked file can never appear in a PR diff. The
  filesystem walk is retained as a fallback for non-git contexts (unpacked sdist) with
  `.claude` added to its denylist. `tests/test_check_lockfile_freshness.py::test_discover_unmapped_in_files_is_empty_for_real_repo`
  was failing on any working copy with worktrees present; 2 regression tests added. The
  repo-data test now drives off `LOCKFILE_PAIRS` and covers all 10 pairs
  (`test_current_repo_hash_completeness_for_all_pairs`): it previously hand-listed 8, excluding
  `requirements.txt` and `environments/requirements.lock` because of accumulated Dependabot
  drift that PR #177's relock has since cleared.
- **`train_one_fold` device-placement bug** (`src/model.py`): `train_one_fold` never
  guaranteed the model was on the resolved device itself - it silently relied on the
  caller. `run_cv` and `train_final_model` already place the model via `.to(device)`
  at construction, so they were unaffected, but any caller constructing a model
  without pre-placement and passing an explicit `device=` argument would hit a
  CPU/GPU tensor mismatch. Found during Windows/Blackwell (RTX 5070 Ti, sm_120) GPU
  bring-up; fixed with `model = model.to(device)` immediately after device
  resolution. Full suite: 1213 passed / 2 skipped / 0 failed.
- **`external_predictors.py` coverage 88% -> 100%** (issue #77): 13 targeted tests
  covering proline/PDE/RKYFW mock-score paths, OOB index in `parse_netchop_html`,
  poll-success return, TAPreg threshold kwarg, and parse success/empty-parse branches.
  Removed dead conditional `if mock_fallback or True:` in `query_netchop`; deleted
  unreachable `raise RuntimeError`; annotated structurally unreachable
  `except (ValueError, IndexError)` with `# pragma: no cover`.

### Security
- **Orphaned doc-cited commit SHAs (20 dead citations across 12 files)**: Fixed at
  the root cause - a prior `git rebase --signoff` backfill rewrote every SHA in
  the rebased range, silently breaking commit citations in tracked docs and
  provenance sidecars. Added a `prepare-commit-msg` hook that appends the DCO
  `Signed-off-by` trailer at commit time (removing the reason to ever backfill),
  and a CI gate (`.github/workflows/doc_commit_refs.yml`,
  `scripts/check_doc_commit_refs.py`) that fails a PR if any cited commit SHA is
  dead or unreachable from the base branch. Repointed the 7 live successor SHAs
  (`data/iedb_negatives_v5_provenance.json`, `lanl_hiv_v5`, `vdjdb_v5`,
  `viral_decoys_{denv,ebv,hiv1,iav}_provenance.json`) by tree-identity match;
  `models/peptide_binding_matrix_v3.provenance.json`'s `git_sha` was set to
  `null` (object unrecoverable) with a note pointing to the verifiable
  commit that added the file instead of a guessed SHA.
- **Alert #51 (HIGH - Token-Permissions)**: Fixed - `dco.yml` top-level
  `permissions: contents: read / pull-requests: read` added (commit `eef10c7`).
- **Alert #52 (MEDIUM - Pinned-Dependencies)**: Dismissed false positive - pip
  smoke-test install cannot be hash-pinned by design.
- **Alert #50 (HIGH - Token-Permissions)**: Dismissed won't-fix - `contents: write`
  required by `gh release create`; top-level `permissions: read` already restricts
  all other jobs.
- **Alert #15 (HIGH - CVE-2025-3000, torch)**: Dismissed won't-fix - no upstream
  patch; `torch.jit.script` not exposed to untrusted input; EPSS 0.08%; will reopen
  when PyTorch releases a fix. **(SUPERSEDED 2026-08-05 - torch 2.13.0 shipped the
  fix and the advisory is now resolved by upgrade, not dismissal. See the torch
  entry in the Security section at the top of this release.)**
- **Dependabot #35 (torch CVE-2025-3000)**: Dismissed `tolerable_risk` - same
  rationale as alert #15. **(SUPERSEDED 2026-08-05, same as above.)**
- **Dependabot #99-#103 (5x HIGH - GitPython URL/config injection and env-var
  expansion, secret exfiltration on fetch)**: Fixed - `gitpython` bumped 3.1.52
  -> 3.1.54 (PR #157, clears GHSA-r9mr-m37c-5fr3 / GHSA-6p8h-3wgx-97gf /
  GHSA-fjr4-x663-mwxc / GHSA-3rp5-jjmw-4wv2) -> 3.1.55 (PR #158/#159, clears
  GHSA-94p4-4cq8-9g67) in both hash-pinned lockfiles (`environments/requirements-ci.txt`,
  `environments/requirements.lock`). CI-only transitive dependency (`# via snakemake`);
  not on the runtime peptide-scoring path.

## [2.0.3] - 2026-06-17

This release delivers the next test-coverage and CI hardening pass: 154 new
unit tests, a library-coverage ratchet advance to 90%, and a complete PyPI
publish pipeline.

### Added
- **154 new unit tests** across 9 test modules, bringing the total suite to
  **476 passing tests**:
  - `test_features_advanced` (23): `compute_sample_weights` virus/length
    correction, `compute_features_for_dataset` vectorised batch extraction,
    and `compute_weisfeiler_lehman_features` WL kernel.
  - `test_iedb_extractor` (43): full branch coverage of
    `src/verify/iedb_multi_virus_extractor.py` - REST mocking, VDJdb TSV
    parsing, decoy generation, `process_target`, and `main()` entry point.
  - `test_promote_gnn_runner` (15): `check_promotion_gates` short-circuit and
    aggregation logic; `promote_model` config-mutation and checksum behaviour.
  - `test_sestrav_evaluator_extended` (15): pipeline-runner paths in
    `src/verify/sestrav_evaluator.py`.
  - `test_statistical_bootstrap` (9): 98% coverage of
    `src/statistical_bootstrap.py` including the joblib worker path via
    `_inline_parallel` mock.
  - `test_train_gnn_dataset` (16): `GraphPeptideDataset` and `set_seed`
    reproducibility in `src/train_gnn.py`.
  - `test_external_predictors_extended` (13): proline/PDE/RKYFW mock-score
    paths, OOB index in `parse_netchop_html`, successful poll return, TAPreg
    threshold kwarg, and parse success/empty-parse branches.
  - `test_model_extended` (7): CUDA mock paths for `get_device` and
    `set_seeds`; `device=None` auto-detect in `train_one_fold`, `run_cv`, and
    `train_final_model`; epoch-exhaustion and `best_state=None` branches.
  - `test_features_graph` (13): `get_cb_cb_edges` for 9/10/11-mers, ERAP
    short-flanking-sequence padding, and `compute_sample_weights` without a
    peptide column.
- **PyPI publish job** in `.github/workflows/release.yml`: runs after the
  existing build/attest/GitHub-Release job; installs twine from a hash-pinned
  lockfile (`environments/requirements-ci-twine.{in,txt}`); uploads sdist and
  wheel; smoke-tests the published package from the live PyPI index. Skipped
  automatically when `PYPI_API_TOKEN` is not configured.
  - Includes a `checkout` step (without which `requirements-ci-twine.txt`
    would not be present on the runner - a bug caught pre-commit).

### Fixed
- **7 mypy type errors** resolved across four source files:
  - `src/data_curation_qc.py`: renamed lambda capture variable to eliminate a
    late-binding closure error.
  - `src/expand_negatives.py`, `src/external_benchmark_comparison.py`:
    `type: ignore[index]` annotations for typed-dict list subscripts on
    `GOLD_STANDARD_NEGATIVES`.
  - `src/external_benchmark_comparison.py`: renamed a list variable that was
    shadowed by a later `np.array` assignment of the same name.
  - `src/verify/structural_gnn.py`: `type: ignore[misc]` for the dynamic
    `Dataset if HAS_PYG else object` base class.

### Changed
- **Library coverage ratchet** advanced: `fail_under` in `.coveragerc.library`
  raised from 85 -> **90**. Actual library coverage is **96.03%** combined
  statement+branch (~96% statement, ~94% branch) - both above the OpenSSF
  Gold targets (>=90% statement, >=80% branch).
- **Whole-repo coverage floor** unchanged at 33 (`pyproject.toml`); actual is
  33.74%. Executable research scripts (those with a `__main__` guard) are
  validated by integration tests and CI gates, not unit statement coverage.

---

## [2.0.2] - 2026-06-16

This release completes the OpenSSF Best Practices hardening pass: governance and
assurance documentation, automated signed releases with build provenance, and a
two-scope test-coverage regime meeting the Gold coverage targets.

### Added
- **OpenSSF governance & assurance documentation**: `GOVERNANCE.md`, `ROADMAP.md`, `BUS_FACTOR.md`, `CONTRIBUTORS.md`, `docs/threat_model.md`, and `docs/security_review.md`.
- **Signed releases with provenance**: `.github/workflows/release.yml` builds the distribution on a version tag and publishes a keyless SLSA build-provenance attestation (Sigstore via GitHub OIDC), guarded by a fail-fast tag/version consistency check. Verification and the release procedure are documented in `docs/releasing.md` and `SECURITY.md`.
- **Two-scope test-coverage measurement**: library-scope coverage via `.coveragerc.library` (OpenSSF Silver `test_statement_coverage80`), kept in sync mechanically by `tools/check_library_coverage.py`, with a subprocess-coverage hook (`tools/coverage_subprocess`). Library coverage raised to ~91% statement / ~81% branch (OpenSSF Gold targets) with new unit tests.

### Fixed
- **Stage 4 MC-dropout path**: corrected a missing `import torch` on the uncertainty-scoring branch.
- **IEDB data loader**: added a missing `import sys`.
- **PRIME wrapper**: corrected a `temp_peptides_file` reference.
- **Dependency Security Vulnerabilities**: Additional dependency hardening applied after the v2.0.0-rc1 tag and re-compiled with `pip-compile --generate-hashes --allow-unsafe`:
  - `tornado==6.5.6` (mitigates four advisories surfaced by the OSSF Scorecard OSV scan): GHSA-fqwm-6jpj-5wxc (cookie attribute injection, high), GHSA-qjxf-f2mg-c6mc (DoS via multipart parts, high), GHSA-78cv-mqj4-43f7 (incomplete cookie validation, medium), and GHSA-cx3h-4qpv-8hc9 (out-of-bounds memory access, low). The 6.5.6 release also restores `manylinux_2_28` wheel availability (absent from 6.5.5).
  - `protobuf==7.35.1` (patch bump over the 7.35.0 baseline shipped in rc1).

### Changed
- **License detection**: `LICENSE` now opens with the canonical `MIT License` text so GitHub and automated tooling identify it as MIT (the SPDX identifier is retained in `pyproject.toml`).
- **Dependency updates** (Dependabot): `starlette` 1.1.0->1.3.1 (#75), `aiohttp` 3.14.0->3.14.1 (#74), and a Python minor/patch group of six updates (#73).

### Security
- **Hash-pinned security-scanner installs**: The `semgrep` and `pip-audit` jobs in `security.yml` now install from hash-pinned lockfiles (`environments/requirements-semgrep.txt`, `environments/requirements-pip-audit.txt`) via `pip install --require-hashes`, resolving the OpenSSF Scorecard *Pinned-Dependencies* findings. Lockfiles are generated from `.in` sources with `pip-compile --generate-hashes`.

---

## [2.0.0-rc1] - 2026-06-10

This release candidate for SESTRAV v2.0 focuses on API & frontend demo containerization, OpenSSF Scorecard compliance, and strict security and reproducibility gating.

### Added
- **FastAPI prediction microservice**: Deployed a scalable FastAPI backend (`api/main.py`) with strict input schema validation (amino acid IUPAC constraints) and cached singleton model loading.
- **Streamlit interactive interface**: Built a frontend GUI (`app/demo.py`) supporting single-peptide predictions, real-time SHAP waterfall visualizations (headless-compatible via matplotlib Agg backend), and dynamic PDF report generation.
- **Docker Compose orchestration**: Standardized deployments via a two-service compose stack (`Dockerfile.api`, `Dockerfile.demo`, `docker-compose.yml`) utilizing local-only loopback binds (`127.0.0.1`) for local research environment safety.
- **PII & absolute path gatekeeper**: Added a pre-merge action workflow (`.github/workflows/pii_scan.yml`) to block commits containing machine-specific filesystem path leaks (Windows user-profile or WSL mount paths) or unresolved TODO placeholders.
- **Hypothesis Property-Based Fuzzing**: Integrated standard property-based fuzz tests in CI (`.github/workflows/fuzzing.yml` and `tests/test_fuzz.py`) with customizable test example ranges (200 for standard pushes, 1000 for weekly schedules).
- **Consensus Rank Aggregation**: Added Borda count-based rank aggregation ensemble inside `src/consensus_ensemble.py` as a robust alternative to geometric mean pooling to bypass zero-cancellation issues.
- **Aho-Corasick Contamination Gate**: Deployed a dedicated verification step in Stage 3 to screen IEDB evaluation records against the training corpus for exact and substring contamination.
- **License SPDX Identifier**: Added machine-readable `SPDX-License-Identifier: MIT` tag to `LICENSE` for automated OSSF Scorecard detection.

### Changed
- **Cross-Platform Path Standardization**: Standardized absolute Windows filesystem paths (`C:\Users\<username>\...`) to relative, POSIX-compliant expressions (`Path` bindings, `.relative_to().as_posix()`, and relative markdown paths) across `README.md`, `src/verify/sestrav_evaluator.py`, and `scripts/benchmark_runner.py` to allow execution on UNIX/Linux/WSL hosts.
- **GitHub Actions Security Hardening**: Pinned all upstream action runners to secure, verified commit SHAs rather than mutable version tags. Locked down workflow run tokens to a strict `permissions: read-all` default state.
- **Branch Rulesets & Review Gating**: Applied automated branch protection configurations via Git credential tokens:
  - Required PR reviews for external contributors while allowing frictionless self-merge bypasses for the repo owner.
  - Enforced strict merge gates requiring status checks (`Require human review` and `SESTRAV CI / test (3.13)`) to pass on clean branches.
  - Restricted branch deletions and force pushes on `main`.

### Removed
- **Unused Stub Codes**: Removed orphaned empty duplicate stubs of `run_evaluation_pipeline` in `src/verify/sestrav_evaluator.py` to prevent naming clashes.

### Fixed
- **Dependency Security Vulnerabilities**: Upgraded minimum versions for vulnerable libraries in `requirements.in` and compiled the hashes using `pip-compile --generate-hashes --allow-unsafe`:
  - `keras==3.14.1` (mitigates GHSA-36fq-jgmw-4r9c, GHSA-4f3f-g24h-fr8m, GHSA-cjgq-5qmw-rcj6, GHSA-hjqc-jx6g-rwp9, GHSA-mq84-hjqx-cwf2, GHSA-7gcm-g887-7qv7).
  - `protobuf==7.35.1` (mitigates Any-message DoS recursion vulnerability GHSA-m2f8-v8q4-3m59).
  - Pinned `nvidia-nccl-cu12==2.30.4` transitive hash matching on Linux systems.
- **Git Index Cleanup**: Cleaned up the tracking index by appending transient test/CI output artifacts (e.g. `ci_install_test.log`, `temp_test_out.txt`, and `bandit_text.txt`) to `.gitignore` to prevent tracking of local runtime logs.
- **Semgrep Custom Rules**: Restructured rules in `semgrep-rules/sestrav-custom.yml` to remove overly-broad match patterns triggering false positives on safe `load_verified_joblib` operations.

---

## Version 2.0.0 (2026-06-04)

### Release Summary

SESTRAV v2.0.0 finalizes the semester core pipeline and integrates advanced computational biology models and validation tracks for public release using the **v2.0.0-alpha dataset** (expansion_alpha).

- **Canonical release track**: **30-feature integrated model/config** (20 physicochemical + 10 multi-allele MHC binding features)
- **Secondary/Optional track**: Neural Network (FlexibleMLP) and Graph Neural Network (GCN/GAT) benchmark modules
- **Legacy comparator track**: **21-feature sequence-only configuration** (for historical comparison)
- **Training dataset**: **v2.0.0-alpha** (1004 peptides, 3.35:1 class ratio)

### What Is Included

- **Four-stage pipeline**: Peptide generation, multi-allele binding prediction, feature extraction, and immunogenicity scoring (RF and XGBoost)
- **FlexibleMLP Extension**: PyTorch ANN classification with 14-configuration hyperparameter architecture search
- **GNN Benchmark Suite**: GCN, GAT, and Bipartite Peptide-Allele graphs for structure-based benchmarking
- **Ablation Studies**: Multi-group feature ablation analyses to quantify contact-residue contribution
- **Final validation bundle generation**:
  - `results/gold_standard_validation.csv`
  - `results/baseline_comparison.csv`
  - `results/h2_tier_a_summary.csv`
  - `results/final_validation_report.md`
- **Security & Dependency Hardening**:
  - Refactored scripts clean of `bandit` security findings (such as shell injections, path handling, and try-catch safety)
  - Upgraded dependencies inside `environments/requirements.lock` resolving 9 CVEs/vulnerabilities
- **Multi-run stability evidence**: `results/multi_run_stability_report.md` demonstrating perfect deterministic reproducibility
- **Platt calibrator refit** on the v2 class distribution to output calibrated probabilities

### Key Results (v2)

- RF AUC-ROC: `0.5684` | AUC-PR: `0.8047` | ISSR@10: `0.7895` | ISSR@25: `0.8285`
- Gold-standard positive recovery: `15/15` found, `7/15` in top 25% (R10 = 0.9494)
- Gold-standard negative discrimination: `9/10` pushed down (TCR features add value)
- SHAP feature split: 60% binding / 40% TCR-contact features
- H2 Tier A decision: **NOT SUPPORTED** ($R_{10} = 0.9494$, below standard threshold)

### Reproducibility Commands

These are the commands as run for the 2.0.0 release, kept verbatim as a historical record.
They no longer execute as written: `--model-dir` later became a required flag on
`src.train_classifier`, so the two `train_classifier` lines now exit with an argparse error.
The release wrote into `models/`, which today holds published artifacts that the overwrite
guard refuses to replace without `--allow-overwrite`. To re-run this sequence now, pass
`--model-dir models/local` on both `train_classifier` lines and repoint the
`final_validation_report` line's `--model-dir` and `--model-path` at `models/local` to read
back what those two lines just wrote.

```bash
conda env create -f environment.yml
conda activate sestrav
pip install snakemake
mhcflurry-downloads fetch models_class1_presentation
python -m src.train_classifier --data data/immunogenicity_dataset_v3.csv --feature-mode 30 --binding-matrix models/peptide_binding_matrix_v3.csv
python -m src.train_classifier --data data/immunogenicity_dataset_v3.csv --feature-mode 21
python -m pytest tests/ -v
snakemake --snakefile pipeline.smk --cores 4
python -m src.final_validation_report --results-dir results --model-dir models --data data/immunogenicity_dataset_v3.csv --binding-matrix models/peptide_binding_matrix_v3.csv --model-path models/rf_30feature_integrated.joblib --dataset-mode expansion_alpha --dataset-version 2.0.0-alpha
python -m src.release_bundle --output-dir release_artifacts --bundle-name sestrav-v2
```

### Known Environment Notes

- Base Python 3.13 is not compatible with this `mhcflurry` stack. Use the project conda env with Python 3.11.
- `setuptools==80.9.0` is required for `pkg_resources` compatibility with the `mhcflurry` release.
- Model serialization warnings may appear if scikit-learn versions differ from the model training environment (models should be trained fresh each cycle).
- XGBoost SHAP TreeExplainer has compatibility issues with the `shap` library version; RF SHAP (the canonical model) works correctly.

### Canonical Decision Statement

The 30-feature integrated track is selected as canonical because it best balances:
- predictive performance evidence,
- biological defensibility,
- reproducibility readiness, and
- alignment with proposal scope.

The v2 dataset is selected over v1 because:
- Class balance is more honest (3.35:1 vs 5.58:1)
- 63% more negative training examples (231 vs 141)
- Gold-standard negative discrimination (9/10 pushed down) is a novel capability
- TCR features contribute 40% of model explanation power (SHAP)

The 21-feature track remains documented as a legacy comparator.

### Limitation and Claim Boundary (Required)

SESTRAV v2 should be communicated as a reproducible computational prioritization prototype. It should not be described as biologically or clinically validated in this release.

Use:
- `docs/limitations_statement_v1.md`
- `docs/archive/colloquium_evidence_freeze_v2_20260524.md`
- `results/final_validation_report.md`

for standardized non-overclaim language and current supported statements.

---

## Version 1.0.0 (2026-04-01)

### Release Summary

Historical baseline release of SESTRAV using the v1 dataset (928 peptides, 5.58:1 class ratio) with the legacy 21-feature sequence-only comparator track.

### Key Results (v1)

- RF AUC-ROC: `0.820` | AUC-PR: `0.953` | Above-trivial AUC-PR: `+0.105`
