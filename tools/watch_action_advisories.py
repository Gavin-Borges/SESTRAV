#!/usr/bin/env python
"""List published advisories that cover a GitHub Action pinned in .github/workflows/.

WHY THIS EXISTS
---------------
Every `uses:` line here pins a full commit SHA, and Dependabot raises no alert for an
action pinned that way. pypa/gh-action-pypi-publish's GHSA-5xjx-3w67-w9x9 (critical) was
public for 17 days in late 2026 while this repository pinned an affected release, and
nothing said so (SECURITY.md's register entry on SHA-pinned actions). This script asks for
the advisories directly.

WHAT IT READS
-------------
Pins: each `uses:` line of every tracked-tree workflow file (.yml and .yaml), as text,
because the version lives in the trailing comment: `owner/repo[/path]@<40-hex> # v1.2.3`.
A local `./path` is skipped. Any other form (a tag or branch, a docker:// image, a SHA with
no version comment) is UNREAD: it is printed and the run cannot exit 0 or 1.
The comment is trusted: whether the SHA really is that release is not checked here.

Advisories, read-only, from two places, since an advisory can sit in the first for days
before it reaches the second:
    gh api ... "repos/<owner>/<repo>/security-advisories?per_page=100"   (each repository)
    gh api ... "advisories?ecosystem=actions&per_page=100"               (GitHub's database)
A listing that fails, or a database listing with no advisory in it, is UNCHECKED, and the
run cannot exit 0 or 1. It never reads as clean.

MATCHING
--------
Names are compared as `owner/repo`, ignoring case and any path after it, so an advisory on
one sub-action is reported for a pin on another: over-reporting is the safe direction.
In a repository's own listing, an entry with an empty name, or an ecosystem of `other` or
none, counts as naming that repository. The database listing has no such repository, so an
entry there that names no `owner/repo` is reported as UNPARSABLE, with version "-", and is
a finding: nothing can match it to a pin, and it must not read as a pass.
Entries in any other ecosystem (npm, go) never
match a pin; they are printed as OTHER-ECOSYSTEM and need reading by hand.
Ranges are classified by tools/watch_upstream_advisories.classify, whose docstring gives
the rules: IN_RANGE, UNDETERMINED and UNPARSABLE are findings, FIXED is not.

This tool has no acceptance file: to clear an IN_RANGE finding, move the pin. --json writes
the full report, which tools/triage_watch_report.py judges against the rows already read.

EXIT CODES
----------
0  every line read, every listing read, no finding
1  at least one finding
2  could not certify: no workflow or no pin found, an UNREAD line, or an UNCHECKED listing

NOT IN SCOPE
------------
Advisories against the npm, Go or container code an action bundles, unless its own
repository lists them.

Usage:
    python tools/watch_action_advisories.py [--json report.json]
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

if __package__:
    from tools import watch_upstream_advisories as watch
else:
    import watch_upstream_advisories as watch  # type: ignore[no-redef]

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DATABASE = "advisories?ecosystem=actions"
NO_NAME = "(no name)"
NO_VERSION = "-"

_USES_RE = re.compile(r"^\s*(?:-\s+)?[\"']?uses[\"']?\s*:\s*(.*?)\s*$")
_PIN_RE = re.compile(
    r"^[\"']?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)((?:/[A-Za-z0-9_./-]+)?)@([0-9a-f]{40})[\"']?"
    r"\s+#\s*(v?[0-9]+(?:\.[0-9]+)*)(?:\s.*)?$"
)
_ANY_ACTION = frozenset({"actions", "other", ""})


@dataclass(frozen=True)
class Pin:
    slug: str  # owner/repo, as written
    version: str  # from the comment, without its leading v
    places: tuple[str, ...]  # file:line


@dataclass(frozen=True)
class Row:
    status: str
    rule: str
    ghsa: str
    severity: str
    slug: str
    version: str
    range_text: str
    patched_text: str
    published: str
    source: str
    places: tuple[str, ...]

    def line(self) -> str:
        return (
            f"{self.status} {self.ghsa} [{self.severity or 'no severity'}] "
            f"{self.slug}@{self.version} range={watch.show(self.range_text)} "
            f"patched={watch.show(self.patched_text)} published={self.published} "
            f"source={self.source} rule={self.rule} at {', '.join(self.places)}"
        )


@dataclass
class Result:
    pins: list[Pin] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)
    unchecked: dict[str, str] = field(default_factory=dict)
    rows: list[Row] = field(default_factory=list)
    other_ecosystem: list[str] = field(default_factory=list)
    listed: int = 0

    @property
    def findings(self) -> list[Row]:
        return [row for row in self.rows if row.status != watch.FIXED]

    def exit_code(self) -> int:
        if not self.pins or self.unread or self.unchecked:
            return 2
        return 1 if self.findings else 0


def collect_pins(workflows: pathlib.Path) -> tuple[list[Pin], list[str]]:
    """Every pinned action, one Pin per (repository, version), and every unread line."""
    places: dict[tuple[str, str], list[str]] = {}
    spelled: dict[tuple[str, str], str] = {}
    unread: list[str] = []
    for path in sorted([*workflows.glob("*.yml"), *workflows.glob("*.yaml")]):
        for number, text in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            found = _USES_RE.match(text)
            if not found:
                continue
            value, where = found.group(1), f"{path.name}:{number}"
            if value.lstrip("\"'").startswith("./"):
                continue
            pin = _PIN_RE.match(value)
            if not pin:
                unread.append(f"{where}: {watch.show(value)}")
                continue
            key = (pin.group(1).lower(), pin.group(4).removeprefix("v"))
            spelled.setdefault(key, pin.group(1))
            places.setdefault(key, []).append(where)
    pins = [Pin(spelled[key], key[1], tuple(where)) for key, where in sorted(places.items())]
    return pins, unread


def database_fetcher(timeout: int = watch.DEFAULT_TIMEOUT_SECONDS) -> Callable[[], watch.Listing]:
    def fetch() -> watch.Listing:
        code, out, err = watch._run_gh(
            ["api", "--method", "GET", "--paginate", "--slurp", f"{DATABASE}&per_page=100"],
            timeout,
        )
        if code != 0:
            lines = [line.strip() for line in err.splitlines() if line.strip()]
            return watch.Listing(None, lines[-1] if lines else f"gh exited {code}")
        return watch.parse_listing(out)

    return fetch


def _slug_of(name: str) -> str:
    return "/".join(name.strip().split("/")[:2]).lower()


def _patched(entry: Mapping[str, Any]) -> str:
    """`patched_versions` in a repository listing, `first_patched_version` in the database."""
    value = entry.get("patched_versions") or entry.get("first_patched_version") or ""
    if isinstance(value, Mapping):
        value = value.get("identifier") or ""
    return str(value)


def _usable(advisory: Mapping[str, Any]) -> bool:
    state = str(advisory.get("state") or "published").strip().lower()
    return not advisory.get("withdrawn_at") and state == "published"


def evaluate(
    pins: Sequence[Pin],
    by_repo: Mapping[str, Sequence[Mapping[str, Any]]],
    database: Sequence[Mapping[str, Any]],
) -> tuple[list[Row], list[str], int]:
    """(rows, other-ecosystem notes, advisories listed). One row per advisory and pin."""
    best: dict[tuple[str, str, str], Row] = {}
    notes: set[str] = set()
    listed = 0
    pinned: dict[str, list[Pin]] = {}
    for pin in pins:
        pinned.setdefault(pin.slug.lower(), []).append(pin)

    def consider(advisory: Mapping[str, Any], listing_slug: str, source: str) -> None:
        ghsa = str(advisory.get("ghsa_id") or "(no ghsa_id)")
        entries: Iterable[Any] = advisory.get("vulnerabilities") or [{}]
        for entry in entries:
            entry = entry if isinstance(entry, Mapping) else {}
            package = entry.get("package") or {}
            ecosystem = str(package.get("ecosystem") or "").strip().lower()
            name = str(package.get("name") or "").strip()
            if ecosystem not in _ANY_ACTION:
                if listing_slug:
                    notes.add(f"{ghsa} {listing_slug}: {ecosystem} {watch.show(name)}")
                continue
            # A repository's own listing speaks for that repository unless the entry names
            # another action outright.
            named = _slug_of(name) if "/" in name else ""
            slug = named if ecosystem == "actions" and named else listing_slug
            if not slug:
                # Only the database listing has no repository of its own to fall back on.
                # Nothing can be matched to a pin, so the entry is a row to read, never a pass.
                label = watch.show(name) or NO_NAME
                best[(ghsa, label.lower(), NO_VERSION)] = Row(
                    status=watch.UNPARSABLE, rule="names no owner/repo, so matches no pin",
                    ghsa=ghsa, severity=str(advisory.get("severity") or ""), slug=label,
                    version=NO_VERSION,
                    range_text=str(entry.get("vulnerable_version_range") or ""),
                    patched_text=_patched(entry),
                    published=str(advisory.get("published_at") or "")[:10],
                    source=source, places=("no pin",),
                )
                continue
            for pin in pinned.get(slug, []):
                status, rule = watch.classify(
                    entry.get("vulnerable_version_range"), _patched(entry), pin.version
                )
                row = Row(
                    status=status, rule=rule, ghsa=ghsa,
                    severity=str(advisory.get("severity") or ""), slug=pin.slug,
                    version=pin.version,
                    range_text=str(entry.get("vulnerable_version_range") or ""),
                    patched_text=_patched(entry),
                    published=str(advisory.get("published_at") or "")[:10],
                    source=source, places=pin.places,
                )
                key = (ghsa, slug, pin.version)
                held = best.get(key)
                if held is None or watch._PRECEDENCE[status] > watch._PRECEDENCE[held.status]:
                    best[key] = row

    for slug, advisories in sorted(by_repo.items()):
        for advisory in advisories:
            listed += 1
            if _usable(advisory):
                consider(advisory, slug.lower(), "repository")
    for advisory in database:
        listed += 1
        if _usable(advisory):
            consider(advisory, "", "database")
    return [best[key] for key in sorted(best)], sorted(notes), listed


def run(
    workflows: pathlib.Path,
    repo_fetcher: watch.RepoFetcher,
    fetch_database: Callable[[], watch.Listing],
    jobs: int = watch.DEFAULT_JOBS,
) -> Result:
    result = Result()
    result.pins, result.unread = collect_pins(workflows)
    if not result.pins:
        return result
    slugs = sorted({pin.slug.lower(): pin.slug for pin in result.pins}.values(), key=str.lower)
    by_repo, result.unchecked = watch.list_repositories(slugs, repo_fetcher, jobs)
    database = fetch_database()
    if not database.advisories:
        result.unchecked[DATABASE] = database.detail or "the listing is empty"
    result.rows, result.other_ecosystem, result.listed = evaluate(
        result.pins, by_repo, database.advisories or []
    )
    return result


def as_json(result: Result) -> dict[str, Any]:
    """The report tools/triage_watch_report.py judges; each row names its action as `package`."""
    return {
        "exit_code": result.exit_code(),
        "unread_lines": result.unread,
        "unchecked": result.unchecked,
        "other_ecosystem": result.other_ecosystem,
        "rows": [
            {
                "status": row.status, "rule": row.rule, "ghsa": row.ghsa,
                "severity": row.severity, "package": row.slug, "version": row.version,
                "range": row.range_text, "patched": row.patched_text,
                "published": row.published, "source": row.source, "places": list(row.places),
                "finding": row.status != watch.FIXED,
            }
            for row in result.rows
        ],
    }


def report(result: Result) -> list[str]:
    lines = [row.line() for row in result.findings]
    lines += [f"OTHER-ECOSYSTEM {note}" for note in result.other_ecosystem]
    lines += [f"UNREAD {line}" for line in result.unread]
    lines += [f"UNCHECKED {name}: {why}" for name, why in sorted(result.unchecked.items())]
    lines.append(
        f"TOTAL: {len(result.pins)} pinned action version(s), {result.listed} advisories listed, "
        f"{len(result.findings)} finding(s), {len(result.rows) - len(result.findings)} fixed, "
        f"{len(result.unread)} unread, {len(result.unchecked)} unchecked"
    )
    code = result.exit_code()
    if code == 0:
        lines.append("PASS - no published advisory covers a pinned action.")
    elif code == 1:
        lines.append("::error::The rows above cover a pinned action or could not be ruled out.")
    else:
        lines.append("::error::Could not certify the pinned actions. This is not a pass.")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", default=None, help="also write the full report to this file")
    args = parser.parse_args(argv)
    result = run(REPO_ROOT / ".github" / "workflows", watch.gh_fetcher(), database_fetcher())
    if args.json:
        try:
            pathlib.Path(args.json).write_text(
                json.dumps(as_json(result), indent=1, ensure_ascii=True) + "\n", encoding="utf-8"
            )
        except OSError as exc:
            print(f"::error::--json {args.json}: {exc}")
            return 2
    for line in report(result):
        print(line)
    return result.exit_code()


if __name__ == "__main__":
    sys.exit(main())
