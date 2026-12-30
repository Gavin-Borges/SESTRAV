#!/usr/bin/env python
"""Fail when a date in SECURITY.md's Risk-Acceptance Register has passed.

WHY THIS EXISTS
---------------
The register's own standing lesson is that an acceptance with no scheduled re-review
decays silently. In December 2026 three did: the websockets acceptance lapsed on the 13th
and the pinned-actions one on the 18th, both unmarked until the 30th, and the weekly anyio
re-review stopped after 5 December. The dates were prose, so nothing could read them.

environments/register_dates.toml now lists every register entry once: `[[dated]]` with the
day something is due, or `[[undated]]` with the reason it has no date. `register_entry` is
matched as a literal substring of one line of the entry's opening text, as
environments/accepted_advisories.toml's is.

It fails when an entry is in neither table, or in both; when a row matches no entry, or
several; when an advisory accepted in environments/accepted_advisories.toml has no date;
and when a due day is over. A date falling within WARN_DAYS is a warning.

EXIT CODES: 0 nothing overdue; 1 something overdue; 2 the file and the register disagree,
or could not be read. Days are UTC. The test suite checks the agreement, never the dates,
so a pull request cannot turn red because a day passed.

Usage:
    python tools/check_register_dates.py [--today YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import re
import sys
import tomllib
from dataclasses import dataclass

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DATES_FILE = "environments/register_dates.toml"
ACCEPT_FILE = "environments/accepted_advisories.toml"
REGISTER_FILE = "SECURITY.md"
REGISTER_HEADING = "## Risk-Acceptance Register"
WARN_DAYS = 7


@dataclass(frozen=True)
class Item:
    register_entry: str
    why: str
    due: dt.date | None


def register_entries(security_md: str) -> list[str]:
    """Each top-level `- **...` bullet of the register, up to its first sub-bullet."""
    start = security_md.index(REGISTER_HEADING)
    end = security_md.find("\n## ", start + 1)
    section = security_md[start:] if end == -1 else security_md[start:end]
    bullets = re.split(r"\n(?=- \*\*)", section)[1:]
    return [re.split(r"\n  - \*\*", bullet, maxsplit=1)[0] for bullet in bullets]


def load_items(text: str) -> list[Item]:
    data = tomllib.loads(text)
    unknown = set(data) - {"dated", "undated"}
    if unknown:
        raise ValueError(f"unknown table(s): {sorted(unknown)}")
    items = []
    for table in ("dated", "undated"):
        for row in data.get(table, []):
            allowed = {"register_entry", "why"} | ({"due"} if table == "dated" else set())
            if set(row) != allowed:
                raise ValueError(f"[[{table}]] row must have exactly {sorted(allowed)}: {row}")
            due = row.get("due")
            if table == "dated" and type(due) is not dt.date:
                raise ValueError(f"due must be a bare TOML date such as 2027-01-21: {row}")
            for key in ("register_entry", "why"):
                if not isinstance(row[key], str) or not row[key].strip():
                    raise ValueError(f"{key} must be text: {row}")
            items.append(Item(row["register_entry"], row["why"], due))
    return items


def disagreements(items: list[Item], entries: list[str], accepted: list[str]) -> list[str]:
    problems = []
    claimed: dict[int, list[Item]] = {}
    for item in items:
        hits = [i for i, entry in enumerate(entries) if item.register_entry in entry]
        if len(hits) != 1:
            problems.append(f"{item.register_entry!r} matches {len(hits)} register entries, not 1")
        for i in hits:
            claimed.setdefault(i, []).append(item)
    for i, entry in enumerate(entries):
        if len(claimed.get(i, [])) != 1:
            title = " ".join(entry.split())[:90]
            problems.append(f"{len(claimed.get(i, []))} rows, not 1, for the entry: {title}")
    for pointer in sorted(set(accepted)):
        hits = [i for i, entry in enumerate(entries) if pointer in entry]
        if not any(item.due for i in hits for item in claimed.get(i, [])):
            problems.append(f"accepted advisory pointing at {pointer!r} has no dated row")
    return problems


def main(argv: list[str] | None = None, root: pathlib.Path = REPO_ROOT) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None)
    args = parser.parse_args(argv)
    today = args.today or dt.datetime.now(dt.timezone.utc).date()
    try:
        items = load_items((root / DATES_FILE).read_text(encoding="utf-8"))
        entries = register_entries((root / REGISTER_FILE).read_text(encoding="utf-8"))
        accepted = [
            str(row["register_entry"])
            for row in tomllib.loads((root / ACCEPT_FILE).read_text(encoding="utf-8")).get(
                "accepted", []
            )
        ]
    except (OSError, ValueError, KeyError) as exc:
        print(f"::error::cannot read the register or its dates: {exc}")
        return 2
    problems = disagreements(items, entries, accepted)
    if problems or not items:
        for problem in problems or [f"{DATES_FILE} lists nothing"]:
            print(f"::error::{problem}")
        return 2
    overdue = 0
    for item in sorted((i for i in items if i.due), key=lambda i: i.due or today):
        assert item.due is not None
        days = (item.due - today).days
        text = f"{item.due} {item.register_entry} - {item.why}"
        if days < 0:
            overdue += 1
            print(f"::error::OVERDUE by {-days} day(s): {text}")
        elif days <= WARN_DAYS:
            print(f"::warning::Due in {days} day(s): {text}")
        else:
            print(f"ok, due in {days} days: {text}")
    dated = sum(1 for item in items if item.due)
    print(f"TOTAL: {len(items)} register entries, {dated} dated, {overdue} overdue on {today}")
    return 1 if overdue else 0


if __name__ == "__main__":
    sys.exit(main())
