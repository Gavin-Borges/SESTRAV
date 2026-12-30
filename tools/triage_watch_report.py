#!/usr/bin/env python
"""Judge a watch report against the rows already looked at, so only NEW ones turn a job red.

WHY THIS EXISTS
---------------
tools/watch_upstream_advisories.py reports three kinds of row that no acceptance can
clear: UNDETERMINED (upstream's own patched text does not resolve the pin) and UNPARSABLE
(its range or patched text is not a version at all). Several are permanent: GitPython's
advisories give `<= 3.1.57` as the FIX, Pillow's give `Pillow 12.1.1`, and ipython's give
a sentence. Those rows recur on every run and cannot be fixed from this repository, so a
daily job that fails on them is red for ever, and a job that is always red is read by
nobody - which is the failure this repository's own policy warns about.

This tool draws the line in the one place that is safe: a row stays red until someone
records that they read it, and goes red again the moment anything about it changes.

WHAT IT READS
-------------
A report written by `--json` from tools/watch_upstream_advisories.py (`--watch packages`)
or tools/watch_action_advisories.py (`--watch actions`), and an acknowledgement file:

    [[acknowledged]]
    watch = "packages"                 # which report the row is in: packages or actions
    advisory = "GHSA-3f7w-8rr8-f37f"   # the advisory id, case-insensitive
    package = "gitpython"              # the package, or `owner/repo` for an action
    version = "3.2.1"                  # the PINNED version this was judged at
    why = "one line: what was checked and why this row cannot be cleared"

Only the entries of the watch being judged are used: each job sees half the file, and an
entry for the other half is not stale. A row is acknowledged only when advisory, package
and version all match, so a version bump re-opens it. An entry of this watch that matches
no row is an error, so the file cannot quietly rot. An IN_RANGE row (an advisory whose
range covers the pin) can never be acknowledged here: move the pin, or for a package take a
dated decision in environments/accepted_advisories.toml and the register in SECURITY.md.

EXIT CODES
----------
0  the watch certified its run and every finding is acknowledged
1  a finding no entry names
2  could not judge: an unreadable report or acknowledgement file, a report whose own exit
   code is not 0 or 1 or contradicts its rows, an acknowledgement of an IN_RANGE row, or an
   entry matching no row

Usage:
    python tools/triage_watch_report.py report.json --watch packages
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import tomllib
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_ACK_FILE = "environments/acknowledged_advisory_rows.toml"
IN_RANGE = "IN_RANGE"
WATCHES = ("packages", "actions")
FIELDS = ("watch", "advisory", "package", "version", "why")
Key = tuple[str, str, str]


def load_acknowledgements(path: pathlib.Path, watch: str) -> dict[Key, str]:
    """(advisory, package, version) -> why, for one watch. The whole file is validated."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    unknown = set(data) - {"acknowledged"}
    if unknown:
        raise ValueError(f"unknown table(s): {sorted(unknown)}")
    seen: dict[tuple[str, Key], str] = {}
    for entry in data.get("acknowledged", []):
        if set(entry) != set(FIELDS):
            raise ValueError(f"an [[acknowledged]] row must have exactly {FIELDS}: {entry}")
        for field in FIELDS:
            if not isinstance(entry[field], str) or not entry[field].strip():
                raise ValueError(f"{field} must be text: {entry}")
        if entry["watch"] not in WATCHES:
            raise ValueError(f"watch must be one of {WATCHES}: {entry}")
        key = (entry["advisory"].strip().upper(), entry["package"].strip().lower(),
               entry["version"].strip())
        if (entry["watch"], key) in seen:
            raise ValueError(f"two rows acknowledge {key}")
        seen[(entry["watch"], key)] = entry["why"].strip()
    return {key: why for (name, key), why in seen.items() if name == watch}


def _rows(report: Any) -> list[dict[str, Any]]:
    rows = report.get("rows")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("the report has no 'rows' list")
    return rows


def _key(row: dict[str, Any]) -> Key:
    return (str(row.get("ghsa", "")).upper(), str(row.get("package", "")).lower(),
            str(row.get("version", "")))


def judge(report: Any, acknowledgements: dict[Key, str]) -> tuple[int, list[str]]:
    """(exit code, lines to print)."""
    lines: list[str] = []
    rows = _rows(report)
    findings = [row for row in rows if row.get("finding")]
    seen: set[Key] = set()
    open_rows: list[dict[str, Any]] = []
    bad_ack: list[str] = []
    for row in findings:
        key = _key(row)
        why = acknowledgements.get(key)
        if why is None:
            open_rows.append(row)
            continue
        seen.add(key)
        if row.get("status") == IN_RANGE:
            bad_ack.append(
                f"{key[0]} {key[1]}=={key[2]} is IN_RANGE: a real advisory covering the pin "
                f"cannot be acknowledged here. Move the pin, or for a package accept it in "
                f"environments/accepted_advisories.toml with a register entry."
            )
            continue
        lines.append(f"ACK {row.get('status')} {key[0]} {key[1]}=={key[2]} - {why}")
    stale = sorted(set(acknowledgements) - seen)
    for ghsa, package, version in stale:
        lines.append(f"::error::acknowledged row {ghsa} {package}=={version} is not in this "
                     f"report. Remove the entry, or find out why the row went away.")
    for problem in bad_ack:
        lines.append(f"::error::{problem}")
    for row in open_rows:
        lines.append(f"::error::NEW {row.get('status')} {row.get('ghsa')} "
                     f"{_key(row)[1]}=={row.get('version')}: {row.get('rule')}")
    reported = report.get("exit_code")
    certified = reported == (1 if findings else 0)
    if not certified:
        lines.append(f"::error::the watch did not certify its run (its exit code was "
                     f"{reported}, with {len(findings)} finding(s)); see its own output.")
    if not certified or stale or bad_ack:
        code = 2
    elif open_rows:
        code = 1
    else:
        code = 0
    lines.append(
        f"TRIAGE: {len(findings)} finding(s), {len(findings) - len(open_rows) - len(bad_ack)} "
        f"acknowledged, {len(open_rows)} new, {len(stale)} stale entr(ies), exit {code}"
    )
    if code == 0:
        lines.append("PASS - nothing new since these rows were last read.")
    return code, lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("report", help="a --json report from one of the watch tools")
    parser.add_argument("--watch", required=True, choices=WATCHES,
                        help="which watch wrote the report")
    parser.add_argument("--ack", default=None, help=f"default: {DEFAULT_ACK_FILE}")
    args = parser.parse_args(argv)
    ack_path = pathlib.Path(args.ack) if args.ack else REPO_ROOT / DEFAULT_ACK_FILE
    try:
        report = json.loads(pathlib.Path(args.report).read_text(encoding="utf-8"))
        acknowledgements = load_acknowledgements(ack_path, args.watch)
    except (OSError, ValueError, tomllib.TOMLDecodeError) as exc:
        print(f"::error::cannot judge the watch report: {exc}")
        return 2
    try:
        code, lines = judge(report, acknowledgements)
    except ValueError as exc:
        print(f"::error::cannot judge the watch report: {exc}")
        return 2
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
