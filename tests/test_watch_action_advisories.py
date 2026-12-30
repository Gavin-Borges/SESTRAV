"""Tests for tools/watch_action_advisories.py. Offline: fake listings stand in for `gh api`."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from tools import triage_watch_report as triage
from tools import watch_action_advisories as actions
from tools import watch_upstream_advisories as watch

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
SHA = "a" * 40
PUBLISH = "pypa/gh-action-pypi-publish"


def _tree(tmp_path: Path, *uses: str) -> Path:
    lines = "\n".join(f"      - uses: {value}" for value in uses)
    (tmp_path / "w.yml").write_text(f"jobs:\n  a:\n    steps:\n{lines}\n", encoding="utf-8")
    return tmp_path


def _advisory(name: str, affected: str, patched: str | None, eco: str = "actions", **extra):
    entry = {
        "package": {"ecosystem": eco, "name": name},
        "vulnerable_version_range": affected,
        "patched_versions": patched,
    }
    return {"ghsa_id": "GHSA-5xjx-3w67-w9x9", "severity": "critical", "state": "published",
            "published_at": "2026-10-21T00:00:00Z", "vulnerabilities": [entry], **extra}


UNRELATED = _advisory("someone/else", "<= 1.0", "1.1", ghsa_id="GHSA-2222-3333-4444")


def _run(tree: Path, repo: list | None = None, database: list | None = None):
    return actions.run(
        tree, lambda slug: watch.Listing(repo if repo is not None else []),
        lambda: watch.Listing([UNRELATED] if database is None else database),
    )


def test_the_pin_that_was_affected_in_2026_is_reported_from_either_source(tmp_path):
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.2")
    advisory = _advisory(PUBLISH, "<= 1.14.2", "1.14.3")
    for kwargs in ({"repo": [advisory]}, {"database": [advisory]}):
        result = _run(tree, **kwargs)
        assert result.exit_code() == 1
        assert [row.status for row in result.findings] == [watch.IN_RANGE]
    fixed = _run(_tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.3"), repo=[advisory])
    assert fixed.exit_code() == 0
    assert [row.status for row in fixed.rows] == [watch.FIXED]


def test_the_database_field_for_the_fix_is_read(tmp_path):
    advisory = _advisory(PUBLISH, ">= 1.0", None)
    advisory["vulnerabilities"][0]["first_patched_version"] = {"identifier": "1.14.3"}
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.3")
    assert _run(tree, database=[advisory]).exit_code() == 0


def test_a_sub_action_matches_its_repository(tmp_path):
    tree = _tree(tmp_path, f"github/codeql-action/init@{SHA} # v4.39.7")
    assert _run(tree, database=[_advisory("GitHub/CodeQL-Action", "< 5", "5.0")]).exit_code() == 1


def test_a_repository_listing_with_no_name_or_an_odd_range_is_not_clean(tmp_path):
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.2")
    assert _run(tree, repo=[_advisory("", "<= 1.14.2", None, eco="")]).exit_code() == 1
    assert _run(tree, repo=[_advisory(PUBLISH, "some of them", None)]).exit_code() == 1
    assert _run(tree, repo=[dict(_advisory(PUBLISH, "", None), vulnerabilities=[])]).exit_code() == 1


def test_withdrawn_unpublished_and_other_ecosystem_entries_are_not_findings(tmp_path):
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.2")
    hit = _advisory(PUBLISH, "<= 1.14.2", None)
    assert _run(tree, repo=[dict(hit, withdrawn_at="2026-11-01T00:00:00Z")]).exit_code() == 0
    assert _run(tree, repo=[dict(hit, state="draft")]).exit_code() == 0
    npm = _run(tree, repo=[_advisory("undici", "< 6", "6.0", eco="npm")])
    assert npm.exit_code() == 0
    assert npm.other_ecosystem, "an unread ecosystem must be printed, not dropped"


@pytest.mark.parametrize("uses", [
    f"{PUBLISH}@v1.14.2", f"{PUBLISH}@{SHA}", f"{PUBLISH}@{SHA} # main", "docker://alpine:3",
])
def test_a_pin_it_cannot_read_never_passes(tmp_path, uses):
    result = _run(_tree(tmp_path, f"actions/checkout@{SHA} # v7.0.1", uses))
    assert result.exit_code() == 2
    assert len(result.unread) == 1


def test_a_failed_or_empty_listing_never_passes(tmp_path):
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.3", "./local")
    good = lambda: watch.Listing([UNRELATED])  # noqa: E731
    failed = actions.run(tree, lambda slug: watch.Listing(None, "HTTP 403"), good)
    empty = actions.run(tree, lambda slug: watch.Listing([]), lambda: watch.Listing([]))
    assert failed.exit_code() == empty.exit_code() == 2
    assert actions.run(tmp_path / "none", lambda slug: watch.Listing([]), good).exit_code() == 2


def test_every_action_in_the_live_workflows_is_read():
    """The text scan finds exactly the `uses:` values a YAML parser finds, and reads each."""
    pins, unread = actions.collect_pins(WORKFLOWS)
    assert unread == []
    parsed = 0
    for path in WORKFLOWS.glob("*.y*ml"):
        for job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].values():
            steps = [step["uses"] for step in job.get("steps", []) if "uses" in step]
            steps += [job["uses"]] if "uses" in job else []
            parsed += sum(not value.startswith("./") for value in steps)
    assert sum(len(pin.places) for pin in pins) == parsed > 0


@pytest.mark.parametrize(("name", "eco"), [
    ("", "actions"), ("gh-action-pypi-publish", "actions"), ("some prose", "actions"),
    ("", "other"), ("", ""),
])
def test_a_database_entry_that_names_no_action_is_a_finding(tmp_path, name, eco):
    """It was skipped, and the run could print PASS."""
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.3")
    result = _run(tree, database=[_advisory(name, "<= 1.14.2", None, eco=eco)])
    assert result.exit_code() == 1
    assert [row.status for row in result.findings] == [watch.UNPARSABLE]
    # A person can still clear it, once they have read it.
    report = actions.as_json(result)
    row = report["rows"][0]
    key = (row["ghsa"].upper(), row["package"].lower(), row["version"])
    assert triage.judge(report, {})[0] == 1
    assert triage.judge(report, {key: "read"})[0] == 0


def test_a_database_advisory_with_no_entries_is_a_finding(tmp_path):
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.3")
    empty = dict(_advisory("", "", None), vulnerabilities=[])
    assert _run(tree, database=[empty]).exit_code() == 1


def test_a_database_entry_for_other_software_is_not_a_finding(tmp_path):
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.3")
    assert _run(tree, database=[_advisory("left-pad", "< 2", "2", eco="npm")]).exit_code() == 0


def test_the_json_report_carries_the_exit_code_and_every_finding(tmp_path):
    tree = _tree(tmp_path, f"{PUBLISH}@{SHA} # v1.14.2")
    result = _run(tree, repo=[_advisory(PUBLISH, "<= 1.14.2", "1.14.3")])
    report = actions.as_json(result)
    assert report["exit_code"] == 1
    assert [row["package"] for row in report["rows"] if row["finding"]] == [PUBLISH]
    unread = _run(_tree(tmp_path, f"{PUBLISH}@v1"), repo=[])
    assert actions.as_json(unread)["exit_code"] == 2


def test_the_watch_runs_daily_and_cannot_pass_on_a_failure():
    text = (WORKFLOWS / "advisory_watch.yml").read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    triggers = workflow[True]  # PyYAML reads the bare key `on` as a boolean
    assert re.fullmatch(r"\d+ \d+ \* \* \*", triggers["schedule"][0]["cron"])
    assert workflow["permissions"] == {"contents": "read"}
    runs = [step.get("run", "") for job in workflow["jobs"].values() for step in job["steps"]]
    for tool in ("watch_upstream_advisories", "watch_action_advisories", "check_register_dates"):
        assert sum(f"python tools/{tool}.py" in run for run in runs) == 1
    # Each watch's exit code is caught, so its report must reach the step that judges it.
    for name, tool in (("packages", "watch_upstream_advisories"),
                       ("actions", "watch_action_advisories")):
        steps = [step.get("run", "") for step in workflow["jobs"][name]["steps"]]
        ran = next(i for i, run in enumerate(steps) if f"tools/{tool}.py" in run)
        assert f'--json "${{RUNNER_TEMP}}/{name}.json"' in steps[ran]
        assert steps[ran + 1] == ("python tools/triage_watch_report.py "
                                  f'"${{RUNNER_TEMP}}/{name}.json" --watch {name}')
        assert "if" not in workflow["jobs"][name]["steps"][ran + 1]
    for job in workflow["jobs"].values():
        assert "continue-on-error" not in job
        for step in job["steps"]:
            assert "continue-on-error" not in step
            if "| tee" in step.get("run", ""):
                assert step["shell"] == "bash", "only `shell: bash` sets pipefail"
