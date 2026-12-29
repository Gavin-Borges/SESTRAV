"""The CodeQL job analyses the workflow files as well as the Python code.

Until this test, security.yml's CodeQL job named `python` alone, so CodeQL never read
.github/workflows/ for expression injection, untrusted checkout or excessive
permissions, although jobs there hold the release and publishing permissions.

The job's name is pinned too. `CodeQL Static Analysis` is a required status check on
ruleset 16846770, matched by exact string: turning the job into a per-language matrix
would report `CodeQL Static Analysis (python)` instead, and the required context would
stay pending on every pull request.
"""

from __future__ import annotations

from pathlib import Path

import yaml

SECURITY_YML = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "security.yml"


def _codeql_job() -> dict:
    return yaml.safe_load(SECURITY_YML.read_text(encoding="utf-8"))["jobs"]["codeql"]


def test_codeql_analyses_python_and_actions() -> None:
    inits = [
        step["with"]
        for step in _codeql_job()["steps"]
        if step.get("uses", "").startswith("github/codeql-action/init@")
    ]
    assert len(inits) == 1
    languages = {part.strip() for part in inits[0]["languages"].split(",")}
    assert {"python", "actions"} <= languages
    assert inits[0]["queries"] == "security-extended"


def test_codeql_stays_one_job_under_its_required_name() -> None:
    job = _codeql_job()
    assert job["name"] == "CodeQL Static Analysis"
    assert "strategy" not in job
