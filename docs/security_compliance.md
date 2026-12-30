# SESTRAV Security & Compliance Posture

This document tracks SESTRAV's posture against the [OpenSSF Best Practices Badge](https://www.bestpractices.dev/projects/13191) (formerly CII Best Practices). SESTRAV has attained the **Passing** level ([project 13191](https://www.bestpractices.dev/projects/13191)) as of version 2.0. **Passing is the intended terminal tier**: Silver and Gold both require multi-person criteria (`bus_factor`, `two_person_review`, `contributors_unassociated`) that a solo-maintained project cannot satisfy, and they are formally declined as of 2026-08-17 (see `BUS_FACTOR.md`). Individual Silver/Gold criteria that SESTRAV does meet are documented below on their own merits.

## 1. Basics
- **Project Description:** SESTRAV is a T-cell epitope immunogenicity prediction pipeline.
- **URL / Repository:** Hosted on GitHub (https://github.com/Gavin-Borges/SESTRAV).
- **License:** Open Source (specified in repo).

## 2. Change Control
- **Version Control:** Git/GitHub is strictly utilized.
- **Release Tracking:** Releases are tagged with semantic versions (e.g., `v2.0.2`) and published as GitHub Releases whose wheel and sdist carry build-provenance attestations (for v2.0.2 and v2.0.3 these are held in GitHub's attestation store, not attached as release assets).
- **Review:** All pull requests to `main` require a successful GitHub Actions CI check before merging.

## 3. Reporting
- **Vulnerability Reporting:** Described in `SECURITY.md`. Issues can be reported confidentially; the sole maintainer commits to the response SLA stated there (acknowledgement within 3-5 business days, initial assessment within 10 business days).
- **Bug Tracking:** GitHub Issues is used as the primary issue tracker.

## 4. Quality
- **Automated Testing:** 
  - More than 1,200 pytest test cases (`tests/`) validate core logic, schema conformity, and feature store deterministic behavior. No exact count is published here; reproduce the current number from a checkout with `pytest --collect-only -q`. (Corrected 2026-08-08: this line read "200+", which understated the suite by roughly 9x and contradicted the 1,200 floor stated in `docs/claims_register.md` and `docs/openssf_best_practices_readiness.md`.)
  - Test suite executes cleanly with no critical failures.
- **CI/CD Integration:** Tests are executed via `.github/workflows/ci.yml` on every pull request.
- **Statement coverage (OpenSSF Silver `test_statement_coverage80`):** Coverage is
  measured on two scopes; only the library scope is gated in CI:
  - *Library scope* - the importable library surface (`src`/`functions` modules
    with no `__main__` CLI entry point), measured via `.coveragerc.library` and
    gated at `fail_under=95`. Currently 98.91% combined (~99% statement /
    ~98% branch; measured 2026-06-22), clearing the OpenSSF Gold targets
    (>=90% statement, >=80% branch).
    The omit list is generated mechanically from the presence of a `__main__`
    guard (`tools/check_library_coverage.py --check` enforces it stays in sync),
    so the scope is objective rather than hand-picked.
  - *Whole-repo floor* - a regression floor across the entire tree
    (`pyproject.toml`), gated at `fail_under=35`, currently **49.36%** (branch-inclusive,
    re-measured 2026-08-16 at `a336360`) - comfortably above the floor. Supersedes both
    the 47.88% (2026-08-08) and the 49.71% (2026-08-15) readings, and before those the
    34.37% / "a hair under the floor" (measured 2026-06-22). The figure drifts with
    ordinary development, so re-measure rather than restate it.
    Executable research/pipeline
    scripts (those with `__main__`) are validated by integration tests and the CI
    data/benchmark gates rather than by unit statement coverage.
- **Strict Data Typing:** Pydantic is utilized via `SestravConfig` to enforce configuration schema, preventing runtime type coercion errors and hardcoded path injection.

## 5. Security
- **Secure Architecture:** 
  - Avoidance of `eval()`/`exec()` and unsafe `shell=True` subprocesses.
  - Transitioned from unsafe file loading (`json.loads(open(path).read())`) to context-managed explicit IO logic.
  - Safe model unpickling via `ModelRegistry` validating expected features.
- **Dependency Management:** Dependencies are rigorously pinned with `--require-hashes` to prevent supply chain injection. Manifests that have a `.in` source are compiled by `tools/update_dependencies.py`, which wraps `uv pip compile --generate-hashes`, and each of those records its exact argv in its own header. The hand-maintained hash locks in `CONTRIBUTING.md`'s tier 4 have no `.in` source, are curated with `pip download` + `pip hash`, and `tools/update_dependencies.py` states that they are deliberately not managed by it. (Corrected 2026-09-20: this read "using `pip-compile`", accurate when written on 2026-06-13. Re-corrected the same day: a first replacement claimed ALL hash-pinned manifests are tool-compiled with a recorded argv, which tier 4 refutes, and dated the move to uv to a single day. The move was staggered per manifest between 2026-07-28 and 2026-08-22.)
- **Static Analysis (SAST):** CodeQL, Bandit, and Semgrep are integrated into GitHub actions.

## 6. Analysis
- **Dynamic Analysis / Fuzzing:** Hypothesis property-based fuzz testing is integrated in CI via `.github/workflows/fuzzing.yml`. Tests in `tests/test_fuzz.py` exercise `compute_features` and `get_tcr_positions` under adversarial and edge-case amino acid inputs. Standard runs use 200 examples per push; weekly scheduled runs use 1000 examples. The Hypothesis database is persisted as an artifact to retain failure examples across runs.
- **Pipeline Data Integrity:** `freeze_mode` constraints enforce data immutability during reproducibility benchmarking - this is a correctness guard, not a security control.
- **Hygiene:** 0 High-severity issues in the core Python codebase (verified by Bandit 2026-06-18, session 5 Day 4 audit - see section 7).

## 7. Day 4 Security Audit (2026-06-18)

### Bandit (`bandit -r . -ll`)

| Severity | Count | Disposition |
|----------|-------|-------------|
| High     | 0     | - |
| Medium   | 5     | All B614 (PyTorch load/save); all false positives in context - see table |
| Low      | 1184  | Not actionable at `-ll` threshold; dominated by assert-use and subprocess patterns in test harness |

**Medium findings detail (all B614 - CWE-502):**

| Location | Context | Disposition |
|----------|---------|-------------|
| `scripts/resave_checkpoint.py:61` (2026-06-18 scan; now line 63) | `torch.save(ckpt, path)` - internal maintenance script saving trusted model state | Acceptable: script not exposed to user input; data is internally generated. **Reproducibility caveat (2026-08-11): this file is gitignored** (`.gitignore:366`, "Legacy pipeline configs and checkpoint utilities"), so it is absent from a fresh clone and a reader cannot reproduce these two findings without the local working tree. |
| `scripts/resave_checkpoint.py:355` (2026-06-18 scan; now line 357) | `torch.save(new_ckpt, output_path)` - same script | Same rationale, and the same gitignored-reproducibility caveat as the row above. |
| `tests/test_graph_builder.py:48` (2026-06-18 scan; now line 67) | `torch.save(dist, tmp_path / name)` - test fixture writing a known tensor; the name is now built by `structural_cache_filename` | `# nosec B614` added 2026-06-18 |
| `tests/test_graph_builder.py:80` (2026-09-04; now line 90) | `torch.save(` - second test fixture, added with the allele-keyed structural cache, writing a known tensor. It now writes the LEGACY `PEP_dist.pt` name on purpose, so the test fails if the reader ever accepts a peptide-only key again | `# nosec B614` added 2026-09-04 |
| `tests/test_graph_builder.py`, in `test_build_spatial_adj_is_allele_specific`, `test_report_structural_cache_coverage_counts_partial_hits` and `test_report_structural_cache_coverage_is_quiet_prefix_on_full_hit` (2026-09-04) | `torch.save(` - three further fixtures, each writing a known tensor. Cited by test name rather than line number on purpose: the two rows above have been re-anchored twice already, and the symbol does not move | `# nosec B614` added 2026-09-04 |
| `tests/test_sestrav_evaluator_extended.py`, in `test_load_torch_checkpoint_success` (2026-06-18 scan) | `torch.save(state, chk)` - test fixture writing known state dict. Re-anchored by test name 2026-09-15, for the reason the row above already gives: the line pin had drifted a third time, and the symbol does not move | `# nosec B614` added 2026-06-18 |
| `tests/test_sestrav_evaluator_extended.py`, in `test_load_torch_checkpoint_raises_on_weights_only_failure` (2026-06-18 scan) | `torch.save(state, chk)` - second test fixture in same file. Re-anchored by test name 2026-09-15 | `# nosec B614` added 2026-06-18 |

**Action:** The two `scripts/resave_checkpoint.py` findings are accepted as tolerable operational risk (`torch.save` is necessary for checkpoint maintenance; the file is not reachable from user-facing CLI paths). **Corrected 2026-08-11:** this paragraph previously said "No `# nosec` added there to preserve visibility". That is false - both call sites carry `# nosec B614` (now at lines 63 and 357). The document will be updated if the threat model changes.

### Semgrep (`semgrep scan --config p/python`)

Run 2026-06-18 (Day 5) with semgrep 1.167.0. **2 findings, both false positives in research-only scripts.**

| Location | Rule | Finding | Disposition |
|----------|------|---------|-------------|
| `scripts/run_predig_wrapper.py`, the `subprocess.run(cmd, check=True)` call inside the Docker-invocation `try` block | `dangerous-subprocess-use-tainted-env-args` | `subprocess.run(cmd, check=True)` where `cmd` is a Docker invocation list | **False positive.** `cmd` is a Python list (no `shell=True`); list-form subprocess is not shell-injectable. This is a Docker wrapper script for PredIG, not reachable from user-facing endpoints. |
| `scripts/run_prime_wrapper.py`, the `subprocess.run(cmd, check=True)` call inside the PRIME/WSL `try` block | `dangerous-subprocess-use-tainted-env-args` | `subprocess.run(cmd, check=True)` where `cmd` wraps the PRIME/WSL binary | **False positive.** Same rationale - list-form subprocess, paths are internally constructed, not from untrusted user input. |

*Both rows were de-line-numbered 2026-08-17. They previously carried `:NNN` pins that had already drifted once (recorded in-cell as "2026-06-18 scan; now line NNN") and drifted again on the very next edit to these files, which is the failure mode `CLAUDE.md` bans `file.py:NNN` citations in tracked docs to prevent.*

**Action, corrected 2026-08-17.** This entry previously read "No code changes required", and the disposition above (false positive, list-form subprocess) still stands on the merits. **But the suppressions that were supposed to record that disposition in the code were inert, so both findings resurfaced on every scan for the entire period this document described them as dispositioned.** Two independent defects: the `# nosemgrep` sat on a preceding line with another comment between it and the statement (semgrep honours only the finding's own line or the one immediately before), and it named the rule *path*
`python.lang.security.audit.dangerous-subprocess-use-tainted-env-args` rather than the real id, which repeats the final component. Fixing the placement alone still left the finding, which is how the second defect was found. Both now carry a bare inline `# nosemgrep`, matching `scripts/run_predig_batched.py`, which suppresses the same rule and was the working control this was verified against. Verified in both directions: removing the suppression reproduces the finding, restoring it clears it; repo-wide `semgrep scan --config p/python` is now 0 findings, exit 0. Both scripts remain researcher-only external-tool wrappers outside the installed package surface (`sestrav[pipeline]`). If either ever accepts direct user command-line input, `shlex.quote()` should be applied at that point.

**Known consequence of that repair, recorded rather than worked around.** The repair raised 2 new
code-scanning alerts (#77, #78) against the pull request that carried it. **Corrected 2026-08-17:**
this paragraph previously blamed an "external Semgrep OSS GitHub App" that "does not honour
`nosemgrep`" and "scans only lines changed by a pull request". All three halves were wrong, and the
real mechanism was read off the uploaded SARIF rather than inferred:

1. `semgrep` **does** honour the inline `# nosemgrep`. The CI step's own verdict is
   `Ran 154 rules on 166 files: 0 findings.` / `Findings: 0 (0 blocking)`.
2. It nevertheless still **emits** every suppressed finding into `semgrep.sarif`, tagged
   `"suppressions": [{"state": "accepted"}]` with no `kind` field. GitHub code scanning does not act
   on that tag, so all 3 call sites are ingested as alerts from a step that reported none. The stored
   analysis records `results_count: 3`.
3. What kept the Security tab clean was therefore never the inline markers - it was three manual
   dismissals (`false positive`, 2026-06-14). GitHub carries a dismissal forward only while the
   result's `partialFingerprints.primaryLocationLineHash` is stable, and that hash is computed from
   the finding's own line forward.
4. Appending ` # nosemgrep` to the two `subprocess.run(...)` statement lines changed that hash for
   exactly the two files the repair touched, so their dismissals stopped matching and the findings
   resurfaced as new alerts. `run_predig_batched.py` was not edited, its hash is unchanged, and its
   dismissal still applies - which is why 3 SARIF results produce 2 alerts and not 3.

**It is not an external app and it is not diff-scoped.** The alerts come from this repository's own
`.github/workflows/security.yml` `semgrep` job uploading SARIF through
`github/codeql-action/upload-sarif`; `Semgrep OSS` is simply semgrep's own SARIF tool name, and the
`github-advanced-security` app only posts the resulting check run. The scan covers the whole tree;
only the check's *verdict* is scoped to lines the pull request changed.

**The trade is deliberate and it is not symmetrical.** Before the repair,
`semgrep scan --config p/python` reported these 2 findings on *every* local and CI run while this
document described them as dispositioned; a scanner that always reports the same two false positives
trains a reader to skip its output, which is how a real third finding would be missed. After the
repair the repo-scoped scan is 0 findings, so anything new is visible.

**The alerts were advisory while they stood:** `Semgrep OSS` is not among the required status checks
on `Protect Main Branch` (`test (3.13)`, `Require human review`, `check_dco`,
`Cited commits resolve`, `Cited lines still hold their content`), and that ruleset's code-scanning
rule names `CodeQL` only, so they never gated a merge. (List re-read from the live ruleset API
2026-08-24; the fifth check was added 2026-08-22 and this enumeration was one short until then.)

> *Enumeration superseded 2026-09-13, kept as the 2026-08-24 reading rather than rewritten.* The
> ruleset now requires **seven** checks, adding `Bandit Security Scan` and `CodeQL Static Analysis`.
> The load-bearing claim of the paragraph above is unaffected and still holds: `Semgrep OSS` is
> still not a required check, so the alerts discussed here still never gated a merge. Only the
> parenthetical enumeration has gone stale. `SECURITY.md` carries the current list and the command
> to re-measure it. (Re-read 2026-12-30: the ruleset has required nineteen checks since 2026-12-28,
> and `Semgrep OSS` is still not one of them.)

**Fixed at the root 2026-08-17 rather than dismissed.** `security.yml` now carries a
`Drop nosemgrep-suppressed results from the SARIF` step between the scan and the upload, which
removes results carrying a `suppressions` tag so the uploaded SARIF states what the scanner
actually concluded. Verified against the real uploaded artifact: 3 results in, 0 out, matching the
step's own verdict at the time, `Ran 154 rules on 164 files: 0 findings` (166 files as of
`529c5bc`, 2026-09-13 - the tracked-file count moves independently of this fix). Only explicitly
suppressed findings are
removed - an unsuppressed finding still reaches the Security tab, so the "anything new is visible"
property above is preserved. This retires the per-alert dismissal ritual: #77 and #78 close as
`fixed` on the next run of the workflow, and a future edit to a suppressed line no longer resurrects
an alert by changing its fingerprint. The earlier plan recorded here - dismiss both by hand in the
Security tab - is superseded and needs no owner action.

### pip-audit (`pip-audit -r environments/requirements.lock`)

Run 2026-06-18 (Day 5) with pip-audit 2.10.1. **4 packages flagged; 3 are transitive dependencies of mhcflurry/research tools, 1 is the pre-documented torch CVE.**

| Package | Version | Vulnerability | Fix | Disposition |
|---------|---------|--------------|-----|-------------|
| `aiohttp` | 3.13.5 | CVE-2026-54273 through CVE-2026-54280, CVE-2026-50269 (9 CVEs) | >=3.14.1 | **RESOLVED 2026-08-05** (disposition at the time of this run was "tolerable risk - transitive dependency": `aiohttp` is pulled in by `mhcflurry` as an HTTP client for model download, and SESTRAV's inference pipeline makes no network calls at prediction time, with the stated intent to "upgrade when mhcflurry releases a compatible version"). `environments/requirements.lock` now pins `aiohttp==3.14.3`, which satisfies the `>=3.14.1` fix. |
| `cryptography` | 46.0.7 | GHSA-537c-gmf6-5ccf | >=48.0.1 | **RESOLVED 2026-08-05** (disposition at the time of this run was "tolerable risk - transitive dependency" of `mhcflurry`/`paramiko`). A `cryptography>=48.0.1` floor was subsequently added to `environments/requirements-lock.in`, and raised to `>=50.0.0` on 2026-08-05 to close GHSA-g6cj-pr64-35w5 / CVE-2026-69247 (PKCS#7 `EnvelopedData` Bleichenbacher oracle, affects `>=44.0.0,<50.0.0`). The vulnerable code path is unreachable from SESTRAV regardless: the package is never imported by tracked source, and there are zero PKCS#7 / `EnvelopedData` / S-MIME call sites repo-wide. **The floor has since been deleted:** nothing in the closure of `requirements.in` + `requirements-ci.in` requires `cryptography`, so the floor itself was what installed it, and it is no longer in `environments/requirements.lock`. |
| `pyjwt` | 2.12.0 | PYSEC-2026-175-179 | >=2.13.0 | **RESOLVED 2026-08-05** (disposition at the time of this run was "tolerable risk - transitive dependency", pulled in by semgrep/mcp tooling; not a SESTRAV runtime dependency, and SESTRAV does not issue or verify JWTs). `environments/requirements.lock` pinned `pyjwt==2.13.0` in response, which satisfied the `>=2.13.0` fix. **Superseded 2026-09-29:** CVE-2026-102274 / GHSA-w6j9-cwv2-h6wq (published 2026-09-29) affects `>=2.9.0,<=2.13.0`, so that pin became vulnerable in turn; the lock then pinned `pyjwt==2.14.0` under a `requirements-lock.in` floor of `>=2.14.0`. GHSA-42vr-xj54-vc7v / CVE-2026-101918 then covered 2.14.0 as well (fixed in 2.15.0). **Now resolved by removal:** as this row's first sentence says, pyjwt is not a SESTRAV runtime dependency, so the floor was what installed it; the floor has been deleted and pyjwt is no longer in `environments/requirements.lock`. Not accepted, so this needs no Risk-Acceptance entry. |
| `torch` | 2.11.0 | CVE-2025-3000 (CVSS 5.3) | >=2.13.0 | **RESOLVED 2026-08-05** (disposition at the time of this run was "pre-documented tolerable risk", on the grounds that no upstream patch existed and `torch.jit.script` is not exposed to untrusted input; local-only AV, EPSS 0.08%). PyTorch published 2.13.0, the first patched release, on 2026-07-08. SESTRAV upgraded to `torch==2.13.0` across `requirements.in`, `requirements.txt`, `environments/requirements.lock` and `environments/requirements-ci-torch-cpu.txt`, and floored `torch>=2.13.0` in `pyproject.toml` so non-lockfile consumers cannot resolve into the affected range (`<= 2.12.1`). The unreachability argument still holds and is why the exposure was never urgent, but it is no longer the remediation. |

**Summary (as of 2026-08-05): all four findings from this run are now RESOLVED** - every one is pinned at or above its fix version in `environments/requirements.lock` (`cryptography` and `pyjwt` have since been removed from that lock altogether; see their rows). At the time of the run there were 0 actionable CVEs in SESTRAV's own code; three of the four findings were transitive dependencies of third-party ML tooling with no exposure surface in the deployed package, and the fourth (`torch`) is a direct runtime dependency whose vulnerable code path (`torch.jit.script`) SESTRAV never invokes.

## Future Upgrades
Automated dependency updates are in place via Dependabot (`.github/dependabot.yml`)
alongside the Dependency-review Action and OSSF Scorecard. Each tagged release's
wheel and sdist now carry a Sigstore build-provenance attestation produced by the
`release.yml` workflow (v2.0.2 onward; verify with `gh attestation verify`).
Neither OpenSSF measure that bears on release signing records it as met, and they
are two different measures, not two readings of one. The Best
Practices badge's `signed_releases` is a Silver-level criterion (the project's
badge level is Passing), and the badge form leaves it unanswered: read
2026-10-01, the project JSON (<https://www.bestpractices.dev/projects/13191.json>)
gives `"signed_releases_status":"?"`, last updated 2026-06-16. OpenSSF
Scorecard's separate Signed-Releases check matches release asset NAMES against
signature and provenance suffixes such as `.intoto.jsonl`. It scored 0 on
2026-08-26 (dated record in `CHANGELOG.md`) and 0 again in the result of the
2026-10-01 `scorecard.yml` run on `153d2b06`, because v2.0.2 and v2.0.3 keep
their attestations in GitHub's attestation store rather than as release assets.
Since `da905e32` (2026-08-26) the workflow also uploads the attestation as a
`sestrav-<version>.intoto.jsonl` release asset, but no release has been cut
under it yet. Remaining
planned work: publish the package to PyPI, and clear `version_tags_signed`
(a SUGGESTED criterion). Note what that now requires: the tags are already being
signed - v2.0.3 carries an SSH signature - but GitHub reports it `unknown_key`
because the key that signed it is not the SSH signing key registered on the
account, so the criterion is unsatisfied despite the signing. A signing key IS
registered, and GitHub reports commits signed with it as verified; the
outstanding step is to sign the next tag with that registered key (expected to
verify, not yet measured on a tag). See `ROADMAP.md` for the declined-tier position
on the multi-person Silver/Gold criteria, and the coverage ratchet.
