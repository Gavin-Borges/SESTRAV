"""Tests for tools/watch_upstream_advisories.py, the upstream repository-advisory watch.

Every test here is offline. A fake fetcher stands in for `gh api`, and fixture trees stand
in for the locks, except where a test says it reads the LIVE map or the LIVE locks; those
check structure and agreement only, never which packages are pinned, so a Dependabot bump
cannot fail them.

Non-ASCII test values are built with chr(), never written as string literals, so the
repository's AST-level non-ASCII literal gate stays clean (.claude/rules/encoding.md, 4b).
"""

from __future__ import annotations

import itertools
import json
import pathlib
import runpy
import subprocess
import sys
import tomllib

import pytest
from packaging.specifiers import InvalidSpecifier
from packaging.version import Version

from tools import audit_all_locks
from tools import check_lockfile_advisories as advisories
from tools import watch_upstream_advisories as watch

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

GHSA_A = "GHSA-2222-3333-4444"
GHSA_B = "GHSA-cccc-ffff-gggg"
GHSA_C = "GHSA-hhhh-jjjj-mmmm"


# --------------------------------------------------------------------------- fixtures


def vuln(name, rng, patched=None, eco="pip"):
    return {
        "package": {"ecosystem": eco, "name": name},
        "vulnerable_version_range": rng,
        "patched_versions": patched,
    }


def adv(ghsa, *entries, state="published", withdrawn_at=None, cve=None, severity="high"):
    return {
        "ghsa_id": ghsa,
        "cve_id": cve,
        "state": state,
        "withdrawn_at": withdrawn_at,
        "severity": severity,
        "published_at": "2026-11-20T08:19:42Z",
        "summary": "fixture",
        "vulnerabilities": list(entries),
    }


def pins(**versions):
    """pins(filelock="4.2.4") -> the Pins shape, every pin in one fixture lock."""
    return {
        watch.normalize(name): {version: ("environments/requirements-x.txt",)}
        for name, version in versions.items()
    }


def repo_map(repos, unmapped=None):
    return watch.RepoMap(repos=dict(repos), unmapped=dict(unmapped or {}))


def only(evaluation):
    assert len(evaluation.rows) == 1, evaluation.rows
    return evaluation.rows[0]


def write_tree(tmp_path, locks, repos, unmapped=None, accepted=""):
    """A fixture checkout: lock files, a map and an acceptance file. Returns lock names."""
    for name, lines in locks.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        body = "".join(f"{line} \\\n    --hash=sha256:{'0' * 64}\n" for line in lines)
        path.write_text("# fixture lock\n" + body, encoding="utf-8")
    table = "".join(f'{key} = "{value}"\n' for key, value in repos.items())
    other = "".join(f'{key} = "{value}"\n' for key, value in (unmapped or {}).items())
    (tmp_path / "upstream_repos.toml").write_text(
        f"[repos]\n{table}\n[unmapped]\n{other}", encoding="utf-8"
    )
    (tmp_path / "accepted.toml").write_text(accepted, encoding="utf-8")
    return list(locks)


def run_main(tmp_path, capsys, locks, listings, extra=(), feed=None):
    """Run main() against a fixture tree. ``listings``: slug -> list, or a Listing."""

    def fetcher(slug):
        value = listings.get(slug, [])
        return value if isinstance(value, watch.Listing) else watch.Listing(list(value))

    argv = ["--map", str(tmp_path / "upstream_repos.toml"),
            "--accept", str(tmp_path / "accepted.toml"), *extra]
    code = watch.main(argv, fetcher=fetcher, feed_lookup=feed, locks=locks, root=tmp_path)
    return code, capsys.readouterr().out


# --------------------------------------------------------------------------- matching


@pytest.mark.parametrize("eco", ["pip", "pypi", "PyPI", "PIP", "", "other"])
def test_python_ecosystems_match_by_name(eco):
    result = watch.evaluate(
        pins(tornado="6.6"), repo_map({"tornado": "tornadoweb/tornado"}),
        {"tornadoweb/tornado": [adv(GHSA_A, vuln("tornado", "<= 6.6.0", "6.6.1", eco=eco))]},
    )
    row = only(result)
    assert (row.status, row.match) == (watch.IN_RANGE, watch.NAME_MATCH)


@pytest.mark.parametrize("eco", ["npm", "actions", "c++", "maven", "free text ecosystem"])
def test_a_non_python_ecosystem_of_the_same_name_never_matches(eco):
    result = watch.evaluate(
        pins(tornado="6.6"), repo_map({"tornado": "tornadoweb/tornado"}),
        {"tornadoweb/tornado": [adv(GHSA_A, vuln("tornado", "<= 6.6.0", "6.6.1", eco=eco))]},
    )
    assert result.rows == []
    assert len(result.non_python) == 1
    text = result.non_python[0].text
    assert text.startswith(f'{GHSA_A} in tornadoweb/tornado: names "tornado" (ecosystem {eco})')
    assert "the name IS a pinned package" in text


def test_a_skipped_ecosystem_is_named_in_the_report_not_only_counted(tmp_path, capsys):
    # An unknown ecosystem naming a pinned package, in range: not a finding, but never silent.
    locks = write_tree(tmp_path, {"lock.txt": ["torch==2.13.0"]}, {"torch": "pytorch/pytorch"})
    code, out = run_main(tmp_path, capsys, locks, {"pytorch/pytorch": [
        adv(GHSA_A, vuln("torch", "< 3.0", "3.0", eco="python"))]})
    assert code == 0
    assert any(line.startswith(f'NON-PYTHON   {GHSA_A} in pytorch/pytorch: names "torch" '
                               f"(ecosystem python)") and "the name IS a pinned package" in line
               for line in out.splitlines())
    assert "1 non-Python entr(ies) skipped" in out
    verdict = out.splitlines()[-1]
    assert verdict.startswith("OK: ")
    assert "READ BY HAND: 1 advisory entr(ies)" in verdict
    assert f'{GHSA_A} ("torch", ecosystem python)' in verdict


def test_an_empty_name_matches_every_package_mapped_to_the_repository():
    result = watch.evaluate(
        pins(torch="2.14.1", triton="3.7.1", numpy="2.0.0"),
        repo_map({"torch": "pytorch/pytorch", "triton": "pytorch/pytorch",
                  "numpy": "numpy/numpy"}),
        {"pytorch/pytorch": [adv(GHSA_A, vuln("", ">=2.0.0", None, eco=""))],
         "numpy/numpy": []},
    )
    assert {(row.package, row.match) for row in result.rows} == {
        ("torch", watch.REPO_MATCH), ("triton", watch.REPO_MATCH)
    }


@pytest.mark.parametrize(
    ("pinned", "status", "rule"),
    [
        ("2.13.0", watch.FIXED, "out-of-range"),
        ("2.14.1", watch.IN_RANGE, "in-range"),
        ("2.15.0", watch.FIXED, "lower-bound-only-patched"),
    ],
)
def test_torch_like_empty_package_fields_are_repo_matched(pinned, status, rule):
    # pytorch/pytorch GHSA-v32g-mr63-3j83's shape: ecosystem and name both empty strings.
    entry = {"package": {"ecosystem": "", "name": ""},
             "vulnerable_version_range": ">=2.14.0", "patched_versions": "2.15.0"}
    result = watch.evaluate(
        pins(torch=pinned), repo_map({"torch": "pytorch/pytorch"}),
        {"pytorch/pytorch": [adv(GHSA_A, entry)]},
    )
    row = only(result)
    assert (row.status, row.rule, row.match) == (status, rule, watch.REPO_MATCH)


def test_a_null_package_object_is_repo_matched_not_dropped():
    entry = {"package": None, "vulnerable_version_range": "<3.0", "patched_versions": "3.0"}
    result = watch.evaluate(pins(six="1.17.0"), repo_map({"six": "benjaminp/six"}),
                            {"benjaminp/six": [adv(GHSA_A, entry)]})
    row = only(result)
    assert (row.status, row.match) == (watch.IN_RANGE, watch.REPO_MATCH)


def test_a_name_no_lock_pins_is_listed_as_unpinned_not_matched():
    result = watch.evaluate(
        pins(torch="2.13.0"), repo_map({"torch": "pytorch/pytorch"}),
        {"pytorch/pytorch": [adv(GHSA_A, vuln("pytorch", "<2.20", "2.20"))]},
    )
    assert result.rows == []
    assert len(result.unpinned_names) == 1
    assert '"pytorch"' in result.unpinned_names[0].text
    assert "mapped here: torch" in result.unpinned_names[0].text


def test_an_unpinned_name_is_named_in_the_ok_verdict(tmp_path, capsys):
    # pytorch/pytorch files some advisories under the name `pytorch`; the pin is `torch`.
    locks = write_tree(tmp_path, {"lock.txt": ["torch==2.13.0"]}, {"torch": "pytorch/pytorch"})
    code, out = run_main(tmp_path, capsys, locks, {"pytorch/pytorch": [
        adv(GHSA_A, vuln("pytorch", "< 3.0", "3.0"))]})
    assert code == 0  # visibility, not a finding: no alias maps pytorch to torch
    assert f'UNPINNED-NAME {GHSA_A} in pytorch/pytorch: names "pytorch"' in out
    verdict = out.splitlines()[-1]
    assert verdict.startswith("OK: ")
    assert f'{GHSA_A} ("pytorch", ecosystem pip)' in verdict


def test_the_findings_verdict_also_names_unread_entries(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["torch==2.13.0"]}, {"torch": "pytorch/pytorch"})
    code, out = run_main(tmp_path, capsys, locks, {"pytorch/pytorch": [
        adv(GHSA_A, vuln("pytorch", "< 3.0", "3.0")), adv(GHSA_B, vuln("torch", "< 3.0", "3.0"))]})
    assert code == 1
    verdict = out.splitlines()[-1]
    assert verdict.startswith("FINDINGS: ")
    assert f'{GHSA_A} ("pytorch", ecosystem pip)' in verdict
    assert GHSA_B not in verdict


@pytest.mark.parametrize(
    "name",
    ["Tornado (Python async web framework) " + chr(0x2014) + " tornado.web",
     "tornado web", "tornado)", "-tornado"],
)
def test_a_name_that_is_no_distribution_name_is_repo_matched(name):
    # tornadoweb/tornado GHSA-wwv5-g3v4-889x's shape: a sentence as the package name.
    entry = vuln(name, "v6.5.5 (the fix) through current master", None, eco="")
    result = watch.evaluate(pins(tornado="6.6"), repo_map({"tornado": "tornadoweb/tornado"}),
                            {"tornadoweb/tornado": [adv(GHSA_A, entry)]})
    row = only(result)
    assert (row.status, row.match, row.entry_name) == (watch.UNPARSABLE, watch.REPO_MATCH, name)
    assert result.unpinned_names == []


def test_a_free_text_name_fails_the_run_and_shows_its_name(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["tornado==6.6"]}, {"tornado": "o/r"})
    name = "Tornado (Python async web framework)"
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [
        adv(GHSA_A, vuln(name, "<= 6.6", "6.6.1", eco=""))]})
    assert code == 1
    line = next(line for line in out.splitlines() if line.startswith("IN_RANGE "))
    assert f'match=REPO-MATCHED entry-name="{name}"' in line
    assert "OK:" not in out


@pytest.mark.parametrize(
    ("advisory_name", "lock_name"),
    [("PyYAML", "pyyaml"), ("pyyaml", "PyYAML"), ("ruamel.yaml", "ruamel-yaml"),
     ("ruamel-yaml", "ruamel.yaml"), ("Typing_Extensions", "typing-extensions")],
)
def test_names_compare_in_pep_503_form(tmp_path, capsys, advisory_name, lock_name):
    canonical = watch.normalize(lock_name)
    locks = write_tree(tmp_path, {"lock.txt": [f"{lock_name}==1.0"]}, {canonical: "o/r"})
    code, out = run_main(tmp_path, capsys, locks,
                         {"o/r": [adv(GHSA_A, vuln(advisory_name, "< 2.0", "2.0"))]})
    assert code == 1
    assert f"IN_RANGE     {GHSA_A}" in out
    assert f"{canonical}==1.0" in out


def test_an_advisory_listed_by_two_repositories_is_evaluated_once():
    # A renamed or transferred repository answers under both names.
    same = adv(GHSA_A, vuln("filelock", "<= 4.2.11", "4.2.12"))
    result = watch.evaluate(
        pins(filelock="4.2.4"),
        repo_map({"filelock": "tox-dev/filelock"}),
        {"tox-dev/filelock": [same], "tox-dev/py-filelock": [dict(same)]},
    )
    row = only(result)
    assert row.repos == ("tox-dev/filelock", "tox-dev/py-filelock")
    assert (result.listed, result.distinct) == (2, 1)


@pytest.mark.parametrize(("pinned", "status"), [("0.143.2", watch.IN_RANGE),
                                                ("0.160.0", watch.IN_RANGE),
                                                ("0.163.2", watch.FIXED)])
def test_several_entries_for_one_package_give_one_row_with_the_strongest_verdict(pinned, status):
    # fastapi GHSA-f56c-v883-vx8r lists two entries with adjacent ranges.
    result = watch.evaluate(
        pins(fastapi=pinned), repo_map({"fastapi": "fastapi/fastapi"}),
        {"fastapi/fastapi": [adv(GHSA_A,
                                 vuln("fastapi", ">= 0.123.2, < 0.157.0", "0.163.2"),
                                 vuln("fastapi", ">= 0.157.0, < 0.163.2", "0.163.2"))]},
    )
    assert only(result).status == status


def test_an_advisory_listing_no_package_is_unparsable_for_the_repository():
    result = watch.evaluate(pins(six="1.17.0"), repo_map({"six": "benjaminp/six"}),
                            {"benjaminp/six": [adv(GHSA_A)]})
    row = only(result)
    assert (row.status, row.match) == (watch.UNPARSABLE, watch.REPO_MATCH)


def test_withdrawn_and_unpublished_advisories_are_skipped_and_counted():
    listing = [
        adv(GHSA_A, vuln("six", "< 2.0"), withdrawn_at="2026-11-21T00:00:00Z"),
        adv(GHSA_B, vuln("six", "< 2.0"), state="withdrawn"),
        adv(GHSA_C, vuln("six", "< 2.0"), state="draft"),
    ]
    result = watch.evaluate(pins(six="1.17.0"), repo_map({"six": "benjaminp/six"}),
                            {"benjaminp/six": listing})
    assert result.rows == []
    assert (result.withdrawn, result.not_published) == (2, 1)


# --------------------------------------------------------------------------- ranges


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        # `= X`: upstream assessed X only.
        ("= 4.2.12", "4.3.0", "4.2.4", watch.UNDETERMINED, "single-version-pin-below"),
        ("= 4.2.12", None, "4.2.4", watch.UNDETERMINED, "single-version-pin-below"),
        ("= 4.2.12", "4.3.0", "4.2.12", watch.IN_RANGE, "single-version-equal"),
        ("= 4.2.12", None, "4.2.12", watch.IN_RANGE, "single-version-equal"),
        ("= 4.2.12", "4.3.0", "4.3.0", watch.FIXED, "single-version-pin-above-patched"),
        ("= 4.2.12", "4.3.0", "4.2.13", watch.UNDETERMINED,
         "single-version-pin-above-unresolved"),
        ("= 4.2.12", None, "4.3.0", watch.UNDETERMINED, "single-version-pin-above-unresolved"),
        ("== 4.14.7", "4.14.8", "4.11.3", watch.UNDETERMINED, "single-version-pin-below"),
        # Lower bound only.
        (">= 2.5", ">=41.0.4", "50.0.2", watch.FIXED, "lower-bound-only-patched"),
        (">= 2.5", None, "50.0.2", watch.IN_RANGE, "in-range"),
        (">= 2.5", "51.0.0", "50.0.2", watch.IN_RANGE, "in-range"),
        ("> 2.5", "3.3.2+", "50.0.2", watch.FIXED, "lower-bound-only-patched"),
        (">= 2.5", "< 3.0", "50.0.2", watch.IN_RANGE, "in-range"),
        # Bounded ranges: a patched version never overrides the range.
        (">= 1.0, < 2.0", "1.4", "1.5", watch.IN_RANGE, "in-range"),
        (">= 1.0, < 2.0", "2.0", "2.0", watch.FIXED, "out-of-range"),
        ("<= 4.16.0", None, "4.14.2", watch.IN_RANGE, "in-range"),
        ("< 4.14.0", "4.14.0", "4.14.0", watch.FIXED, "out-of-range"),
        ("<=v6.5.8", "6.5.9", "6.6", watch.FIXED, "out-of-range"),
        ("< 2.0", None, "2.0rc1", watch.IN_RANGE, "in-range"),
        # PEP 440 ORDER, not SpecifierSet membership, which drops these two pins.
        ("> 2.5", None, "2.5.post1", watch.IN_RANGE, "in-range"),
        (">= 1.0, < 2.0", None, "2.0.dev1", watch.IN_RANGE, "in-range"),
    ],
)
def test_classification(rng, patched, pinned, status, rule):
    assert watch.classify(rng, patched, pinned) == (status, rule)


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule", "note"),
    [
        # pydantic/pydantic GHSA-5jqp-qgf6-3pvh's shape: one fix per release line. 1.7.0 is
        # on line 1.7 and below its fix 1.7.4, so it is affected whatever 1.6.2 says.
        ("all", "v1.8.2,v1.7.4,v1.6.2", "1.7.0", watch.IN_RANGE, "in-range", "below 1.7.4"),
        (">= 1.0", "1.6.2, 1.7.4, 1.8.2", "1.7.0", watch.IN_RANGE, "in-range", "below 1.7.4"),
        # At its own line's fix, or above it on that line: FIXED (an all-fixes-below rule
        # would wrongly keep 1.7.4 open, because 1.8.2 is above it).
        (">= 1.0", "1.6.2, 1.7.4, 1.8.2", "1.7.4", watch.FIXED, "lower-bound-only-patched",
         "at or above 1.7.4, the fix on its release line"),
        (">= 1.0", "1.6.2, 1.7.4, 1.8.2", "1.7.9", watch.FIXED, "lower-bound-only-patched",
         "at or above 1.7.4, the fix on its release line"),
        # 1.9.0 is on a line the list names no fix for, but it is later than EVERY listed
        # fix, the newest line's 1.8.2 included: FIXED, the reading a single patched
        # version gets. Below the newest fix, a line with no fix of its own stays open.
        (">= 1.0", "1.6.2, 1.7.4, 1.8.2", "1.9.0", watch.FIXED, "lower-bound-only-patched",
         "at or above every listed fix, the newest 1.8.2"),
        ("all", "v1.8.2,v1.7.4,v1.6.2", "1.9.0", watch.FIXED, "lower-bound-only-patched",
         "at or above every listed fix, the newest 1.8.2"),
        (">= 1.0", "1.6.2, 1.8.2", "1.7.0", watch.IN_RANGE, "in-range",
         "no listed fix is on the pin's release line"),
        # Two fixes on one line: both must be at or below the pin.
        (">= 1.0", "1.7.4, 1.7.6, 1.8.2", "1.7.5", watch.IN_RANGE, "in-range", "below 1.7.6"),
        # A fix carrying an epoch is a clause the watch does not read, like a range with
        # one, so the list resolves nothing rather than comparing across epochs.
        (">= 0", "1.7.4, 1!2.0.1", "1!1.7.5", watch.IN_RANGE, "in-range",
         "1 of 2 clause(s) name no version"),
        # A coarser line (2.0 is on line 2) never clears a pin a finer one (2.5) leaves open.
        (">= 1.0", "2.0, 2.5.3, 3.1.0", "2.5.1", watch.IN_RANGE, "in-range", "below 2.5.3"),
        # ipython GHSA-pq7m-3gw7-gq5x's list: 5.11 is on line 5, 7.16.3 on 7.16.
        (">= 0", "8.0.1, 7.31.1, 7.16.3, 5.11", "5.10", watch.IN_RANGE, "in-range",
         "below 5.11"),
        (">= 0", "8.0.1, 7.31.1, 7.16.3, 5.11", "7.20.0", watch.IN_RANGE, "in-range",
         "no listed fix is on the pin's release line"),
        (">= 0", "8.0.1, 7.31.1, 7.16.3, 5.11", "7.16.3", watch.FIXED,
         "lower-bound-only-patched", "at or above 7.16.3"),
        # A clause naming no version: the list resolves nothing, not even above every fix
        # it could read, since the unread clause may be the newest fix.
        (">= 1.0", "1.6.2, 1.8.2 (main)", "1.7.0", watch.IN_RANGE, "in-range",
         "1 of 2 clause(s) name no version"),
        (">= 1.0", "1.6.2, 1.8.2 (main)", "1.9.0", watch.IN_RANGE, "in-range",
         "1 of 2 clause(s) name no version"),
        # The `= X` rule reads a list of fixes the same way.
        ("= 1.7.3", "1.7.4, 1.8.2", "1.8.0", watch.UNDETERMINED,
         "single-version-pin-above-unresolved", "below 1.8.2"),
        ("= 1.7.3", "1.7.4, 1.8.2", "1.7.5", watch.FIXED, "single-version-pin-above-patched",
         "at or above 1.7.4"),
    ],
)
def test_several_patched_versions_clear_only_the_pins_own_release_line(
    rng, patched, pinned, status, rule, note
):
    got_status, got_rule = watch.classify(rng, patched, pinned)
    assert (got_status, watch.rule_name(got_rule)) == (status, rule), got_rule
    assert f"; patched: {note}" in got_rule


@pytest.mark.parametrize("pinned", ["1.7.0", "1.8.1"])
def test_one_patched_version_above_the_pin_never_clears_it(pinned):
    assert watch.classify(">= 1.0", "1.8.2", pinned) == (watch.IN_RANGE, "in-range")


@pytest.mark.parametrize("pinned", ["2.13.5", "2.14.1", "2.14.4"])
def test_the_live_pydantic_backport_list_still_clears_the_pins_this_repository_holds(pinned):
    # pydantic 2.13.5 and 2.14.1 are main's pins and 2.14.4 is SEC4's: above every fix.
    status, rule = watch.classify("all", "v1.8.2,v1.7.4,v1.6.2", pinned)
    assert status == watch.FIXED
    assert rule == ("lower-bound-only-patched (interpreted: all-versions); "
                    "patched: at or above every listed fix, the newest 1.8.2")


def test_a_pin_below_its_own_lines_fix_fails_the_run_end_to_end(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["pydantic==1.7.0"]}, {"pydantic": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [
        adv(GHSA_A, vuln("pydantic", "all", "v1.8.2,v1.7.4,v1.6.2"))]})
    assert code == 1
    assert f"IN_RANGE     {GHSA_A}" in out
    assert "OK:" not in out


def test_fixed_rows_are_counted_by_rule_name_whatever_their_note(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["pydantic==1.7.5", "six==1.9.0"]},
                       {"pydantic": "o/r", "six": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [
        adv(GHSA_A, vuln("pydantic", ">= 1.0", "1.6.2, 1.7.4, 1.8.2")),
        adv(GHSA_B, vuln("six", ">= 1.0", "1.6.2, 1.7.4, 1.8.2"))]})
    assert code == 0
    assert "FIXED 2 row(s) (lower-bound-only-patched 2)" in out


@pytest.mark.parametrize(
    ("rng", "pinned", "status", "rule"),
    [
        # Local versions: ordering puts 2.0+cpu above 2.0, membership ignores the label.
        ("<= 2.0", "2.0+cpu", watch.IN_RANGE, "in-range"),
        (">= 1.0, <= 2.0", "2.0+cu121", watch.IN_RANGE, "in-range"),
        ("= 2.0", "2.0+cpu", watch.IN_RANGE, "single-version-equal"),
        ("< 2.0", "2.0+cpu", watch.FIXED, "out-of-range"),  # neither reading puts it inside
        ("< 2.0", "1.9+cpu", watch.IN_RANGE, "in-range"),
    ],
)
def test_a_pin_is_in_range_when_ordering_or_membership_says_so(rng, pinned, status, rule):
    assert watch.classify(rng, None, pinned) == (status, rule)


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        # Each clause holds by ordering OR its own membership, never the whole range by one
        # reading: 2.0+cpu holds `> 2.0rc1` by ordering (membership drops a local build of
        # the bound's release from `>`) and `<= 2.0` by membership. Read whole-range, these
        # local builds were cleared while their public versions read IN_RANGE.
        ("> 2.0rc1, <= 2.0.post1", None, "2.0.post1+cpu", watch.IN_RANGE, "in-range"),
        ("> 2.0rc1, <= 2.0", None, "2.0+cpu", watch.IN_RANGE, "in-range"),
        ("> 2.0, <= 2.0.post1", None, "2.0.post1+cpu", watch.IN_RANGE, "in-range"),
        ("> 2.0, <= 2.0.post1, != 2.0", None, "2.0.post1+cpu", watch.IN_RANGE, "in-range"),
        ("> 2.0rc1, <= 2.0.post1.dev1", None, "2.0.post1.dev1+cpu", watch.IN_RANGE,
         "in-range"),
        ("> 2.0rc1, <= 2.0.post1", "2.0.post2", "2.0.post1+cpu", watch.IN_RANGE, "in-range"),
        # The base-release guard reads each clause the same way: 2.0.post1+cpu holds
        # `<= 2.0.post1` by membership, so that clause leaves its base 2.0+cpu to decide.
        ("== 2.0, <= 2.0.post1", None, "2.0.post1+cpu", watch.IN_RANGE, "post-release-in-range"),
        # Their public versions, inside on their own.
        ("> 2.0rc1, <= 2.0.post1", None, "2.0.post1", watch.IN_RANGE, "in-range"),
        ("> 2.0rc1, <= 2.0", None, "2.0", watch.IN_RANGE, "in-range"),
        # A clause naming that exact local version still excludes it.
        ("<= 2.0, != 2.0+cpu", None, "2.0+cpu", watch.FIXED, "out-of-range"),
    ],
)
def test_each_clause_holds_by_ordering_or_its_own_membership(rng, patched, pinned, status, rule):
    assert watch.classify(rng, patched, pinned) == (status, rule)


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        # Side effect of the clause-by-clause reading, fail-closed by design: a range no
        # public version is inside still holds a local version clause by clause.
        ("> 2.0rc1, <= 2.0rc1", None, "2.0rc1+cpu", watch.IN_RANGE, "in-range"),
        # Its public version stays outside, and the range describes nothing: not FIXED.
        ("> 2.0rc1, <= 2.0rc1", None, "2.0rc1", watch.UNPARSABLE,
         "range: no version satisfies every clause"),
    ],
)
def test_an_empty_range_that_holds_a_local_version_reads_in_range(
    rng, patched, pinned, status, rule
):
    assert watch.classify(rng, patched, pinned) == (status, rule)


_GRID_BOUNDS = ["1.9", "2.0rc1", "2.0", "2.0.post1.dev1", "2.0.post1", "2.1"]
_GRID_PUBLIC_PINS = ["1.9", "2.0rc1", "2.0", "2.0.post1.dev1", "2.0.post1", "2.0rc1.post1",
                     "2.1"]
_GRID_EXCLUSIONS = [None, "!= 2.0", "!= 2.0.post1", "!= 2.0+cpu", "!= 2.0.post1+cpu"]


def _grid_ranges() -> list[str]:
    lowers = [None] + [f"{op} {bound}" for op in (">", ">=") for bound in _GRID_BOUNDS]
    uppers = [None] + [f"{op} {bound}" for op in ("<", "<=") for bound in _GRID_BOUNDS]
    ranges = {", ".join(part for part in parts if part)
              for parts in itertools.product(lowers, uppers, _GRID_EXCLUSIONS) if any(parts)}
    return sorted(ranges | {f"= {bound}" for bound in _GRID_BOUNDS} | {"= 2.0+cpu", "all"})


def test_a_local_build_never_reads_fixed_where_its_public_version_reads_in_range():
    # A local build carries its public version's code, so where that version reads
    # IN_RANGE the build must not read FIXED, unless the range itself excludes the build
    # in a `!=` clause: naming that exact local version, or the local release it is a
    # post-release of (2.0.post1+cpu carries 2.0+cpu's code, so `!= 2.0+cpu` excludes it).
    checked = inside = 0
    wrong = []
    for rng, patched, public in itertools.product(_grid_ranges(), [None, "2.1"],
                                                  _GRID_PUBLIC_PINS):
        pinned = f"{public}+cpu"
        base = watch.post_release_base(Version(pinned))
        excluded = {f"!= {pinned}"} | ({f"!= {base}"} if base is not None else set())
        if excluded & {clause.strip() for clause in rng.split(",")}:
            continue
        checked += 1
        if watch.classify(rng, patched, public)[0] != watch.IN_RANGE:
            continue
        inside += 1
        got = watch.classify(rng, patched, pinned)
        if got[0] == watch.FIXED:
            wrong.append((rng, patched, pinned, got))
    assert not wrong, wrong[:10]
    assert checked > 10_000 and inside > 2_000, (checked, inside)  # not vacuous


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        # A post-release carries its base release's code, so it is inside any range that
        # release is inside, though ordering and membership both put 2.0.post1 above 2.0.
        ("<= 2.0", None, "2.0.post1", watch.IN_RANGE, "post-release-in-range"),
        ("1.0 - 2.0", None, "2.0.post1", watch.IN_RANGE,
         "post-release-in-range (interpreted: hyphen-range-inclusive)"),
        ("2.0 and earlier", None, "2.0.post1", watch.IN_RANGE,
         "post-release-in-range (interpreted: and-earlier)"),
        ("<= 2.9.0", "2.9.1", "2.9.0.post0", watch.IN_RANGE, "post-release-in-range"),
        ("<= 2.0", None, "2.0.post1+cpu", watch.IN_RANGE, "post-release-in-range"),
        ("<= 2.0", None, "2.0.post1.dev1", watch.IN_RANGE, "post-release-in-range"),
        # The patched-version rule still clears a pin at or above a listed fix.
        ("<= 2.9.0", "2.9.0.post1", "2.9.0.post1", watch.FIXED, "post-release-patched"),
        ("<= 2.9.0", "2.9.0.post1", "2.9.0.post2", watch.FIXED, "post-release-patched"),
        ("<= 2.9.0", "2.9.0.post1", "2.9.0.post0", watch.IN_RANGE, "post-release-in-range"),
        ("<= 2.9.0", "2.8.3, 2.9.0.post1", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range; patched: below 2.9.0.post1, a fix on its release line"),
        # Never wider than the base release: these stay outside.
        ("< 2.0", None, "2.0.post1", watch.FIXED, "out-of-range"),
        ("<= 1.9", None, "2.0.post1", watch.FIXED, "out-of-range"),
        ("< 2.0", None, "2.0.post1.dev1", watch.FIXED, "out-of-range"),
        (">= 2.0", None, "2.0rc1.post1", watch.FIXED, "out-of-range"),
        # A pin inside on its own keeps its rule, and `= X` keeps its own rules.
        (">= 1.0, < 2.0.1", None, "2.0.post1", watch.IN_RANGE, "in-range"),
        ("<= 2.0", None, "1.9.post1", watch.IN_RANGE, "in-range"),
        ("= 2.0", None, "2.0.post1", watch.UNDETERMINED, "single-version-pin-above-unresolved"),
    ],
)
def test_a_post_release_is_inside_any_range_its_base_release_is_inside(
    rng, patched, pinned, status, rule
):
    assert watch.classify(rng, patched, pinned) == (status, rule)


def test_a_post_release_pin_at_its_base_bound_fails_the_run_end_to_end(tmp_path, capsys):
    # The live locks pin python-dateutil==2.9.0.post0; `<= 2.9.0` must not clear it.
    locks = write_tree(tmp_path, {"lock.txt": ["python-dateutil==2.9.0.post0"]},
                       {"python-dateutil": "dateutil/dateutil"})
    code, out = run_main(tmp_path, capsys, locks, {"dateutil/dateutil": [
        adv(GHSA_A, vuln("python-dateutil", "<= 2.9.0", "2.9.1"))]})
    assert code == 1
    assert f"IN_RANGE     {GHSA_A}" in out
    assert "rule=post-release-in-range" in out
    assert "OK:" not in out


_THROUGH_BASE = "; patched: also resolves its base release {}, which the range holds"


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        # A patched list that also resolves the base release contradicts the range, which
        # holds that release, so it cannot clear the post-release either: the pin reads as
        # its base does, never cleaner.
        ("<= 2.9.0", "2.9.0", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.9.0")),
        ("<= 2.9.0", "2.8.0", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.9.0")),
        ("<= 2.9.0", "2.8.3, 2.9.0", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.9.0")),
        (">= 2.0, <= 2.9.0", "2.9.0", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.9.0")),
        ("2.9.0 and earlier", "2.9.0", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range (interpreted: and-earlier)" + _THROUGH_BASE.format("2.9.0")),
        ("1.0 - 2.9.0", "2.9.0", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range (interpreted: hyphen-range-inclusive)"
         + _THROUGH_BASE.format("2.9.0")),
        ("<= 2.9.0", ">= 2.9.0", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.9.0")),
        ("<= 2.9.0", "= 2.9.0", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.9.0")),
        ("<= 2.0rc1", "2.0rc1", "2.0rc1.post1", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.0rc1")),
        # The same through the `= X` rule: the pin reads as 2.0.post1 does with no fix.
        ("= 2.0", "2.0", "2.0.post1", watch.UNDETERMINED,
         "single-version-pin-above-unresolved" + _THROUGH_BASE.format("2.0")),
        ("= 2.0", "1.9", "2.0.post1", watch.UNDETERMINED,
         "single-version-pin-above-unresolved" + _THROUGH_BASE.format("2.0")),
        ("= 2.0rc1", "1.9", "2.0rc1.post1", watch.UNDETERMINED,
         "single-version-pin-above-unresolved" + _THROUGH_BASE.format("2.0rc1")),
        # A fix spelt with a local label at the base is a build of the base release.
        ("<= 2.9.0", "2.9.0+cpu", "2.9.0.post0", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.9.0")),
        ("> 2.0rc1, <= 2.0", "2.0+cpu", "2.0.post1", watch.IN_RANGE,
         "post-release-in-range" + _THROUGH_BASE.format("2.0")),
        ("= 2.0", "2.0+cpu", "2.0.post1", watch.UNDETERMINED,
         "single-version-pin-above-unresolved" + _THROUGH_BASE.format("2.0")),
    ],
)
def test_a_patched_version_that_also_resolves_the_base_release_resolves_nothing(
    rng, patched, pinned, status, rule
):
    assert watch.classify(rng, patched, pinned) == (status, rule)
    base = watch.post_release_base(Version(pinned))
    assert watch.classify(rng, patched, str(base))[0] == watch.IN_RANGE


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        # A fix above the base release (a post-release of it) still clears the pin.
        ("<= 2.9.0", "2.9.0.post1", "2.9.0.post1", watch.FIXED, "post-release-patched"),
        ("<= 2.9.0", "2.9.0.post1", "2.9.0.post2", watch.FIXED, "post-release-patched"),
        ("= 2.0", "2.0.post1", "2.0.post1", watch.FIXED, "single-version-pin-above-patched"),
        ("<= 2.9.0", "2.9.0.post0", "2.9.0.post0+cpu", watch.FIXED, "post-release-patched"),
        # A backport fix on another line does not stop the pin's own line's fix clearing it.
        ("<= 2.9.0", "2.8.3, 2.9.0.post1", "2.9.0.post1", watch.FIXED,
         "post-release-patched; patched: at or above every listed fix, the newest 2.9.0.post1"),
        ("<= 2.9.0", "2.9.0+cpu, 2.9.0.post1", "2.9.0.post1", watch.FIXED,
         "post-release-patched; patched: at or above every listed fix, the newest 2.9.0.post1"),
        # A pin inside on its own keeps its rule, and so does a base the range does not hold.
        (">= 1.0", "2.0", "2.0.post1", watch.FIXED, "lower-bound-only-patched"),
        ("= 1.5", "1.6", "2.0.post1", watch.FIXED, "single-version-pin-above-patched"),
    ],
)
def test_a_patched_version_above_the_base_release_still_clears_a_post_release(
    rng, patched, pinned, status, rule
):
    assert watch.classify(rng, patched, pinned) == (status, rule)


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        # A clause the pin fails, bounded above the base release: upstream distinguishes
        # post-releases there, so the pin's own ordering decides, not its base release.
        ("< 2.9.0.post1", None, "2.9.0.post2", watch.FIXED, "out-of-range"),
        ("< 2.9.0.post1", "", "2.9.0.post2", watch.FIXED, "out-of-range"),
        ("<= 2.9.0.post1", None, "2.9.0.post2", watch.FIXED, "out-of-range"),
        (">= 2.0, < 2.9.0.post1", None, "2.9.0.post3", watch.FIXED, "out-of-range"),
        ("< 2.0.post1", None, "2.0.post1+cpu", watch.FIXED, "out-of-range"),
        ("< 2.0.post0.dev1", None, "2.0.post0", watch.FIXED, "out-of-range"),
        ("<= 2.0, != 2.0.post1", None, "2.0.post1", watch.FIXED, "out-of-range"),
        ("< 2.9.0.post1", "2.9.0.post1", "2.9.0.post2", watch.FIXED, "out-of-range"),
        ("< 2.0rc1.post1", "1.9", "2.0rc1.post1", watch.FIXED, "out-of-range"),
        # Controls: inside on its own, and a bound above the base that the pin passes.
        ("< 2.9.0.post1", None, "2.9.0.post0", watch.IN_RANGE, "in-range"),
        ("<= 2.9.0.post1", None, "2.9.0.post1", watch.IN_RANGE, "in-range"),
        ("<= 2.9.0, < 3.0", None, "2.9.0.post0", watch.IN_RANGE, "post-release-in-range"),
    ],
)
def test_a_range_bound_above_the_base_release_is_read_by_the_pins_own_ordering(
    rng, patched, pinned, status, rule
):
    assert watch.classify(rng, patched, pinned) == (status, rule)


@pytest.mark.parametrize("patched", ["2.9.0", "2.8.0"])
def test_a_fix_at_or_below_the_base_release_does_not_clear_a_post_release_end_to_end(
    tmp_path, capsys, patched
):
    # The live locks pin python-dateutil==2.9.0.post0, which carries 2.9.0's code.
    locks = write_tree(tmp_path, {"lock.txt": ["python-dateutil==2.9.0.post0"]},
                       {"python-dateutil": "dateutil/dateutil"})
    code, out = run_main(tmp_path, capsys, locks, {"dateutil/dateutil": [
        adv(GHSA_A, vuln("python-dateutil", "<= 2.9.0", patched))]})
    assert code == 1
    assert f"IN_RANGE     {GHSA_A}" in out
    assert "rule=post-release-in-range" + _THROUGH_BASE.format("2.9.0") in out
    assert "OK:" not in out


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        (chr(0x2264) + " 12.2.0", ">= 12.3.0", "13.0.0", watch.FIXED, "out-of-range"),
        (chr(0x2265) + " 12.0.0", None, "13.0.0", watch.IN_RANGE, "in-range"),
        # The boundaries: U+2264 is `<=` and U+2265 is `>=`, inclusive, never `<` or `>`.
        (chr(0x2264) + " 12.2.0", ">= 12.3.0", "12.2.0", watch.IN_RANGE, "in-range"),
        (chr(0x2265) + " 12.0.0", None, "12.0.0", watch.IN_RANGE, "in-range"),
        ("7.2.0 - 12.3.0", "13.0.0", "12.3.0", watch.IN_RANGE, "in-range"),
        ("7.2.0 - 12.3.0", "13.0.0", "13.0.0", watch.FIXED, "out-of-range"),
        ("0.15.0 and earlier", "0.16.0", "0.15.0", watch.IN_RANGE, "in-range"),
        ("0.15.0 and earlier", "0.16.0", "0.16.0", watch.FIXED, "out-of-range"),
        ("2.13.0", "2.14.0", "2.15.1", watch.FIXED, "single-version-pin-above-patched"),
        ("2.13.0", "2.14.0", "2.12.0", watch.UNDETERMINED, "single-version-pin-below"),
        ("all", None, "2.14.4", watch.IN_RANGE, "in-range"),
        ("All versions", "v1.8.2,v1.7.4,v1.6.2", "2.14.4", watch.FIXED,
         "lower-bound-only-patched"),
    ],
)
def test_interpreted_spellings_are_named_on_the_rule(rng, patched, pinned, status, rule):
    got_status, got_rule = watch.classify(rng, patched, pinned)
    assert got_status == status
    assert got_rule.startswith(rule + " (interpreted: ")


@pytest.mark.parametrize(
    "rng",
    ["", None, "All version prior and including to 8.0.0, 7.31.0, 5.10",
     "<=1.17.0/0.38b0", "v6.5.5 (the fix) through current master", ">= 1.0 or < 0.5",
     "1.0 -- 2.0", "~= 1.0"],
)
def test_anything_else_is_unparsable(rng):
    status, rule = watch.classify(rng, "9.9", "1.0")
    assert status == watch.UNPARSABLE
    assert rule.startswith("range: ")


def test_a_pinned_version_that_is_not_pep_440_is_unparsable():
    assert watch.classify("< 2.0", None, "not-a-version")[0] == watch.UNPARSABLE


# --------------------------------------------------------------------------- the run


def test_unparsable_free_text_prints_verbatim_and_exits_non_zero(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["ipython==9.16.1"]}, {"ipython": "ipython/ipython"})
    text = "All version prior and including to 8.0.0, 7.31.0, 5.10"
    code, out = run_main(tmp_path, capsys, locks,
                         {"ipython/ipython": [adv(GHSA_A, vuln("ipython", text, "8.0.1"))]})
    assert code == 1
    assert f'UNPARSABLE   {GHSA_A}' in out
    assert f'range="{text}"' in out
    assert "UNPARSABLE 1 row(s)" in out
    assert "OK:" not in out


def test_non_ascii_upstream_text_is_escaped_not_emitted(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    text = "1.0 " + chr(0x2014) + " 2.0"
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", text))]})
    assert code == 1
    assert out.isascii()
    assert "\\u2014" in out


def test_a_clean_run_exits_zero_and_says_so(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0"]}, {"six": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    assert code == 0
    assert out.splitlines()[-1].startswith("OK: ")
    assert "FIXED 1 row(s) (out-of-range 1)" in out


@pytest.mark.parametrize(
    "listing",
    [watch.Listing(None, "HTTP 403: API rate limit exceeded"),
     watch.Listing(None, "HTTP 404: Not Found"),
     watch.Listing(None, "gh exited 1: could not resolve host")],
)
def test_a_failed_listing_is_unchecked_and_exits_two(tmp_path, capsys, listing):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0", "attrs==25.0.0"]},
                       {"six": "o/r", "attrs": "python-attrs/attrs"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": listing})
    assert code == 2
    assert f"UNCHECKED    o/r: {listing.detail} (packages: six)" in out
    assert "1 UNCHECKED" in out
    assert out.splitlines()[-1].startswith("NOT CERTIFIED: ")
    assert "OK:" not in out


def test_unchecked_outranks_findings(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0", "attrs==25.0.0"]},
                       {"six": "o/r", "attrs": "python-attrs/attrs"})
    code, out = run_main(tmp_path, capsys, locks, {
        "o/r": [adv(GHSA_A, vuln("six", "< 2.0"))],
        "python-attrs/attrs": watch.Listing(None, "HTTP 403: Forbidden"),
    })
    assert code == 2
    assert f"IN_RANGE     {GHSA_A}" in out  # findings from the listed repo still print


def test_a_fetcher_that_raises_fails_closed(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0"]}, {"six": "o/r"})

    def boom(slug):
        raise RuntimeError("network down")

    code = watch.main(["--map", str(tmp_path / "upstream_repos.toml"),
                       "--accept", str(tmp_path / "accepted.toml")],
                      fetcher=boom, locks=locks, root=tmp_path)
    out = capsys.readouterr().out
    assert code == 2
    assert "fetch raised RuntimeError: network down" in out


@pytest.mark.parametrize(
    ("stdout", "ok"),
    [
        ("[[]]", True),
        (json.dumps([[adv(GHSA_A)], [adv(GHSA_B)]]), True),
        ('{"message": "Not Found"}', False),
        ("[{}]", False),
        ("[[1]]", False),
        ("not json", False),
    ],
)
def test_parse_listing_accepts_only_pages_of_advisory_objects(stdout, ok):
    listing = watch.parse_listing(stdout)
    assert (listing.advisories is not None) is ok


def test_the_live_fetcher_is_one_read_only_paginated_get(monkeypatch):
    seen = []

    def fake_run(command, **kwargs):
        seen.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="[[]]", stderr="")

    monkeypatch.setattr(watch.subprocess, "run", fake_run)
    assert watch.gh_fetcher()("o/r") == watch.Listing([])
    assert seen == [["gh", "api", "--method", "GET", "--paginate", "--slurp",
                     "repos/o/r/security-advisories?per_page=100"]]


@pytest.mark.parametrize(
    ("code", "stderr", "detail"),
    [
        (1, "gh: Resource not accessible by integration (HTTP 403)\n", "HTTP 403"),
        (1, "gh: Not Found (HTTP 404)\n", "HTTP 404"),
        (1, "gh: API rate limit exceeded for user (HTTP 403)\n", "HTTP 403"),
        (4, "To get started with GitHub CLI, please run:  gh auth login\n", "gh exited 4"),
    ],
)
def test_the_live_fetcher_reports_any_failure_as_unchecked(monkeypatch, code, stderr, detail):
    monkeypatch.setattr(
        watch.subprocess, "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, code, "", stderr),
    )
    listing = watch.gh_fetcher()("o/r")
    assert listing.advisories is None
    assert listing.detail.startswith(detail)


def test_the_live_fetcher_survives_a_missing_gh(monkeypatch):
    def missing(command, **kwargs):
        raise FileNotFoundError("gh")

    monkeypatch.setattr(watch.subprocess, "run", missing)
    listing = watch.gh_fetcher()("o/r")
    assert listing.advisories is None
    assert "could not start gh" in listing.detail


def test_unmapped_packages_are_printed_by_name_and_do_not_fail_the_run(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0", "mystery-pkg==1.0", "docutils==0.22"]},
                       {"six": "o/r"}, unmapped={"docutils": "off-GitHub host"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": []})
    assert code == 0
    assert "UNMAPPED     mystery-pkg==1.0 in lock.txt: in neither table of the map" in out
    assert "UNCOVERED    docutils: off-GitHub host" in out
    assert "1 UNMAPPED package(s), 1 UNCOVERED package(s)" in out


def test_feed_lookup_classifies_hidden_in_feed_and_unknown(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    status = {GHSA_A: 404, GHSA_B: 200, GHSA_C: 502}
    asked = []

    def lookup(ghsa):
        asked.append(ghsa)
        return status[ghsa]

    listing = [adv(g, vuln("six", "< 2.0")) for g in (GHSA_A, GHSA_B, GHSA_C)]
    code, out = run_main(tmp_path, capsys, locks, {"o/r": listing}, extra=["--feed"], feed=lookup)
    assert code == 1
    assert sorted(asked) == sorted(status)
    for ghsa, feed in ((GHSA_A, "HIDDEN"), (GHSA_B, "IN_FEED"), (GHSA_C, "UNKNOWN")):
        assert any(line.startswith(f"IN_RANGE     {ghsa}") and f"feed={feed}" in line
                   for line in out.splitlines())
    assert "1 IN_FEED, 1 HIDDEN, 1 UNKNOWN" in out


def test_feed_lookup_also_covers_undetermined_rows(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    asked = []
    listing = [adv(GHSA_A, vuln("six", "= 1.5"))]  # 1.0 is below 1.5: UNDETERMINED
    code, out = run_main(tmp_path, capsys, locks, {"o/r": listing}, extra=["--feed"],
                         feed=lambda g: asked.append(g) or 404)
    assert code == 1
    assert asked == [GHSA_A]
    line = next(line for line in out.splitlines() if line.startswith("UNDETERMINED "))
    assert "feed=HIDDEN" in line
    assert "feed over 1 in-range/undetermined advisories: 0 IN_FEED, 1 HIDDEN" in out


def test_a_hostile_advisory_id_cannot_start_a_line_of_its_own(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    hostile = adv(GHSA_A, vuln("six", "< 2.0"))
    hostile["ghsa_id"] = "GHSA-x\n::error::forged"
    hostile["severity"] = "high\nforged"
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [hostile]})
    assert code == 1
    assert not any(line.startswith(("::error::", "forged")) for line in out.splitlines())
    assert "GHSA-x\\n::error::forged" in out


def test_feed_lookup_is_skipped_without_the_flag_and_for_fixed_rows(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0", "attrs==1.0"]},
                       {"six": "o/r", "attrs": "o/r"})

    def lookup(ghsa):
        raise AssertionError(f"looked up {ghsa}")

    listing = [adv(GHSA_A, vuln("six", "< 2.0")), adv(GHSA_B, vuln("attrs", "< 2.0"))]
    code, out = run_main(tmp_path, capsys, locks, {"o/r": listing}, feed=lookup)
    assert code == 1
    assert "feed not checked" in out
    asked = []
    run_main(tmp_path, capsys, locks, {"o/r": listing}, extra=["--feed"],
             feed=lambda g: asked.append(g) or 404)
    assert asked == [GHSA_B]  # GHSA_A is FIXED for six==2.0


def _acceptance(ghsa, package, lock):
    return (f'[[accepted]]\nid = "{ghsa}"\npackage = "{package}"\nreason = "fixture"\n'
            f'register_entry = "SECURITY.md, fixture"\nlock = "{lock}"\n')


def test_an_acceptance_for_every_lock_clears_an_in_range_row(tmp_path, capsys):
    accepted = _acceptance(GHSA_A, "six", "a.txt") + _acceptance(GHSA_A, "six", "b.txt")
    locks = write_tree(tmp_path, {"a.txt": ["six==1.0"], "b.txt": ["six==1.0"]},
                       {"six": "o/r"}, accepted=accepted)
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    assert code == 0
    assert "ACCEPTED in 2 of 2 lock(s) (register: SECURITY.md, fixture" in out
    assert "(1 row(s) ACCEPTED in every lock, 0 not)" in out


def test_an_acceptance_for_one_lock_of_two_still_fails(tmp_path, capsys):
    locks = write_tree(tmp_path, {"a.txt": ["six==1.0"], "b.txt": ["six==1.0"]},
                       {"six": "o/r"}, accepted=_acceptance(GHSA_A, "six", "a.txt"))
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    assert code == 1
    assert "ACCEPTED in 1 of 2 lock(s)" in out
    assert "(0 row(s) ACCEPTED in every lock, 1 not)" in out


def test_an_acceptance_may_name_the_cve_alias(tmp_path, capsys):
    locks = write_tree(tmp_path, {"a.txt": ["six==1.0"]}, {"six": "o/r"},
                       accepted=_acceptance("CVE-2026-0001", "six", "a.txt"))
    listing = [adv(GHSA_A, vuln("six", "< 2.0"), cve="CVE-2026-0001")]
    code, _ = run_main(tmp_path, capsys, locks, {"o/r": listing})
    assert code == 0


def test_an_acceptance_does_not_clear_an_undetermined_row(tmp_path, capsys):
    locks = write_tree(tmp_path, {"a.txt": ["six==1.0"]}, {"six": "o/r"},
                       accepted=_acceptance(GHSA_A, "six", "a.txt"))
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "= 1.5"))]})
    assert code == 1
    assert sum(1 for line in out.splitlines() if line.startswith("UNDETERMINED ")) == 1
    assert "ACCEPTED in 1 of 1 lock(s)" in out


def test_an_acceptance_for_another_package_does_not_apply(tmp_path, capsys):
    locks = write_tree(tmp_path, {"a.txt": ["six==1.0"]}, {"six": "o/r"},
                       accepted=_acceptance(GHSA_A, "attrs", "a.txt"))
    code, _ = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    assert code == 1


def test_a_malformed_acceptance_file_exits_two(tmp_path, capsys):
    locks = write_tree(tmp_path, {"a.txt": ["six==1.0"]}, {"six": "o/r"},
                       accepted='[[accepted]]\nid = "x"\n')
    code, out = run_main(tmp_path, capsys, locks, {"o/r": []})
    assert code == 2
    assert "cannot read" in out


def test_the_total_line_carries_every_count(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    _, out = run_main(tmp_path, capsys, locks, {"o/r": []})
    totals = [line for line in out.splitlines() if line.startswith("TOTAL: ")]
    assert len(totals) == 1
    for phrase in ("lock(s)", "pin(s)", "UNMAPPED package(s)", "UNCOVERED package(s)",
                   "repo(s) queried", "UNCHECKED", "advisories listed", "withdrawn skipped",
                   "not-published skipped", "non-Python", "IN_RANGE", "ACCEPTED in every lock",
                   "UNDETERMINED", "UNPARSABLE", "FIXED", "REPO-MATCHED", "UNPINNED-NAME",
                   "feed"):
        assert phrase in totals[0], phrase


def test_the_json_report_carries_fixed_rows(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0"]}, {"six": "o/r"})
    report = tmp_path / "report.json"
    code, _ = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]},
                       extra=["--json", str(report)])
    data = json.loads(report.read_text(encoding="utf-8"))
    assert code == data["exit_code"] == 0
    assert [(row["ghsa"], row["status"]) for row in data["rows"]] == [(GHSA_A, watch.FIXED)]


def test_an_unreadable_lock_exits_two(tmp_path, capsys):
    write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    code, out = run_main(tmp_path, capsys, ["missing.txt"], {})
    assert code == 2
    assert "cannot read a lock" in out


def test_a_map_that_queries_no_repository_is_not_certified(tmp_path, capsys):
    # Every package UNMAPPED, so nothing was asked: that is no evidence, never "OK".
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {})
    code, out = run_main(tmp_path, capsys, locks, {})
    assert code == 2
    assert "0 repo(s) queried" in out
    assert out.splitlines()[-1].startswith("NOT CERTIFIED: no repository was queried")
    assert "OK:" not in out


def test_offline_prints_the_uncovered_packages_too(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0", "docutils==0.22"]},
                       {"six": "o/r"}, unmapped={"docutils": "off-GitHub host"})
    code, out = run_main(tmp_path, capsys, locks, {}, extra=["--offline"])
    assert code == 0
    assert "UNCOVERED    docutils: off-GitHub host" in out


@pytest.mark.parametrize("which", ["save-raw-is-a-file", "json-parent-missing", "json-is-a-dir"])
def test_an_unwritable_output_path_exits_two_before_any_listing(tmp_path, capsys, which):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    (tmp_path / "taken").write_text("x", encoding="utf-8")
    extra = {
        "save-raw-is-a-file": ["--save-raw", str(tmp_path / "taken")],
        "json-parent-missing": ["--json", str(tmp_path / "no" / "such" / "r.json")],
        "json-is-a-dir": ["--json", str(tmp_path)],
    }[which]

    listed = []

    def no_listing(slug):
        listed.append(slug)
        return watch.Listing([])

    argv = ["--map", str(tmp_path / "upstream_repos.toml"),
            "--accept", str(tmp_path / "accepted.toml"), *extra]
    code = watch.main(argv, fetcher=no_listing, locks=locks, root=tmp_path)
    out = capsys.readouterr().out
    assert code == 2
    assert listed == []  # refused before any listing, not after the network was used
    assert out.startswith("::error::")
    assert "OK:" not in out and "FINDINGS:" not in out


@pytest.mark.parametrize("accepted", ['[accepted]\nid = "GHSA-2222-3333-4444"\n',
                                      "accepted = [1]\n", 'accepted = "GHSA-2222-3333-4444"\n'])
def test_an_acceptance_file_of_the_wrong_shape_exits_two(tmp_path, capsys, accepted):
    # Each raised TypeError inside the shared loader, which v1 reported as exit 1.
    locks = write_tree(tmp_path, {"a.txt": ["six==1.0"]}, {"six": "o/r"}, accepted=accepted)
    code, out = run_main(tmp_path, capsys, locks, {"o/r": []})
    assert code == 2
    assert "cannot read" in out


@pytest.mark.parametrize("flag", [["--jobs", "0"], ["--timeout", "0"], ["--no-such-flag"]])
def test_a_bad_argument_exits_two(flag):
    with pytest.raises(SystemExit) as raised:
        watch.main(flag, fetcher=lambda slug: watch.Listing([]), locks=[])
    assert raised.value.code == 2


# --------------------------------------------------------------------------- the map


@pytest.mark.parametrize(
    ("data", "fragment"),
    [
        ({"repos": {}}, "[unmapped] is missing"),
        ({"repos": {"PyYAML": "yaml/pyyaml"}, "unmapped": {}}, "not in PEP 503 form"),
        ({"repos": {"ruamel.yaml": "x/y"}, "unmapped": {}}, "not in PEP 503 form"),
        ({"repos": {"six": "benjaminp"}, "unmapped": {}}, "not an owner/repo slug"),
        ({"repos": {"six": "a/b/c"}, "unmapped": {}}, "not an owner/repo slug"),
        ({"repos": {"six": "../six"}, "unmapped": {}}, "not an owner/repo slug"),
        ({"repos": {"six": "https://github.com/benjaminp/six"}, "unmapped": {}},
         "not an owner/repo slug"),
        ({"repos": {"six": ""}, "unmapped": {}}, "non-empty string"),
        ({"repos": {}, "unmapped": {"six": " "}}, "non-empty string"),
        ({"repos": {"six": "benjaminp/six"}, "unmapped": {"six": "why"}}, "in both"),
        ({"repos": {}, "unmapped": {}, "extra": {}}, "unexpected top-level"),
    ],
)
def test_map_problems_catch_each_malformed_shape(data, fragment):
    assert any(fragment in problem for problem in watch.map_problems(data)), \
        watch.map_problems(data)


def test_a_malformed_map_exits_two(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"Six": "benjaminp/six"})
    code, out = run_main(tmp_path, capsys, locks, {})
    assert code == 2
    assert "not in PEP 503 form" in out


def test_the_live_map_is_well_formed():
    data = tomllib.loads((REPO_ROOT / watch.DEFAULT_MAP_FILE).read_text(encoding="utf-8"))
    assert watch.map_problems(data) == []
    assert data["repos"], "the [repos] table is empty"
    assert set(data["repos"]).isdisjoint(data["unmapped"])


def test_the_live_map_file_is_ascii():
    # Not a line-ending check: a Windows checkout with core.autocrlf=true writes CRLF.
    assert (REPO_ROOT / watch.DEFAULT_MAP_FILE).read_bytes().isascii()


# --------------------------------------------------------------------------- live locks


def test_offline_smoke_on_the_live_locks_needs_no_network(capsys):
    def no_network(*args):
        raise AssertionError("the offline mode made a network call")

    code = watch.main(["--offline"], fetcher=no_network, feed_lookup=no_network)
    out = capsys.readouterr().out
    assert code == 0
    total = next(line for line in out.splitlines() if line.startswith("TOTAL: "))
    assert total.startswith("TOTAL: OFFLINE - 0 repositories queried, NOT an advisory verdict; ")
    assert f"; {len(audit_all_locks.discover_locks())} lock(s), " in total
    assert "OK:" not in out


def test_the_map_is_not_a_lock_and_the_watch_reads_every_live_pin():
    # Second instrument: the name parser the pip-audit gate scopes findings with.
    locks = audit_all_locks.discover_locks()
    assert watch.DEFAULT_MAP_FILE not in locks
    read, unread = watch.collect_pins(locks, REPO_ROOT)
    names = set().union(*(advisories.parse_lockfile_packages(REPO_ROOT / lock) for lock in locks))
    assert unread == []
    assert read, "no pin read from the live locks"
    assert set(read) == names


# --------------------------------------------------------------------------- unsatisfiable


@pytest.mark.parametrize("patched", [None, "9.0"])
@pytest.mark.parametrize(
    ("rng", "pinned"),
    [
        (">= 2.0, < 1.0", "1.5"),
        (">= 2.0, < 1.0", "3.0"),
        ("> 1.0, < 1.0", "1.0"),
        (">= 1.0, < 1.0", "1.0"),
        ("> 2.0, <= 2.0", "2.0"),
        (">= 2.0, <= 2.0, != 2.0", "2.0"),
        ("> 1.0, >= 3.0, < 2.0", "2.5"),
        ("= 1.0, = 2.0", "1.5"),
        ("= 1.0, = 2.0", "3.0"),
        ("= 2.0, != 2.0", "3.0"),
        ("= 1.0, > 2.0", "3.0"),
        ("2.0 - 1.0", "1.5"),
    ],
)
def test_a_range_no_version_satisfies_is_unparsable_never_fixed(rng, patched, pinned):
    status, rule = watch.classify(rng, patched, pinned)
    assert status == watch.UNPARSABLE, (status, rule)
    assert rule.startswith("range: no version satisfies every clause"), rule


@pytest.mark.parametrize(
    ("rng", "pinned", "status"),
    [
        # Narrow ranges one version satisfies are read as before.
        (">= 2.0, <= 2.0", "2.0", watch.IN_RANGE),
        (">= 2.0, <= 2.0.0", "3.0", watch.FIXED),
        (">= 2.0rc1, < 2.0", "2.0", watch.FIXED),
        (">= 2.0, <= 2.0, != 2.1", "3.0", watch.FIXED),
        ("> 2.0, < 2.1", "3.0", watch.FIXED),
    ],
)
def test_a_narrow_range_one_version_satisfies_is_not_unsatisfiable(rng, pinned, status):
    assert watch.classify(rng, None, pinned)[0] == status


def test_an_unsatisfiable_range_fails_the_run_end_to_end(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.5"]}, {"six": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [
        adv(GHSA_A, vuln("six", ">= 2.0, < 1.0"))]})
    assert code == 1
    assert f"UNPARSABLE   {GHSA_A}" in out
    assert "OK:" not in out


# --------------------------------------------------------------------------- above the range


@pytest.mark.parametrize(
    ("rng", "patched", "pinned"),
    [
        ("< 3.0", "3.2", "3.1"),
        ("<= 2.0", "2.5", "2.1"),
        (">= 1.0, < 1.5", "1.5.1", "1.5"),
        ("1.0 - 2.0", "2.5", "2.1"),
        (">= 2.0, < 2.5.0", "2.5.0, 3.1", "2.6"),  # no listed fix on the pin's line
        ("< 2.0", "2.0 (unreleased)", "3.0"),  # the list names no version
        ("< 2.0", "< 2.0", "3.0"),
        (">= 2.0, < 2.5", "1.9", "2.6"),  # the only fix is below the range it should close
    ],
)
def test_a_pin_above_the_range_is_not_fixed_while_the_patched_list_leaves_it_open(
    rng, patched, pinned
):
    status, rule = watch.classify(rng, patched, pinned)
    assert status == watch.UNDETERMINED, (status, rule)
    assert watch.rule_name(rule) == "above-range-patched-unresolved", rule


@pytest.mark.parametrize(
    ("rng", "patched", "pinned"),
    [
        ("< 3.0", "3.2", "3.2"),  # at the listed fix
        ("< 3.0", None, "3.1"),  # no patched list: the range is all there is
        ("< 3.0", "", "3.1"),
        (">= 2.0, < 2.5", "2.6", "1.5"),  # below the range: never affected
        ("< 3.0, != 2.5", "3.0", "2.5"),  # excluded by name, not above the range
    ],
)
def test_a_pin_outside_the_range_stays_fixed_when_nothing_contradicts_it(rng, patched, pinned):
    assert watch.classify(rng, patched, pinned) == (watch.FIXED, "out-of-range")


def test_a_pin_between_the_range_and_the_fix_fails_the_run_end_to_end(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==3.1"]}, {"six": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [
        adv(GHSA_A, vuln("six", "< 3.0", "3.2"))]})
    assert code == 1
    assert f"UNDETERMINED {GHSA_A}" in out
    assert "OK:" not in out


# --------------------------------------------------------- fixes at or below the lower bound


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "status", "rule"),
    [
        (">= 2.0", "1.9", "2.5", watch.IN_RANGE, "in-range"),
        (">= 2.0", "2.0", "2.5", watch.IN_RANGE, "in-range"),
        ("> 2.0", "2.0", "2.5", watch.IN_RANGE, "in-range"),
        (">= 2.0", "2.0+cpu", "2.5", watch.IN_RANGE, "in-range"),
        (">= 2.5.3", "2.5.1, 3.0", "2.5.4", watch.IN_RANGE, "in-range"),
        ("= 2.0", "1.9", "2.5", watch.UNDETERMINED, "single-version-pin-above-unresolved"),
        ("= 2.0", "2.0", "2.5", watch.UNDETERMINED, "single-version-pin-above-unresolved"),
        ("2.0", "1.9", "2.5", watch.UNDETERMINED, "single-version-pin-above-unresolved"),
        # `= X` beside another clause still names one version.
        ("= 2.0, = 2.0", None, "1.9", watch.UNDETERMINED, "single-version-pin-unproven"),
        ("= 2.0, = 2.0", None, "2.5", watch.UNDETERMINED, "single-version-pin-unproven"),
        ("= 2.0, < 3.0", None, "1.9", watch.UNDETERMINED, "single-version-pin-unproven"),
        ("= 2.0, >= 1.0", "1.9", "2.5", watch.UNDETERMINED, "single-version-pin-unproven"),
        # A fix listed below the range and above the pin, on the pin's line or another.
        (">= 2.0", "1.9", "1.5", watch.UNDETERMINED, "below-range-patched-above-pin"),
        (">= 2.0, < 3.0", "1.9.4, 3.0", "1.9.2", watch.UNDETERMINED,
         "below-range-patched-above-pin"),
        (">= 2.0, < 2.5", "1.9.1, 2.5", "1.5", watch.UNDETERMINED,
         "below-range-patched-above-pin"),
        # A pin BELOW its own release line's backport is still unresolved: 1.6.1 sits under
        # 1.6.2, so narrowing this rule to spare pins their own line already fixed must not
        # spare this one. Guards the narrowing against over-reach in the FIXED direction.
        (">= 1.8.0, < 1.8.2", "1.8.2, 1.7.4, 1.6.2", "1.6.1", watch.UNDETERMINED,
         "below-range-patched-above-pin"),
        # Nor a pin whose list holds a clause that names no version: that clause may be a fix
        # on 1.6.3's line above it, so the own-line reading spares nothing (the first row read
        # FIXED while the spare ignored such clauses). A fix on that line above the pin,
        # written in an unreadable clause or listed, keeps the row open as well.
        (">= 1.8.0, < 1.8.2", "1.8.2, 1.7.4, 1.6.2, see notes", "1.6.3", watch.UNDETERMINED,
         "below-range-patched-above-pin"),
        (">= 1.8.0, < 1.8.2", "1.8.2, 1.7.4, 1.6.2, 1.6.9 (backport)", "1.6.3",
         watch.UNDETERMINED, "below-range-patched-above-pin"),
        (">= 1.8.0, < 1.8.2", "1.8.2, 1.7.4, 1.6.2, 1.6.9", "1.6.3", watch.UNDETERMINED,
         "below-range-patched-above-pin"),
        # No listed fix is on the pin's line at all (1.25.x appears nowhere), so the several-fix
        # reading resolves nothing and the row stays open. Pinned because a mutant of this rule
        # that reads "every set-aside fix is above the pin" instead of "any of them is" passes
        # the whole suite while flipping exactly this input to FIXED.
        (">= 2.0.0, < 2.2.2", "2.2.2, 1.26.19, 1.24.5", "1.25.11", watch.UNDETERMINED,
         "below-range-patched-above-pin"),
    ],
)
def test_a_fix_at_or_below_the_lower_bound_clears_nothing(rng, patched, pinned, status, rule):
    got_status, got_rule = watch.classify(rng, patched, pinned)
    assert (got_status, watch.rule_name(got_rule)) == (status, rule), got_rule


@pytest.mark.parametrize(
    ("rng", "patched", "pinned", "rule"),
    [
        (">= 2.0", "1.9, 2.3", "2.5", "lower-bound-only-patched"),  # 2.3 is above the bound
        ("= 2.0", "1.9, 2.1", "2.5", "single-version-pin-above-patched"),
        ("= 2.0, < 3.0", "3.0", "3.1", "out-of-range"),
        (">= 2.0", "1.9", "1.9.5", "out-of-range"),  # at or above that line's listed fix
        (">= 2.0, < 2.5", "1.9.1, 2.5", "1.9.1", "out-of-range"),  # at the fix below the range
        (">= 2.14.0", "2.15.0", "2.13.0", "out-of-range"),  # the ordinary shape
        # Several fixes, and the pin sits ABOVE the one on its own release line (1.6.3 over
        # 1.6.2). Its line is patched, so the row resolves instead of being doubted forever:
        # an acceptance cannot clear an UNDETERMINED row, so without this the pin would hold
        # the gate at exit 1 until it moved to another release line it does not need.
        (">= 1.8.0, < 1.8.2", "1.8.2, 1.7.4, 1.6.2", "1.6.3", "out-of-range"),
        # Only the set-aside fixes are read for that test, and 1.9, above the lower bound, is
        # not one. Read with them, 1.9 (release line 1) would be a fix on 1.6.3's line above
        # it and keep the row open. Pins the choice of list, which no other test does.
        (">= 1.8.0, < 1.8.2", "1.7.4, 1.6.2, 1.9", "1.6.3", "out-of-range"),
    ],
)
def test_a_fix_above_the_lower_bound_still_clears(rng, patched, pinned, rule):
    got_status, got_rule = watch.classify(rng, patched, pinned)
    assert (got_status, watch.rule_name(got_rule)) == (watch.FIXED, rule), got_rule


def test_a_fix_below_the_lower_bound_fails_the_run_end_to_end(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.5"]}, {"six": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [
        adv(GHSA_A, vuln("six", ">= 2.0", "1.9"))]})
    assert code == 1
    assert f"IN_RANGE     {GHSA_A}" in out
    assert "at or below the range" in out
    assert "OK:" not in out


# --------------------------------------------------------------------------- epochs


@pytest.mark.parametrize(
    ("rng", "patched", "pinned"),
    [
        ("< 2.0", None, "1!1.0"),
        ("<= 2.0", "2.1", "1!1.0"),
        (">= 1.0, < 2.0", None, "1!1.5"),
        (">= 1.0", "2.0", "1!0.5"),
        ("= 2.0", "2.1", "1!3.0"),
    ],
)
def test_a_pin_with_an_epoch_is_never_fixed_by_bounds_without_one(rng, patched, pinned):
    status, rule = watch.classify(rng, patched, pinned)
    assert status == watch.UNDETERMINED, (status, rule)
    assert watch.rule_name(rule) == "pin-epoch-unproven", rule


def test_a_pin_with_an_epoch_inside_the_range_stays_in_range():
    assert watch.classify(">= 2.0", None, "1!1.0") == (watch.IN_RANGE, "in-range")
    assert watch.classify("< 2.0", None, "0!2.5")[0] == watch.FIXED  # epoch 0 is no epoch


def test_a_locked_epoch_pin_fails_the_run_end_to_end(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1!1.0"]}, {"six": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    assert code == 1
    assert f"UNDETERMINED {GHSA_A}" in out


# ------------------------------------------------------- accepted rows and their siblings


@pytest.mark.parametrize(
    ("sibling", "status"),
    [
        ("v6.5.5 (the fix) through current master", "UNPARSABLE"),
        (">= 2.0, < 1.0", "UNPARSABLE"),
        ("= 1.5", "UNDETERMINED"),
    ],
)
@pytest.mark.parametrize("order", ["in-range-first", "sibling-first"])
def test_an_acceptance_never_hides_an_unresolved_entry_of_the_same_advisory(
    tmp_path, capsys, sibling, status, order
):
    entries = [vuln("six", "< 2.0"), vuln("six", sibling)]
    if order == "sibling-first":
        entries.reverse()
    locks = write_tree(tmp_path, {"a.txt": ["six==1.0"]}, {"six": "o/r"},
                       accepted=_acceptance(GHSA_A, "six", "a.txt"))
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, *entries)]})
    assert code == 1, out
    assert any(line.startswith(f"{status:<12} {GHSA_A}") for line in out.splitlines()), out
    assert any(line.startswith(f"IN_RANGE     {GHSA_A}") and "ACCEPTED in 1 of 1" in line
               for line in out.splitlines()), out


@pytest.mark.parametrize(
    ("first", "second", "pinned"),
    [
        # The sibling's only doubt is that its patched list is above the pin, which the
        # entry holding the pin explains: adjacent ranges that name one final fix, the
        # shape of fastapi's GHSA-f56c-v883-vx8r.
        (vuln("six", ">= 1.0, < 2.0", "3.0"), vuln("six", ">= 2.0, < 3.0", "3.0"), "2.5"),
        (vuln("six", ">= 1.0, < 2.0", "3.0"), vuln("six", ">= 2.0, < 3.0", "3.0"), "1.5"),
        # And the mirror: below one entry's range, under a fix the other entry names.
        (vuln("six", "< 1.7.4", "1.7.4"), vuln("six", ">= 1.8.0, < 1.8.2", "1.7.4, 1.8.2"),
         "1.7.0"),
    ],
)
def test_a_patched_list_doubt_another_entry_answers_adds_no_row(
    tmp_path, capsys, first, second, pinned
):
    locks = write_tree(tmp_path, {"a.txt": [f"six=={pinned}"]}, {"six": "o/r"},
                       accepted=_acceptance(GHSA_A, "six", "a.txt"))
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, first, second)]})
    assert code == 0, out
    assert "UNDETERMINED 0 row(s)" in out


# Entry 2's patched list, the pin, and the rule entry 2 reads against `= 2.0, < 3.0`.
# F1 and F2 are the fixtures of the outside review of 8ea736b9; the last is the same layout
# above the range. Entry 1, `>= 1.0`, holds every pin here.
_ONE_VERSION_DOUBTS = [
    ("1.8.2, 1.7.4, see notes", "1.7.0", "below-range-patched-above-pin"),  # F1
    ("1.8.2, 1.7.4, see notes", "1.7.4", "below-range-patched-above-pin"),  # F1
    ("1.8.2, 1.7.4, 1.6.9", "1.7.0", "below-range-patched-above-pin"),  # F2
    ("1.8.2, 1.7.4, 1.6.9", "1.7.4", "single-version-pin-unproven"),  # F2
    ("3.6", "3.5", "above-range-patched-unresolved"),
]


@pytest.mark.parametrize(("patched", "pinned", "rule"), _ONE_VERSION_DOUBTS)
def test_an_acceptance_never_hides_the_doubt_of_an_entry_naming_one_version(
    tmp_path, capsys, patched, pinned, rule
):
    # An `= X` entry says which release upstream assessed, so in these two-entry advisories
    # its doubt stays beside the accepted row whichever rule left it open (with three or
    # more entries, another entry's doubt can be the one printed: see the module docstring
    # of tools/watch_upstream_advisories.py). The below-range rule is tested before
    # single-version-pin-unproven, so with F2 the pin that IS the fix on its own line (1.7.4)
    # and the more doubtful 1.7.0 read different rules: both must fail the run.
    locks = write_tree(tmp_path, {"a.txt": [f"six=={pinned}"]}, {"six": "o/r"},
                       accepted=_acceptance(GHSA_A, "six", "a.txt"))
    listing = [adv(GHSA_A, vuln("six", ">= 1.0"), vuln("six", "= 2.0, < 3.0", patched))]
    code, out = run_main(tmp_path, capsys, locks, {"o/r": listing})
    assert code == 1, out
    doubts = [line for line in out.splitlines() if line.startswith(f"UNDETERMINED {GHSA_A}")]
    assert len(doubts) == 1 and f"rule={rule}" in doubts[0], out
    assert any(line.startswith(f"IN_RANGE     {GHSA_A}") and "ACCEPTED in 1 of 1" in line
               for line in out.splitlines()), out


@pytest.mark.parametrize(("patched", "pinned"), [case[:2] for case in _ONE_VERSION_DOUBTS])
def test_without_an_equals_clause_the_same_layout_is_still_answered(
    tmp_path, capsys, patched, pinned
):
    # The control: entry 2 without its `= X` clause. Its doubt asks only whether a pin
    # outside its range is affected, which entry 1 answers, so the acceptance clears the run.
    locks = write_tree(tmp_path, {"a.txt": [f"six=={pinned}"]}, {"six": "o/r"},
                       accepted=_acceptance(GHSA_A, "six", "a.txt"))
    listing = [adv(GHSA_A, vuln("six", ">= 1.0"), vuln("six", ">= 2.0, < 3.0", patched))]
    code, out = run_main(tmp_path, capsys, locks, {"o/r": listing})
    assert code == 0, out
    assert "UNDETERMINED 0 row(s)" in out


def test_an_equals_clause_keeps_the_doubt_wherever_it_sits_in_the_range(tmp_path, capsys):
    # F2 at 1.7.0 with `= X` as the range's LAST clause. Every range above puts it first,
    # and two mutants of _answered_by_in_range, one reading only the first clause and one
    # asking whether the range text starts with `=`, passed every other test here (an
    # outside review, 2026-12-01, NIT-2). The below-range rule is one entry 1 answers, so
    # only the `= X` clause keeps this row beside the accepted one.
    rng, patched = "< 3.0, = 2.0", "1.8.2, 1.7.4, 1.6.9"
    status, read = watch.classify(rng, patched, "1.7.0")
    assert (status, watch.rule_name(read)) == ("UNDETERMINED", "below-range-patched-above-pin")
    locks = write_tree(tmp_path, {"a.txt": ["six==1.7.0"]}, {"six": "o/r"},
                       accepted=_acceptance(GHSA_A, "six", "a.txt"))
    listing = [adv(GHSA_A, vuln("six", ">= 1.0"), vuln("six", rng, patched))]
    code, out = run_main(tmp_path, capsys, locks, {"o/r": listing})
    assert code == 1, out
    doubts = [line for line in out.splitlines() if line.startswith(f"UNDETERMINED {GHSA_A}")]
    assert len(doubts) == 1, out
    assert f'range="{rng}"' in doubts[0] and "rule=below-range-patched-above-pin" in doubts[0]
    assert any(line.startswith(f"IN_RANGE     {GHSA_A}") and "ACCEPTED in 1 of 1" in line
               for line in out.splitlines()), out


# The layouts above with entry 2 read as `>= 2.0, != 2.1, < 3.0`, where it still leaves a
# doubt, and the rule it reads. F2 at 1.7.4 is left out: it reads FIXED out-of-range there.
_NOT_EQUAL_RANGE = ">= 2.0, != 2.1, < 3.0"
_NOT_EQUAL_DOUBTS = [
    ("1.8.2, 1.7.4, see notes", "1.7.0", "below-range-patched-above-pin"),  # F1
    ("1.8.2, 1.7.4, see notes", "1.7.4", "below-range-patched-above-pin"),  # F1
    ("1.8.2, 1.7.4, 1.6.9", "1.7.0", "below-range-patched-above-pin"),  # F2
    ("3.6", "3.5", "above-range-patched-unresolved"),
]


@pytest.mark.parametrize(("patched", "pinned", "rule"), _NOT_EQUAL_DOUBTS)
def test_a_not_equal_clause_does_not_keep_the_doubt_an_equals_clause_keeps(
    tmp_path, capsys, patched, pinned, rule
):
    # The boundary of _answered_by_in_range: only an `= X` clause keeps the doubt. `!= 2.1`
    # also names one version, but excludes it rather than saying which release upstream
    # assessed, so entry 1 answers the doubt as in the control above. A check widened to
    # `op in ("==", "!=")` passed every other test here (an outside review, 2026-12-01, NIT-3).
    status, read = watch.classify(_NOT_EQUAL_RANGE, patched, pinned)
    assert (status, watch.rule_name(read)) == ("UNDETERMINED", rule)
    locks = write_tree(tmp_path, {"a.txt": [f"six=={pinned}"]}, {"six": "o/r"},
                       accepted=_acceptance(GHSA_A, "six", "a.txt"))
    listing = [adv(GHSA_A, vuln("six", ">= 1.0"), vuln("six", _NOT_EQUAL_RANGE, patched))]
    code, out = run_main(tmp_path, capsys, locks, {"o/r": listing})
    assert code == 0, out
    assert "UNDETERMINED 0 row(s)" in out


# --------------------------------------------------------------------------- lock lines


_HASH = "    --hash=sha256:" + "0" * 64 + "\n"


def write_lock(tmp_path, body, encoding="utf-8"):
    """One hand-written lock, for line shapes write_tree cannot produce."""
    locks = write_tree(tmp_path, {"lock.txt": []}, {"six": "o/r", "attrs": "o/r"})
    (tmp_path / "lock.txt").write_bytes(body.encode(encoding))
    return locks


def has_unread(out, number):
    """Whether the report names line ``number`` of the fixture lock as UNREAD. Assembled, so
    the line-citation gate does not read a fixture position as a citation."""
    prefix = f"UNREAD       lock.txt:{number}: "
    return any(text.startswith(prefix) for text in out.splitlines())


@pytest.mark.parametrize(
    "body",
    [
        "six == 1.0 \\\n" + _HASH,
        "    six==1.0 \\\n" + _HASH,
        "attrs==25.0.0 \\\n" + _HASH + "    six==1.0 \\\n" + _HASH,
        "six===1.0 \\\n" + _HASH,
        "six [extra] == 1.0 \\\n" + _HASH,
        "six==1.0;python_version<'4' \\\n" + _HASH,
        "six\\\n==1.0 \\\n" + _HASH,
        "six==1.0 " + _HASH.strip() + "  # via attrs\n",
    ],
)
def test_every_pinned_lock_line_pip_reads_is_read(tmp_path, capsys, body):
    locks = write_lock(tmp_path, body)
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    assert code == 1, out
    assert f"IN_RANGE     {GHSA_A}" in out
    assert "six==1.0 " in out


def test_a_byte_order_mark_does_not_hide_the_first_pin(tmp_path, capsys):
    locks = write_lock(tmp_path, "six==1.0 \\\n" + _HASH, encoding="utf-8-sig")
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    assert code == 1, out
    assert f"IN_RANGE     {GHSA_A}" in out


def test_two_versions_of_one_package_in_one_lock_are_both_checked(tmp_path, capsys):
    body = ('six==1.0 ; python_version < "3.12" \\\n' + _HASH
            + 'six==3.0 ; python_version >= "3.12" \\\n' + _HASH)
    locks = write_lock(tmp_path, body)
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    assert code == 1, out
    assert "six==1.0 " in out
    assert "FIXED 1 row(s)" in out


@pytest.mark.parametrize(
    "line",
    [
        "six @ https://example.invalid/six-1.0.tar.gz",
        "https://example.invalid/six-1.0.tar.gz",
        "./vendor/six",
        "six>=1.0",
        "six",
        "six==1.*",
        "six==1.0,>=0.9",
        "six==1.0.tar.gz",
        "six===1,<",  # packaging raises InvalidSpecifier here, not InvalidRequirement
        "six==${SIX_VERSION}",
        "-r other.txt",
        "--requirement=other.txt",
        "-e .",
        "--no-such-option",
    ],
)
@pytest.mark.parametrize("offline", [False, True])
def test_a_lock_line_that_pins_no_readable_version_is_not_certified(
    tmp_path, capsys, line, offline
):
    locks = write_lock(tmp_path, "attrs==25.0.0 \\\n" + _HASH + line + "\n")
    code, out = run_main(tmp_path, capsys, locks, {"o/r": []},
                         extra=["--offline"] if offline else [])
    assert code == 2, out
    assert has_unread(out, 3), out
    assert "1 UNREAD lock line(s)" in out
    assert out.splitlines()[-1].startswith("NOT CERTIFIED: ")
    assert "OK:" not in out


@pytest.mark.parametrize(
    "line",
    ["--index-url https://pypi.org/simple", "--require-hashes", "--only-binary :all:",
     "-c constraints.txt", "# six>=1.0 in a comment", ""],
)
def test_an_option_or_comment_line_that_installs_nothing_is_not_reported(tmp_path, capsys, line):
    locks = write_lock(tmp_path, line + "\nattrs==25.0.0 \\\n" + _HASH)
    code, out = run_main(tmp_path, capsys, locks, {"o/r": []})
    assert code == 0, out
    assert "0 UNREAD lock line(s)" in out


@pytest.mark.parametrize(
    "prefix", [b"# coding: utf-7\n", b"# \xff not UTF-8\n"], ids=["coding", "bytes"]
)
def test_a_lock_pip_would_decode_differently_is_not_certified(tmp_path, capsys, prefix):
    locks = write_lock(tmp_path, "")
    (tmp_path / "lock.txt").write_bytes(prefix + ("attrs==25.0.0 \\\n" + _HASH).encode())
    code, out = run_main(tmp_path, capsys, locks, {"o/r": []})
    assert code == 2, out
    assert has_unread(out, 1), out


def test_unread_lines_are_in_the_json_report_and_outrank_findings(tmp_path, capsys):
    locks = write_lock(tmp_path, "six==1.0 \\\n" + _HASH + "attrs>=25.0\n")
    report = tmp_path / "report.json"
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]},
                         extra=["--json", str(report)])
    data = json.loads(report.read_text(encoding="utf-8"))
    assert code == data["exit_code"] == 2
    assert f"IN_RANGE     {GHSA_A}" in out  # the lines that were read are still judged
    assert [(bad["lock"], bad["line"]) for bad in data["unread_lines"]] == [("lock.txt", 3)]


def test_the_live_locks_have_no_unread_line(capsys):
    code = watch.main(["--offline"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "; 0 UNREAD lock line(s)" in out


@pytest.mark.parametrize(
    "line",
    [
        # `===` takes any text, and pip reads an archive extension as a local file.
        "six===1.0.tar.gz",
        "six===../vendor/six",
        "six==1.0+x.tar.gz",  # a PEP 440 version, and still a local file to pip
        "six===not-a-version",
        # A ${VAR} on an option-only line, in an option of a pinned line, and in a marker.
        "--pre ${EXTRA}",
        "six==1.0 --hash=sha256:${H}",
        "six==1.0 ; python_version < '${PY}'",
    ],
)
def test_a_line_pip_could_resolve_to_something_else_is_unread(tmp_path, capsys, line):
    locks = write_lock(tmp_path, "attrs==25.0.0 \\\n" + _HASH + line + "\n")
    code, out = run_main(tmp_path, capsys, locks, {"o/r": []})
    assert code == 2, out
    assert has_unread(out, 3), out
    assert "1 UNREAD lock line(s)" in out


def test_every_unread_line_of_every_lock_is_reported(tmp_path, capsys):
    locks = write_tree(tmp_path, {"a.txt": [], "b.txt": []}, {"six": "o/r"})
    (tmp_path / "a.txt").write_text("six>=1.0\nsix\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("-e .\n", encoding="utf-8")
    code, out = run_main(tmp_path, capsys, locks, {})
    assert code == 2, out
    assert "3 UNREAD lock line(s)" in out
    assert sum(1 for line in out.splitlines() if line.startswith("UNREAD ")) == 3


def test_the_unread_verdict_keeps_the_other_reasons_to_read_further(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": []}, {"six": "o/r", "attrs": "o/s"})
    body = "six==1.0 \\\n" + _HASH + "attrs==25.0.0 \\\n" + _HASH + "six>=1.0\n"
    (tmp_path / "lock.txt").write_text(body, encoding="utf-8")
    code, out = run_main(tmp_path, capsys, locks, {
        "o/r": [adv(GHSA_A, vuln("six", "< 2.0")), adv(GHSA_B, vuln("pytorch", "< 3.0"))],
        "o/s": watch.Listing(None, "HTTP 403: Forbidden"),
    })
    verdict = out.splitlines()[-1]
    assert code == 2, out
    assert verdict.startswith("NOT CERTIFIED: 1 lock line(s) could not be read")
    assert " 1 repository listing(s) failed too." in verdict
    assert " FINDINGS are listed above too" in verdict
    assert "READ BY HAND: 1 advisory entr(ies)" in verdict and GHSA_B in verdict


@pytest.mark.parametrize("accept", [False, True], ids=["unaccepted", "accepted"])
def test_the_unread_verdict_mentions_findings_only_when_there_are_some(
    tmp_path, capsys, accept
):
    accepted = _acceptance(GHSA_A, "six", "lock.txt") if accept else ""
    locks = write_tree(tmp_path, {"lock.txt": []}, {"six": "o/r"}, accepted=accepted)
    (tmp_path / "lock.txt").write_text("six==1.0 \\\n" + _HASH + "six>=1.0\n", encoding="utf-8")
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]})
    verdict = out.splitlines()[-1]
    assert code == 2, out
    assert ("FINDINGS are listed above too" in verdict) is (not accept), verdict
    assert "failed too" not in verdict


@pytest.mark.parametrize(
    ("rng", "pinned"),
    [
        (">= 2.0, < 1.0, < 3.0", "0.5"),  # the tightest upper bound is the lowest
        (">= 1.0, <= 1.0, < 1.0", "0.5"),  # of two equal upper bounds, the strict one
        (">= 1.0, > 1.0, <= 1.0", "0.5"),  # and the same for lower bounds
        ("> 1.0, >= 3.0, >= 0.5, < 2.0", "0.1"),  # the tightest lower bound is the highest
    ],
)
def test_the_tightest_bounds_decide_whether_a_range_is_empty(rng, pinned):
    assert watch.classify(rng, None, pinned) == (
        watch.UNPARSABLE, "range: no version satisfies every clause")


def test_one_named_version_satisfying_every_clause_is_enough():
    # 2.0+x satisfies both `= 2.0` and `= 2.0+x`, so the range is not empty.
    assert watch.classify("= 2.0, = 2.0+x", None, "3.0") == (
        watch.UNDETERMINED, "single-version-pin-unproven")


@pytest.mark.parametrize("order", list(itertools.permutations(["< 2.0", "= 0.5", "junk"])))
def test_beside_an_in_range_row_only_the_strongest_doubt_is_kept(order):
    result = watch.evaluate(
        pins(six="1.0"), repo_map({"six": "o/r"}),
        {"o/r": [adv(GHSA_A, *(vuln("six", rng) for rng in order))]},
    )
    assert [(row.status, row.range_text) for row in result.rows] == [
        (watch.IN_RANGE, "< 2.0"), (watch.UNDETERMINED, "= 0.5")]


@pytest.mark.parametrize(
    "patched",
    ["1.26.19 (backport)", "2.2.2; 1.26.19", "2.2.2, `1.26.19` (backport)",
     "urllib3 1.26.19.", "2.2.2/v1.26.19",
     # A release number fused to a word, `-` or `_` is read inside the run.
     "2.2.2, urllib3-1.26.19", "1.26.19-backport", "1.26.19-lts", "2.2.2, 1.26.19_lts",
     "2.2.2, v1.26.19-lts"],
)
def test_a_version_in_an_unreadable_clause_still_doubts_a_pin_below_the_range(patched):
    status, rule = watch.classify(">= 2.0.0, < 2.2.2", patched, "1.26.18")
    assert (status, watch.rule_name(rule)) == (
        watch.UNDETERMINED, "below-range-patched-above-pin"), rule
    assert "an unreadable clause writes 1.26.19, at or below" in rule


@pytest.mark.parametrize(
    ("patched", "pinned"),
    [
        ("1.26.19 (backport)", "1.26.19"),  # at the written version
        ("1.26.19 (backport)", "1.99"),  # above the written version, on another line
        ("2.2.2 (main)", "1.26.18"),  # written above the lower bound
        ("1.26.x", "1.26.18"),  # reads 1.26, which is below the pin
        ("see CVE-2026-0001", "1.26.18"),
    ],
)
def test_an_unreadable_clause_raises_no_other_doubt_below_the_range(patched, pinned):
    assert watch.classify(">= 2.0.0, < 2.2.2", patched, pinned) == (watch.FIXED, "out-of-range")


def test_a_written_version_above_the_lower_bound_is_the_ordinary_shape():
    # Introduced in 2.0.5, fixed in 2.0.9: 2.0.1 predates the defect.
    assert watch.classify(">= 2.0.5, < 2.2.2", "2.0.9 (backport)", "2.0.1") == (
        watch.FIXED, "out-of-range")


def test_a_version_in_an_unreadable_clause_never_resolves_a_pin():
    status, rule = watch.classify(">= 1.0", "1.5 (backport)", "2.0")
    assert (status, watch.rule_name(rule)) == (watch.IN_RANGE, "in-range")
    assert watch.versions_in_unusable_clauses("1.5, 2.0 (main), >= 3.0") == [Version("2.0")]


@pytest.mark.parametrize(
    ("patched", "found"),
    [
        ("urllib3-1.26.19", ["1.26.19"]),
        ("1.26.19_lts", ["1.26.19"]),
        # Both readings of a run are kept, each version once.
        ("1.26.19.post1 (backport)", ["1.26.19.post1", "1.26.19"]),
        ("2.0+fix (backport)", ["2.0+fix", "2.0"]),
        ("1.26.19 (backport)", ["1.26.19"]),
        ("1.26.x", ["1.26"]),
        # A one-component number inside a longer run gives nothing, so neither does a CVE id
        # or a date written with `-`.
        ("see CVE-2026-12345", []),
        ("fixed 2024-01-05", []),
        ("urllib3-2", []),
        ("v2-lts", []),
    ],
)
def test_the_versions_read_in_an_unreadable_clause(patched, found):
    assert watch.versions_in_unusable_clauses(patched) == [Version(one) for one in found]


def test_a_post_release_fix_in_an_unreadable_clause_is_read_whole():
    # The run's own reading, 1.26.19.post1, is above the pin; its release number alone is not.
    status, rule = watch.classify(">= 2.0.0, < 2.2.2", "1.26.19.post1 (backport)", "1.26.19")
    assert (status, watch.rule_name(rule)) == (
        watch.UNDETERMINED, "below-range-patched-above-pin"), rule


@pytest.mark.parametrize("pinned", ["1.26.19rc1", "1.26.19.dev1"])
@pytest.mark.parametrize("patched", ["1.26.19", "1.26.19 (backport)"])
def test_a_pre_release_of_a_fix_below_the_range_stays_open(patched, pinned):
    # 1.26.19rc1 and 1.26.19.dev1 precede the fix 1.26.19, so they may carry the defect.
    status, rule = watch.classify(">= 2.0.0, < 2.2.2", patched, pinned)
    assert (status, watch.rule_name(rule)) == (
        watch.UNDETERMINED, "below-range-patched-above-pin"), rule


@pytest.mark.parametrize(
    ("rng", "patched", "pinned"),
    [
        (">= 2.0, < 2.2.2", "2.0+fix (backport)", "2.0rc1"),
        # The same with a one-component fix, where only the run's own reading finds it.
        (">= 2, < 3", "2+fix (backport)", "2rc1"),
    ],
)
def test_a_written_fix_with_a_local_label_at_the_lower_bound_still_doubts(rng, patched, pinned):
    # The fix is compared with the lower bound without its local label, as a readable one is.
    status, rule = watch.classify(rng, patched, pinned)
    assert (status, watch.rule_name(rule)) == (
        watch.UNDETERMINED, "below-range-patched-above-pin"), rule


@pytest.mark.parametrize(
    ("patched", "pinned"),
    [
        ("2.2.2, 1.26.19", "1.25.11"),
        ("2.2.2, 1.26.19", "1.9.0"),
        ("2.2.2, 1.26.19", "0.9"),
        ("1", "0.9"),
        ("1.26.19 (backport)", "1.25.0"),
        ("2.2.2, urllib3-1.26.19", "1.25.11"),
    ],
)
def test_a_pin_on_an_older_line_below_a_fix_under_the_range_stays_open(patched, pinned):
    # The fix shows the range is incomplete below its lower bound, whatever line it is on.
    status, rule = watch.classify(">= 2.0.0, < 2.2.2", patched, pinned)
    assert (status, watch.rule_name(rule)) == (
        watch.UNDETERMINED, "below-range-patched-above-pin"), rule


@pytest.mark.parametrize("pinned", ["1.26.19", "1.99"])
def test_a_pin_at_or_above_every_fix_under_the_range_stays_fixed(pinned):
    assert watch.classify(">= 2.0.0, < 2.2.2", "2.2.2, 1.26.19", pinned) == (
        watch.FIXED, "out-of-range")


def test_a_pin_on_an_older_line_below_a_fix_under_the_range_fails_the_run(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["urllib3==1.25.11"]}, {"urllib3": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [
        adv(GHSA_A, vuln("urllib3", ">= 2.0.0, < 2.2.2", "2.2.2, 1.26.19"))]})
    assert code == 1, out
    assert f"UNDETERMINED {GHSA_A}" in out
    assert "below-range-patched-above-pin" in out
    assert "OK:" not in out


def test_a_fix_fused_to_a_word_fails_the_run_end_to_end(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["urllib3==1.26.18"]}, {"urllib3": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [
        adv(GHSA_A, vuln("urllib3", ">= 2.0.0, < 2.2.2", "2.2.2, urllib3-1.26.19"))]})
    assert code == 1, out
    assert f"UNDETERMINED {GHSA_A}" in out
    assert "below-range-patched-above-pin" in out
    assert "OK:" not in out


# --------------------------------------------------------------------------- error paths
# Each error below must fail closed: exit 2, UNCHECKED, UNPARSABLE, or a feed verdict that
# is never IN_FEED. None of them may end in a clean verdict.


def _argv(tmp_path, *extra):
    return [
        "--map",
        str(tmp_path / "upstream_repos.toml"),
        "--accept",
        str(tmp_path / "accepted.toml"),
        *extra,
    ]


@pytest.mark.parametrize(
    "body",
    [None, b"[repos\nsix = 'o/r'\n", b"[repos]\nsix = 'o/r'\n[unmapped]\n# " + bytes([0xFF])],
    ids=["missing", "invalid-toml", "not-utf-8"],
)
def test_a_map_that_cannot_be_read_exits_two_before_any_listing(tmp_path, capsys, body):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    map_path = tmp_path / "other_map.toml"
    if body is not None:
        map_path.write_bytes(body)
    listed = []

    def fetcher(slug):
        listed.append(slug)
        return watch.Listing([])

    argv = ["--map", str(map_path), "--accept", str(tmp_path / "accepted.toml")]
    code = watch.main(argv, fetcher=fetcher, locks=locks, root=tmp_path)
    out = capsys.readouterr().out
    assert code == 2
    assert listed == []
    assert out.startswith(f"::error::cannot read {map_path}: ")
    assert "TOTAL:" not in out


@pytest.mark.parametrize("rng", ["< 2.0+cpu", ">= 3.0+cpu", "> 1.0, <= 2.0+cpu"])
@pytest.mark.parametrize("pinned", ["1.5", "2.5"])
def test_a_range_packaging_refuses_as_a_specifier_set_is_unparsable(rng, pinned):
    # Every clause is '<op> <version>' with a PEP 440 version, but a local label is valid
    # only beside == and !=, so packaging refuses the set. Reading the bound without its
    # label instead would clear 2.5 as FIXED against every range here.
    with pytest.raises(watch.RangeError) as raised:
        watch.parse_range(rng)
    assert isinstance(raised.value.__cause__, InvalidSpecifier)
    status, rule = watch.classify(rng, None, pinned)
    assert status == watch.UNPARSABLE
    assert rule.startswith("range: ")


def test_a_range_packaging_refuses_fails_the_run_end_to_end(tmp_path, capsys):
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.5"]}, {"six": "o/r"})
    code, out = run_main(tmp_path, capsys, locks, {"o/r": [adv(GHSA_A, vuln("six", "< 2.0+cpu"))]})
    assert code == 1
    assert any(line.startswith(f"UNPARSABLE   {GHSA_A}") for line in out.splitlines()), out
    assert "OK:" not in out


def test_a_gh_call_that_times_out_is_unchecked_and_exits_two(tmp_path, capsys, monkeypatch):
    locks = write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    allowed = []

    def too_slow(command, **kwargs):
        allowed.append(kwargs["timeout"])
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(watch.subprocess, "run", too_slow)
    # No fetcher: main() builds the live one, which calls the fake subprocess.run above.
    code = watch.main(_argv(tmp_path, "--timeout", "7"), locks=locks, root=tmp_path)
    out = capsys.readouterr().out
    assert code == 2
    assert allowed == [7]
    assert "UNCHECKED    o/r: gh exited -1: timed out after 7s (packages: six)" in out
    assert out.splitlines()[-1].startswith("NOT CERTIFIED: ")


@pytest.mark.parametrize(
    ("outcome", "status", "feed"),
    [
        ((0, '{"ghsa_id": "GHSA-2222-3333-4444"}', ""), 200, "IN_FEED"),
        ((1, "", "gh: Not Found (HTTP 404)\n"), 404, "HIDDEN"),
        ((1, "", "gh: Bad Gateway (HTTP 502)\n"), 502, "UNKNOWN"),
        ((1, "", "error connecting to api.github.com\n"), None, "UNKNOWN"),
        ("timeout", None, "UNKNOWN"),
        ("no gh", None, "UNKNOWN"),
    ],
)
def test_the_live_feed_lookup_never_reads_a_failed_call_as_in_feed(
    monkeypatch, outcome, status, feed
):
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs["timeout"]))
        if outcome == "timeout":
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])
        if outcome == "no gh":
            raise FileNotFoundError("gh")
        return subprocess.CompletedProcess(command, *outcome)

    monkeypatch.setattr(watch.subprocess, "run", fake_run)
    lookup = watch.gh_feed_lookup(timeout=9)
    assert lookup(GHSA_A) == status
    row = only(
        watch.evaluate(
            pins(six="1.0"), repo_map({"six": "o/r"}), {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]}
        )
    )
    assert watch.annotate_feed([row], lookup)[0].feed == feed
    assert calls == [(["gh", "api", "--method", "GET", f"advisories/{GHSA_A}"], 9)] * 2


@pytest.mark.parametrize("how", ["discovered", "given"])
def test_no_lock_found_exits_two_before_any_listing(tmp_path, capsys, monkeypatch, how):
    write_tree(tmp_path, {"lock.txt": ["six==1.0"]}, {"six": "o/r"})
    monkeypatch.setattr(watch.all_locks, "discover_locks", lambda: [])
    listed = []

    def fetcher(slug):
        listed.append(slug)
        return watch.Listing([])

    locks = None if how == "discovered" else []
    code = watch.main(_argv(tmp_path), fetcher=fetcher, locks=locks, root=tmp_path)
    out = capsys.readouterr().out
    assert code == 2
    assert listed == []
    assert out == "::error::no hash-pinned lock found - tooling failure, not a clean scan\n"


def test_save_raw_writes_each_listing_and_each_failure(tmp_path, capsys):
    locks = write_tree(
        tmp_path,
        {"lock.txt": ["six==2.0", "attrs==25.0.0"]},
        {"six": "o/r", "attrs": "python-attrs/attrs"},
    )
    raw = tmp_path / "raw" / "nested"
    listing = [adv(GHSA_A, vuln("six", "< 2.0"))]
    failed = watch.Listing(None, "HTTP 403: Forbidden")
    code, _ = run_main(
        tmp_path,
        capsys,
        locks,
        {"o/r": listing, "python-attrs/attrs": failed},
        extra=["--save-raw", str(raw)],
    )
    assert code == 2
    assert sorted(path.name for path in raw.iterdir()) == ["o__r.json", "python-attrs__attrs.json"]
    assert json.loads((raw / "o__r.json").read_text(encoding="utf-8")) == listing
    assert json.loads((raw / "python-attrs__attrs.json").read_text(encoding="utf-8")) == {
        "unchecked": "HTTP 403: Forbidden"
    }


def test_a_raw_listing_that_cannot_be_written_exits_two_without_a_verdict(tmp_path, capsys):
    # A clean listing: only the failed write stands between this run and exit 0.
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0"]}, {"six": "o/r"})
    raw = tmp_path / "raw"
    (raw / "o__r.json").mkdir(parents=True)  # the listing's file name is taken
    code, out = run_main(
        tmp_path,
        capsys,
        locks,
        {"o/r": [adv(GHSA_A, vuln("six", "< 2.0"))]},
        extra=["--save-raw", str(raw)],
    )
    assert code == 2
    assert out.startswith(f"::error::--save-raw {watch.show(raw)}: ")
    assert "TOTAL:" not in out and "OK:" not in out


def test_a_json_report_that_cannot_be_written_exits_two_without_a_verdict(tmp_path, capsys):
    # The path passes the check made before any listing, then is taken while listing.
    locks = write_tree(tmp_path, {"lock.txt": ["six==2.0"]}, {"six": "o/r"})
    report = tmp_path / "report.json"

    def fetcher(slug):
        report.mkdir()
        return watch.Listing([adv(GHSA_A, vuln("six", "< 2.0"))])

    code = watch.main(
        _argv(tmp_path, "--json", str(report)), fetcher=fetcher, locks=locks, root=tmp_path
    )
    out = capsys.readouterr().out
    assert code == 2
    assert out.startswith(f"::error::--json {watch.show(report)}: ")
    assert "TOTAL:" not in out and "OK:" not in out


def test_a_post_release_keeps_its_epoch_in_its_base_release():
    assert watch.post_release_base(Version("1!2.0.post1")) == Version("1!2.0")
    # Not a fail-closed path: with the epoch dropped, 1!2.0.post1 would read IN_RANGE here,
    # and with it kept it reads UNDETERMINED. Neither is clean.
    assert watch.classify("<= 2.0", None, "1!2.0.post1") == (
        watch.UNDETERMINED,
        "pin-epoch-unproven",
    )


def test_the_script_runs_offline_with_the_imports_beside_it(monkeypatch, capsys):
    # Reads the LIVE locks and map, as `python tools/watch_upstream_advisories.py --offline`
    # does: no package, so the sibling modules are imported from tools/ itself.
    script = REPO_ROOT / "tools" / "watch_upstream_advisories.py"
    siblings = ("audit_all_locks", "check_hash_pins", "check_lockfile_advisories")
    added = [name for name in siblings if name not in sys.modules]
    monkeypatch.syspath_prepend(str(script.parent))
    monkeypatch.setattr(sys, "argv", [str(script), "--offline"])
    try:
        with pytest.raises(SystemExit) as raised:
            runpy.run_path(str(script), run_name="__main__")
        assert all(name in sys.modules for name in siblings)
    finally:
        for name in added:
            sys.modules.pop(name, None)
    assert raised.value.code == 0
    assert "TOTAL: OFFLINE - 0 repositories queried" in capsys.readouterr().out
