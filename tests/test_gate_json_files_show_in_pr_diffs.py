"""The JSON files that hold a gate's pinned content show their diffs in a pull request.

`.gitattributes` marks every `*.json` file `linguist-generated=true`, and GitHub hides a
generated file's diff by default (GitHub Docs, "Customizing how changed files appear on
GitHub"). Three JSON files hold what a reviewer must read to see a gate being weakened:
the pinned line content that scripts/check_doc_line_citations.py checks, the bindings
that scripts/check_qualifier_bindings.py enforces, and the corpus provenance sidecar that
tools/check_dataset_provenance.py compares. Each is unmarked with `-linguist-generated`,
the form those docs give for unmarking a file, which `git check-attr` reports as `unset`.

docs/sbom.json is the control: it is rewritten whenever a lock is regenerated, so it
stays collapsed, which is why the unmarking names three files rather than docs/*.json.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SHOWN = (
    "docs/line_citations.json",
    "docs/qualifier_bindings.json",
    "data/immunogenicity_dataset_v5_provenance.json",
)
COLLAPSED = "docs/sbom.json"


def _linguist_generated(*paths: str) -> dict[str, str]:
    """`git check-attr -z` prints path, attribute and value, each ended by a NUL."""
    if not (ROOT / ".git").exists():
        pytest.skip("not a git work tree, so git check-attr cannot read .gitattributes")
    out = subprocess.run(
        ["git", "-C", str(ROOT), "check-attr", "-z", "linguist-generated", "--", *paths],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    fields = out.split("\0")[:-1]
    assert len(fields) == 3 * len(paths), fields
    return {fields[i]: fields[i + 2] for i in range(0, len(fields), 3)}


def test_the_three_gate_files_and_the_control_exist() -> None:
    # A renamed file would leave its attribute line naming nothing, and the
    # check-attr assertions below would still pass on the old name.
    missing = [p for p in (*SHOWN, COLLAPSED) if not (ROOT / p).is_file()]
    assert missing == [], f"rename the .gitattributes line along with the file: {missing}"


def test_the_three_gate_files_are_not_collapsed_as_generated() -> None:
    assert _linguist_generated(*SHOWN) == dict.fromkeys(SHOWN, "unset")


def test_the_sbom_stays_collapsed_as_generated() -> None:
    assert _linguist_generated(COLLAPSED) == {COLLAPSED: "true"}
