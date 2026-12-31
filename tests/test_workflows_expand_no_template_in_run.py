"""No workflow may write a `${{ ... }}` expression into the text of a script.

GitHub substitutes the expression before the shell parses the script, so a value holding
shell syntax runs. Passing it through `env:` keeps it data.
"""

from __future__ import annotations

from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((REPO_ROOT / ".github" / "workflows").glob("*.y*ml"))


def expansions(text: str) -> list[str]:
    """`job / step` for every run: block that contains a template expression."""
    jobs = yaml.safe_load(text).get("jobs") or {}
    return [
        f"{job} / {step.get('name', '(unnamed step)')}"
        for job, body in jobs.items()
        for step in body.get("steps") or []
        if "${{" in str(step.get("run", ""))
    ]


def test_there_are_workflows_to_read():
    assert len(WORKFLOWS) > 10


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_no_run_block_expands_a_template(path):
    found = expansions(path.read_text(encoding="utf-8"))
    assert not found, f"{path.name}: pass these values through env: instead: {found}"


def test_the_check_sees_an_expansion_and_allows_env():
    step = "jobs:\n  a:\n    steps:\n      - name: s\n"
    assert expansions(step + "        run: echo ${{ github.ref }}\n") == ["a / s"]
    assert not expansions(step + "        env:\n          R: ${{ github.ref }}\n        run: echo $R\n")
