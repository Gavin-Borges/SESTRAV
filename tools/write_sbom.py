#!/usr/bin/env python
"""Write docs/sbom.json and docs/DEPENDENCY_LICENSES.md from the installed environment.

WHY THIS EXISTS
---------------
Both files list every installed distribution with its version and one license. They used to
be `pip-licenses` output, which put three third-party packages and a hand-maintained lock
behind a table that Python's own importlib.metadata can produce. pip-licenses 5.5.5 then
drew GHSA-v5g4-rj82-j6hf, and its fixed release, 6.0.2, joins every license field a package
declares, so whole license texts (64 kB for matplotlib) landed in the table. This reads the
same metadata with the standard library and keeps the format.

WHICH LICENSE
-------------
The first of these that a distribution declares, which is the rule pip-licenses 5 applied:

1. `License-Expression` (PEP 639)
2. its `License ::` classifiers, the last part of each, sorted and joined with "; "
3. the free-text `License` field; when a package pastes a whole license text there, its
   first line
4. `UNKNOWN`

It reports what a package declares and does not judge it. Versions are written in PEP 440
normal form, so a wheel that spells its version `2.9.0post0` matches the lock's
`2.9.0.post0`.

WHAT IS LISTED
--------------
Every distribution of the interpreter that runs this, except pip and wheel: pip is the
runner's own, and environments/requirements.lock pins neither.

Usage:
    python tools/write_sbom.py --json sbom.json --markdown DEPENDENCY_LICENSES.md
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections.abc import Iterable
from importlib import metadata

from packaging.version import InvalidVersion, Version

NOT_LISTED = frozenset({"pip", "wheel"})
UNKNOWN = "UNKNOWN"
COLUMNS = ("Name", "Version", "License")


def declared_license(meta: metadata.PackageMetadata) -> str:
    """The one license to report, by the rule in the module docstring."""
    fields = {key.lower(): value for key, value in meta.items()}
    expression = str(fields.get("license-expression") or "").strip()
    if expression and expression != UNKNOWN:
        return expression
    classifiers = {
        str(value).split(" :: ")[-1].strip()
        for key, value in meta.items()
        if key.lower() == "classifier" and str(value).startswith("License ::")
    }
    # "License :: OSI Approved" alone names no license.
    classifiers -= {"OSI Approved", "License"}
    if classifiers:
        return "; ".join(sorted(classifiers))
    text = str(fields.get("license") or "").strip()
    return text.splitlines()[0].strip() if text else UNKNOWN


def normal_version(text: str) -> str:
    try:
        return str(Version(text))
    except InvalidVersion:
        return text


def rows(distributions: Iterable[metadata.Distribution]) -> list[dict[str, str]]:
    """One row per distribution name, in the order the committed files use."""
    found: dict[str, dict[str, str]] = {}
    for dist in distributions:
        name = str(dist.metadata["Name"] or "").strip()
        if not name or name.lower() in NOT_LISTED or name.lower() in found:
            continue  # the first on sys.path is the one that imports
        found[name.lower()] = {
            "License": declared_license(dist.metadata),
            "Name": name,
            "Version": normal_version(dist.version),
        }
    return sorted(found.values(), key=lambda row: row["Name"])


def as_json(table: list[dict[str, str]]) -> str:
    return json.dumps(table, indent=2, ensure_ascii=False) + "\n"


def as_markdown(table: list[dict[str, str]]) -> str:
    cells = [[" ".join(row[c].split()).replace("|", "\\|") for c in COLUMNS] for row in table]
    widths = [max(len(line[i]) for line in [list(COLUMNS), *cells]) for i in range(len(COLUMNS))]
    lines = ["| " + " | ".join(c.ljust(w) for c, w in zip(COLUMNS, widths, strict=True)) + " |"]
    lines.append("|" + "|".join("-" * (w + 2) for w in widths) + "|")
    lines += [
        "| " + " | ".join(c.ljust(w) for c, w in zip(line, widths, strict=True)) + " |"
        for line in cells
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", required=True, help="where to write the JSON list")
    parser.add_argument("--markdown", required=True, help="where to write the table")
    args = parser.parse_args(argv)
    table = rows(metadata.distributions())
    if not table:
        print("::error::no installed distribution was found; nothing was written.")
        return 2
    for path, text in ((args.json, as_json(table)), (args.markdown, as_markdown(table))):
        pathlib.Path(path).write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {len(table)} package(s) to {args.json} and {args.markdown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
