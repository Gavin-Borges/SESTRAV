#!/usr/bin/env python
"""List upstream repository advisories that cover a pinned version, including ones no feed carries.

WHY THIS EXISTS
---------------
A project can publish a security advisory in its own GitHub repository that GitHub's
global advisory database, which Dependabot alerts from, does not carry. Such an advisory
can be invisible to every gate this repository runs: fastapi's GHSA-f56c-v883-vx8r is
published on fastapi/fastapi, `gh api advisories/<id>` answered 404 for it on 2026-11-21,
and pip-audit's OSV and PyPI feeds reported nothing for it that day (CHANGELOG.md's entry
lifting fastapi to 0.163.2 records it). The instrument that sees such advisories asks each
upstream repository directly, which is what this script does for every package the
tracked locks pin that the map assigns to a repository (the rest are named, see below).

One shape of advisory cannot be matched to a pin by package name at all: pytorch/pytorch's
GHSA-v32g-mr63-3j83 lists its affected package with an EMPTY name and an empty ecosystem.
Such an entry is matched here by REPOSITORY (see MATCHING).

WHAT IT READS
-------------
Pins: every lock tools/audit_all_locks.discover_locks() returns (the hash-pinned manifests
of tools/check_hash_pins.py), parsed by tools/check_lockfile_freshness.parse_compiled_file.
Names are compared in PEP 503 form everywhere.

Map: environments/upstream_repos.toml. `[repos]` maps a package to the "owner/repo" its
own metadata names; `[unmapped]` records, with a reason, a package this script cannot
cover (an off-GitHub host, NVIDIA's bulletin-only publication, no repository URL in the
metadata). A pinned package in NEITHER table is printed as UNMAPPED by name. Neither kind
is ever reported as clean, and neither changes the exit code: they are a standing
population, counted in the TOTAL line. (A map that leaves no repository to query at all
exits 2; see EXIT CODES.)

Advisories, read-only:
    gh api --method GET --paginate --slurp "repos/<owner>/<repo>/security-advisories?per_page=100"
No `state` filter is sent: GitHub's REST reference for this endpoint accepts only triage,
draft, published and closed there, while a listed advisory's own `state` can also be
withdrawn. So the filtering is done here: an advisory with `withdrawn_at` set or state
withdrawn is skipped and counted, and one in draft, triage or closed is skipped and
counted separately. An advisory listed under two repository names (a renamed or
transferred repository answers under both) is evaluated once, by its GHSA id.

A listing that fails for any reason - a non-zero `gh` exit, an HTTP error such as 403, 404
or a rate limit, or a body that is not a list of advisory pages - marks that repository
UNCHECKED, and the run cannot exit 0. An unchecked repository never reads as clean.

MATCHING
--------
An entry of an advisory's `vulnerabilities` list is considered when its package ecosystem
is `pip` or `pypi` (case-insensitive; GitHub's schema names only `pip`, but tornado's
GHSA-5cjw-f85j-cv6r is filed under `pypi`, and a `pip`-only filter silently skipped it in
an earlier sweep), `other`, or empty. Any other ecosystem (npm, actions, c++, free text)
never matches, and every entry skipped that way is printed as a NON-PYTHON line naming its
advisory, ecosystem and package name, never only counted.

- A NAMED entry, whose name is a valid distribution name (PEP 508's name pattern), matches
  the pin of the same PEP 503 name, whichever repository listed it. One that names no
  pinned package is printed as UNPINNED-NAME: a name such as `pytorch` where the pin is
  `torch` falls there. No alias table maps one name to another, because an alias is a
  guess unless it is reviewed entry by entry.
- An entry with an EMPTY name, or with a name that is not a valid distribution name (free
  text, such as a sentence naming the project), matches every pinned package the map
  assigns to the repository that listed it, labelled REPO-MATCHED, because the package
  was inferred. The row carries the entry's own name text, if it had one.
- An advisory that lists no vulnerable package at all is UNPARSABLE for every pinned
  package mapped to its repository.

UNPINNED-NAME and NON-PYTHON entries never change the exit code, so the verdict line names
every advisory that has one: those entries were read by no rule, and need reading by hand.

CLASSIFICATION
--------------
Each (advisory, pinned package, pinned version) is classified once. Ranges are parsed with
packaging.specifiers in GitHub's form: comma-separated clauses of `<op> <version>`, where
`=` means `==` (`>= 1.0, < 2.0`, `<= 4.16.0`, `= 4.14.7`). Five other spellings occur in
the upstream repositories this reads, and each is rewritten only into its widest reading,
with the rewrite named on the row as "(interpreted: ...)":
    the U+2264 and U+2265 symbols   ->  `<=` and `>=`
    `A - B`                         ->  `>= A, <= B`  (inclusive)
    `X and earlier` (or below)      ->  `<= X`
    a bare `X`                      ->  `= X`  (so the single-version rules below apply)
    `all` or `all versions`         ->  every version
Any other text is UNPARSABLE. A pin is inside a range when every clause holds for it, and
a clause holds when PEP 440 version ORDERING or that clause's own specifier membership
says so; either one is enough, read clause by clause. Membership alone excludes
pre-releases from `< X` and post-releases from `> X` (a rule for selecting releases, not
for describing a defect), so 2.0rc1 is inside `< 2.0` by ordering; ordering alone puts a
local version such as 2.0+cpu above 2.0, so it is inside `<= 2.0` by membership; and
2.0+cpu is inside `> 2.0rc1, <= 2.0` by ordering on the first clause and membership on the
second. So a range no public version is inside can still hold a local version
(`> 2.0rc1, <= 2.0rc1` holds 2.0rc1+cpu), which reads IN_RANGE: the reading that fails
closed. Likewise a `!= X` clause holds for a local build of X by ordering, so it never
excludes that build: `<= 2.0, != 2.0` holds 2.0+cpu, which reads IN_RANGE while 2.0 reads
FIXED, an over-report and never a false all-clear. A post-release is also inside any range
the release it is a post-release of is inside (PEP 440: a post-release fixes errors that
do not affect the distributed software), so 2.9.0.post0 is inside `<= 2.9.0`, while
2.0.post1 stays outside `< 2.0`. That does not apply where a clause that holds for the pin
by neither reading has its bound above that base release (`< 2.9.0.post1` against
2.9.0.post2): upstream distinguishes post-releases there, so the pin's own reading
decides. A one-version `= X` range keeps its own rules below, so 2.0.post1 against `= 2.0`
is UNDETERMINED, not IN_RANGE.

- IN_RANGE      the pin is inside the range, and no rule below resolves it (rule
                post-release-in-range when it is inside only through its base release).
- FIXED         the pin is not inside the range (rule out-of-range); or the range has
                lower bounds only and the patched versions resolve the pin (rule
                lower-bound-only-patched); or the range is one version `= X`, the pin is
                above X and the patched versions resolve the pin (rule
                single-version-pin-above-patched); or the pin is a post-release that only
                its base release puts inside the range, and the patched versions resolve
                the pin (rule post-release-patched). In those last two, patched versions
                that also resolve the pin's base release, which the range holds, resolve
                nothing (each fix read without its local label): they contradict the
                range at the base, and the post-release carries the base's code.
- UNDETERMINED  the range is one version `= X` and the pin is below X (upstream assessed X
                only, not older releases), or above X while the patched versions do not
                resolve the pin. Never reported as clean.
- UNPARSABLE    the range (or the pinned version) does not parse. Printed verbatim, with
                non-ASCII escaped, and never counted clean.

When the patched versions resolve a pin: a patched-versions clause counts only in the
forms `X`, `= X`, `== X` or `>= X` (a trailing `+` is ignored).
- ONE listed version is read as the first fixed release of the whole range, so it
  resolves every pin at or above it.
- SEVERAL listed versions are read as fixes for several release lines (backports:
  pydantic's GHSA-5jqp-qgf6-3pvh lists v1.8.2, v1.7.4 and v1.6.2). A pin is resolved when
  it is at or above every listed fix, or when its own release line has a listed fix and
  every fix on that line is at or below it. A pin on a line no listed fix belongs to,
  below the newest fix, is not resolved, and neither is a pin below its own line's fix:
  against that list with range `all`, 1.7.0 stays IN_RANGE while 1.7.4 and 1.9.0 are
  FIXED. A fix's release line is its epoch and its release with the last component
  removed, never shorter than one component (1.7.4 is on line 1.7, 7.31.1 on 7.31, 5.11
  on 5), the granularity the list itself is written at; a pin is on that line when its
  epoch matches and its release begins with that prefix.
- A list holding any clause that names no version resolves nothing, since the missing
  clause may be the pin's own line's fix or the newest one.
A range holding any clause other than a lower bound (`>=`, `>`) is never overridden by a
patched version, apart from the `= X` rule and the post-release rule above. When one
advisory has several entries for the same package, the strongest verdict wins, in the
order IN_RANGE, UNDETERMINED, UNPARSABLE, FIXED.

FEED VISIBILITY (--feed)
------------------------
For every IN_RANGE or UNDETERMINED advisory, `gh api --method GET advisories/<GHSA>`:
200 is IN_FEED, 404 is HIDDEN, anything else is UNKNOWN. Off by default, so tests and
offline runs make no such call.

ACCEPTED
--------
environments/accepted_advisories.toml, read with tools/check_lockfile_advisories'
load_all_acceptances (parsed, never grepped). A row is ACCEPTED for a lock when an entry
names (its GHSA id or its CVE id, its package, that lock). An IN_RANGE row stops counting
as a finding only when it is accepted for every lock that pins it; an UNDETERMINED row is
annotated but still counts. The register schema carries no expiry field, so the row shows
the entry's register_entry pointer, which is where the re-review trigger lives.

OUTPUT
------
One line per IN_RANGE or UNDETERMINED row (status, GHSA, severity, name==pin, locks,
range, patched, feed, upstream publication date, match, rule, and the entry's own name
when it was REPO-MATCHED from free text), then UNPARSABLE rows, UNPINNED-NAME entries,
NON-PYTHON entries, UNMAPPED packages, UNCOVERED packages (the [unmapped] table) and
UNCHECKED repositories, then ONE `TOTAL:` line carrying every count, then a verdict line.
A rule decided by a list of several patched versions says how, after a `;`, and so does a
rule whose patched versions resolved nothing because they resolve the base release too.
FIXED rows are counted, by rule, and listed only in the --json report.

EXIT CODES
----------
0  at least one repository was queried, every repository listed, and no unaccepted
   IN_RANGE, no UNDETERMINED and no UNPARSABLE row remains
1  findings: an IN_RANGE row not accepted for some lock, or any UNDETERMINED or
   UNPARSABLE row
2  could not certify: a usage error (including a --json or --save-raw path that cannot be
   written), an unreadable or malformed map or acceptance file, an unreadable lock, no
   lock found, no repository to query, or any repository UNCHECKED
--offline queries nothing and exits 0 once the locks and the map load; it prints UNMAPPED
and UNCOVERED packages and a TOTAL line that says it is not an advisory verdict. Never
gate on it.

NOT IN SCOPE
------------
Advisories that exist only in GitHub's global database and were never filed upstream:
pip-audit covers those (tools/audit_all_locks.py). Packages in the [unmapped] table.
Whether this runs in CI.

Usage:
    python tools/watch_upstream_advisories.py --feed
    python tools/watch_upstream_advisories.py --offline
    python tools/watch_upstream_advisories.py --feed --json report.json --save-raw raw/
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import pathlib
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from packaging.specifiers import InvalidSpecifier, Specifier, SpecifierSet
from packaging.version import InvalidVersion, Version

if __package__:  # imported as tools.watch_upstream_advisories (the tests, or `python -m`)
    from tools import audit_all_locks as all_locks
    from tools import check_lockfile_advisories as advisories
    from tools import check_lockfile_freshness as freshness
else:  # `python tools/watch_upstream_advisories.py`: the siblings beside this file
    import audit_all_locks as all_locks  # type: ignore[no-redef]
    import check_lockfile_advisories as advisories  # type: ignore[no-redef]
    import check_lockfile_freshness as freshness  # type: ignore[no-redef]

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_MAP_FILE = "environments/upstream_repos.toml"
DEFAULT_TIMEOUT_SECONDS = 120
DEFAULT_JOBS = 4

PYTHON_ECOSYSTEMS = frozenset({"pip", "pypi", "other", ""})

IN_RANGE = "IN_RANGE"
FIXED = "FIXED"
UNDETERMINED = "UNDETERMINED"
UNPARSABLE = "UNPARSABLE"
# Strongest first: when one advisory has several entries for one pin, this order decides.
_PRECEDENCE = {IN_RANGE: 3, UNDETERMINED: 2, UNPARSABLE: 1, FIXED: 0}

NAME_MATCH = "NAME"
REPO_MATCH = "REPO-MATCHED"

_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_GHSA_RE = re.compile(r"^GHSA(-[23456789cfghjmpqrvwx]{4}){3}$", re.IGNORECASE)
_CLAUSE_RE = re.compile(r"^(<=|>=|==|!=|<|>|=)\s*([^\s,<>=!]+)$")
# Built with chr() so no string literal here holds a non-ASCII value.
_LESS_EQUAL_SIGN = chr(0x2264)
_GREATER_EQUAL_SIGN = chr(0x2265)
_ALL_RE = re.compile(r"^all(?:\s+versions)?$", re.IGNORECASE)
_HYPHEN_RANGE_RE = re.compile(r"^(\S+)\s+-\s+(\S+)$")
_AND_EARLIER_RE = re.compile(r"^(\S+)\s+and\s+(?:earlier|below|lower|prior)$", re.IGNORECASE)
_BARE_VERSION_RE = re.compile(r"^v?[0-9][0-9A-Za-z.!+_-]*$")
_PATCHED_CLAUSE_RE = re.compile(r"^(?:>=|==|=)?\s*([^\s,<>=!~]+?)\+?$")
# PEP 508's distribution-name pattern. An advisory entry whose name fails it (free text,
# such as a sentence naming the project) is matched by repository, never by name.
_DIST_NAME_RE = re.compile(r"^([A-Z0-9]|[A-Z0-9][A-Z0-9._-]*[A-Z0-9])$", re.IGNORECASE)
_HTTP_STATUS_RE = re.compile(r"\(HTTP (\d{3})\)")


class MapError(ValueError):
    """environments/upstream_repos.toml is unreadable or malformed."""


class RangeError(ValueError):
    """A vulnerable-version range is not in GitHub's `<op> <version>, ...` form."""


def normalize(name: str) -> str:
    """PEP 503 form, the one every comparison here uses."""
    return advisories._normalize(name)


def show(text: object) -> str:
    """Upstream text as one ASCII line: verbatim, with non-ASCII and controls escaped."""
    return ascii(str(text))[1:-1]


# --------------------------------------------------------------------------- map


@dataclass(frozen=True)
class RepoMap:
    repos: dict[str, str]
    unmapped: dict[str, str]


def map_problems(data: Mapping[str, Any]) -> list[str]:
    """Every way a parsed map breaks the rules the header of the map file states."""
    problems: list[str] = []
    extra = sorted(set(data) - {"repos", "unmapped"})
    if extra:
        problems.append(f"unexpected top-level key(s): {', '.join(extra)}")
    tables: dict[str, Mapping[str, Any]] = {}
    for table in ("repos", "unmapped"):
        value = data.get(table)
        if not isinstance(value, Mapping):
            problems.append(f"[{table}] is missing or is not a table")
            continue
        tables[table] = value
        for key, item in value.items():
            if key != normalize(key):
                problems.append(
                    f"[{table}] key {key!r} is not in PEP 503 form ({normalize(key)!r})"
                )
            if not isinstance(item, str) or not item.strip():
                problems.append(f"[{table}] {key!r} must be a non-empty string")
                continue
            if table == "repos":
                owner, _, repo = item.partition("/")
                if not _SLUG_RE.match(item) or owner in {".", ".."} or repo in {".", ".."}:
                    problems.append(f"[repos] {key!r} = {item!r} is not an owner/repo slug")
    if len(tables) == 2:
        both = sorted(set(tables["repos"]) & set(tables["unmapped"]))
        if both:
            problems.append(f"in both [repos] and [unmapped]: {', '.join(both)}")
    return problems


def load_map(path: pathlib.Path) -> RepoMap:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise MapError(f"cannot read {path}: {exc}") from exc
    problems = map_problems(data)
    if problems:
        raise MapError(f"{path}: " + "; ".join(problems))
    return RepoMap(
        repos={key: str(value).strip() for key, value in data["repos"].items()},
        unmapped={key: str(value).strip() for key, value in data["unmapped"].items()},
    )


# --------------------------------------------------------------------------- pins

Pins = dict[str, dict[str, tuple[str, ...]]]  # package -> version -> locks pinning it


def collect_pins(locks: Sequence[str], root: pathlib.Path) -> Pins:
    """name -> version -> sorted locks. Raises OSError when a lock cannot be read."""
    found: dict[str, dict[str, set[str]]] = {}
    for lock in locks:
        for name, entry in freshness.parse_compiled_file(root / lock).items():
            found.setdefault(normalize(name), {}).setdefault(entry.version, set()).add(lock)
    return {
        name: {version: tuple(sorted(where)) for version, where in sorted(versions.items())}
        for name, versions in sorted(found.items())
    }


# --------------------------------------------------------------------------- ranges


def normalise_range(text: str) -> tuple[str, str]:
    """(range in `<op> <version>, ...` form, the interpretation applied or "").

    Only the five rewrites the module docstring lists, each to its widest reading.
    "all" comes back as the empty string, which parse_range reads as every version.
    """
    value = text.strip()
    used: list[str] = []
    if _LESS_EQUAL_SIGN in value or _GREATER_EQUAL_SIGN in value:
        value = value.replace(_LESS_EQUAL_SIGN, "<=").replace(_GREATER_EQUAL_SIGN, ">=")
        used.append("unicode-operators")
    if _ALL_RE.match(value):
        return "", ", ".join([*used, "all-versions"])
    hyphen = _HYPHEN_RANGE_RE.match(value)
    earlier = _AND_EARLIER_RE.match(value)
    if hyphen:
        value = f">= {hyphen.group(1)}, <= {hyphen.group(2)}"
        used.append("hyphen-range-inclusive")
    elif earlier:
        value = f"<= {earlier.group(1)}"
        used.append("and-earlier")
    elif _BARE_VERSION_RE.match(value):
        value = f"= {value}"
        used.append("bare-version-as-single-version")
    return value, ", ".join(used)


def parse_range(text: object) -> tuple[list[tuple[str, Version]], SpecifierSet, str]:
    """GitHub's range text as clauses, a SpecifierSet and the interpretation applied."""
    raw = "" if text is None else str(text)
    if not raw.strip():
        raise RangeError("empty range")
    normalised, interpretation = normalise_range(raw)
    if not normalised:  # "all": every version, no clause
        return [], SpecifierSet("", prereleases=True), interpretation
    clauses: list[tuple[str, Version]] = []
    for part in normalised.split(","):
        match = _CLAUSE_RE.match(part.strip())
        if not match:
            raise RangeError(f"clause {part.strip()!r} is not '<op> <version>'")
        operator = "==" if match.group(1) == "=" else match.group(1)
        try:
            clauses.append((operator, Version(match.group(2))))
        except InvalidVersion as exc:
            raise RangeError(f"{match.group(2)!r} is not a PEP 440 version") from exc
    try:
        spec = SpecifierSet(",".join(f"{op}{ver}" for op, ver in clauses), prereleases=True)
    except InvalidSpecifier as exc:
        raise RangeError(str(exc)) from exc
    return clauses, spec, interpretation


def parse_patched(text: object) -> tuple[list[Version], int]:
    """(versions a patched-versions string names as fixed, clauses that named no version).

    Empty clauses (a trailing comma) are not counted. The second number matters only for
    a list of several clauses, which resolves nothing while any clause is unusable.
    """
    out: list[Version] = []
    unusable = 0
    for part in ("" if text is None else str(text)).split(","):
        part = part.strip()
        if not part:
            continue
        match = _PATCHED_CLAUSE_RE.match(part)
        if not match:
            unusable += 1
            continue
        try:
            out.append(Version(match.group(1)))
        except InvalidVersion:
            unusable += 1
    return out, unusable


# A fix's RELEASE LINE is the series it was released for: its epoch and its release minus
# the last component, never shorter than one component. 1.7.4 is on line 1.7, 7.31.1 on
# 7.31, 5.11 on 5, and a fix spelt `3` on line 3. Why that granularity: the two backport
# lists the upstream repositories carried when this was written name one fix per series,
# each written one component below the series it closes (pydantic's GHSA-5jqp-qgf6-3pvh:
# v1.8.2, v1.7.4, v1.6.2 for 1.8, 1.7 and 1.6; ipython's GHSA-pq7m-3gw7-gq5x: 8.0.1,
# 7.31.1, 7.16.3, 5.11). Whatever the granularity, a pin on no listed fix's line is
# FIXED only when it is at or above every listed fix; otherwise it stays open. Where two
# fixes put a pin on two lines (2.0 and 2.5.3 for a pin 2.5.1), the pin is resolved only
# if BOTH are at or below it, so a coarser line can never clear a pin a finer one leaves
# open.
ReleaseLine = tuple[int, tuple[int, ...]]


def release_line(fixed: Version) -> ReleaseLine:
    """The release line a fixed version closes (see the comment above)."""
    return fixed.epoch, fixed.release[: max(1, len(fixed.release) - 1)]


def on_line(pin: Version, line: ReleaseLine) -> bool:
    """Whether ``pin``'s release begins with the line's prefix (missing parts read as 0)."""
    epoch, prefix = line
    release = pin.release + (0,) * max(0, len(prefix) - len(pin.release))
    return pin.epoch == epoch and release[: len(prefix)] == prefix


def patched_resolves(pin: Version, patched: Sequence[Version], unusable: int) -> tuple[bool, str]:
    """(whether the patched versions resolve ``pin``, how, for the row; "" for one fix).

    One fix is read as the first fixed release of the whole range. Several fixes are read
    per release line, and a pin they do not clearly resolve stays open: the reading that
    fails closed, never toward FIXED.
    """
    if len(patched) + unusable <= 1:  # one clause, or none
        return bool(patched) and patched[0] <= pin, ""
    if unusable:
        return False, (f"patched: {unusable} of {len(patched) + unusable} clause(s) name no "
                       f"version, so the list resolves nothing")
    newest = max(patched)
    if pin >= newest:
        return True, f"patched: at or above every listed fix, the newest {newest}"
    own = sorted(fixed for fixed in patched if on_line(pin, release_line(fixed)))
    if not own:
        return False, (f"patched: no listed fix is on the pin's release line, and the pin "
                       f"is below the newest fix {newest}")
    if all(fixed <= pin for fixed in own):
        return True, (f"patched: at or above {', '.join(str(fixed) for fixed in own)}, "
                      f"the fix on its release line")
    above = min(fixed for fixed in own if fixed > pin)
    return False, f"patched: below {above}, a fix on its release line"


def classify(range_text: object, patched_text: object, version: str) -> tuple[str, str]:
    """(status, rule) for one pinned version against one vulnerability entry.

    The rule is `<name>`, then ` (interpreted: ...)` when the range was rewritten, then
    `; patched: ...` when a list of several patched versions decided it, or when patched
    versions resolved nothing because they resolve the pin's base release too.
    """
    try:
        clauses, spec, interpretation = parse_range(range_text)
    except RangeError as exc:
        return UNPARSABLE, f"range: {exc}"
    try:
        pin = Version(version)
    except InvalidVersion:
        return UNPARSABLE, f"pinned version {version!r} is not PEP 440"
    patched, unusable = parse_patched(patched_text)
    status, rule, note = _classify(clauses, spec, pin, patched, unusable)
    if interpretation:
        rule = f"{rule} (interpreted: {interpretation})"
    return status, f"{rule}; {note}" if note else rule


def rule_name(rule: str) -> str:
    """The rule's name alone, without its interpretation or patched note."""
    return re.split(r"[ ;]", rule, maxsplit=1)[0]


_ORDER: dict[str, Callable[[Version, Version], bool]] = {
    "<": lambda pin, bound: pin < bound,
    "<=": lambda pin, bound: pin <= bound,
    ">": lambda pin, bound: pin > bound,
    ">=": lambda pin, bound: pin >= bound,
    "==": lambda pin, bound: pin == bound,
    "!=": lambda pin, bound: pin != bound,
}


def post_release_base(pin: Version) -> Version | None:
    """The release ``pin`` is a post-release of, or None when it is not a post-release.

    Only the post segment is removed, with a dev segment of that post-release (2.0.post1.dev1
    is a snapshot of 2.0.post1). The epoch, a pre-release and a local label stay, so the
    base of 2.0rc1.post1 is 2.0rc1, never 2.0.
    """
    if not pin.is_postrelease:
        return None
    text = ".".join(str(part) for part in pin.release)
    if pin.epoch:
        text = f"{pin.epoch}!{text}"
    if pin.pre is not None:
        text += f"{pin.pre[0]}{pin.pre[1]}"
    if pin.local is not None:
        text += f"+{pin.local}"
    return Version(text)


def _holds(op: str, bound: Version, pin: Version) -> bool:
    """Whether one clause holds for ``pin``: by PEP 440 ordering OR that clause's membership.

    Read clause by clause, never the whole range by one reading: 2.0+cpu holds `> 2.0rc1`
    by ordering (membership drops a local build of the bound's release from `>`) and
    `<= 2.0` by membership (ordering puts the local label above 2.0).
    """
    return _ORDER[op](pin, bound) or Specifier(f"{op}{bound}", prereleases=True).contains(pin)


def _inside(pin: Version, clauses: Sequence[tuple[str, Version]], spec: SpecifierSet) -> bool:
    """Whether ``pin`` itself is inside the range: every clause holds for it (_holds), or
    the whole set's membership says so, which implies the first."""
    return all(_holds(op, bound, pin) for op, bound in clauses) or spec.contains(pin)


def in_range(pin: Version, clauses: Sequence[tuple[str, Version]], spec: SpecifierSet) -> bool:
    """Whether ``pin`` is inside the range: by PEP 440 version ORDERING, OR by membership,
    read clause by clause (_holds), OR, for a post-release, because the release it is a
    post-release of is inside.

    Ordering alone: under PEP 440 a specifier `< 2.0` excludes 2.0rc1 and `> 2.5` excludes
    2.5.post1, which are pip's rules for SELECTING a release. An advisory range is about
    which releases carry the defect, and 2.0rc1 precedes the fixed 2.0, so ordering reads
    it as inside `< 2.0`. Membership alone: ordering puts a local version such as 2.0+cpu
    above 2.0, while a specifier ignores the local label, so `<= 2.0` contains it. Clause
    by clause: 2.0+cpu holds `> 2.0rc1` by ordering and `<= 2.0` by membership, so it is
    inside `> 2.0rc1, <= 2.0` as 2.0 is, though neither reading holds both clauses. Base
    release: ordering and membership both put 2.0.post1 above 2.0, so outside `<= 2.0`,
    while PEP 440 defines a post-release as fixing errors that do not affect the
    distributed software, so 2.0.post1 carries 2.0's code and is inside wherever 2.0 is
    (post_release_base). Any one saying "inside" is enough: the union is the reading that
    cannot hide a pin. For a pin without a local label, membership never holds a clause
    ordering fails, so the clause-by-clause reading changes nothing there.

    Except where the range draws its own line between the base and the pin: when a clause
    that holds for the pin by neither reading has its bound above the base (a post-release
    of it or a dev release of one, as in `< 2.9.0.post1` against 2.9.0.post2, or
    `!= 2.0.post1` against 2.0.post1), upstream distinguishes post-releases there, so the
    pin's own reading decides.

    Side effect, fail-closed: a range no public version is inside can hold a local version
    clause by clause, so `> 2.0rc1, <= 2.0rc1` holds 2.0rc1+cpu, which reads IN_RANGE.
    """
    if _inside(pin, clauses, spec):
        return True
    base = post_release_base(pin)
    if base is None:
        return False
    if any(base < bound and not _holds(op, bound, pin) for op, bound in clauses):
        return False
    return _inside(base, clauses, spec)


def base_also_resolved(base: Version, patched: Sequence[Version], unusable: int) -> bool:
    """Whether the patched versions resolve a post-release's base release ``base`` too.

    Each fix is read without its local label, since 2.9.0+cpu is a local build of 2.9.0.
    It decides a pin only in the `= X` rule and the post-release rule, and only where the
    range holds the base, which then reads IN_RANGE whatever the list says. A list that
    resolves the base contradicts the range there, and the post-release carries the
    base's code, so the list cannot clear the post-release either.
    """
    return patched_resolves(base, [Version(fixed.public) for fixed in patched], unusable)[0]


_THROUGH_BASE_NOTE = "patched: also resolves its base release {}, which the range holds"


def _classify(
    clauses: list[tuple[str, Version]], spec: SpecifierSet, pin: Version,
    patched: list[Version], unusable: int,
) -> tuple[str, str, str]:
    """(status, rule name, patched note). The note is kept only where patched decided."""
    resolved, note = patched_resolves(pin, patched, unusable)
    base = post_release_base(pin)
    # Used only where the base release decides the pin: the `= X` rule and the
    # post-release rule. A pin inside on its own keeps its rule (see base_also_resolved).
    through_base = (resolved and base is not None and _inside(base, clauses, spec)
                    and base_also_resolved(base, patched, unusable))
    if len(clauses) == 1 and clauses[0][0] == "==":
        only = clauses[0][1]
        if pin == only or spec.contains(pin):
            return IN_RANGE, "single-version-equal", ""
        if pin < only:
            return UNDETERMINED, "single-version-pin-below", ""
        if through_base:
            return (UNDETERMINED, "single-version-pin-above-unresolved",
                    _THROUGH_BASE_NOTE.format(base))
        if resolved:
            return FIXED, "single-version-pin-above-patched", note
        return UNDETERMINED, "single-version-pin-above-unresolved", note
    if not in_range(pin, clauses, spec):
        return FIXED, "out-of-range", ""
    if not _inside(pin, clauses, spec):  # inside only through its base release
        if through_base:
            return IN_RANGE, "post-release-in-range", _THROUGH_BASE_NOTE.format(base)
        if resolved:
            return FIXED, "post-release-patched", note
        return IN_RANGE, "post-release-in-range", note
    if all(op in (">=", ">") for op, _ in clauses):
        if resolved:
            return FIXED, "lower-bound-only-patched", note
        return IN_RANGE, "in-range", note
    return IN_RANGE, "in-range", ""


# --------------------------------------------------------------------------- fetching


@dataclass(frozen=True)
class Listing:
    """One repository's advisories, or why they could not be listed (``advisories`` None)."""

    advisories: list[dict[str, Any]] | None
    detail: str = ""


RepoFetcher = Callable[[str], Listing]
FeedLookup = Callable[[str], "int | None"]


def _http_status(stderr: str) -> int | None:
    found = _HTTP_STATUS_RE.findall(stderr or "")
    return int(found[-1]) if found else None


def _run_gh(args: list[str], timeout: int) -> tuple[int, str, str]:
    try:
        done = subprocess.run(
            ["gh", *args], capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        return -1, "", f"timed out after {timeout}s"
    except OSError as exc:
        return -1, "", f"could not start gh: {exc}"
    return done.returncode, done.stdout or "", done.stderr or ""


def parse_listing(stdout: str) -> Listing:
    """Flatten `gh api --paginate --slurp` output: a JSON list of pages of advisories."""
    try:
        pages = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return Listing(None, f"response is not JSON: {exc}")
    if not isinstance(pages, list) or not all(isinstance(page, list) for page in pages):
        return Listing(None, "response is not a list of advisory pages")
    items = [item for page in pages for item in page]
    if not all(isinstance(item, dict) for item in items):
        return Listing(None, "a listed advisory is not a JSON object")
    return Listing(items)


def gh_fetcher(timeout: int = DEFAULT_TIMEOUT_SECONDS) -> RepoFetcher:
    """The live fetcher: one paginated read-only GET per repository."""

    def fetch(repo: str) -> Listing:
        code, out, err = _run_gh(
            ["api", "--method", "GET", "--paginate", "--slurp",
             f"repos/{repo}/security-advisories?per_page=100"],
            timeout,
        )
        if code != 0:
            lines = [line.strip() for line in err.splitlines() if line.strip()]
            status = _http_status(err)
            said = f"HTTP {status}" if status is not None else f"gh exited {code}"
            return Listing(None, f"{said}: {lines[-1] if lines else 'no error text'}")
        return parse_listing(out)

    return fetch


def gh_feed_lookup(timeout: int = DEFAULT_TIMEOUT_SECONDS) -> FeedLookup:
    """The live global-database lookup: the HTTP status of advisories/<GHSA>."""

    def lookup(ghsa: str) -> int | None:
        code, _, err = _run_gh(["api", "--method", "GET", f"advisories/{ghsa}"], timeout)
        return 200 if code == 0 else _http_status(err)

    return lookup


# --------------------------------------------------------------------------- evaluation


@dataclass(frozen=True)
class Row:
    status: str
    rule: str
    ghsa: str
    cve: str
    severity: str
    package: str
    version: str
    locks: tuple[str, ...]
    range_text: str
    patched_text: str
    published: str
    match: str
    repos: tuple[str, ...]
    feed: str = "not checked"
    accepted_locks: tuple[str, ...] = ()
    register: tuple[str, ...] = ()
    entry_name: str = ""  # an entry's free-text name, when it was REPO-MATCHED from it

    @property
    def unaccepted_locks(self) -> tuple[str, ...]:
        return tuple(lock for lock in self.locks if lock not in self.accepted_locks)

    @property
    def is_finding(self) -> bool:
        if self.status == IN_RANGE:
            return bool(self.unaccepted_locks)
        return self.status in (UNDETERMINED, UNPARSABLE)

    def line(self) -> str:
        accepted = ""
        if self.accepted_locks:
            accepted = (
                f" ACCEPTED in {len(self.accepted_locks)} of {len(self.locks)} lock(s)"
                f" (register: {'; '.join(self.register)}; expiry: none in the register schema)"
            )
        named = f" entry-name=\"{show(self.entry_name)}\"" if self.entry_name else ""
        return (
            f"{self.status:<12} {show(self.ghsa)} sev={show(self.severity) or '-'} "
            f"{self.package}=={self.version} locks={','.join(self.locks)} "
            f"range=\"{show(self.range_text)}\" patched=\"{show(self.patched_text)}\" "
            f"feed={self.feed} published={show(self.published) or '-'} match={self.match}"
            f"{named} rule={show(self.rule)}{accepted}"
        )

    def as_json(self) -> dict[str, Any]:
        return {
            "status": self.status, "rule": self.rule, "ghsa": self.ghsa, "cve": self.cve,
            "severity": self.severity, "package": self.package, "version": self.version,
            "locks": list(self.locks), "range": self.range_text, "patched": self.patched_text,
            "published": self.published, "match": self.match, "repos": list(self.repos),
            "feed": self.feed, "accepted_locks": list(self.accepted_locks),
            "register": list(self.register), "entry_name": self.entry_name,
            "finding": self.is_finding,
        }


@dataclass(frozen=True, order=True)
class Unmatched:
    """An advisory entry no rule read: its name matches no pin, or its ecosystem is not Python."""

    ghsa: str
    name: str
    ecosystem: str
    text: str

    def label(self) -> str:
        return f"{show(self.ghsa)} (\"{show(self.name)}\", ecosystem {show(self.ecosystem) or 'empty'})"


@dataclass
class Evaluation:
    rows: list[Row] = field(default_factory=list)
    listed: int = 0
    distinct: int = 0
    withdrawn: int = 0
    not_published: int = 0
    non_python: list[Unmatched] = field(default_factory=list)
    unpinned_names: list[Unmatched] = field(default_factory=list)


@dataclass(frozen=True)
class _Advisory:
    """The fields of one listed advisory that every row it produces carries."""

    ghsa: str
    cve: str
    severity: str
    published: str
    repos: tuple[str, ...]

    def row(self, status: str, rule: str, package: str, version: str,
            locks: tuple[str, ...], range_text: str, patched_text: str, match: str) -> Row:
        return Row(status=status, rule=rule, ghsa=self.ghsa, cve=self.cve,
                   severity=self.severity, package=package, version=version, locks=locks,
                   range_text=range_text, patched_text=patched_text,
                   published=self.published, match=match, repos=self.repos)


def _text(value: object) -> str:
    return "" if value is None else str(value)


def evaluate(
    pins: Pins, repo_map: RepoMap, listings: Mapping[str, Sequence[Mapping[str, Any]]]
) -> Evaluation:
    """Classify every listed advisory against every pin it can apply to."""
    result = Evaluation()
    repo_packages: dict[str, set[str]] = {}
    for package, slug in repo_map.repos.items():
        if package in pins:
            repo_packages.setdefault(slug.lower(), set()).add(package)

    first_seen: dict[str, tuple[Mapping[str, Any], set[str]]] = {}
    for slug in sorted(listings):
        for index, advisory in enumerate(listings[slug]):
            result.listed += 1
            ghsa = _text(advisory.get("ghsa_id")).strip() or f"(no ghsa_id: {slug} #{index})"
            first_seen.setdefault(ghsa, (advisory, set()))[1].add(slug.lower())
    result.distinct = len(first_seen)

    best: dict[tuple[str, str, str], Row] = {}
    for ghsa, (advisory, repos) in sorted(first_seen.items()):
        state = _text(advisory.get("state")).strip().lower()
        if advisory.get("withdrawn_at") or state == "withdrawn":
            result.withdrawn += 1
            continue
        if state in ("draft", "triage", "closed"):
            result.not_published += 1
            continue
        mapped_here = sorted(set().union(*(repo_packages.get(slug, set()) for slug in repos)))
        facts = _Advisory(
            ghsa=ghsa,
            cve=_text(advisory.get("cve_id")),
            severity=_text(advisory.get("severity")),
            published=_text(advisory.get("published_at"))[:10],
            repos=tuple(sorted(repos)),
        )
        entries = advisory.get("vulnerabilities")
        if not isinstance(entries, list) or not entries:
            for package in mapped_here:
                for version, locks in pins[package].items():
                    _keep(best, facts.row(UNPARSABLE, "the advisory lists no vulnerable package",
                                          package, version, locks, "", "", REPO_MATCH))
            continue
        for entry in entries:
            package_info = entry.get("package") if isinstance(entry, Mapping) else None
            if not isinstance(package_info, Mapping):
                package_info = {}
            ecosystem = _text(package_info.get("ecosystem")).strip().lower()
            raw_name = _text(package_info.get("name")).strip()
            is_dist_name = bool(_DIST_NAME_RE.match(raw_name))
            where = (f"{show(ghsa)} in {','.join(sorted(repos))}: names \"{show(raw_name)}\" "
                     f"(ecosystem {show(ecosystem) or 'empty'})")
            mapped = f"mapped here: {', '.join(mapped_here) or 'none'}"
            if ecosystem not in PYTHON_ECOSYSTEMS:
                pinned = is_dist_name and normalize(raw_name) in pins
                result.non_python.append(Unmatched(ghsa, raw_name, ecosystem, (
                    f"{where}, an ecosystem this watch does not read; "
                    f"{'the name IS a pinned package; ' if pinned else ''}{mapped}")))
                continue
            entry_name = ""
            if is_dist_name:
                name = normalize(raw_name)
                if name not in pins:
                    result.unpinned_names.append(Unmatched(ghsa, raw_name, ecosystem, (
                        f"{where}, which no lock pins; {mapped}")))
                    continue
                targets, how = [name], NAME_MATCH
            else:  # empty, or free text that is no distribution name: inferred from the repo
                targets, how, entry_name = mapped_here, REPO_MATCH, raw_name
            entry_map: Mapping[str, Any] = entry if isinstance(entry, Mapping) else {}
            range_text = _text(entry_map.get("vulnerable_version_range"))
            patched_text = _text(entry_map.get("patched_versions"))
            for package in targets:
                for version, locks in pins[package].items():
                    status, rule = classify(range_text, patched_text, version)
                    _keep(best, replace(
                        facts.row(status, rule, package, version, locks,
                                  range_text, patched_text, how),
                        entry_name=entry_name))
    result.rows = sorted(
        best.values(), key=lambda r: (-_PRECEDENCE[r.status], r.package, r.version, r.ghsa)
    )
    result.unpinned_names = sorted(set(result.unpinned_names))
    result.non_python = sorted(result.non_python)
    return result


def _keep(best: dict[tuple[str, str, str], Row], row: Row) -> None:
    key = (row.ghsa, row.package, row.version)
    held = best.get(key)
    if held is None or _PRECEDENCE[row.status] > _PRECEDENCE[held.status]:
        best[key] = row


def annotate_acceptances(
    rows: Iterable[Row], acceptances: Mapping[tuple[str, str, str], advisories.Acceptance]
) -> list[Row]:
    out = []
    for row in rows:
        if row.status not in (IN_RANGE, UNDETERMINED):
            out.append(row)
            continue
        ids = {row.ghsa, row.cve} - {""}
        hits = [
            acceptances[(advisory_id, row.package, lock)]
            for lock in row.locks for advisory_id in sorted(ids)
            if (advisory_id, row.package, lock) in acceptances
        ]
        out.append(replace(
            row,
            accepted_locks=tuple(sorted({hit.lock for hit in hits})),
            register=tuple(sorted({hit.register_entry for hit in hits})),
        ))
    return out


def annotate_feed(rows: Iterable[Row], lookup: FeedLookup) -> list[Row]:
    rows = list(rows)
    wanted = sorted({row.ghsa for row in rows if row.status in (IN_RANGE, UNDETERMINED)})
    verdict: dict[str, str] = {}
    for ghsa in wanted:
        status = lookup(ghsa) if _GHSA_RE.match(ghsa) else None
        verdict[ghsa] = {200: "IN_FEED", 404: "HIDDEN"}.get(status or 0, "UNKNOWN")
    return [replace(row, feed=verdict[row.ghsa]) if row.ghsa in verdict else row for row in rows]


# --------------------------------------------------------------------------- report


@dataclass
class Report:
    locks: list[str]
    pins: Pins
    repo_map: RepoMap
    queried: list[str] = field(default_factory=list)
    unchecked: dict[str, str] = field(default_factory=dict)
    evaluation: Evaluation = field(default_factory=Evaluation)
    feed_checked: bool = False
    offline: bool = False

    @property
    def unmapped(self) -> list[str]:
        known = set(self.repo_map.repos) | set(self.repo_map.unmapped)
        return [package for package in self.pins if package not in known]

    @property
    def uncovered(self) -> list[str]:
        return [package for package in self.pins if package in self.repo_map.unmapped]

    @property
    def stale_map_entries(self) -> list[str]:
        known = set(self.repo_map.repos) | set(self.repo_map.unmapped)
        return sorted(known - set(self.pins))

    def by_status(self, status: str) -> list[Row]:
        return [row for row in self.evaluation.rows if row.status == status]

    def exit_code(self) -> int:
        if self.offline:
            return 0
        if self.unchecked or not self.queried:
            return 2
        return 1 if any(row.is_finding for row in self.evaluation.rows) else 0

    def total_line(self) -> str:
        pin_count = sum(
            len(where) for versions in self.pins.values() for where in versions.values()
        )
        distinct_pins = sum(len(versions) for versions in self.pins.values())
        head = (
            f"{len(self.locks)} lock(s), {pin_count} pin(s), {distinct_pins} distinct "
            f"name==version pin(s), {len(self.pins)} package(s); "
            f"{len(self.unmapped)} UNMAPPED package(s), {len(self.uncovered)} UNCOVERED "
            f"package(s) ([unmapped] table), {len(self.stale_map_entries)} map entr(ies) for "
            f"unpinned packages"
        )
        if self.offline:
            return f"TOTAL: OFFLINE - 0 repositories queried, NOT an advisory verdict; {head}"
        e = self.evaluation
        in_range = self.by_status(IN_RANGE)
        unaccepted = [row for row in in_range if row.unaccepted_locks]
        undetermined = self.by_status(UNDETERMINED)
        unparsable = self.by_status(UNPARSABLE)
        fixed = self.by_status(FIXED)
        fixed_rules: dict[str, int] = {}
        for row in fixed:
            rule = rule_name(row.rule)
            fixed_rules[rule] = fixed_rules.get(rule, 0) + 1
        by_rule = ", ".join(f"{rule} {n}" for rule, n in sorted(fixed_rules.items())) or "none"
        feed = "feed not checked"
        if self.feed_checked:
            ids = {row.ghsa: row.feed for row in in_range + undetermined}
            seen = {name: sum(1 for v in ids.values() if v == name)
                    for name in ("IN_FEED", "HIDDEN", "UNKNOWN")}
            feed = (f"feed over {len(ids)} in-range/undetermined advisories: "
                    f"{seen['IN_FEED']} IN_FEED, {seen['HIDDEN']} HIDDEN, "
                    f"{seen['UNKNOWN']} UNKNOWN")
        return (
            f"TOTAL: {head}; {len(self.queried)} repo(s) queried, "
            f"{len(self.queried) - len(self.unchecked)} listed, "
            f"{len(self.unchecked)} UNCHECKED; "
            f"{e.listed} advisories listed ({e.distinct} distinct), "
            f"{e.withdrawn} withdrawn skipped, {e.not_published} not-published skipped, "
            f"{len(e.non_python)} non-Python entr(ies) skipped; "
            f"IN_RANGE {len(in_range)} row(s) / {_distinct(in_range)} advisories "
            f"({len(in_range) - len(unaccepted)} row(s) ACCEPTED in every lock, "
            f"{len(unaccepted)} not); "
            f"UNDETERMINED {len(undetermined)} row(s) / {_distinct(undetermined)} advisories; "
            f"UNPARSABLE {len(unparsable)} row(s) / {_distinct(unparsable)} advisories; "
            f"FIXED {len(fixed)} row(s) ({by_rule}); "
            f"REPO-MATCHED {sum(1 for row in e.rows if row.match == REPO_MATCH)} row(s); "
            f"{len(e.unpinned_names)} UNPINNED-NAME entr(ies); {feed}"
        )

    def unmatched_note(self) -> str:
        """Every advisory with an entry no rule read, by id, for the verdict line."""
        entries = sorted(set(self.evaluation.unpinned_names) | set(self.evaluation.non_python))
        if not entries:
            return ""
        labels = list(dict.fromkeys(entry.label() for entry in entries))
        return (f" READ BY HAND: {len(labels)} advisory entr(ies) matched no pin and were read "
                f"by no rule (the UNPINNED-NAME and NON-PYTHON lines above): "
                f"{'; '.join(labels)}.")

    def verdict_line(self) -> str:
        code = self.exit_code()
        if self.offline:
            return ("OFFLINE: enumeration only; no repository was queried, so this is no "
                    "evidence about advisories.")
        if code == 2 and not self.queried:
            return ("NOT CERTIFIED: no repository was queried, because the map assigns no "
                    "pinned package to a repository, so this run is no evidence about "
                    "advisories.")
        if code == 2:
            return (f"NOT CERTIFIED: {len(self.unchecked)} repository listing(s) failed; their "
                    f"packages were not checked, so this run is no evidence that they are "
                    f"clean." + self.unmatched_note())
        if code == 1:
            return ("FINDINGS: see the IN_RANGE, UNDETERMINED and UNPARSABLE lines above."
                    + self.unmatched_note())
        return (f"OK: all {len(self.queried)} mapped repositor(ies) were listed, and no "
                "unaccepted IN_RANGE, no UNDETERMINED and no UNPARSABLE row remains (UNMAPPED "
                "and UNCOVERED packages are not covered)." + self.unmatched_note())

    def lines(self) -> list[str]:
        out: list[str] = []
        if not self.offline:
            for status in (IN_RANGE, UNDETERMINED, UNPARSABLE):
                out.extend(row.line() for row in self.by_status(status))
            out.extend(f"UNPINNED-NAME {entry.text}" for entry in self.evaluation.unpinned_names)
            out.extend(f"NON-PYTHON   {entry.text}" for entry in self.evaluation.non_python)
        for package in self.unmapped:
            versions = self.pins[package]
            where = sorted({lock for locks in versions.values() for lock in locks})
            out.append(f"UNMAPPED     {package}=={','.join(versions)} in {','.join(where)}: "
                       f"in neither table of the map")
        for package in self.uncovered:
            out.append(f"UNCOVERED    {package}: {show(self.repo_map.unmapped[package])}")
        if not self.offline:
            for slug, detail in sorted(self.unchecked.items()):
                packages = sorted(package for package, mapped in self.repo_map.repos.items()
                                  if mapped.lower() == slug.lower() and package in self.pins)
                out.append(f"UNCHECKED    {slug}: {show(detail)} "
                           f"(packages: {', '.join(packages)})")
        out.append(self.total_line())
        out.append(self.verdict_line())
        return out

    def as_json(self) -> dict[str, Any]:
        return {
            "offline": self.offline,
            "exit_code": self.exit_code(),
            "total": self.total_line(),
            "locks": self.locks,
            "queried": self.queried,
            "unchecked": self.unchecked,
            "unmapped": self.unmapped,
            "uncovered": {package: self.repo_map.unmapped[package] for package in self.uncovered},
            "stale_map_entries": self.stale_map_entries,
            "unpinned_names": [entry.text for entry in self.evaluation.unpinned_names],
            "non_python_entries": [entry.text for entry in self.evaluation.non_python],
            "rows": [row.as_json() for row in self.evaluation.rows],
        }


def _distinct(rows: Sequence[Row]) -> int:
    return len({row.ghsa for row in rows})


def repos_to_query(pins: Pins, repo_map: RepoMap) -> list[str]:
    """Each repository a pinned package maps to, once (compared case-insensitively)."""
    chosen: dict[str, str] = {}
    for package, slug in sorted(repo_map.repos.items()):
        if package in pins:
            chosen.setdefault(slug.lower(), slug)
    return sorted(chosen.values(), key=str.lower)


def list_repositories(
    repos: Sequence[str], fetcher: RepoFetcher, jobs: int
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, str]]:
    listings: dict[str, list[dict[str, Any]]] = {}
    unchecked: dict[str, str] = {}

    def one(slug: str) -> tuple[str, Listing]:
        try:
            return slug, fetcher(slug)
        except Exception as exc:  # a fetcher that raises must still fail closed
            return slug, Listing(None, f"fetch raised {type(exc).__name__}: {exc}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for slug, listing in pool.map(one, repos):
            if listing.advisories is None:
                unchecked[slug] = listing.detail or "no detail"
            else:
                listings[slug] = listing.advisories
    return listings, unchecked


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--offline", action="store_true",
                        help="query nothing: enumerate the locks and the map, print UNMAPPED")
    parser.add_argument("--feed", action="store_true",
                        help="look up each in-range or undetermined GHSA in the global database")
    parser.add_argument("--map", default=None,
                        help=f"package -> repository map (default: {DEFAULT_MAP_FILE})")
    parser.add_argument("--accept", default=None,
                        help=f"acceptance file (default: {advisories.DEFAULT_ACCEPT_FILE})")
    parser.add_argument("--json", default=None,
                        help="also write the full report, FIXED rows included, to this file")
    parser.add_argument("--save-raw", default=None,
                        help="write each repository's raw listing into this directory")
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS,
                        help="repositories listed concurrently (default: %(default)s)")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS,
                        help="seconds allowed per gh call (default: %(default)s)")
    return parser


def main(
    argv: list[str] | None = None,
    *,
    fetcher: RepoFetcher | None = None,
    feed_lookup: FeedLookup | None = None,
    locks: Sequence[str] | None = None,
    root: pathlib.Path | None = None,
) -> int:
    """CLI entry. The keyword-only arguments exist for tests: a fake fetcher and feed
    lookup, and a fixture tree's locks. The command line always uses discover_locks().

    Every usage error exits 2: argparse's own, a --jobs or --timeout below 1, and a --json
    or --save-raw path that cannot be written, which is checked before any listing.
    """
    parser = _parser()
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    if args.timeout < 1:
        parser.error("--timeout must be at least 1 second")
    json_path = pathlib.Path(args.json) if args.json else None
    if json_path is not None and (json_path.is_dir() or not json_path.parent.is_dir()):
        print(f"::error::--json {show(json_path)}: a directory, or its parent directory "
              f"does not exist")
        return 2

    base = root if root is not None else REPO_ROOT
    lock_list = list(locks) if locks is not None else all_locks.discover_locks()
    if not lock_list:
        print("::error::no hash-pinned lock found - tooling failure, not a clean scan")
        return 2
    try:
        pins = collect_pins(lock_list, base)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"::error::cannot read a lock: {exc}")
        return 2
    map_path = pathlib.Path(args.map) if args.map else base / DEFAULT_MAP_FILE
    try:
        repo_map = load_map(map_path)
    except MapError as exc:
        print(f"::error::{exc}")
        return 2

    report = Report(locks=lock_list, pins=pins, repo_map=repo_map, offline=args.offline)
    if not args.offline:
        accept_path = (pathlib.Path(args.accept) if args.accept
                       else base / advisories.DEFAULT_ACCEPT_FILE)
        try:
            acceptances = advisories.load_all_acceptances(accept_path)
        except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError, KeyError, TypeError,
                ValueError) as exc:  # TypeError: `accepted` is a table, or holds a non-table
            print(f"::error::cannot read {show(accept_path)}: {exc!r}")
            return 2
        raw_dir = pathlib.Path(args.save_raw) if args.save_raw else None
        if raw_dir is not None:
            try:
                raw_dir.mkdir(parents=True, exist_ok=True)
            except OSError as exc:  # an existing file of that name, or no permission
                print(f"::error::--save-raw {show(raw_dir)}: {show(exc)}")
                return 2
        report.queried = repos_to_query(pins, repo_map)
        listings, report.unchecked = list_repositories(
            report.queried, fetcher or gh_fetcher(args.timeout), args.jobs
        )
        if raw_dir is not None:
            try:
                for slug in report.queried:
                    body: Any = listings.get(slug, {"unchecked": report.unchecked.get(slug)})
                    (raw_dir / (slug.replace("/", "__") + ".json")).write_text(
                        json.dumps(body, indent=1, ensure_ascii=True) + "\n", encoding="utf-8"
                    )
            except OSError as exc:
                print(f"::error::--save-raw {show(raw_dir)}: {show(exc)}")
                return 2
        evaluation = evaluate(pins, repo_map, listings)
        evaluation.rows = annotate_acceptances(evaluation.rows, acceptances)
        if args.feed:
            lookup = feed_lookup or gh_feed_lookup(args.timeout)
            evaluation.rows = annotate_feed(evaluation.rows, lookup)
            report.feed_checked = True
        report.evaluation = evaluation

    if json_path is not None:  # before the report, so a failed write prints no verdict
        try:
            json_path.write_text(
                json.dumps(report.as_json(), indent=1, ensure_ascii=True) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            print(f"::error::--json {show(json_path)}: {show(exc)}")
            return 2
    for line in report.lines():
        print(line)
    return report.exit_code()


if __name__ == "__main__":
    sys.exit(main())
