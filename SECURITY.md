# Security Policy

## Overview

SESTRAV is a solo-maintained, academic research project developed at the University
of Rhode Island. There is one active maintainer. Please keep this in mind when
setting expectations around response timelines.

## Supported Versions

Only the latest major release of SESTRAV is actively supported with security updates.

| Version | Supported          |
| ------- | ------------------ |
| 2.0.x   | :white_check_mark: |
| < 2.0   | :x:                |

## Reporting a Vulnerability

**Please do NOT open a public GitHub Issue for security vulnerabilities.**
Public disclosure before a fix is available puts all users at risk.

### Preferred: Private Email Report

Send a confidential report to the maintainer directly:

**Email:** `gavinmborges1104@gmail.com`

Please include the following in your report:

- **Summary:** A clear description of the vulnerability and its potential impact.
- **Reproduction steps:** Step-by-step instructions to reproduce the issue,
  including any sample inputs, scripts, or configuration needed.
- **Environment:** Python version, OS, relevant package versions.
- **Proposed fix (optional):** Any remediation ideas or patches you have.

### Alternative: GitHub Private Vulnerability Reporting

GitHub's built-in private reporting is also available:

1. Navigate to the [SESTRAV Security tab](https://github.com/Gavin-Borges/SESTRAV/security).
2. Click **"Report a vulnerability"**.
3. Fill in the advisory form. The report is private: it goes to the repository's
   maintainers rather than to a public issue, and GitHub adds you to it as a
   collaborator. GitHub does not describe it as encrypted end to end.

## Response Commitment

As a solo-maintained project, the maintainer commits to:

- **Acknowledge** receipt of your report within **3-5 business days**.
- **Provide an initial assessment** (severity, scope, reproducibility) within
  **10 business days** of acknowledgement.
- **Coordinate a fix and disclosure timeline** with you collaboratively.
- **Credit reporters** in the release notes (unless you prefer anonymity).

## Thank You

Responsible disclosure helps keep SESTRAV and its users safe.
Thank you for taking the time to report vulnerabilities privately.

## Maintainership & Continuity

SESTRAV is led by a single active maintainer; the v1 collaborators credited in
`CONTRIBUTORS.md` are no longer active. **There is no backup maintainer and no
succession arrangement**, and none is planned - `GOVERNANCE.md` and `BUS_FACTOR.md`
record that honest status rather than a continuity plan.

The project therefore **cannot** survive the loss of the maintainer as a *maintained*
project. What it does have is weaker but real: the source, full history and build
procedure are public and MIT-licensed, so a third party may fork and continue the work
independently. If you are assessing whether a security report will be actioned in the
maintainer's absence, assume it will not be.

### Account Security
All accounts with write access to this repository **MUST have Two-Factor
Authentication (2FA)** enabled on GitHub. In practice that is one account, the sole
maintainer's.

## Release Integrity & Verification

Release artifacts are distributed via GitHub Releases over HTTPS with a
**SHA-256 checksum manifest**, `SHA256SUMS.txt`, written by the "Generate SHA-256
checksum manifest" step of `.github/workflows/release.yml`, which lets consumers
verify **integrity**:

```bash
sha256sum -c SHA256SUMS.txt   # run in the directory holding the files it lists
```

What it lists depends on the release. For the two shipped releases, v2.0.2 and
v2.0.3, it lists the wheel and the sdist, which with `SHA256SUMS.txt` itself are
their only uploaded assets (GitHub's auto-generated source archives are covered by
neither the checksums nor the attestation). The current workflow, which no tag has
run yet, writes it over `dist/` (the sdist, the wheel and the `.intoto.jsonl`
attestation bundle) and also uploads a results-bundle ZIP and its
`*.manifest.json`, neither of which `SHA256SUMS.txt` lists. That JSON manifest is
written by `src/release_bundle.py` and records the SHA-256 of each `results/` file
packed into the ZIP; it is not in `sha256sum` format, so `sha256sum -c` cannot
check it. The ZIP is covered by the provenance attestation below; the JSON
manifest is covered only through the copy packed inside the ZIP. **`SHA256SUMS.txt`
itself carries no attestation**, so the attestation below does not cover every
uploaded asset: `gh attestation verify` on it returns HTTP 404 for its digest,
while the wheel and the sdist each resolve one (read 2026-10-02, v2.0.3).

Release **authenticity** (signing) is automated by
[`.github/workflows/release.yml`](.github/workflows/release.yml): pushing a version
tag builds the distribution and produces a **keyless SLSA build-provenance
attestation** (Sigstore, via GitHub OIDC - no maintainer-managed keys). From the
release at which signing is introduced onward:

- **Tags**: v2.0.3 IS signed with an SSH key and carries a signature block;
  v2.0.2 and earlier are annotated but unsigned. `version_tags_signed` is
  nevertheless still Unmet, for a different reason than "no signed tag exists":
  GitHub reports v2.0.3 as unverified with reason `unknown_key`, because the SSH
  key that signed it is not the signing key registered on the account. A signing
  key IS registered, and GitHub reports commits signed with it as verified, so the
  next tag should be signed with that registered key. No tag has been signed with
  it yet, so a verified tag is expected, not measured. See `docs/releasing.md`.
- **Artifacts** carry a Sigstore provenance attestation, verifiable with:

  ```bash
  gh attestation verify sestrav-<version>-py3-none-any.whl --repo Gavin-Borges/SESTRAV --signer-workflow Gavin-Borges/SESTRAV/.github/workflows/release.yml --source-ref refs/tags/v<version>
  ```

  `--repo` alone accepts an attestation signed by any workflow in the repository, at
  any ref. `--signer-workflow` and `--source-ref` require it to come from `release.yml`
  running on that version's tag. Checked 2026-10-19 on the v2.0.2 and v2.0.3 wheels and
  the v2.0.3 sdist: each verifies, and naming another workflow or another tag fails.

The full release procedure is documented in [`docs/releasing.md`](docs/releasing.md).

> Maintainer note: artifact attestation is keyless, so there is no artifact-signing
> key to record. When tag signing is introduced, note the first signed version here
> and record the signing identity per `BUS_FACTOR.md`.

---

## Personally Identifiable Information (PII) & Patient Health Data (PHI)

SESTRAV is designed as a standalone, offline bioinformatics pipeline. 

- **Data Privacy by Design**: All scoring and feature extraction processes execute strictly on the local machine or host environment. SESTRAV does not transmit, upload, or collect any sequence data, user parameters, or predictive outputs.
- **No PII/PHI Requirement**: The pipeline accepts standard FASTA, CSV, and YAML configurations. It does not require, accept, or process personally identifiable information (PII) or protected health information (PHI). Users are cautioned against introducing patient metadata or identifying fields into sequence inputs.
- **Credential Safety**: The pipeline does not connect to external patient databases and has no credential store or public telemetry APIs.

---

## Vulnerability Triage & Remediation Policy

How findings from Dependabot, code scanning, and the CI security workflows are
prioritized and acted on. The policy is deliberately **two-tiered**, but "blocking"
here means one specific, verifiable thing: gating the merge button via the
`Protect Main Branch` ruleset (id `16846770`) - its **nineteen** required status checks
plus its code-scanning rule, which names `CodeQL`. A tool that is not on either of those
two lists cannot block a merge, even if it fails its own CI job red. The nineteen, read
from the live ruleset on 2026-12-30 (UTC) and last changed on 2026-12-28:

- tests, typing and style: `test (3.13)`, `compat (3.11)`, `compat (3.12)`, `lint`,
  `verify-benchmark (3.13)`
- security: `Bandit Security Scan`, `CodeQL Static Analysis`, `Custom Secret Pattern Scan`,
  `Semgrep Custom Rules (blocking)`, `Check for Paths and Credentials`,
  `dependency-review`, `Locked packages are Dependabot-visible`
- review and provenance: `Require human review`, `check_dco`
- documentation and data: `Cited commits resolve`, `Cited lines still hold their content`,
  `Recorded digests reproduce from Git`, `Published values keep their qualifiers`,
  `Institution names are allowlisted`

The ruleset's bypass list is empty, so while it stands no account can merge past a red
required check. A second ruleset, `main-updates-pr-only` (id `30739730`, created 2026-12-28), refuses every
update of `main`, and lets the repository admin role past it for pull requests only. The
maintainer therefore ticks GitHub's bypass box to merge any pull request: that box lifts
the second ruleset and not the first.

**One of the nineteen is satisfied automatically for the maintainer, and this list
alone would not tell you.** `Require human review` is a genuine required context, but
`.github/workflows/pr-review-check.yml` returns success without any review when the
pull request author is the repository owner, and the ruleset's
`required_approving_review_count` is **0**, so nothing else supplies one. Its
`require_code_owner_review` is `false` (re-read 2026-12-30), so `.github/CODEOWNERS`
does not either.

This is a **declared accommodation, not a hole**, and the workflow says so in its own
header: it enforces review for EXTERNAL contributors only, and records that it "does
NOT establish independent review for owner-authored changes, which are the large
majority of merges. SESTRAV is solo-maintained; the required CI checks, not a second
reviewer, are the real gate on those changes." `BUS_FACTOR.md` and
`docs/security_compliance.md` record the same position - OpenSSF Silver and Gold are
formally declined on `bus_factor` / `two_person_review` grounds as of 2026-08-17.
Noted here because a reader of the enumeration above, without this paragraph, would
conclude owner merges are human-reviewed. They are CI-reviewed.

**It is satisfied automatically for one dependency bot as well.** The same workflow
returns success, again before reading any review, when the pull request author's login
is exactly the one entry in its `TRUSTED_BOTS` list, `dependabot[bot]`. Its own comment
rests that bypass on the CI suite enforcing correctness, so a Dependabot pull request,
like an owner one, is CI-reviewed rather than human-reviewed. Until 2026-10-09 the list
also named Renovate's bot login, an author that has never opened a pull request here;
that entry was removed. For every
other author the check counts only each reviewer's latest non-comment review, and
passes only on an `APPROVED` one from an account whose `author_association` is `OWNER`,
`MEMBER` or `COLLABORATOR` and which is not the pull request author. A second required
check has a wider exemption: `.github/workflows/dco.yml` exits 0 before checking any
sign-off when the author's login ends in `[bot]`, so `check_dco` passes for any bot
account, not only Dependabot.

**Corrected 2026-09-13.** The opening paragraph of this section read "its five required
status checks" and enumerated five, omitting `Bandit Security Scan` and
`CodeQL Static Analysis`. That understated enforcement, and it contradicted this
document's own CI gate map below, which was corrected on 2026-09-12 to record Bandit as
blocking. Both statements were true of different dates and neither said so. **Do not
quote this enumeration as current** - the count has already changed at least three times
(five as of 2026-08-24, seven as of 2026-09-13, nineteen as of 2026-12-28). Re-measure
instead:

```bash
gh api repos/Gavin-Borges/SESTRAV/rulesets/16846770 \
  --jq '[.rules[] | select(.type=="required_status_checks")
         | .parameters.required_status_checks[].context] | sort'
```

Note the classic branch-protection API is a confident false negative here:
`gh api .../branches/main/protection` returns 404 "Branch not protected", because
this repository uses a ruleset rather than legacy branch protection.

### Severity -> action (target SLA)

| Severity | Action | Target SLA | Gate |
| -------- | ------ | ---------- | ---- |
| Critical | Patch or documented mitigation before the next merge to `main` | 48 hours | **Blocking** |
| High     | Patch or mitigation within the current release cycle | 7 days | **Blocking** |
| Medium   | Scheduled fix; risk-acceptable with written justification | 30 days | Advisory |
| Low      | Best-effort; batched with routine dependency updates | Next cycle | Advisory |

Timelines follow the solo-maintainer cadence described under **Response Commitment** above.
The Severity column states intent; the CI gate map below states what is
mechanically enforced today, and the two are not yet the same for every row.

### CI gate map

Every job in `security.yml`, `dependency-review.yml`, `pii_scan.yml`,
`dependency-lockfile-check.yml`, `lock_manifest_coverage.yml`, `scorecard.yml`,
`dismissal_justifications_advisory.yml` and `advisory_watch.yml` has a row below, named by its check context
(the job's `name:`, or its job id when it has none), followed by the two repository-level GitHub features that raise security
alerts. A row is **Required** only when its context is one of ruleset 16846770's
required status checks listed above, or when the ruleset's code-scanning rule names
its tool; every other row is advisory. Of the nineteen required contexts, the seven
listed under "security" above come from these eight workflows.
`tests/test_security_gate_map_covers_security_jobs.py` fails if a job in those eight
workflows has no row here.

| Check context (workflow, job id) | What it checks | Tier |
| -------------------------------- | -------------- | ---- |
| `Bandit Security Scan` (`security.yml`, `bandit`) | Python SAST, `-ll`: MEDIUM+ severity | **Required** - that exact context is among ruleset 16846770's required status checks, so a MEDIUM+ finding fails the job AND holds the merge button. Corrected 2026-09-12: this row read "Advisory - ... is not a required status check, so it does not gate the merge button", which the ruleset refutes; the error understated enforcement. **Gap recorded 2026-12-02, since closed:** a `.bandit` file added by a pull request could narrow the tests this job ran until the step began passing `--ini /dev/null`; see the Register entry on the required Bandit check, now marked resolved |
| `Custom Secret Pattern Scan` (`security.yml`, `secret-pattern-scan`) | `scripts/check_secrets.py`, whose comments define the patterns exactly: an `=` or `:` assignment to a name carrying a credential-class keyword (`api_key`, `token`, `secret`, `password`, `passwd`, `pwd`, `credential` or `credentials`, `auth`, `private_key`) after any prefix and before only `_`- or `-`-separated suffixes, so `accessToken`, `dbpassword` and `AWS_SECRET_ACCESS_KEY` all qualify; the value must be quoted, except in `.yml`, `.yaml`, `.sh`, `.md`, `.txt`, `.cfg`, `.ini`, `.def`, `.qmd` and `Dockerfile*` files, dotenv files (`.env` and every `.env.<variant>`) and extensionless hooks under `scripts/hooks/`, where an unquoted value counts too, and in a file named `Makefile`, where an unquoted value counts only after one of Make's assignment operators (`=`, `:=`, `::=`, `?=`, `+=`, `!=`). **Corrected 2026-10-08:** this row said `.env`, `.cfg` and `.ini` sat in that bare-value list but were never opened, so tracked `pytest.ini` was not scanned. That stopped being true at `89112f3f`, which added all three to the separate suffix set that decides what is opened at all; `1c244738` then made every `.env.<variant>` name scannable, and `c59dab44` added `.def` and `.qmd` to the bare-value list. Measured 2026-10-08 by calling the script's own helpers: an unquoted high-entropy assignment in `.env`, `.env.production`, `app.cfg`, `setup.cfg` and `pytest.ini` is flagged by `scan_file` and reached by a tree walk, tracked `pytest.ini` is among the files a scan of this repository opens, and a `.toml` is opened but read for quoted values only. Beside that base pattern the script carries further shapes (type annotations, string prefixes, `os.getenv` defaults, Bearer headers, URL query strings and URL-embedded credentials among them), each described in its comments. A value one of those patterns captures is flagged when it has no whitespace, is longer than 8 characters and has Shannon entropy above 3.0; a known vendor token format (a PEM private-key header and GitHub, Slack and AWS key prefixes among them) is flagged on sight, whatever name it is assigned to. A file it cannot read, or a scan over fewer than 10 files, also fails | **Required** since 2026-12-28 (advisory before that) - a finding fails the job and holds the merge button. `scripts/hooks/pre-push` runs the same script locally. Added 2026-09-23: until then this job had no row in the map |
| `CodeQL Static Analysis` (`security.yml`, `codeql`) | Deep SAST, `security-extended` query suite -> Security > Code scanning | **Required, twice** - the context is a required status check, and the ruleset's code-scanning rule names the `CodeQL` tool (`security_alerts_threshold: all`, `alerts_threshold: errors_and_warnings`) |
| `Semgrep Custom Rules (blocking)` (`security.yml`, `semgrep-custom`, `semgrep-rules/`) | SESTRAV's own seven rules: the three ERROR rules in `sestrav-custom.yml` (unsafe `pickle.load`, raw `joblib.load` bypassing `load_verified_joblib`, `subprocess(..., shell=True)`) and the four recurring-defect rules in `sestrav-recurring.yml` | **Required** since 2026-12-28 - no `continue-on-error`, so any finding fails the job and holds the merge button. Until then it failed its own run without gating a merge |
| `Semgrep Security Scan (advisory)` (`security.yml`, `semgrep`) | Registry `p/python` ruleset plus `semgrep-rules/` -> Security > Code scanning | Advisory - the scan step is `continue-on-error`, so a finding leaves this job green. It still surfaces in two places: as a code-scanning alert, and, on a pull request, in the `Semgrep OSS` check run from the `github-advanced-security` app, which a finding can turn red, as PR #418's did. That check run is not required, but it shares one check suite with the `CodeQL` check run, so a red run makes the suite conclude `failure`, and OpenSSF Scorecard's SAST check, which reads check suites rather than runs, then counts the commit as not SAST-scanned; the `semgrep-custom` job's comments in `security.yml` record this cost (code-scanning alert #87). The job does go red on a TOOLING failure: a missing or unparseable SARIF, or one carrying 0 rules, fails its assertion step, so a scan that never ran cannot upload a zero-result analysis |
| `pip-audit Dependency Scan (advisory)` (`security.yml`, `pip-audit`; push to `main`, pull request, weekly) | CVEs in the installed `environments/requirements.lock` set, and in every tracked hash-pinned lock (`tools/audit_all_locks.py`), both audited against the OSV feed (`-s osv`) -> step log; plus a run-summary digest of the installed set from pip-audit's default PyPI feed | Advisory - the audit step itself is `continue-on-error`, but the `tools/check_lockfile_advisories.py` step after it is not, so an advisory against a package pinned in `environments/requirements.lock` fails the job red unless `environments/accepted_advisories.toml` accepts that exact (advisory, package) PAIR for that lock - `load_acceptances` keys on both, and an entry covers only the lock its optional `lock` field names, `environments/requirements.lock` when it names none - so an ID accepted for one package still fails when the same ID surfaces on a different pinned package, as does a tooling failure. Findings on packages the lock does not pin, such as the runner's own `pip`, are reported but never fail. The all-locks step judges every other tracked lock the same way, against the entries naming that lock, and fails the job too since 2026-12-30; until then it was `continue-on-error`, by the owner ruling of 2026-10-17 that it first run green for one week. The job is not a required status check |
| `Python SBOM` (`security.yml`, `python-sbom`) | Regenerates the dependency SBOM from the pinned lockfile and compares it with the committed `docs/sbom.json` and `docs/DEPENDENCY_LICENSES.md` | Advisory - fails red when either committed file is stale, or when the generated SBOM lacks any of its production sentinels (`numpy`, `pandas`, `scikit-learn`); not a required status check |
| `dependency-review` (`dependency-review.yml`, `dependency-review`; pull requests only) | New deps introduced in a PR (`fail-on-severity: moderate`) | **Required** since 2026-12-28 (advisory before that) - a finding fails the job and holds the merge button. The job declares no `name:`, so its check context is its job id |
| `Check lockfile freshness and hash pinning` (`dependency-lockfile-check.yml`, `lockfile-freshness`) | `tools/check_lockfile_freshness.py --check`: each `requirements*.in` pin is honoured by its compiled lockfile, and every compiled entry carries a `--hash=sha256:` pin; on a pull request authored by `dependabot[bot]`, also refuses any edit to `environments/requirements-ci-render.txt` | Advisory - red on a finding, but it runs only on pull requests that touch a file in its `paths:` filter, and it is not a required status check |
| `Locked packages are Dependabot-visible` (`lock_manifest_coverage.yml`, `check_lock_manifest_coverage`) | `tools/check_lock_manifest_coverage.py`: every distribution pinned in `environments/requirements.lock` is declared in a manifest GitHub's dependency graph parses, so none is invisible to Dependabot alerts by name. It matches distribution names only and does not compare versions | **Required** since 2026-12-28 (advisory before that) - red on an uncovered distribution, which holds the merge button |
| `Check for Paths and Credentials` and `Content Scan of Published Refs` (`pii_scan.yml`, `scan-leaks` and `scan-published-refs`) | Workstation absolute paths in ADDED lines only (`scan-leaks`: a pull request's diff against its base, or a push's last commit against its first parent), plus a grep of the whole checkout, `.git` and the workflow itself excluded, for the unfilled email-placeholder token that step names (`scan-leaks`'s placeholder step; the token is deliberately not spelled out here, since this file is inside the checkout it greps); and workstation paths plus AI-tooling filenames in the full content of the published refs the job fetches from the remote: `main`, `release/*` and every tag (`scan-published-refs`). **Corrected 2026-10-08:** this cell said both checks ran "over the tracked tree". Neither job scans a pull request's own tree for workstation paths or AI-tooling filenames: on a pull request `scan-published-refs` scans the published `main`, not the pull request's head (measured 2026-10-08 on a Dependabot pull request's run, which scanned `refs/scan/main` at the base commit and the two tags and nothing else), so in CI an AI-tooling filename a pull request adds is first flagged by the push to `main` that merges it | **`Check for Paths and Credentials` is required** since 2026-12-28, so its findings hold the merge button; `Content Scan of Published Refs` is advisory, because it judges refs that are already published. Its enforcement is **split**: pushes to `main`/`release/**` and pull requests are ENFORCED (hard `exit 1`), while **tags are REPORTED only** - the ref loop passes `report`, which downgrades a finding to a `::warning`. That exemption is deliberate and commented in the workflow: a tag is immutable published provenance, so wiring it to `exit 1` would wedge the job red on history no push can change. Note the workflow has **no tag trigger at all**, so a tag is first examined on the next `main` push, pull request or weekly sweep |
| `Scorecard analysis` (`scorecard.yml`, `analysis`) | OpenSSF Scorecard supply-chain checks -> published score and Security > Code scanning | Advisory - it runs on push to `main` and weekly, never on a pull request, and the workflow sets no score threshold (its only action inputs are `results_file`, `results_format` and `publish_results`), so it cannot gate a merge |
| `Report undocumented alert dismissals` (`dismissal_justifications_advisory.yml`, `dismissal-justifications`; weekly schedule only) | `tools/check_dismissal_justifications.py --branch main`: reports dismissed code-scanning alerts on `main` whose `dismissed_comment` is absent or blank, and warns on dismissed repo-level alerts, which OpenSSF Scorecard raises once per check | Advisory, and cannot turn red on a finding: its only trigger is a weekly `schedule` (cron `17 13 * * 1`, Mondays), so it never runs on a pull request or a push, and its report step is `continue-on-error: true`, so neither a finding nor a failed alert fetch fails the job |
| `Upstream advisories for pinned packages` (`advisory_watch.yml`, `packages`; daily, and on pull requests that touch the watch or a lock) | `tools/watch_upstream_advisories.py --feed`: every advisory published in the own repository of a package any tracked lock pins, including ones GitHub's database, Dependabot and pip-audit do not carry. Packages with no known GitHub repository are printed as not covered | Advisory - red on an unaccepted advisory, on one it cannot classify, and when any listing could not be read, unless `environments/acknowledged_advisory_rows.toml` already records the row (see below). Deliberately not required: an advisory published today would hold every unrelated pull request |
| `Advisories for pinned actions` (`advisory_watch.yml`, `actions`; same triggers) | `tools/watch_action_advisories.py`: advisories, in each action's own repository and in GitHub's database, against every action pinned by commit SHA, using the version in the pin's comment | Advisory - red on a finding, on a `uses:` line it cannot read, on a database entry that names no action, and when a listing could not be read, unless the row is already recorded as above |
| `Risk register dates` (`advisory_watch.yml`, `register-dates`; same triggers) | `tools/check_register_dates.py`: whether a due day in `environments/register_dates.toml` has passed, and whether every register entry below has a row there | Advisory - red once a date is over |
| Dependabot alerts (repository setting) | Known CVEs in dependencies -> Security > Dependabot | Advisory (triaged). Vulnerability alerts and Dependabot security updates were both enabled when re-measured 2026-09-23. It raises no alert for a GitHub Action pinned by commit SHA; see the Register entry on SHA-pinned actions |
| GitHub secret scanning and push protection (repository settings) | Secrets in GitHub's provider patterns -> Security > Secret scanning; push protection rejects a push carrying one | Not a status check, so it never holds the merge button; push protection acts at push time instead. Re-measured 2026-09-23 from the repository's `security_and_analysis`: `secret_scanning` and `secret_scanning_push_protection` are `enabled`, while `secret_scanning_non_provider_patterns` and `secret_scanning_validity_checks` are `disabled`, so this layer does not look for generic credentials that follow no provider format. In CI those are left to the required `Custom Secret Pattern Scan` |

Advisory findings never block a merge on their own - none of them is a required status
check or a code-scanning rule on `Protect Main Branch`. **Advisory does not mean never
red.** These advisory jobs fail their own run on a finding:
`pip-audit Dependency Scan (advisory)` (on an unaccepted advisory against a package
pinned in any tracked hash-pinned lock), `Python SBOM` (on a stale committed SBOM),
`Check lockfile freshness and hash pinning`, the three `advisory_watch.yml` jobs and
`Content Scan of Published Refs` (tag findings in the last are reported, not failed). The `Semgrep Security Scan (advisory)` job itself
goes red on a tooling failure only; its findings can instead turn the separate
`Semgrep OSS` check run red on a pull request, as its row describes. That failure is
visible in the run and in branch-status UI, but does not prevent the merge button from
going green. **Corrected 2026-09-23:** this paragraph said "Three of them (Dependency
Review, pip-audit and the Semgrep custom-rules job)", which the PII row above already
contradicted, and the table had no row for `Custom Secret Pattern Scan`, the SBOM job,
the two dependency-integrity jobs, Scorecard or secret scanning. **Changed 2026-12-30:**
five jobs left the list above because they became required on 2026-12-28. The list is
enumerated rather than counted so that it can be checked against the table. Findings
surface as **(a)** tracked, dismissable alerts in *Security > Code scanning* (CodeQL,
Semgrep and Scorecard SARIF), **(b)** a red or markdown-annotated job run (any workflow
row above), or a red `Semgrep OSS` code-scanning check run on a pull request, **(c)**
Dependabot alerts/PRs, and **(d)** secret-scanning alerts. They are reviewed on the
weekly cadence and logged in the register below whenever consciously deferred.

### Recording a risk acceptance

When a finding is intentionally left unfixed (no upstream patch, not reachable in
SESTRAV's offline model, etc.):

1. Add an entry to the **Risk-Acceptance Register** below: identifier, component,
   rationale, and a re-review trigger or date. Add its row to
   `environments/register_dates.toml`, which the daily `Risk register dates` job reads:
   the test suite fails while an entry has none.
2. If it is noisy in CI, suppress it *at the source* with the verified advisory ID
   and a pointer back to this register entry:
   - For a `pip-audit` finding on `environments/requirements.lock` (the production
     lockfile), add an entry to `environments/accepted_advisories.toml` -
     `.github/workflows/security.yml`'s `pip-audit` job fails closed on any finding
     not listed there (`tools/check_lockfile_advisories.py`). For a finding the
     all-locks step reports on another tracked lock, give the entry
     `lock = "<that lock's repo-relative path>"`: an entry covers only the lock it
     names, and none at all means `environments/requirements.lock`. Do **not** use
     pip-audit's `--ignore-vuln` flag for this: it is applied before pip-audit
     writes its own report, so a suppressed finding becomes invisible to every tool
     that reads that report, including the ones meant to notice when it gets fixed
     upstream. That gap is exactly how CVE-2025-3000 sat patched-but-unnoticed for
     four weeks; see the entry below.
   - For anything else (Semgrep/CodeQL SARIF, Dependabot), dismiss-with-reason in
     the Security tab, citing this register entry in the dismissal comment.
   - Never suppress without a register entry.
3. Note material changes in the `CHANGELOG.md` `Unreleased / Security` section as
   the audit trail.

---

### Rows the advisory watch cannot decide

Some repository advisories cannot be compared with a pin by any tool. GitPython's
GHSA-3f7w-8rr8-f37f gives `<= 3.1.57` as its patched version, which is a range; Pillow's
GHSA-cfh3-3jmp-rvhc gives `Pillow 12.1.1`; ipython's GHSA-pq7m-3gw7-gq5x gives its range
as a sentence. The first live run reported ten such rows, seven for packages and three for
actions. This repository cannot correct upstream's text, so each recurs on every run while
the pin stays where it is, and a job that is always red is soon read by nobody.

`environments/acknowledged_advisory_rows.toml` records each such row with the job that
reports it, the version it was read at and what was checked, and
`tools/triage_watch_report.py` fails a job on any finding that file does not name. Three
rules keep the file from silencing the watch:

- A row is matched on the advisory, the package **and the pinned version**, so moving the
  pin re-opens it.
- An entry that matches no row in its own job's report fails that job, so an entry that no
  longer applies is noticed.
- An `IN_RANGE` row - an advisory whose range covers the pin - is refused. For a package it
  is cleared by moving the pin or by a dated decision in
  `environments/accepted_advisories.toml` and the register below; for an action, by moving
  the pin.

An entry here is not a risk acceptance. It says that upstream's text could not be read by a
tool, that a person read it, and why the pin is outside what it describes.

## Risk-Acceptance Register & Upstream Mitigations

As a standalone, offline scientific tool, SESTRAV occasionally relies on complex
third-party libraries (e.g., PyTorch) that may contain upstream vulnerabilities
with no available vendor patch. Each consciously-deferred advisory is logged here.

- **Pillow 12.3.0 in the demo image:** **RESOLVED 2026-10-22 (UTC) - no longer
  risk-accepted.** `environments/requirements-demo.in` now pins `streamlit==1.66.1`, which
  declares `pillow<14,>=9.2.0`, and `environments/requirements-demo.txt` pins Pillow
  13.0.0. The entry is kept as the record of the acceptance, made on 2026-10-21 (UTC), and
  of the statements in it that are retracted below. Pillow 13.0.0's release notes, as
  tagged on 2026-10-16, list 38 security fixes (2 critical, 13 high, 20 medium, 3 low)
  and cite 42 GHSA ids; the default branch has since added GHSA-654x-cwwv-5j9c and reads
  39 fixes and 43 ids. Every Pillow advisory that the GitHub advisory database (which Dependabot reads and OSV
  imports; pip-audit's default PyPI feed lags it) lists against 12.3.0 is first patched in
  13.0.0. The database has been taking them in from Pillow's repository advisories on `python-pillow/Pillow`: nine
  arrived on 2026-10-20 and nineteen more on 2026-10-21 between 19:58 and 21:29 UTC. As of
  2026-10-22T01:11Z, 40 of the 42 tagged ids are published repository advisories and 28 of
  those are in the database, all listed against 12.3.0, which it grades 3 critical, 16 high
  and 9 medium; Pillow's notes grade the same 28 as 1 critical, 7 high, 17 medium and 3
  low. The other 12 published ones may follow, so re-count before quoting these figures.
  `requirements.txt`, `environments/requirements.lock`,
  `environments/requirements-api.txt` and `environments/requirements-demo.txt` all pin
  13.0.0.
  - **Identifiers (the 28 in the advisory database as of 2026-10-22T01:11Z):** critical,
    CVE-2026-112393 / GHSA-332p-7hrc-92wf (heap buffer overflow when saving TIFF to an
    in-memory buffer), CVE-2026-112403 / GHSA-8g5g-8vmr-9782 (heap buffer overflow in
    `ImagingJpegDecode`) and CVE-2026-112900 / GHSA-w889-685w-c8fh (argument injection in
    the Ghostscript call); high, CVE-2026-112390, CVE-2026-112392, CVE-2026-112397,
    CVE-2026-112399, CVE-2026-112400, CVE-2026-112402, CVE-2026-112404, CVE-2026-112405,
    CVE-2026-112406, CVE-2026-112892, CVE-2026-112893, CVE-2026-112894, CVE-2026-112895,
    CVE-2026-112896, CVE-2026-112897 and CVE-2026-112902; medium, CVE-2026-112391,
    CVE-2026-112394, CVE-2026-112395, CVE-2026-112396, CVE-2026-112401, CVE-2026-112891,
    CVE-2026-112898, CVE-2026-112899 and CVE-2026-112901. These are the advisory-database
    severities; the release notes rank 15 of the same 28 differently.
  - **Resolution:** streamlit 1.66.1 was uploaded to PyPI at 2026-10-21T17:02Z. Its wheel
    declares `pillow<14,>=9.2.0` where 1.65.0 and 1.66.0 declare `pillow<13`, and streamlit's
    `1.66.0...1.66.1` comparison on GitHub carries the commit "[chore] Allow Pillow 13
    (#17589)". `environments/requirements-demo.in` moved its pin from 1.65.0 to 1.66.1, and
    `python tools/update_dependencies.py --target streamlit` recompiled the demo lock (the
    same command with `--target pillow` writes a byte-identical file). In that lock Pillow
    moved from 12.3.0 to 13.0.0 and streamlit from 1.65.0 to 1.66.1, and `httptools` and
    `toml` left it: streamlit 1.66 requires neither (`httptools` moved to its `performance`
    extra), and the lock recorded no other package requiring them. No other pin moved. The
    demo entry in `IMAGE_LOCK_ALLOWED_DRIFT`
    (`tests/test_images_install_only_hashed_dependencies.py`) and the demo sentence on the
    `pillow` floor in `environments/requirements-lock.in` are deleted.
  - **Retracted 2026-10-22 (UTC).** From 2026-10-21T17:02Z, when streamlit 1.66.1 reached
    PyPI, four statements this entry made were false or overstated:
    - Its heading said the acceptance held "until streamlit admits Pillow 13". A streamlit
      release that admits it, 1.66.1, already existed.
    - "as does 1.66.0, its newest release as of 2026-10-21 (UTC)". 1.66.0 does declare
      `pillow<13`, but from 17:02Z that day streamlit's newest release was 1.66.1.
    - "A resolver that honours that metadata cannot select 13.0.0." That held only while
      the pin stayed at 1.65.0. It was given as the reason the demo lock could not move,
      and raising the pin to 1.66.1 is how the lock moved.
    - That `pip install ".[demo]"` (the route `USAGE.md` documents) resolves Pillow 12.x.
      The `[demo]` extra then declared `streamlit>=1.54.0` with no upper bound, so a fresh
      resolve can select streamlit 1.66.1 and Pillow 13.0.0, and
      `uv pip compile pyproject.toml --extra demo` does, for Python 3.11 and 3.13 on Linux
      and on Windows (measured 2026-10-22T20:38Z).
  - **Mitigation, while it was accepted:** the nine that reached the database on
    2026-10-20 each need Pillow to process image or PDF data that an attacker shapes: decode it, save it back, or run
    morphology on it. The nineteen that followed were weighed for this entry by their
    titles, which name decoders, encoders, file parsers (PDF, GIF, TIFF, XBM, MSP, MIC,
    APNG, and EPS through Ghostscript) and image operations (quantize, merge, transform,
    rank filters, font rendering), and the two new critical ones also by their
    descriptions. The 12 published repository advisories not yet in the database were
    weighed by their titles alone, which name BMP, FlashPix JPEG, WMF/EMF, PNG eXIf,
    SPIDER, MPO, DCX and TarIO parsing, the bundled OpenJPEG library, JPEG comment
    writing, PDF append, multi-frame loading and native integer operations. In
    `app/demo.py` a user shapes nothing
    Pillow parses. The demo has no file or image input; its only data inputs are a text
    field, accepted only as 8 to 11 standard amino-acid letters, and a selection box over a
    fixed list of alleles. That peptide is drawn as text into the matplotlib figures the app
    renders, and those self-rendered figures are the only images Pillow handles. Streamlit's
    own server endpoints were not audited for this entry.
  - **Fixed in 13.0.0, which the demo lock now pins:** GHSA-654x-cwwv-5j9c
    (medium, published 2026-10-19) is fixed in Pillow 13.0.0 by
    python-pillow/Pillow@19f64946eb ("Reject exporting Arrow arrays from non-contiguous
    images", upstream PR 10172), an ancestor of the `13.0.0` tag. It did affect the
    12.3.0 this entry accepted: measured 2026-10-21 (UTC) with the advisory's own
    reproducer, 12.3.0 exports stale heap bytes in every process layout tried (how many
    depends on the layout: 114 to 142 of 2440), while 13.0.0 refuses the export with
    `ValueError: Image rows are not contiguous in memory.` It needs `PILLOW_ALIGNMENT` set
    above 1 and an image exported to Arrow; no tracked file sets `PILLOW_ALIGNMENT` or
    imports Pillow. Pillow's own repository advisory, which gained CVE-2026-114501 on
    2026-10-21 (UTC), still records 11.2.1 to 13.0.0 as vulnerable with no patched
    version. The advisory database did not carry it as of 2026-10-22T01:11Z; if it is
    imported with that range, scanners that read the database will flag 13.0.0 until
    Pillow corrects it. Re-checked 2026-10-22T20:37Z: the repository advisory still
    records that range with no patched version, and the database still does not carry it.
  - **Re-review trigger, now met:** a streamlit release whose metadata admits Pillow 13;
    the Resolution above carries out the steps this trigger named. While the entry was
    live, it was also to be re-reviewed at once if the demo gained a file, image or camera
    input, or if the advisory database listed a Pillow 12.x advisory that needs no
    attacker-shaped data. Re-reviewed by the maintainer on 2026-10-21 (UTC), after the
    database count rose from nine to 28 and from one critical to three, and re-confirmed.
    The two new critical advisories need a TIFF saved to an in-memory target such as
    `io.BytesIO` (GHSA-332p-7hrc-92wf) or an EPS file rendered through Ghostscript
    (GHSA-w889-685w-c8fh); `app/demo.py` saves no TIFF and opens no EPS file.
  - **Suppression:** none was set. The fail-closed pip-audit gate audits the environment
    that `environments/requirements.lock` installs, which does not include the demo lock,
    so nothing in CI needed silencing. Scorecard's vulnerability check and Dependabot were
    left to keep reporting this until it was fixed.

- **CVE-2025-3000 (PyTorch JIT script memory corruption):** **RESOLVED 2026-08-05 - no
  longer risk-accepted.** PyTorch `<= 2.12.1` contains a memory corruption flaw inside
  `torch.jit.script`.
  - **Identifiers:** `CVE-2025-3000`, `GHSA-rrmf-rvhw-rf47`, `PYSEC-2025-194`.
  - **Resolution:** upgraded to `torch==2.13.0`, the first patched release (published
    2026-07-08), across `requirements.in`, `requirements.txt`,
    `environments/requirements.lock` and `environments/requirements-ci-torch-cpu.txt`,
    plus a `torch>=2.13.0` floor in `pyproject.toml`. The lockfiles only govern
    hash-pinned installs; the `pyproject.toml` floor is what stops `pip install -e .` or
    a downstream consumer from resolving back into the affected range (`<= 2.12.1`).
  - **How this entry went stale, recorded deliberately:** it asserted "No upstream patch
    is available" and set a re-review trigger of "publication of a patched release." That
    trigger fired on 2026-07-08 and went unnoticed for four weeks, because nothing
    re-evaluates this register on a schedule - the suppression was set once and never
    revisited. The advisory's own metadata (`firstPatchedVersion: 2.13.0`) was the
    authoritative signal and was queryable the whole time.
  - **Suppressions removed:** the `--ignore-vuln PYSEC-2025-194` /
    `GHSA-rrmf-rvhw-rf47` flags have been deleted from `.github/workflows/security.yml`,
    so pip-audit now reports this advisory again if it ever reappears. Any previously
    dismissed Dependabot alerts for it are superseded by the upgrade.
  - **Side effect, intentional:** torch 2.12.0 declared a `setuptools<82` build-metadata
    cap that collided with this repo's `setuptools>=83.0.0` floor
    (GHSA-h35f-9h28-mq5c) and forced every lockfile recompile through a `uv` override
    file. torch 2.13.0 declares `setuptools>=77.0.3`, so `overrides.txt` has been retired
    and both application lockfiles now resolve unaided. The setuptools floor itself is
    unchanged - it was the security constraint, not the workaround.

- **Standing lesson from the entry above:** a risk acceptance with no scheduled
  re-review is a claim that decays silently. Every **live** entry in this register carries
  a re-review trigger; none of them fire on their own. (Writing this sentence exposed a
  counter-example: the `-W error` bypass below had no trigger at all. One was added rather
  than weakening the rule.) Re-check this register whenever
  dependencies are audited, and treat an advisory's `firstPatchedVersion` field as the
  authoritative test of "is a patch available yet," not the prose in this file.

- **Semgrep `dangerous-subprocess-use-tainted-env-args` (external-tool wrappers):**
  Risk-accepted false positive. The benchmark wrappers shell out to external binaries
  (PRIME, PredIG/Docker) via `subprocess.run`.
  - **Identifiers:** Semgrep
    `python.lang.security.audit.dangerous-subprocess-use-tainted-env-args`,
    Bandit `B603`.
  - **Scope:** `scripts/run_prime_wrapper.py`, `scripts/run_predig_wrapper.py`,
    `scripts/run_predig_batched.py`.
  - **Severity:** Error (Semgrep default); not exploitable in SESTRAV's model.
  - **Mitigation:** All calls use the list/argv form (`shell=False`), so no shell
    interpretation occurs. Command arguments are sourced from the operator's local
    CLI (`argparse`) and constant literals - never from untrusted or network input.
  - **Suppression:** An inline `# nosemgrep` on all three call sites, and a CI step that
    makes GitHub honour it. **Corrected 2026-08-17:** this entry previously stated that
    an inline `# nosemgrep` does *not* clear the taint-mode finding, and that Security-tab
    dismissal was therefore the mechanism. The marker does clear it - the scanner's own
    verdict is `Ran 154 rules on 166 files: 0 findings.` What did not happen was GitHub
    acting on it: semgrep still wrote each finding into the SARIF tagged
    `"suppressions": [{"state": "accepted"}]`, and code scanning ingested it regardless,
    so the alerts were held closed only by manual dismissals that a single edit to the
    suppressed line could invalidate. `security.yml` now drops suppressed results before
    the SARIF upload, so the uploaded analysis matches the scan and no per-alert dismissal
    is required. Unsuppressed findings are untouched and still raise alerts. See
    `docs/security_compliance.md` for the measurement.
  - **Re-review trigger:** if any wrapper begins accepting subprocess arguments from
    untrusted/remote input, or switches to `shell=True`.

- **fastapi denial of service via quadratic processing of request parameters
  (GHSA-f56c-v883-vx8r):** **RESOLVED on 2026-11-28 (UTC) - no longer risk-accepted.** The
  acceptance lapsed by its first condition, before its 2026-12-01T20:24:47Z hard expiry:
  `requirements.txt`, `environments/requirements.lock`, `environments/requirements-api.txt`
  and `environments/requirements-demo.txt`, the only tracked locks that pin fastapi, pin
  0.163.2, the advisory's patched version, and the `[dev]`, `[api]` and `[demo]` extras in
  `pyproject.toml` declare `fastapi>=0.163.2`. The entry is kept as the record of the
  acceptance, as its own expiry clause asks.
  Risk-accepted on 2026-11-22 (UTC) by maintainer decision, until
  `main` pins fastapi 0.163.2 or later in every tracked lock that pins it and every fastapi
  floor in its `pyproject.toml` requires at least 0.163.2, or until 2026-12-01T20:24:47Z,
  whichever comes first. Per the advisory, fastapi `>=0.123.2,<0.163.2` "could perform
  excessive CPU work when extracting request parameters", and requests containing many
  parameters could block a worker's event loop. It lists three affected scenarios: in
  `>=0.123.2,<0.157.0`, endpoints declaring query or header parameters; in
  `>=0.157.0,<0.163.2`, endpoints using Pydantic models for query or header parameters; and
  across the whole range, endpoints accepting form data through `Form()` or `File()`.
  - **Identifiers:** `GHSA-f56c-v883-vx8r`, a repository advisory on `fastapi/fastapi`
    published 2026-11-17 (UTC), with no CVE id. On 2026-11-22 GitHub's global advisory
    database returned 404 for it, this repository had no Dependabot alert for fastapi, and
    pip-audit, run against the OSV feed on every tracked lock, reported nothing against
    fastapi 0.143.2, so neither Dependabot nor pip-audit reported it then.
  - **Scope:** fastapi 0.143.2, inside the first affected range, as pinned on `main` on
    2026-11-22 (UTC) in `requirements.txt`, `environments/requirements.lock`,
    `environments/requirements-api.txt` and `environments/requirements-demo.txt`, the only
    tracked locks that pin fastapi. `requirements.in`, `environments/requirements-api.in` and
    `environments/requirements-demo.in` name the same version, and the `[dev]`, `[api]` and
    `[demo]` extras in `pyproject.toml` declare `fastapi>=0.133.0`, a floor that admits
    affected releases. The advisory gives 0.163.2 as the patched version.
  - **Severity:** High (per the advisory, CVSS 3.1 7.5,
    `AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H`). Not reachable in SESTRAV as measured on 2026-11-22
    (UTC). The only FastAPI application in the tracked tree is `app` in `api/main.py`.
    Imported with the locked fastapi 0.143.2 and starlette 1.3.1, its five routes
    (`GET /health`, `GET /ready`, `POST /score`, `GET /model-card` and `GET /provenance`)
    declare no query, header, cookie, form or file parameter, and neither the app nor any
    route declares a dependency: `/ready` takes only an injected `Response`, and `/score`
    takes one Pydantic model, read as a JSON body. The four routes FastAPI adds by default
    (`/openapi.json`, `/docs`, `/docs/oauth2-redirect` and `/redoc`) are plain Starlette
    routes whose handlers take only the request. In fastapi 0.143.2 the quadratic steps are
    two loops in `fastapi/dependencies/utils.py`, one in `request_params_to_args`, for query
    and header parameters, and one in `_extract_form_body`, for form data, each calling
    `getlist`, itself a scan of every received item, once for each received key that matches
    no declared parameter. `request_params_to_args` returns before its loop when an endpoint
    declares no parameter of the kind being extracted. On every request for which FastAPI runs
    `solve_dependencies` for one of the five routes, Starlette still parses the query string
    and cookies and copies the headers, but without rescanning any of them per key. And
    `_extract_form_body` runs only on a body that `fastapi/routing.py` has parsed as a form,
    which it does only for an endpoint with a `Form()` or `File()` body parameter, including
    one FastAPI infers from an `UploadFile` annotation. The demo image installs
    `environments/requirements-demo.txt` but runs `streamlit run app/demo.py`. streamlit
    1.66.1 serves it through its own Starlette application on uvicorn and imports no fastapi;
    `app/demo.py` imports neither fastapi nor starlette and defines no FastAPI, Starlette or
    `st.App` application object, which `streamlit run` would otherwise serve in place of the
    script. The CLI image (`Dockerfile`, the image `.github/workflows/docker.yml` publishes on
    version tags) and `singularity.def` install `environments/requirements.lock`, and so
    fastapi 0.143.2, but run `sestrav` and `pipeline.py` and copy no `api/` directory.
  - **Mitigation:** none is claimed. The advisory's workaround is request and rate limits at
    a reverse proxy or cloud provider, which it says "do not guarantee protection".
    `Dockerfile.api` starts `uvicorn` directly, with one worker, and `docker-compose.yml`
    defines no proxy in front of it; the advisory says deployments "exposing Uvicorn directly
    without equivalent limits can experience greater impact". `docker-compose.yml` publishes
    the API port on the host's loopback address only, which narrows who can connect but is
    not a request limit. uvicorn's own default request limits were not measured, so this
    entry claims no limit-based mitigation and rests on non-reachability alone. All four
    locks pin starlette 1.3.1, and the advisory says starlette `>=1.3.1` limits form fields
    by default but "does not fix FastAPI's quadratic processing or mitigate the query/header
    cases".
  - **What would make it reachable:** a route `app` serves, or any application a deployer
    builds on an affected fastapi release, that declares, directly or through a dependency,
    either a query or header parameter on a release below 0.157.0 (including a plain scalar
    parameter not named in the path, which FastAPI reads from the query string) or a Pydantic
    model used as a query or header parameter on any affected release, or that accepts form
    data through `Form()` or `File()`, including a parameter annotated `UploadFile`, which
    FastAPI reads as `File()`.
  - **Suppression:** none. There is no Dependabot alert to dismiss, and
    `environments/accepted_advisories.toml` gains no entry. If pip-audit reports the
    advisory against `environments/requirements.lock`, the `pip-audit` job's
    `Fail on unaccepted lockfile advisories` step fails until an entry naming the reported id
    and pointing back here is added. The all-locks step (`tools/audit_all_locks.py`) would
    then report it against the other three locks too; that step has failed the
    job since 2026-12-30, so each of those locks then needs its own entry with a `lock`
    field. If Dependabot alerts on it, dismiss each alert with a reason and a comment citing
    this entry.
  - **Expiry and re-review trigger:** this acceptance lapses when `main` pins fastapi 0.163.2
    or later in every tracked lock that pins it and every fastapi floor in its
    `pyproject.toml` requires at least 0.163.2, or at 2026-12-01T20:24:47Z, 14 days after the
    advisory's publication, whichever comes first, and it does not renew without a new dated
    maintainer decision. When it lapses, mark it resolved or expired here rather than
    deleting it. Re-review at once if a tracked lock comes to pin an affected fastapi release
    other than 0.143.2; if `app` or any route it serves declares a dependency, or a route
    declares a parameter other than one JSON body model or an object FastAPI injects
    (`Request`, `Response`, `BackgroundTasks`, `SecurityScopes`, `HTTPConnection` or
    `WebSocket`); if another FastAPI application is added to the tracked tree; if GitHub's
    advisory database or OSV imports the advisory, or Dependabot or pip-audit reports it; or
    if the advisory's affected or patched versions change.

- **MCP SDK transport vulnerabilities (session hijacking / origin validation):**
  Risk-accepted. The `mcp` package is pulled in transitively as a dev/CI dependency of
  `semgrep`; it is not an application dependency and no MCP server transport is ever
  invoked by SESTRAV.
  - **Identifiers:** `GHSA-vj7q-gjh5-988w`, `GHSA-jpw9-pfvf-9f58`, `GHSA-hvrp-rf83-w775`.
  - **Scope:** `mcp` (transitive, via `semgrep`) in the CI/dev dependency closure.
  - **Severity:** High (per GitHub advisory). All three are server-transport
    vulnerabilities (session-ID authentication bypass, WebSocket origin validation);
    SESTRAV never starts an MCP server, so the vulnerable code path is unreachable.
  - **Mitigation:** Not used. SESTRAV imports `mcp` only as a side effect of installing
    `semgrep` for CI static analysis; no `mcp.server.*` transport is constructed or run
    anywhere in the codebase or CI.
  - **Suppression:** Dependabot alerts dismissed as `not_used`. This entry is the
    authoritative record; the dismissal comment on each alert points back here.
  - **Re-review trigger:** if `mcp` ever becomes a direct/runtime dependency, or an MCP
    server transport is added to the codebase.

- **anyio runs a single `PathLike` command through the shell (GHSA-g36m-r6gw-cj73):**
  **RESOLVED BY VERSION 2026-12-30 (UTC) - no longer risk-accepted.** The change that adds
  this note moves `requirements.txt`, `environments/requirements.lock`,
  `environments/requirements-api.txt`, `environments/requirements-demo.txt` and
  `environments/requirements-semgrep.txt` from anyio 4.14.2 to 4.17.0, which the advisory's
  affected range (`>= 4.5.0, <= 4.16.0`) excludes. anyio 4.17.0 was uploaded to PyPI at
  2026-12-29T22:16:40Z, within the 7-day High target that release started, and its release
  notes list the fix (#1501). Measured on Python 3.13 on Linux before the lift:
  `anyio.run_process()` given one `pathlib.Path` whose name carried `; echo ...` ran the
  injected command under 4.14.2 and raised `FileNotFoundError` without running it under
  4.17.0. Only anyio moved: `python tools/update_dependencies.py --target anyio` changed
  that one pin and its hashes in those five locks and nothing else. PyPI's attestations
  record both 4.17.0 files as published by agronholm/anyio's own `publish.yml` workflow.
  The same release also lists `GHSA-rj4j-hmqp-rh3q` (a symlink race when a UNIX socket is
  created with `local_mode`), which no tracked file and none of the six packages requiring
  anyio exercises. 4.17.0 drops Python 3.10, which `requires-python = ">=3.11"` already
  excludes. Apart from this note the entry is kept as written. Risk-accepted on 2026-11-21
  (UTC) by maintainer decision, until anyio publishes a release that fixes it. Per the advisory, `anyio.run_process()` and `anyio.open_process()` turn a
  command given as one `os.PathLike` into a string and run it through the shell, so an
  untrusted component of that path is command injection; a command given as an argument
  sequence is executed directly.
  - **Identifiers:** `GHSA-g36m-r6gw-cj73`, a repository advisory on `agronholm/anyio`
    published 2026-11-19 (UTC), with no CVE id. On 2026-11-21 GitHub's global advisory
    database returned 404 for it, and pip-audit's OSV and PyPI feeds reported nothing
    against anyio 4.14.2, so neither Dependabot nor pip-audit reports it.
  - **Scope:** anyio 4.14.2, inside the affected range `>=4.5.0,<=4.16.0`, pinned in
    `requirements.txt`, `environments/requirements.lock`,
    `environments/requirements-api.txt`, `environments/requirements-demo.txt` and
    `environments/requirements-semgrep.txt`. No other tracked lock pins anyio.
  - **Severity:** High (per the advisory, CVSS 3.1 7.5, `AV:N/AC:H/PR:L`). Not reachable in
    SESTRAV as measured on 2026-11-21. No tracked Python file calls anyio: `git grep -n -E
    'anyio|open_process|run_process' -- '*.py'` returns one line, a comment in
    `tools/check_dismissal_justifications.py`. The five locks record six packages as
    requiring anyio: fastapi, starlette, streamlit, httpx, mcp and sse-starlette. In their
    wheels at the locked versions, the only calls to `open_process` or `run_process` are
    three in mcp 1.30.0 (`mcp/client/stdio/__init__.py` and `mcp/os/win32/utilities.py`),
    and each passes the argument list `[command, *args]`, not a single path. anyio's own
    `to_process` worker start also passes a list.
  - **Mitigation:** none is needed beyond that, since no code path in these locks passes a
    single `PathLike` command. The fix is merged on anyio's default branch as
    agronholm/anyio@71f5af9dbd ("Fixed path-like command being executed through the shell
    (#1501)", 2026-11-19) and is in no release: 4.16.0, whose GitHub release is dated
    2026-11-01, is the newest on PyPI on 2026-11-21 and is inside the affected range.
  - **Suppression:** none. `environments/accepted_advisories.toml` gains no entry, because
    an entry needs the id pip-audit's report will use, and none exists until a feed imports
    the advisory. If one does before anyio ships a fix, pip-audit will report it against
    `environments/requirements.lock`, and the fail-closed `tools/check_lockfile_advisories.py`
    step will fail the `pip-audit` job until an entry naming that id and pointing back here
    is added.
  - **Re-review trigger:** weekly, by maintainer decision of 2026-11-21, first on 2026-11-28
    (UTC): check anyio's releases for one after 4.16.0, then move every lock above to it and
    retire this entry. Re-review at once if GitHub's advisory database or OSV imports the
    advisory, if tracked code starts calling `anyio.run_process()` or
    `anyio.open_process()`, or if a package these locks pin starts passing either one a
    single `PathLike` command.
  - **Re-reviewed on 2026-11-29 (UTC),** one day after the first weekly date. anyio has
    no release after 4.16.0, which is still the newest on GitHub's releases and tags and
    in PyPI's version list, and GitHub's compare of `4.16.0...71f5af9dbd` puts the fix
    18 commits ahead of 4.16.0 and 0 behind it, so no release carries it. GitHub's
    advisory database still returns 404 for the advisory, and pip-audit's OSV and PyPI
    feeds report nothing against anyio 4.14.2. The five locks above still pin anyio
    4.14.2, no other tracked lock pins it, and no tracked Python file calls anyio. The
    six packages the locks record as requiring anyio are at fastapi 0.163.2, starlette
    1.3.1, streamlit 1.66.1, httpx 0.28.1, mcp 1.30.0 and sse-starlette 3.4.4, and in
    those versions the only calls to `open_process` or `run_process` are still mcp
    1.30.0's three, each passing `[command, *args]`. The acceptance and its triggers
    stand; the next weekly re-review is due 2026-12-05 (UTC).
  - **Re-checked on 2026-11-30 (UTC) for a routine relock** that moved fastapi from
    0.163.2 to 0.165.0 and starlette from 1.3.1 to 1.10.0 in `requirements.txt`,
    `environments/requirements.lock`, `environments/requirements-api.txt` and
    `environments/requirements-demo.txt`; `environments/requirements-semgrep.txt` keeps
    starlette 1.3.1. All five locks above still pin anyio 4.14.2, which both new releases
    admit (fastapi 0.165.0 requires `anyio>=4.1.0`, starlette 1.10.0 `anyio>=4.0.0,<5`),
    and the same six packages still require it. No `.py` file in the fastapi 0.165.0 or
    the starlette 1.10.0 wheel, each matching its locked sha256, names `open_process` or
    `run_process`, so mcp 1.30.0's three remain the only such calls. This re-check moves
    no date: the acceptance, its triggers and the 2026-12-05 (UTC) re-review stand.
  - **Re-reviewed on 2026-12-30 (UTC): a fix is released, so this acceptance has lapsed.**
    This is 25 days after the 2026-12-05 date, and no weekly re-review is recorded in
    between. anyio 4.17.0, uploaded to PyPI at 2026-12-29T22:16:40Z, is the first release
    after 4.16.0. Its release notes list the fix (#1501), and it was measured on Python 3.13
    on Linux: `run_process()` given one `pathlib.Path` whose name contained `; echo ...`
    ran the injected command under 4.14.2, and raised `FileNotFoundError` without running
    it under 4.17.0. The acceptance ran until such a release, so it ended with that upload.
    The five locks above still pin 4.14.2. The lift is due by 2027-01-05 (UTC), the 7-day
    High target counted from that release, in its own pull request; this entry is to be
    marked resolved there. The finding is still not reachable as measured: the same six
    packages require anyio (starlette is now 1.11.2 in all five locks; the rest are
    unchanged), and mcp 1.30.0's three calls are still the only ones in their wheels. The
    same release notes list a fix for `GHSA-rj4j-hmqp-rh3q`, a symlink race when a UNIX
    socket is created with `local_mode`. Its advisory page could not be read for this
    entry, so its severity is not recorded here; no tracked Python file and none of those
    six wheels creates a UNIX listener or passes `local_mode`.

- **websockets: unbounded empty fragments can exhaust process memory
  (GHSA-6m5v-9gmr-5665):** **RESOLVED BY VERSION 2026-12-13 (UTC) - no longer
  risk-accepted. One related exposure stays open and is not accepted.** The acceptance
  lapsed at 2026-12-13T13:42:23Z and was not renewed, as decided on 2026-12-02 (last item
  of this entry), and `main` has pinned websockets 17.4, outside the advisory's range,
  since #848. This note was due on 2026-12-13 and was added on 2026-12-30. **Still open:**
  the uvicorn path described under Severity, which 17.4 does not bound. Re-measured on
  2026-12-30 (UTC) with websockets 17.4, still its newest release: with uvicorn's
  websockets-sansio protocol and a 1,024-byte message limit, one connection made the server
  hold 200,001 empty fragments without being closed, under both uvicorn 0.54.0, the locked
  version, and 0.58.0, the newest. So no version on PyPI closes it. Loopback-only
  publication, described under Mitigation, is what limits it; do not publish the demo
  beyond loopback. Apart from this note the entry is kept as written. Risk-accepted on
  2026-11-28 (UTC) by maintainer
  decision, for loopback-only deployment of the demo, until 2026-12-13T13:42:23Z; it does
  NOT lapse when websockets 17.4 lands. Per the advisory, an attacker who can establish a
  WebSocket connection to a server can start a fragmented message and then send valid
  zero-length, non-final continuation frames indefinitely, which a server awaiting the whole
  message buffers without limit; it names websockets' asyncio, sync, trio and legacy
  implementations.
  - **Identifiers:** `GHSA-6m5v-9gmr-5665`, a repository advisory on
    `python-websockets/websockets` published 2026-10-30T13:42:23Z, with no CVE id. Counted
    from publication, its 30-day target is 2026-11-29T13:42:23Z. On 2026-11-28 GitHub's
    global advisory database returned 404 for it; this repository had no Dependabot alert
    for websockets, although its dependency graph lists websockets 16.1.1; and pip-audit,
    run against the OSV feed on every tracked lock, reported no finding against
    `environments/requirements-demo.txt`. So neither Dependabot nor pip-audit reported it.
  - **Scope:** websockets 16.1.1, inside the affected range `<17.4`, as pinned on `main` on
    2026-11-28 (UTC) in `environments/requirements-demo.txt`, the only tracked lock that
    pins websockets. It arrives through streamlit; no `pyproject.toml` extra and no
    `requirements*.in` file names it. The advisory gives 17.4 as the patched version.
    **Changed 2026-11-29 (UTC):** `main` has pinned websockets 17.4, outside the affected
    range, since #848 (`dda45bdb`, merged 2026-11-29T04:48:10Z), before the 30-day target,
    and on 2026-11-29 the dependency graph lists websockets 17.4. The 16.1.1 readings in
    this entry are as of 2026-11-28. The acceptance does not lapse with the lift: what it
    now accepts is the sans-I/O path described under Severity, which 17.4 does not bound.
  - **Severity:** Medium (per the advisory, CVSS 3.1 5.3,
    `AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:L`). Reachable on the demo's path. The demo image
    runs `streamlit run app/demo.py`, and streamlit 1.66.1 serves it on uvicorn 0.54.0 with
    uvicorn's websockets-sansio protocol, which streamlit selects for every uvicorn release
    from 0.44.0. That protocol uses websockets' sans-I/O parser, where zero-length non-final
    continuation frames never reduce the size budget, and assembles fragments in its own
    list with no frame limit: the message-size limit uvicorn passes to that parser
    (streamlit's `server.maxMessageSize`) bounds payload bytes, not the number of empty
    continuation frames. With the configuration `main` ships, streamlit accepts a
    connection to `/_stcore/stream` from any client that sends no Origin header.
  - **Mitigation:** none bounds the frames; the acceptance rests on loopback-only exposure.
    `docker-compose.yml` publishes the demo on the host's loopback address only (containers
    on its `sestrav_net` network can still reach it). The image listens on 0.0.0.0, so a
    plain `docker run -p 8501:8501` exposes every host interface. **Changed 2026-11-29
    (UTC):** this bullet, as written on 2026-11-28, also said that a local
    `streamlit run app/demo.py` on `main` binds every interface unless the user's own
    Streamlit configuration sets `server.address`, and that the tracked tree carries no
    Streamlit configuration file. The change that adds this note also adds
    `app/.streamlit/config.toml`, which sets `server.address = "127.0.0.1"`. streamlit
    reads it from beside the script, and its values win over those in the user's and the
    working directory's config files, so in a checkout that has it a local
    `streamlit run app/demo.py` binds 127.0.0.1 unless a `--server.address` flag, or a
    `STREAMLIT_SERVER_ADDRESS` or `STREAMLIT_RUN_SERVER_ADDRESS` variable, names another
    address. The image carries the file too, but its `--server.address=0.0.0.0` flag
    outranks it. To stay inside this acceptance, run
    `streamlit run app/demo.py --server.address=127.0.0.1`, which outranks the file and
    both variables, or publish the image with
    `docker run -p 127.0.0.1:8501:8501`. Lifting websockets to 17.4 does not end the exposure:
    17.4 caps fragments only in websockets' own asyncio, sync, trio and legacy assemblers,
    so the lift takes the pin out of the advisory's range but does not bound memory in
    this path, and no uvicorn release or advisory addresses it as of 2026-11-28.
    **Added 2026-11-29 (UTC), on DNS rebinding:** loopback-only exposure keeps other hosts
    out, but not a web page the local user visits. If that page's own name is re-pointed
    at `127.0.0.1` (DNS rebinding), the browser opens the demo's WebSocket on the loopback
    port with that name in both its `Host` and its `Origin` header, and with
    `server.allowedHosts` empty, streamlit's default, streamlit accepts it. Measured on
    loopback with streamlit 1.66.1: a handshake shaped that way got 101 and a session.
    That a browser completes such an attack was not measured. The advisory's frame pattern
    is not reachable from such a page, by inference from the browser API and not measured:
    a page's `WebSocket` API sends whole messages, the browser chooses the framing and
    finishes every message it starts, and a page cannot set the `Upgrade` header with
    `fetch`, so it cannot send an endless run of empty non-final continuation frames. The
    change that adds this note sets `server.allowedHosts = ["localhost", "127.0.0.1"]` in
    `app/.streamlit/config.toml`; with it the same handshake got HTTP 403, while
    handshakes whose `Host` names `localhost` or `127.0.0.1`, with a matching `Origin` or
    none, still got 101. The demo image reads the list too, since its CMD flags do not set
    it. It needs streamlit 1.61.0 or later, now the `[demo]` floor in `pyproject.toml`,
    and in streamlit 1.66.1, the demo lock's pin, it covers the WebSocket only: the HTTP
    routes check no `Host` and, with `server.scriptHealthCheckEnabled` off (its default),
    run neither a session nor the script. streamlit 1.67.0, which the floor admits, adds
    agent API routes under `/_stcore/agent/`; with `server.enableAgentApi` on (off by
    default), its interact and MCP routes run a session over HTTP and refuse a `Host`
    outside the list. The WebSocket of a page whose origin streamlit allows is still
    accepted on any port: one served from `localhost`, `127.0.0.1` or `0.0.0.0`, from the
    hostname of a manually set `browser.serverAddress`, from the machine's internal or
    external IP address, or from a `server.corsAllowedOrigins` entry, per streamlit
    1.66.1's `is_url_from_allowed_origins`; with `server.enableCORS` off, any origin. So
    the Severity bullet's "from
    any client that sends no Origin header" now holds for a client whose `Host` header
    names `localhost` or `127.0.0.1`. The list stops browsers only: a client that is not
    a browser sets its own `Host`, so one on this host, or on any host that can reach
    the port, is still admitted. The acceptance, its expiry and its re-review triggers
    do not change.
  - **Suppression:** none. There is no Dependabot alert to dismiss, and
    `environments/accepted_advisories.toml` gains no entry. If pip-audit reports the
    advisory against `environments/requirements-demo.txt`, the all-locks step
    (`tools/audit_all_locks.py`) reports it; that step has failed the job since
    2026-12-30, so the lock then needs an entry naming the reported id, with
    `lock = "environments/requirements-demo.txt"`, pointing back here.
  - **Expiry and re-review trigger:** this acceptance lapses at 2026-12-13T13:42:23Z, 14
    days after its 30-day target, and does not renew without a new dated maintainer
    decision; it does NOT lapse when websockets 17.4 lands. When it lapses, mark it
    resolved or expired here rather than deleting it. Re-review weekly, and at once if
    uvicorn bounds fragment assembly in its websockets-sansio protocol, if a websockets
    release bounds empty continuation frames in
    its sans-I/O `Protocol`, if streamlit stops selecting that protocol, if the demo is
    published beyond loopback, if a tracked lock other than
    `environments/requirements-demo.txt` comes to pin websockets, if GitHub's advisory
    database or OSV imports the advisory, if Dependabot or pip-audit reports it, or if the
    advisory's affected or patched versions change.
  - **Decision on renewal, 2026-12-02 (UTC): not renewed.** The acceptance runs to
    2026-12-13T13:42:23Z as set above and is not renewed or extended. From that time the
    advisory is resolved by version, since websockets 17.4, outside its range, has been
    pinned since #848, and the sans-I/O path described under Severity, which 17.4 does not
    bound, is no longer risk-accepted here: it remains an exposure in uvicorn's
    websockets-sansio protocol that this entry does not accept. No other Register entry
    accepts it (only this entry mentions that path), so from that time it is an open,
    unaccepted exposure on the demo path, held back only by the loopback-only publication
    described under Mitigation. At that time this entry is to be marked RESOLVED BY VERSION
    in place, not deleted, as its expiry clause says. As of 2026-12-02 (UTC), none of the
    triggers above that GitHub, the demo lock and the Dependabot alert list can show had
    fired (not checked: whether the demo is published beyond loopback, and pip-audit's own
    report): the newest websockets release is 17.4 (2026-10-30); the newest uvicorn release
    is 0.55.0 (2026-11-28), whose release notes do not mention fragment assembly, and the
    last change to its websockets-sansio protocol file is dated 2026-10-25 (the code was not
    read); and streamlit 1.68.0, its newest release, still selects websockets-sansio for
    uvicorn 0.44.0 and later. The advisory is still absent from GitHub's global advisory
    database and unchanged in its own repository (published and updated
    2026-10-30T13:42:23Z, range `<17.4`, patched 17.4).

- **Strict Warning Enforcement (`-W error` bypass) for PyTorch Ecosystem:**
  Risk-accepted. OpenSSF Silver requires strict compiler/linter warnings to be enabled and addressed.
  - **Scope:** `pytest` test collection and runtime.
  - **Rationale:** Deep dependencies within `torch_geometric` raise unpatchable `DeprecationWarning`s during import (e.g., `torch_geometric.distributed` deprecation since 2.7.0). Enforcing `-W error` globally breaks the CI pipeline.
  - **Mitigation:** A selected-rule static-analysis gate. **Corrected 2026-09-02:** this entry
    previously said Ruff was "set to fail on any warning or error", which reads wider than the
    gate that runs. What runs is `ruff check .` in the `lint` job of `.github/workflows/ci.yml`,
    with no `--exit-zero`, so any violation of the ENABLED rule set fails the job. The enabled
    set is `E4`, `E7`, `E9`, `F` and `S` (`[tool.ruff.lint]` in `pyproject.toml`), with nine
    rules ignored repository-wide; Pycodestyle's `W` warning category is **not selected at
    all**. Measured 2026-09-02 against this repository's own config, with a control in each
    direction: trailing whitespace (`W291`) and an over-length line (`E501`) exit 0, while an
    unused import (`F401`) and an insecure hash (`S324`) exit 1 - `S324` fires although `S` is
    outside Ruff's default selection, and `E402` exits 0 although `E4` is selected, which is
    how the measurement is shown to be reading this config and not a default one. The Silver
    static-analysis judgement recorded above predates this correction and is not re-assessed
    here. Runtime PyTorch deprecation warnings continue to pass in test execution.
  - **Re-review trigger:** any `torch` or `torch-geometric` major/minor upgrade (which may
    drop the import-time `DeprecationWarning`s this bypass exists for), or any narrowing of
    the pytest warning filter. Added 2026-08-05: this entry previously carried no trigger,
    which the standing lesson above says is exactly how a risk acceptance decays silently.


- **`environments/requirements.lock` is outside Dependabot's dependency graph (a detection
  gap, not an exposure):** Risk-accepted. GitHub's dependency graph for this repository
  (measured 2026-09-19 at `21bbcac`, re-measured 2026-09-28) parses 15 pip-ecosystem
  manifests: `pyproject.toml`, every tracked `requirements*.txt`, and
  `environments/requirements-lock.in`. `environments/requirements.lock` is not among them,
  so the compiled production closure raises no Dependabot alert of its own.
  - **Identifiers:** none. This is a gap in the alerting surface rather than a vulnerability
    in a package, so no advisory id applies.
  - **Scope:** `environments/requirements.lock` alone. Measured first on 2026-09-19 at
    commit `21bbcac` by two instruments that share no input: GitHub's dependency graph
    reported 31 parsed manifests (34 on 2026-09-28; the 15 pip ones unchanged) and this
    file is absent from all of them, and none of the Dependabot alerts the API returned
    (108 on 2026-09-19, 106 on 2026-09-28) names it. Its compile input
    `environments/requirements-lock.in` IS parsed and HAS raised two alerts, but that
    covers the constraint layer only partly: an exact pin there is checked at its own
    version, but a `>=` floor says nothing about the version the lock resolves to. Its
    `pyjwt>=2.14.0` floor raised no alert for GHSA-42vr-xj54-vc7v (published
    2026-09-30), which covers the 2.14.0 the lock shipped.
  - **Severity:** Medium, and for DETECTION only. This is the file CI installs from in both
    the `pip-audit` and `python-sbom` jobs of `.github/workflows/security.yml` (via
    `pip install --require-hashes --no-deps`), so an advisory affecting only the version
    pinned here, and not a version any parsed manifest declares, would not appear in the
    Security tab.
  - **Mitigation:** the closure is audited, just not alerted on. The `pip-audit` job's
    "Install the pinned lockfile (resolver-free) for auditing" step installs this lock and
    the "Audit installed dependency set" step that follows audits the resulting environment;
    the comment above them records why the `pip-audit -r environments/requirements.lock`
    form is deliberately not used. `tools/check_lockfile_freshness.py`, whose
    `LOCKFILE_PAIRS` names this exact `.in`-to-`.lock` pair, fails when a package the `.in`
    pins with `==` is missing from the lock or at another version, or when one it floors
    with `>=` sits below that floor in the lock; `tools/check_hash_pins.py` separately
    requires hash pins. `tools/check_lock_manifest_coverage.py` (CI job `Locked packages are
    Dependabot-visible`) fails if any distribution pinned here is declared in no parsed
    manifest, judged by a filename rule calibrated against the live graph, so every locked
    package is Dependabot-visible by name; it does not compare versions. **Stated
    precisely, because the direction matters:** that `pip-audit` job is named "(advisory)"
    and is not a required status check, so this mitigation fails that job red on an
    unaccepted advisory against a locked package but does not gate a merge.
  - **Suppression:** none, and none is possible. Nothing is dismissed; the alerts are never
    generated in the first place.
  - **Re-review trigger:** if the `pip-audit` job stops installing this lock or is removed;
    if `tools/check_lockfile_freshness.py` is retired, since the `.in`-to-`.lock`
    propagation is what makes the covered layer meaningful; or if
    `tools/check_lock_manifest_coverage.py` is retired; or if GitHub's dependency graph
    starts parsing this file, at which point this entry should be RETIRED rather than
    re-reviewed. Renaming the file to `environments/requirements-lock.txt` was considered;
    since every tracked `requirements*.txt` is parsed, it would very likely close the gap
    directly. It is not done here because 29 tracked files name this path at `26a36521`,
    and every one that depends on the name would have to change in the same commit: among
    them the `Dockerfile`, `singularity.def` and `.dockerignore`, the `security.yml`,
    `iedb_benchmark.yml` and `lock_manifest_coverage.yml` workflows, and
    `tools/check_hash_pins.py`, `tools/check_lock_manifest_coverage.py`,
    `tools/check_lockfile_advisories.py`, `tools/check_lockfile_freshness.py` and
    `tools/update_dependencies.py`. `scripts/check_doc_commit_refs.py` also names its
    basename.

- **The required Bandit check reads a project `.bandit` file from the pull request's own
  tree (a gate-integrity gap, not a vulnerability in a package):** **RESOLVED - no longer
  risk-accepted.** The gap closed when the maintainer merged the pull request that made
  the `Run Bandit` step of `.github/workflows/security.yml` pass `--ini /dev/null`, which
  is the first of this acceptance's two lapse conditions; that pull request also marked
  this entry. The entry is kept as the record of the acceptance, as its own
  expiry clause asks, and, apart from this preface and the Resolution item, it was
  written before that change and is kept as written. Written on 2026-12-02
  (UTC) in a documentation pull request whose route the maintainer ruled that day; the
  acceptance takes effect when the maintainer merges that pull request, and runs until the
  `Run Bandit` step of `.github/workflows/security.yml` passes `--ini /dev/null`, or until
  2026-12-18 (UTC), whichever comes first. bandit 1.9.4, which that step installs from
  `environments/requirements-security.txt`, searches every scan target for a file named
  `.bandit` before it applies `-x`, and takes the options that file sets wherever the
  command line leaves them at their defaults (read from that version's source, in the wheel
  whose sha256 begins f89ffa66, which `environments/requirements-security.txt` pins, on
  2026-12-02; not run end to end on Linux for this entry). The step passes no `--ini`, so a
  pull request that adds such a file, at any depth and including under the excluded `tests/`
  tree, can narrow or switch off the tests the job runs, or name a config file or a
  baseline, and leave `Bandit Security Scan`, one of the ruleset's required status checks,
  green. Two such files make bandit exit 2, which fails the job.
  - **Identifiers:** none. This is a gap in a CI gate rather than an advisory against a
    package, so no advisory id applies. Found by an internal audit on 2026-11-04.
  - **Resolution:** the `Run Bandit` step now runs `bandit -r . -ll --ini /dev/null -x
    ./tests/,./.ci_test_venv/,./.venv/,./build/`. Given `--ini`, bandit 1.9.4 skips its
    search of the scan targets for `.bandit` and reads only the file named; `/dev/null`
    holds no `[bandit]` section, so bandit logs "Unable to parse config file" and loads no
    option from it (read from that version's source on 2026-12-03, in an installed copy of
    1.9.4). So no `.bandit` file under the scan target is read, including one under the
    excluded `tests/` tree. The same pull request changed the Bandit command that
    `tests/test_scanner_configs_are_root_only.py` pins to carry `--ini /dev/null`, so that
    test fails if the step drops it or names another file, and added the same flag to the
    `Makefile`'s `bandit` target. Measured on 2026-12-03 with bandit 1.9.4 on Windows, where
    an empty file and Git Bash's `nul` stood in for `/dev/null`: a planted `tests/.bandit`
    skipping B307 made a scan with one planted B307 finding exit 0 without `--ini` and exit
    1 with it. The Linux confirmation the Fix item asks for was not run. The test's check
    for a tracked `.bandit` stays as a second layer. This change does not close what the
    Mitigation item says the test does not read, such as a different `bandit` that an
    earlier step installs or what an earlier step writes to the job's environment, nor an
    edit to the test itself.
  - **Scope:** the `bandit` job of `.github/workflows/security.yml` (check context `Bandit
    Security Scan`). No `.bandit` file is tracked, so the check is not silenced today; the
    exposure is a future pull request that adds one. Such a pull request also fails the
    required `test (3.13)` check, unless the same pull request edits
    `tests/test_scanner_configs_are_root_only.py` or stops it from running, for example
    through pytest's configuration or the `test (3.13)` job's command.
  - **Severity:** Medium (gate integrity). No package or shipped code is affected today; the
    risk is that a change carrying a real Bandit finding merges with a green required check.
  - **Why the 30-day target (2026-12-04 (UTC), counted from the audit's date) will be
    missed:**
    the fix is planned, not declined, and is due by the expiry below. Its workflow half is a
    change under `.github/workflows/` that has not been made, and it must change, in the
    same commit, the Bandit command that `tests/test_scanner_configs_are_root_only.py` pins
    and the cases in that test built from it, or the required `test (3.13)` check fails.
  - **Mitigation (partial):** `tests/test_scanner_configs_are_root_only.py`, which the
    required `test (3.13)` check runs, fails if a file named `.bandit` is tracked at any
    depth, or if the bandit command in `.github/workflows/security.yml` sets any option
    differently from the one it pins. It reads tracked file names and the Bandit step in
    `security.yml`, with its job's and the workflow's settings. It does not read a `.bandit`
    that an earlier step of the job writes during the run, a different `bandit` that an
    earlier step installs, or what an earlier step writes to the job's environment, and the
    same pull request can edit the test or stop it from running. A reviewer would see either
    change in another author's pull request; the maintainer's own pull requests need no
    review. `CodeQL Static Analysis` is also required, at the status check and through the
    ruleset's code-scanning rule, and a `.bandit` file does not configure it; it runs its
    own queries rather than Bandit's tests, and how far the two overlap has not been
    measured. Pull requests from authors other than the maintainer and Dependabot need an
    approving review from an owner, member or collaborator before `Require human review`
    passes, and a reviewer can see an added `.bandit` in the diff. Neither of those two
    covers the maintainer's own pull requests: the overlap with CodeQL is unmeasured, and no
    review is required for them, so they are CI-reviewed only (see the Triage section
    above). The `Semgrep Custom Rules (blocking)` job and Ruff's `S` rules in the `lint` job
    flag some of the same patterns, but neither is a required status check.
  - **Fix:** add `--ini /dev/null` to the `Run Bandit` step, so no `.bandit` file can supply
    bandit's options, and in the same commit update the quoted command in the `Makefile` and
    the Bandit command `tests/test_scanner_configs_are_root_only.py` pins, together with
    that test's cases that spell the old command out. Confirm on Linux that a planted
    `.bandit` then no longer silences a planted finding.
  - **Suppression:** none. Nothing is dismissed.
  - **Expiry and re-review trigger:** this acceptance lapses when the step passes `--ini
    /dev/null` on `main`, or on 2026-12-18 (UTC), 14 days after that target as the
    websockets entry sets its own, whichever comes first, and does not renew without a new
    dated maintainer decision. When it lapses, mark it resolved or expired here rather than
    deleting it. Re-review at once if any `.bandit` file is tracked, if the Bandit step's
    command or pinned version changes, if `Bandit Security Scan` leaves the ruleset's
    required status checks, or if `tests/test_scanner_configs_are_root_only.py` stops
    checking for a tracked `.bandit` or stops running in the required `test (3.13)` check.

- **No advisory signal for GitHub Actions pinned by commit SHA (a detection gap in the
  alerting surface, with one case already found):** **RESOLVED - no longer risk-accepted.**
  The change that adds this note adds the job the Fix item below asks for: the daily
  `Advisories for pinned actions` job of `.github/workflows/advisory_watch.yml` runs
  `tools/watch_action_advisories.py`, which reads every `uses:` pin and asks each action's
  own repository and GitHub's advisory database about it. Its tests hold the affected pin
  this entry describes: v1.14.2 is reported and v1.14.3 is not. Two limits remain. It
  trusts the version in the pin's comment and does not check that the SHA is that release,
  and it does not see an advisory filed only against npm, Go or container code that an
  action bundles. The acceptance itself had expired on 2026-12-18 (UTC) and was not
  renewed, so the gap was open and unaccepted from then until that change merged. Apart
  from this note the entry is kept as written. Written on 2026-12-02 (UTC) in a
  documentation pull request whose route the maintainer ruled that day; the acceptance takes
  effect when the maintainer merges that pull request, and runs until a scheduled job on
  `main` checks every pinned action against published advisories, or until 2026-12-18 (UTC),
  whichever comes first. Every `uses:` line in `.github/workflows/` pins a full commit SHA,
  as GitHub's "Secure use reference" advises ("Pin actions to a full-length commit SHA"),
  and the same page states that Dependabot "will not create alerts for actions pinned to SHA
  values" (section "Monitoring the actions in your workflows"; read from GitHub's
  documentation source on 2026-12-02). So an advisory against an action this repository runs
  raises no alert here: as of 2026-12-02, none of the 205 Dependabot alerts ever raised on
  this repository, in any state, is for the `actions` ecosystem.
  - **Identifiers:** none. This is a gap in the alerting surface rather than an advisory
    against a package, so no advisory id applies. Found by an internal audit on 2026-11-04,
    about five days after GitHub's advisory database published an advisory (first published
    in the action's own repository nine days before the database entry) covering the
    then-pinned release of a publishing action, with no alert raised for it. That advisory
    is `GHSA-5xjx-3w67-w9x9` on `pypa/gh-action-pypi-publish`, which GitHub rates critical
    (title: "pypi-publish action revocation of CA in the chain that Sigstore uses in Trusted
    Publishing and Digital Attestations for PyPI"), affecting `<= 1.14.2`, fixed in 1.14.3:
    the repository advisory is dated 2026-10-21 (UTC) and the database entry 2026-10-30
    (UTC). The pin was 1.14.2 until Dependabot's version-update pull request #829 moved it
    to 1.14.3, merged on 2026-11-07 (UTC). The release workflow's publish job runs that
    action with `id-token: write`, behind the repository variable `PYPI_PUBLISH` (its value
    was not readable for this entry), so the pinned release was in the advisory's range (it
    had been since early August 2026, when v1.14.2 was pinned), and from the advisory's
    publication on 2026-10-21 until #829 merged no alert was raised for it; whether that was
    exploitable here was not measured.
  - **Scope:** on `main` at 14869728, every action pinned in `.github/workflows/`: 79
    `uses:` lines, all pinned to a full commit SHA, over 17 distinct action and version
    pairs in 15 repositories. A manual check on 2026-12-02 (UTC) of all 64 reviewed GitHub
    Advisory Database entries in the `actions` ecosystem (newest published 2026-11-10) found
    none whose affected range covers a pinned version: four of them name a repository this
    one pins, and each pinned version, checked against its tag, is outside the range. That
    check does not see advisories filed only in an action's own repository (the advisory
    above was in that state for nine days), or against the npm, Go or container code an
    action bundles.
  - **Severity:** Medium, the grade the 2026-11-04 internal audit gave the gap. The one case
    found so far, `GHSA-5xjx-3w67-w9x9`, is rated critical, and the pin was an affected
    version throughout: v1.14.2 had been the pin on `main` since PR #196 merged on
    2026-08-04, every earlier SHA pin (v1.14.1, v1.14.0 and v1.9.0) was also at or below
    1.14.2, the advisory was public from 2026-10-21 (repository) and 2026-10-30 (database),
    and the pin moved on 2026-11-07. Counted from #196's merge (2026-08-04T22:46:04Z) to
    #829's merge (2026-11-07T19:41:46Z), the pin was v1.14.2 for 77 days 18 hours before
    the repository advisory was published and for 17 days 2 hours after it. Whether the
    release workflow published at any time in that period was not measured. By the Severity
    table above a critical finding carries a 48-hour target; this pin moved just under 8
    days after the database entry and 17 days after the repository advisory, and the entry
    sets no clock origin for that comparison.
    A pinned action runs with its job's permissions, and some jobs hold write
    scopes (as of 14869728; every workflow's top-level `permissions` is read-only):
    `id-token: write` in `release.yml` (two jobs) and `scorecard.yml`, `contents: write` and
    `attestations: write` in `release.yml`, `packages: write` in `docker.yml`, `issues:
    write` in `iedb_benchmark.yml`, and `security-events: write` in `scorecard.yml` and
    `security.yml`.
  - **Why the 30-day target (2026-12-04 (UTC), counted from the audit's date) will be
    missed:**
    the checker is not yet built, and the scheduled job that would run it is a workflow
    change that has not been made.
  - **Mitigation (partial):** Dependabot version updates for the `github-actions` ecosystem
    run weekly, with a seven-day cooldown, and propose newer releases of the pinned actions
    in one grouped pull request. That picks up fixes shipped as new releases, but it runs on
    a schedule, not on advisories, and the case above shows the lag: that pin stayed in the
    affected range until #829 merged on 2026-11-07 (UTC). Every workflow declares top-level
    `permissions`. The advisory check above was made by hand and is repeated only when
    someone runs it; no schedule runs it. GitHub's documentation also describes dependency
    review as screening actions that a pull request adds or updates, and the
    `dependency-review` job (pull requests only, advisory) runs here; whether it flags a
    vulnerable SHA-pinned action was not measured.
  - **Fix:** a checker that fetches advisories for the pinned actions, including ones filed
    in their own repositories, evaluates each affected range locally against the pinned
    version, and fails on a match, tested against a pin known to be affected; then a
    scheduled workflow job that runs it.
  - **Suppression:** none, and none is possible. No alert is generated to dismiss.
  - **Expiry and re-review trigger:** this acceptance lapses when a scheduled job on `main`
    runs that check, or on 2026-12-18 (UTC), 14 days after that target as the websockets
    entry sets its own, whichever comes first, and does not renew without a new dated
    maintainer decision. When it lapses, mark it resolved or expired here rather than
    deleting it. Re-review at once if any action is pinned by tag instead of SHA, if a job
    that runs a pinned action gains a write scope or `id-token: write` that the Severity
    bullet does not list, or if GitHub starts alerting on SHA-pinned actions.

- **fastjsonschema: three unfixed advisories, none reachable through nbformat
  (GHSA-4cv5-8hf8-jcq6, GHSA-36vg-4xc4-c286, GHSA-m93g-h9gg-h869):** Risk-accepted on
  2026-12-31 (UTC) by maintainer decision, until upstream publishes a release each
  advisory's affected range excludes. **Read the Severity note below before renewing: two of
  the three sit above the severity band this register's own table calls risk-acceptable.**
  - **Identifiers and source:** all three were published by the upstream maintainer
    (`horejsek`) on 2026-12-31 (UTC) as **repository** advisories on
    `horejsek/python-fastjsonschema`, reachable at
    `https://github.com/horejsek/python-fastjsonschema/security/advisories/<id>`. None
    carries a CVE id, none is in GitHub's global advisory database, and PyPI's feed reported
    fastjsonschema 2.21.2, 2.22.1, 2.22.2 and 2.22.3 as clean on the same day. Both
    pip-audit steps therefore pass and report nothing; `advisory_watch.yml`'s `packages` job,
    which reads each upstream repository's own advisory listing, is the only gate that sees
    them. A fourth advisory of the same batch, GHSA-pjxj-h9q3-8gpw (Critical, code injection
    via an unescaped property name in boolean `dependencies`), **is fixed** and is not
    accepted here: it lists 2.22.2 as the patched version, and the pins were raised past it
    on 2026-12-31.
  - **Scope:** fastjsonschema 2.22.3, PyPI's newest release, pinned in
    `environments/requirements.lock`, `environments/requirements-ci.txt` and
    `environments/requirements-ci-render.txt`. Every pin is transitive through `nbformat`;
    no tracked file imports or calls fastjsonschema (`git grep -n fastjsonschema -- '*.py'`
    returns nothing outside tests and workflow comments).
  - **Severity:** GHSA-4cv5-8hf8-jcq6 is **Critical** (CWE-94), GHSA-m93g-h9gg-h869 is
    **High** (CWE-1333), GHSA-36vg-4xc4-c286 is **Moderate** (CWE-436). Under
    **Severity -> action** only a Medium is "risk-acceptable with written justification";
    Critical requires "patch or documented mitigation before the next merge to `main`" within
    48 hours and High "patch or mitigation within the current release cycle" within 7 days.
    No patched release exists for any of the three, so the mitigation relied on is the
    measured non-reachability recorded next, and this entry is that documentation. The
    Moderate is covered by the 30-day Medium target, which from the 2026-12-31 publication
    runs to 2027-01-30 (UTC); the other two are accepted on the strength of the measurement
    rather than of a timetable, which is why this entry carries the earlier of the two dates.
  - **Not reachable in SESTRAV as measured on 2026-12-31 (UTC).** fastjsonschema compiles a
    JSON Schema into Python source and `exec()`s it; every one of these three needs something
    in the compiled schema or in the compile call that nbformat does not supply.
    - `nbformat/json_compat.py` calls `fastjsonschema.compile(schema)` with **no**
      `detailed_exceptions` argument, so it keeps the default `True`.
      GHSA-4cv5-8hf8-jcq6's own write-up states that with the default the payload does not
      execute and that only `detailed_exceptions=False` is affected. That is the whole of
      the Critical's trigger condition, and nothing here sets it.
    - The only schemas compiled are the eight nbformat ships
      (`nbformat/v3/nbformat.v3.schema.json` and `nbformat/v4/nbformat.v4*.schema.json`).
      Measured across all eight: **zero `$id` keys**, so GHSA-36vg-4xc4-c286's colliding
      scopes cannot exist; **zero `format` keys**, so GHSA-m93g-h9gg-h869's `email` pattern
      is never compiled; and **no `dependencies` keyword**, so the sink of the fixed
      GHSA-pjxj-h9q3-8gpw is absent from them as well.
    - The schemas are shipped by nbformat and selected by notebook format version, not
      supplied by any input SESTRAV reads. All three advisories require control over the
      schema or the compile call; a notebook can influence only the document validated
      against a fixed schema.
  - **Mitigation:** none is available upstream and none is applied here. No patched release
    exists for any of the three as of 2026-12-31 (UTC); 2.22.3 is PyPI's newest.
  - **Suppression:** `environments/accepted_advisories.toml` gains nine entries, one per
    (advisory, lock) above, each pointing back to this entry. GHSA-m93g-h9gg-h869's
    affected-versions field is prose naming a master commit rather than a version range, so
    the watch reports it UNPARSABLE and an acceptance cannot clear that row; it also has a
    row in `environments/acknowledged_advisory_rows.toml` whose reason points here. Nothing
    is dismissed in the Security tab and no `--ignore-vuln` flag is used.
  - **Expiry and re-review trigger:** this acceptance lapses when upstream publishes a
    release excluding an advisory's range, or at 2027-01-30 (UTC), whichever comes first,
    and does not renew without a new dated maintainer decision. Re-review at once if any
    tracked file calls fastjsonschema directly, if anything sets `detailed_exceptions=False`,
    if nbformat starts shipping a schema carrying `$id` or `format`, if a schema from
    outside the repository is ever compiled, or if any of the three is assigned a CVE or
    enters GitHub's global database, at which point pip-audit will report it too.

- **Pillow: ImageMath integer divide and modulo trap on INT32_MIN / -1
  (GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940):** Risk-accepted on 2026-12-29 (UTC) by maintainer
  decision, until Pillow publishes a release the advisory's affected range excludes. Per the
  advisory, `ImageMath`'s `DIV_I` and `MOD_I` macros guard only against a zero divisor
  (`src/_imagingmath.c:86` and `:89`, instantiated over `INT32` at `:125-126`), so
  `INT32_MIN / -1` and `INT32_MIN % -1` overflow and raise a hardware divide exception. A
  mode-`I` image carrying `INT32_MIN` is obtainable from a crafted TIFF (`SampleFormat=2`,
  `BitsPerSample=32`), so an application that evaluates an ImageMath divide or modulo
  against a `-1` operand can be crashed.
  - **Identifiers:** `GHSA-rr9w-vmjp-9cg9`, published 2026-12-22 (UTC), alias
    `CVE-2026-137940`. pip-audit's OSV feed reports it against pillow 13.0.0 under the id
    `CVE-2026-137940`, which is therefore the `id` the
    `environments/accepted_advisories.toml` entries carry.
  - **Scope:** pillow 13.0.0, which OSV names as the last affected version and which is
    still PyPI's newest release (uploaded 2026-10-16). Pinned in `requirements.txt`,
    `environments/requirements.lock`, `environments/requirements-api.txt` and
    `environments/requirements-demo.txt`; no other tracked lock pins pillow. Every pin is
    transitive: the locks record it as required by `matplotlib`, the demo lock by
    `matplotlib` and `streamlit`, and `environments/requirements-lock.in:75` carries the
    `pillow>=13.0.0` floor raised on 2026-10-22 (UTC) for the nine advisories 13.0.0 fixed
    (corrected 2026-12-30: this read 2026-10-19).
  - **Severity:** Medium (CVSS 4.0 base 5.7,
    `CVSS:4.0/AV:L/AC:H/AT:P/PR:N/UI:P/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N`; GitHub's advisory
    database labels it Moderate), CWE-190. The vector is local, needs user interaction, and
    carries availability impact only: the outcome is a crash, not memory disclosure or code
    execution. Under **Severity -> action** a Medium is risk-acceptable with written
    justification on a 30-day target, which from the 2026-12-22 publication runs to
    2027-01-21 (UTC).
  - **Not reachable in SESTRAV as measured on 2026-12-29 (UTC).** The flaw needs a call into
    `ImageMath` over an image the caller did not produce. No tracked Python file imports PIL
    at all: `git grep -n -E 'ImageMath|from PIL|import PIL|Image\.open' -- '*.py'` returns
    nothing. Pillow is present only because matplotlib requires it, and the eight tracked
    files that import matplotlib - `app/demo.py`, `figures/make_figure1.py`,
    `figures/make_figure2.py`, `functions/stage4_immunogenicity_scoring.py`,
    `src/calibration_analysis.py`, `src/external_benchmark_comparison.py`,
    `src/shap_analysis.py` and `src/training_plots.py` - all set the `Agg` backend and
    write figures SESTRAV has just rendered. None reads an image the pipeline did not write
    and none evaluates an ImageMath expression. The Streamlit demo has no file or image
    input (`app/` contains no `file_uploader`, `st.image` or `Image.` call), and the
    pipeline's only data inputs are FASTA, CSV and YAML, so no tracked path opens a TIFF.
  - **Mitigation:** none is available and none is needed. OSV lists no patched release and
    names 13.0.0 as the last affected version, and 13.0.0 is still PyPI's newest as of
    2026-12-29 (UTC), so there is no version to move to.
  - **Suppression:** `environments/accepted_advisories.toml` gains four entries for
    (`CVE-2026-137940`, `pillow`), one per lock above, each pointing back to this entry. The
    entry with no `lock` field covers `environments/requirements.lock` and is the one the
    fail-closed `tools/check_lockfile_advisories.py` step reads; the other three cover the
    `tools/audit_all_locks.py` step, which has failed the job since 2026-12-30. Nothing is
    dismissed in the Security tab and no `--ignore-vuln` flag is used. Scorecard's
    `Vulnerabilities` check reads OSV and reports this advisory as code scanning alert #15,
    which holds that check at 9 of 10. That alert is left open and no `osv-scanner.toml`
    ignore entry is created, for the reason above; Scorecard's own remediation text offers
    that file as the way to silence the finding, so the decision not to use it is recorded
    here rather than left to be rediscovered. The three fastjsonschema advisories accepted
    alongside this one do not appear in that alert, because they are repository advisories
    that the global advisory database and OSV do not carry.
  - **Expiry and re-review trigger:** this acceptance lapses when Pillow publishes a release
    that the advisory's affected range excludes, or at 2027-01-21 (UTC), the end of the
    30-day Medium target from publication, whichever comes first, and does not renew without
    a new dated maintainer decision. When it lapses, mark it resolved or expired here rather
    than deleting it. Re-review at once if any tracked file imports PIL, evaluates an
    ImageMath expression, or opens an image the pipeline did not write; if the advisory gains
    a patched version, a higher severity or a remote vector; or if a lock begins pinning
    pillow for a reason other than matplotlib or streamlit.
