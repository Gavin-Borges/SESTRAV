"""The JSON files a gate checks other files against show their diffs in a pull request.

`.gitattributes` marks every `*.json` file `linguist-generated=true`, and GitHub hides a
generated file's diff by default (GitHub Docs, "Customizing how changed files appear on
GitHub"). A JSON file holding the reference a gate checks other files against, such as
pinned line content, bindings, a file list, a baseline or a recorded digest, is where a
reviewer must look to see that gate being weakened. Each is unmarked with
`-linguist-generated`, the form those docs give for unmarking a file, which
`git check-attr` reports as `unset`.

The set was derived on 2026-11-30 over all 59 tracked JSON files: `git check-attr` on
each, intersected with a `git grep` for each basename over `.github/workflows/`,
`scripts/` (its hooks included) and `tools/`, then each hit read to see whether a gate
reads the file as its reference. That gives the five files in NAMED, and every manifest
scripts/check_digest_portability.py selects. A basename grep cannot list those, because
that gate selects them by glob, so this test imports the gate's own PATTERNS and a
manifest added later is checked too. Files read only by builders, or by a gate only as
runtime input, are outside the set; files read only by tests were not searched.

docs/sbom.json is the control. It is what tools/check_sbom_freshness.py checks, against
an artifact generated from the lockfile, not a reference other files are checked
against, and it is rewritten whenever a lock is regenerated, so it stays collapsed.
"""

from __future__ import annotations

import fnmatch
import os
import subprocess
from pathlib import Path

import pytest

from scripts.check_digest_portability import PATTERNS as DIGEST_MANIFEST_PATTERNS

ROOT = Path(__file__).resolve().parents[1]

# Each holds the reference of the gate named beside it.
NAMED = (
    "docs/line_citations.json",  # scripts/check_doc_line_citations.py
    "docs/qualifier_bindings.json",  # scripts/check_qualifier_bindings.py
    "data/immunogenicity_dataset_v5_provenance.json",  # tools/check_dataset_provenance.py
    "docs/strict_typing_ratchet.json",  # tools/check_strict_typing.py --check, in ci.yml
    "data/validation_baselines.json",  # src/continuous_validation.py, in iedb_benchmark.yml
)
COLLAPSED = "docs/sbom.json"

_GIT_DISCOVERY_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")


def _git(*args: str) -> str:
    if not (ROOT / ".git").exists():
        pytest.skip("not a git work tree, so git check-attr cannot read .gitattributes")
    env = {key: value for key, value in os.environ.items() if key not in _GIT_DISCOVERY_VARS}
    # Only the TRACKED attributes are in question, so the system attributes file and a
    # per-user core.attributesFile are switched off, and check-attr runs with --cached,
    # which reads .gitattributes from the index: what the next commit records.
    env["GIT_ATTR_NOSYSTEM"] = "1"
    return subprocess.run(
        ["git", "-C", str(ROOT), "-c", f"core.attributesFile={os.devnull}", *args],
        env=env,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")


def _tracked(*pathspec: str) -> list[str]:
    return [p for p in _git("ls-files", "-z", "--", *pathspec).split("\0") if p]


def _attribute(name: str, paths: list[str]) -> dict[str, str]:
    """`git check-attr -z` prints path, attribute and value, each ended by a NUL."""
    fields = _git("check-attr", "--cached", "-z", name, "--", *paths).split("\0")[:-1]
    assert len(fields) == 3 * len(paths), fields
    return {fields[i]: fields[i + 2] for i in range(0, len(fields), 3)}


def _digest_manifests() -> list[str]:
    return [
        p
        for p in _tracked("*.json")
        if any(fnmatch.fnmatch(p, pattern) for pattern in DIGEST_MANIFEST_PATTERNS)
    ]


def _shown() -> list[str]:
    return sorted({*NAMED, *_digest_manifests()})


def test_the_named_files_the_manifests_and_the_control_exist() -> None:
    # A renamed file would leave its attribute line naming nothing, and the
    # check-attr assertions below would still pass on the old name.
    missing = [p for p in (*NAMED, COLLAPSED) if not (ROOT / p).is_file()]
    assert missing == [], f"rename the .gitattributes line along with the file: {missing}"
    assert _digest_manifests(), "the digest gate's PATTERNS select no tracked file"


def test_exactly_the_gate_reference_files_are_not_collapsed_as_generated() -> None:
    values = _attribute("linguist-generated", _tracked("*.json"))
    not_generated = {p: v for p, v in values.items() if v != "true"}
    assert not_generated == dict.fromkeys(_shown(), "unset")


def test_the_gate_reference_files_are_not_marked_binary() -> None:
    # `-diff`, or the `binary` macro that sets it, would hide the diff everywhere.
    assert [p for p, v in _attribute("diff", _shown()).items() if v == "unset"] == []


def test_the_sbom_stays_collapsed_as_generated() -> None:
    assert _attribute("linguist-generated", [COLLAPSED]) == {COLLAPSED: "true"}
