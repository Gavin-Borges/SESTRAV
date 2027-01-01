"""Tests for tools/triage_watch_report.py, which decides when a watch row is new."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools import triage_watch_report as triage

ACK = """[[acknowledged]]
watch = "packages"
advisory = "GHSA-3f7w-8rr8-f37f"
package = "gitpython"
version = "3.2.1"
why = "upstream's patched text is a range"
"""


def _row(**over):
    row = {"status": "UNDETERMINED", "ghsa": "GHSA-3f7w-8rr8-f37f", "package": "gitpython",
           "version": "3.2.1", "rule": "above-range-patched-unresolved", "finding": True}
    row.update(over)
    return row


def _judge(tmp_path: Path, rows, ack: str = ACK, exit_code: int = 1):
    (tmp_path / "ack.toml").write_text(ack, encoding="utf-8")
    report = {"exit_code": exit_code, "rows": rows}
    return triage.judge(report, triage.load_acknowledgements(tmp_path / "ack.toml", "packages"))


def test_a_read_row_passes_and_stays_visible(tmp_path):
    code, lines = _judge(tmp_path, [_row()])
    assert code == 0
    assert any(line.startswith("ACK UNDETERMINED") for line in lines)
    assert any("PASS" in line for line in lines)


def test_a_row_nobody_read_fails(tmp_path):
    code, lines = _judge(tmp_path, [_row(), _row(ghsa="GHSA-cccc-ffff-gggg")])
    assert code == 1
    assert any("::error::NEW" in line for line in lines)


def test_a_version_bump_reopens_the_row(tmp_path):
    """A judgement recorded at one pin says nothing about the next one."""
    code, lines = _judge(tmp_path, [_row(version="3.3.0")])
    assert code == 2, "the entry now matches nothing, which is itself an error"
    assert any("::error::NEW" in line and "3.3.0" in line for line in lines)
    assert any("is not in this report" in line for line in lines)


def test_each_watch_uses_only_its_own_entries(tmp_path):
    """One file serves two jobs; the other job's entries are neither used nor stale."""
    other = ACK.replace('"packages"', '"actions"').replace('"gitpython"', '"owner/repo"')
    assert _judge(tmp_path, [_row()], ack=ACK + other)[0] == 0
    code, lines = _judge(tmp_path, [_row(), _row(package="owner/repo")], ack=ACK + other)
    assert code == 1
    assert any("::error::NEW" in line and "owner/repo" in line for line in lines)


@pytest.mark.parametrize(("rows", "exit_code"), [([], 1), ([_row()], 0), ([_row()], None)])
def test_an_exit_code_that_contradicts_the_rows_is_never_a_pass(tmp_path, rows, exit_code):
    ack = ACK if rows else "acknowledged = []\n"
    assert _judge(tmp_path, rows, ack=ack, exit_code=exit_code)[0] == 2


def test_a_missing_report_or_acknowledgement_file_is_never_a_pass(tmp_path):
    report = tmp_path / "report.json"
    assert triage.main([str(report), "--watch", "packages"]) == 2
    report.write_text('{"exit_code": 0, "rows": []}', encoding="utf-8")
    missing = str(tmp_path / "none.toml")
    assert triage.main([str(report), "--watch", "packages", "--ack", missing]) == 2


def test_an_in_range_row_can_never_be_acknowledged(tmp_path):
    code, lines = _judge(tmp_path, [_row(status="IN_RANGE")])
    assert code == 2
    assert any("accepted_advisories.toml" in line for line in lines)


def test_an_entry_matching_no_row_fails(tmp_path):
    code, lines = _judge(tmp_path, [], exit_code=0)
    assert code == 2
    assert any("is not in this report" in line for line in lines)


def test_a_watch_that_could_not_certify_is_never_a_pass(tmp_path):
    code, lines = _judge(tmp_path, [_row()], exit_code=2)
    assert code == 2
    assert any("did not certify" in line for line in lines)


def test_rows_that_are_not_findings_are_ignored(tmp_path):
    assert _judge(tmp_path, [_row(finding=False), _row()])[0] == 0


@pytest.mark.parametrize("ack", [
    ACK.replace('why = "upstream\'s patched text is a range"\n', ""),
    ACK.replace("GHSA-3f7w-8rr8-f37f", ""),
    ACK.replace('"packages"', '"package"'),
    '[[other]]\nx = 1\n',
    ACK + ACK,  # the same row twice
])
def test_a_malformed_acknowledgement_file_is_refused(tmp_path, ack):
    (tmp_path / "ack.toml").write_text(ack, encoding="utf-8")
    with pytest.raises(ValueError):
        triage.load_acknowledgements(tmp_path / "ack.toml", "packages")


def test_a_report_without_rows_is_refused(tmp_path):
    with pytest.raises(ValueError):
        _judge(tmp_path, None)


@pytest.mark.parametrize("watch", triage.WATCHES)
def test_the_committed_file_passes_each_job_that_reports_only_its_rows(watch):
    """The first version of the file failed both jobs, each on the other's entries."""
    path = Path(triage.REPO_ROOT) / triage.DEFAULT_ACK_FILE
    entries = triage.load_acknowledgements(path, watch)
    assert entries
    rows = [_row(ghsa=ghsa, package=package, version=version)
            for ghsa, package, version in entries]
    code, lines = triage.judge({"exit_code": 1, "rows": rows}, entries)
    assert code == 0, lines
    for (ghsa, package, _), why in entries.items():
        assert ghsa.startswith("GHSA-") and len(why) > 40
        assert ("/" in package) == (watch == "actions"), package


# --- main(), whose exit code turns the packages or actions job red -----------------
#
# Two rules are judged here on files: an entry matching no row fails its job, and an
# IN_RANGE row is refused. Both belong to this tool and its acknowledgement file, not to
# tools/check_lockfile_advisories.py: that gate prints a notice for an acceptance matching
# nothing and passes, and the pip-audit reports it reads carry no IN_RANGE status.

ACTIONS_ACK = ACK.replace('"packages"', '"actions"').replace('"gitpython"', '"owner/repo"')


def _main(tmp_path: Path, capsys, watch: str, rows, ack: str) -> tuple[int, str]:
    report, ack_path = tmp_path / "report.json", tmp_path / "ack.toml"
    exit_code = 1 if any(row["finding"] for row in rows) else 0
    report.write_text(json.dumps({"exit_code": exit_code, "rows": rows}), encoding="utf-8")
    ack_path.write_text(ack, encoding="utf-8")
    code = triage.main([str(report), "--watch", watch, "--ack", str(ack_path)])
    return code, capsys.readouterr().out


def test_main_an_entry_matching_nothing_fails_its_own_job_and_only_that_one(tmp_path, capsys):
    both = ACK + ACTIONS_ACK
    action = _row(package="owner/repo")
    # Control: with every row present, one file passes both jobs.
    assert _main(tmp_path, capsys, "packages", [_row()], both)[0] == 0
    assert _main(tmp_path, capsys, "actions", [action], both)[0] == 0

    # The actions row has gone. Its job fails and names the entry ...
    code, out = _main(tmp_path, capsys, "actions", [], both)
    assert code == 2
    assert "owner/repo==3.2.1 is not in this report" in out
    assert "gitpython" not in out, "an entry for the other job is not stale in this one"
    # ... and a row of another package with the same advisory id does not stand in for it.
    code, out = _main(tmp_path, capsys, "actions", [_row(package="owner/other")], both)
    assert code == 2
    assert "owner/repo==3.2.1 is not in this report" in out

    # One of two rows has gone and the other still matches, same package and version.
    two = ACK + ACK.replace("GHSA-3f7w-8rr8-f37f", "GHSA-539m-9xh6-q6rr")
    code, out = _main(tmp_path, capsys, "packages", [_row()], two)
    assert code == 2
    assert "GHSA-539M-9XH6-Q6RR gitpython==3.2.1 is not in this report" in out

    # A row that has become FIXED is no longer a finding, so its entry is stale too.
    fixed = [_row(status="FIXED", finding=False)]
    code, out = _main(tmp_path, capsys, "packages", fixed, ACK)
    assert code == 2
    assert "gitpython==3.2.1 is not in this report" in out and "did not certify" not in out


def test_main_the_verdict_is_the_process_exit_code(tmp_path):
    script = Path(triage.REPO_ROOT) / "tools" / "triage_watch_report.py"
    report, ack = tmp_path / "report.json", tmp_path / "ack.toml"
    ack.write_text(ACK, encoding="utf-8")
    for rows, want in (([_row()], 0), ([], 2), ([_row(status="IN_RANGE")], 2)):
        report.write_text(json.dumps({"exit_code": len(rows), "rows": rows}), encoding="utf-8")
        run = subprocess.run(
            [sys.executable, str(script), str(report), "--watch", "packages", "--ack", str(ack)],
            capture_output=True, text=True, check=False,
        )
        assert run.returncode == want and "TRIAGE:" in run.stdout, run.stderr


def test_main_an_in_range_row_is_refused_however_exactly_it_is_named(tmp_path, capsys):
    # Control: the same row, same entry, in a status a person may acknowledge.
    assert _main(tmp_path, capsys, "packages", [_row()], ACK)[0] == 0

    code, out = _main(tmp_path, capsys, "packages", [_row(status="IN_RANGE")], ACK)
    assert code == 2
    assert "GHSA-3F7W-8RR8-F37F gitpython==3.2.1 is IN_RANGE" in out
    assert "ACK IN_RANGE" not in out and "PASS" not in out

    action = [_row(package="owner/repo", status="IN_RANGE")]
    code, out = _main(tmp_path, capsys, "actions", action, ACTIONS_ACK)
    assert code == 2 and "owner/repo==3.2.1 is IN_RANGE" in out

    # A properly acknowledged neighbour does not carry it through.
    beside = ACK + ACK.replace('"gitpython"', '"pillow"')
    rows = [_row(), _row(package="pillow", status="IN_RANGE")]
    code, out = _main(tmp_path, capsys, "packages", rows, beside)
    assert code == 2
    assert "pillow==3.2.1 is IN_RANGE" in out and "gitpython==3.2.1 is IN_RANGE" not in out

    # Left out of the file it is an ordinary new finding, so silence is no way past either.
    rows = [_row(status="IN_RANGE")]
    code, out = _main(tmp_path, capsys, "packages", rows, "acknowledged = []\n")
    assert code == 1
    assert "::error::NEW IN_RANGE" in out
