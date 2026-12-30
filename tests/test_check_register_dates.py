"""Tests for tools/check_register_dates.py.

The live files are checked for agreement only. No test compares a live due date with today,
so a pull request cannot turn red because a day passed; the scheduled watch does that.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tools import check_register_dates as dates

ROOT = Path(__file__).resolve().parents[1]

REGISTER = """# Policy
- **Not in the register:** text
## Risk-Acceptance Register & Upstream Mitigations
Intro.
- **Alpha flaw (GHSA-1):** accepted.
  - **Scope:** mentions the Beta flaw in passing
- **Beta flaw:** resolved.
## Next section
- **Also outside:** text
"""
DATED = '[[dated]]\nregister_entry = "Alpha flaw"\ndue = 2027-01-21\nwhy = "end"\n'
UNDATED = '[[undated]]\nregister_entry = "Beta flaw"\nwhy = "resolved"\n'
ACCEPTED = '[[accepted]]\nregister_entry = "Alpha flaw (GHSA-1)"\n'


def _run(tmp_path: Path, table: str, today: str, accepted: str = ACCEPTED) -> int:
    (tmp_path / "environments").mkdir(exist_ok=True)
    (tmp_path / "SECURITY.md").write_text(REGISTER, encoding="utf-8")
    (tmp_path / dates.DATES_FILE).write_text(table, encoding="utf-8")
    (tmp_path / dates.ACCEPT_FILE).write_text(accepted, encoding="utf-8")
    return dates.main(["--today", today], root=tmp_path)


def test_a_date_is_good_through_its_own_day_and_overdue_after(tmp_path, capsys):
    assert _run(tmp_path, DATED + UNDATED, "2027-01-01") == 0
    assert "::warning::" not in capsys.readouterr().out
    assert _run(tmp_path, DATED + UNDATED, "2027-01-21") == 0
    assert "::warning::Due in 0 day(s)" in capsys.readouterr().out
    assert _run(tmp_path, DATED + UNDATED, "2027-01-22") == 1
    assert "OVERDUE by 1 day(s)" in capsys.readouterr().out


@pytest.mark.parametrize("table", [
    "",
    DATED,  # Beta has no row
    DATED + UNDATED + UNDATED,  # Beta has two
    DATED + UNDATED + UNDATED.replace("Beta flaw", "Gamma flaw"),  # matches nothing
    DATED.replace("2027-01-21", '"2027-01-21"') + UNDATED,  # a string, not a date
    DATED.replace("why", "reason") + UNDATED,
    DATED.replace("[[dated]]", "[[date]]") + UNDATED,
    UNDATED + UNDATED.replace("Beta flaw", "Alpha flaw"),  # accepted advisory, no date
    "not toml",
])
def test_a_table_that_disagrees_with_the_register_never_passes(tmp_path, table):
    assert _run(tmp_path, table, "2026-12-30") == 2


def test_the_live_table_agrees_with_the_live_register(capsys):
    assert dates.main(["--today", "2000-01-01"]) == 0, capsys.readouterr().out
