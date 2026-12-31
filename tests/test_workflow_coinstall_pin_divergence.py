"""No workflow job may introduce a NEW cross-file pin divergence.

A single CI job often installs several hash-pinned requirement files into ONE
environment, in sequence. Each file is internally consistent and
``--require-hashes`` verifies it, but nothing checks the LAYERING: when two files
in the same job pin the same package to different versions, the last install
silently wins and the job ends on a version that satisfies only one of them.

The motivating case, measured 2026-09-23. ``ci.yml``'s ``test`` job installs five
files, and ``packaging`` walks ``26.3 -> 25.0 -> 26.2 -> 26.3`` across them. The
pytest run and both ``snakemake --dry-run`` gates sit in the ``26.2`` window,
while ``snakemake==9.27.0`` declares ``packaging<26,>=24.0`` in its own wheel
metadata - so that job runs snakemake against a version its metadata forbids.
``pip`` prints the conflict (steps without ``--no-deps`` run the check) and then
returns 0, so the step passes and the log line sits inside a collapsed section.

No gate saw it, and the reason is structural rather than an oversight:
``tools/check_hash_pins.py`` has no version logic at all, and
``tools/check_lockfile_freshness.py`` compares each ``.in`` against its OWN
compiled ``.txt`` - vertical, never horizontal. ``tools/update_dependencies.py``
compiles each file independently with no shared constraints file, which is the
root cause. There is no ``pip check`` anywhere in the repository.

Severity of the motivating case is metadata-only: the DAG dry-run exits 0 in a
venv holding exactly ``packaging 26.2`` with ``snakemake 9.27.0``, snakemake's five
``packaging`` imports are all function-local and use only ``packaging.version``, and
three of the five sit in its conda and singularity deployment modules. So this test
is regression insurance recorded while green, the same footing as
``tests/test_dependency_floors_match_pins.py``, whose docstring says as much.

**This is a RATCHET, not a clean-slate assertion.** Nine packages diverge, in
five of the nine co-install groups, as re-measured on 2026-11-22 (fourteen when
this test was written); failing on those today would
only add a red test nobody can clear. ``KNOWN_DIVERGENCES`` records them, and
the two tests below pin the boundary in BOTH directions: a package that starts
diverging fails, and a package that stops diverging also fails, so the baseline
can only be changed deliberately. Versions are deliberately NOT recorded -
Dependabot moves them constantly, and a version bump inside an already-known
divergence is not new information, while a newly diverging PACKAGE always is.

Scope limits, stated because they bound what a pass means. Only ``-r FILE``
installs inside a ``run:`` block that mentions ``pip install`` are seen, so a
dependency installed by bare name is invisible here. A job that creates its own
virtualenv mid-run would be treated as one environment and is not modelled; no
job in this repository does that today.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml", reason="needs PyYAML to parse the workflows")

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO_ROOT / ".github" / "workflows"

_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s\\;]+)")
_REQ = re.compile(r"-r\s+(\S+\.(?:txt|lock))")

# Measured 2026-09-23 and re-derived independently 2026-09-24. Every entry is a
# package pinned to two or more versions within one (workflow, job) group. To
# change this baseline, re-run the derivation and say in the commit message which
# direction moved and why. certifi left all five groups on 2026-10-21, when every
# lock that carries it moved to 2026.10.19 for GHSA-6q48-6c7w-9gw2.
# typing-extensions left the four groups that held it on 2026-10-23, when
# pydantic 2.14.1 (which requires typing-extensions>=4.16.0) moved
# environments/requirements-ci.txt from 4.15.0 to 4.16.0.
# filelock left security.yml:pip-audit on 2026-10-24. That job installs
# environments/requirements-pip-audit.txt (filelock 3.29.4) and
# environments/requirements.lock (3.32.0) together, and both moved to 4.2.4 for
# CVE-2026-112940, CVE-2026-112907 and CVE-2026-112913.
# platformdirs left ci.yml:test and security.yml:pip-audit on 2026-11-22, when
# every lock that carries it moved to 4.14.8 for its repository advisories:
# environments/requirements-ci.txt (4.9.6) and requirements-ci-render.txt
# (4.11.1, edited by hand) in the first job, environments/requirements.lock
# (4.11.3) and requirements-pip-audit.txt (4.10.0) in the second.
KNOWN_DIVERGENCES: dict[str, frozenset[str]] = {
    "ci.yml:compat": frozenset({
        "annotated-types", "charset-normalizer", "idna",
        "packaging",
    }),
    # fastjsonschema left this group on 2026-12-31: requirements-ci.txt moved UP from
    # 2.21.2 to 2.22.3 to clear GHSA-pjxj-h9q3-8gpw (critical), and
    # requirements-ci-render.txt moved up from 2.22.2 to the same 2.22.3, so the two
    # files this job co-installs now agree.
    "ci.yml:test": frozenset({
        "annotated-types", "charset-normalizer",
        "idna", "nbformat", "packaging",
        "pygments", "rpds-py", "traitlets",
    }),
    "fuzzing.yml:fuzz": frozenset({
        "annotated-types", "charset-normalizer", "idna",
        "packaging",
    }),
    "security.yml:pip-audit": frozenset({
        "charset-normalizer", "packaging",
    }),
    "sestrav_verify_benchmarking.yml:verify-benchmark": frozenset({
        "annotated-types", "charset-normalizer", "idna",
        "packaging",
    }),
}

# Anti-vacuity anchors. Without these, a parser that silently stops matching
# would make every assertion below trivially true: no groups found means no
# divergence found means green. These are the shapes that must keep resolving.
MIN_GROUPS = 6
LARGEST_GROUP = "ci.yml:test"
LARGEST_GROUP_MIN_FILES = 5


def _normalise(name: str) -> str:
    return name.lower().replace("_", "-").replace(".", "-")


def _pins(rel: str) -> dict[str, str]:
    path = REPO_ROOT / rel
    if not path.is_file():
        return {}
    pins: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = _PIN.match(stripped)
        if match:
            pins.setdefault(_normalise(match.group(1)), match.group(2))
    return pins


def _requirement_files(run: str) -> list[str]:
    """Requirement files a `run:` block installs, in order, de-duplicated.

    Backslash continuations are joined first: CI writes `pip install ... \\` then
    `-r file` on the next line, and a naive per-line scan would either miss that
    or pick up a `-r` belonging to some other command.
    """
    joined = run.replace("\\\n", " ")
    found: list[str] = []
    for line in joined.splitlines():
        if "pip install" not in line:
            continue
        for match in _REQ.finditer(line):
            rel = match.group(1).lstrip("./")
            if rel not in found:
                found.append(rel)
    return found


def _coinstall_groups() -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    for workflow in sorted(WORKFLOWS.glob("*.yml")):
        document = yaml.safe_load(workflow.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            continue
        for job_name, job in (document.get("jobs") or {}).items():
            if not isinstance(job, dict):
                continue
            files: list[str] = []
            for step in job.get("steps") or []:
                if not isinstance(step, dict):
                    continue
                run = step.get("run")
                if not isinstance(run, str) or "pip install" not in run:
                    continue
                for rel in _requirement_files(run):
                    if rel not in files:
                        files.append(rel)
            if len(files) >= 2:
                groups[f"{workflow.name}:{job_name}"] = files
    return groups


def _measured_divergences() -> dict[str, frozenset[str]]:
    out: dict[str, frozenset[str]] = {}
    for group, files in _coinstall_groups().items():
        versions: dict[str, set[str]] = {}
        for rel in files:
            for name, version in _pins(rel).items():
                versions.setdefault(name, set()).add(version)
        diverging = {n for n, v in versions.items() if len(v) > 1}
        if diverging:
            out[group] = frozenset(diverging)
    return out


def test_group_discovery_is_not_vacuous() -> None:
    groups = _coinstall_groups()
    assert len(groups) >= MIN_GROUPS, (
        f"only {len(groups)} co-install group(s) found, expected at least "
        f"{MIN_GROUPS}; the workflow parser has probably stopped matching, which "
        "would make every other assertion in this file vacuously true."
    )
    assert LARGEST_GROUP in groups, (
        f"{LARGEST_GROUP} was not discovered; it is the job that layers the most "
        "requirement files and is the reason this test exists."
    )
    assert len(groups[LARGEST_GROUP]) >= LARGEST_GROUP_MIN_FILES, (
        f"{LARGEST_GROUP} resolved to {len(groups[LARGEST_GROUP])} file(s), "
        f"expected at least {LARGEST_GROUP_MIN_FILES}: "
        f"{groups[LARGEST_GROUP]}"
    )


def test_no_new_cross_file_pin_divergence() -> None:
    measured = _measured_divergences()
    new: list[str] = []
    for group, packages in sorted(measured.items()):
        known = KNOWN_DIVERGENCES.get(group, frozenset())
        for package in sorted(packages - known):
            new.append(f"{group} -> {package}")
    assert not new, (
        "NEW cross-file pin divergence. Each entry names a package pinned to two "
        "different versions among the requirement files one CI job installs into "
        "the same environment, so the last install silently wins:\n  "
        + "\n  ".join(new)
        + "\nFix the pin in whichever file is behind, or add it to "
        "KNOWN_DIVERGENCES with a note saying why it is acceptable."
    )


def test_known_divergences_have_no_stale_entries() -> None:
    measured = _measured_divergences()
    stale: list[str] = []
    for group, packages in sorted(KNOWN_DIVERGENCES.items()):
        found = measured.get(group)
        if found is None:
            stale.append(f"{group} -> entire group no longer diverges")
            continue
        for package in sorted(packages - found):
            stale.append(f"{group} -> {package}")
    assert not stale, (
        "KNOWN_DIVERGENCES records divergences that no longer exist. That is "
        "good news, but the baseline must shrink deliberately rather than drift, "
        "so remove these entries:\n  " + "\n  ".join(stale)
    )
