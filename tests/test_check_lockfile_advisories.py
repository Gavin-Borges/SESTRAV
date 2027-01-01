"""Regression tests for tools/check_lockfile_advisories.py.

The gate this script backs closes a structural blind spot: a vulnerable pin that
exists only in environments/requirements.lock is invisible to Dependabot (GitHub's
dependency graph parses the `requirements*.txt` locks but not that file) and was
previously invisible to CI too, since
every pip-audit invocation in .github/workflows/security.yml carried permanent
`--ignore-vuln` flags applied before any report was written. These tests exercise the
parsing/evaluation logic directly against fixture reports and acceptance files, since
pip-audit itself cannot run against environments/requirements.lock on Windows (it is a
Linux-compiled lockfile; nvidia-cufile has no Windows wheel).
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import textwrap

import pytest

from tools.check_lockfile_advisories import (
    DEFAULT_LOCKFILE,
    REPO_ROOT,
    Acceptance,
    Finding,
    ReportError,
    acceptances_for_lock,
    evaluate,
    filter_in_scope,
    load_acceptances,
    load_all_acceptances,
    lock_identity,
    main,
    normalize_lock,
    unregistered_acceptances,
    parse_lockfile_packages,
    parse_report,
)


def _report(dependencies: list[dict]) -> str:
    return json.dumps({"dependencies": dependencies})


def _write_toml(path, content: str):
    path.write_text(textwrap.dedent(content), encoding="utf-8")
    return path


# --- parse_report -----------------------------------------------------------------


def test_parse_report_extracts_findings_per_vuln():
    text = _report(
        [
            {
                "name": "torch",
                "version": "2.12.0",
                "vulns": [
                    {"id": "PYSEC-2025-194", "fix_versions": ["2.13.0"]},
                ],
            },
            {"name": "numpy", "version": "2.4.6", "vulns": []},
        ]
    )
    findings = parse_report(text)
    assert findings == [
        Finding(package="torch", version="2.12.0", advisory_id="PYSEC-2025-194", fix_versions=("2.13.0",))
    ]


def test_parse_report_normalizes_package_name():
    text = _report(
        [{"name": "Torch_Geometric", "version": "2.7.0", "vulns": [{"id": "X-1", "fix_versions": []}]}]
    )
    findings = parse_report(text)
    assert findings[0].package == "torch-geometric"


def test_parse_report_handles_multiple_vulns_on_one_package():
    text = _report(
        [
            {
                "name": "aiohttp",
                "version": "3.13.5",
                "vulns": [
                    {"id": "GHSA-1", "fix_versions": ["3.14.1"]},
                    {"id": "GHSA-2", "fix_versions": ["3.14.1"]},
                ],
            }
        ]
    )
    findings = parse_report(text)
    assert len(findings) == 2
    assert {f.advisory_id for f in findings} == {"GHSA-1", "GHSA-2"}


def test_parse_report_rejects_invalid_json():
    with pytest.raises(ReportError, match="not valid JSON"):
        parse_report("not json at all")


def test_parse_report_rejects_missing_dependencies_key():
    with pytest.raises(ReportError, match="no 'dependencies' list"):
        parse_report(json.dumps({"something_else": []}))


def test_parse_report_rejects_empty_dependencies_as_tooling_failure():
    # An empty list must never be treated as "clean scan" - it means the lockfile
    # never installed (e.g. a Linux-only wheel failing on a different runner), which
    # is exactly the failure mode the sibling tooling-assert step in CI guards against.
    with pytest.raises(ReportError, match="zero packages"):
        parse_report(_report([]))


def test_parse_report_missing_vuln_id_defaults_to_empty_string():
    text = _report([{"name": "foo", "version": "1.0", "vulns": [{"fix_versions": ["1.1"]}]}])
    findings = parse_report(text)
    assert findings[0].advisory_id == ""


# --- load_acceptances --------------------------------------------------------------


def test_load_acceptances_missing_file_returns_empty(tmp_path):
    assert load_acceptances(tmp_path / "nonexistent.toml") == {}


def test_load_acceptances_parses_entries_keyed_by_id_and_package(tmp_path):
    path = _write_toml(
        tmp_path / "accepted.toml",
        """\
        [[accepted]]
        id = "PYSEC-2025-194"
        package = "torch"
        reason = "temporary, see PR #205"
        register_entry = "SECURITY.md#cve-2025-3000"
        """,
    )
    acceptances = load_acceptances(path)
    assert acceptances == {
        ("PYSEC-2025-194", "torch"): Acceptance(
            advisory_id="PYSEC-2025-194",
            package="torch",
            reason="temporary, see PR #205",
            register_entry="SECURITY.md#cve-2025-3000",
        )
    }


def test_load_acceptances_normalizes_package_name(tmp_path):
    path = _write_toml(
        tmp_path / "accepted.toml",
        """\
        [[accepted]]
        id = "X-1"
        package = "Torch_Geometric"
        reason = "r"
        register_entry = "SECURITY.md"
        """,
    )
    acceptances = load_acceptances(path)
    assert ("X-1", "torch-geometric") in acceptances


def test_load_acceptances_missing_required_field_raises(tmp_path):
    path = _write_toml(
        tmp_path / "accepted.toml",
        """\
        [[accepted]]
        id = "X-1"
        package = "torch"
        """,
    )
    with pytest.raises(KeyError):
        load_acceptances(path)


# --- evaluate ------------------------------------------------------------------


def test_evaluate_accepted_finding_is_not_unaccepted():
    findings = [Finding("torch", "2.12.0", "PYSEC-2025-194", ("2.13.0",))]
    acceptances = {
        ("PYSEC-2025-194", "torch"): Acceptance("PYSEC-2025-194", "torch", "r", "SECURITY.md")
    }
    unaccepted, stale = evaluate(findings, acceptances)
    assert unaccepted == []
    assert stale == []


def test_evaluate_unaccepted_finding_fails():
    findings = [Finding("torch", "2.12.0", "PYSEC-2025-194", ("2.13.0",))]
    unaccepted, stale = evaluate(findings, {})
    assert unaccepted == findings
    assert stale == []


def test_evaluate_acceptance_scoped_to_wrong_package_does_not_cover_finding():
    # The same advisory id surfacing through a different package has not been
    # assessed and must still fail - an accepted (id, package) pair is not a
    # blanket acceptance of the id alone.
    findings = [Finding("other-pkg", "1.0", "PYSEC-2025-194", ())]
    acceptances = {
        ("PYSEC-2025-194", "torch"): Acceptance("PYSEC-2025-194", "torch", "r", "SECURITY.md")
    }
    unaccepted, stale = evaluate(findings, acceptances)
    assert unaccepted == findings


def test_evaluate_stale_acceptance_detected_when_finding_disappears():
    # No findings at all (e.g. torch was upgraded past the vulnerable range) but the
    # acceptance entry was left in place - this must be reported as stale, not fail
    # the build. Catching this automatically is the whole point of the design: a
    # fixed advisory should not require anyone to remember to clean up its exemption.
    acceptances = {
        ("PYSEC-2025-194", "torch"): Acceptance("PYSEC-2025-194", "torch", "r", "SECURITY.md")
    }
    unaccepted, stale = evaluate([], acceptances)
    assert unaccepted == []
    assert stale == [("PYSEC-2025-194", "torch")]


def test_evaluate_mixed_accepted_and_unaccepted():
    findings = [
        Finding("torch", "2.12.0", "PYSEC-2025-194", ("2.13.0",)),
        Finding("some-lib", "1.0.0", "GHSA-new", ("1.0.1",)),
    ]
    acceptances = {
        ("PYSEC-2025-194", "torch"): Acceptance("PYSEC-2025-194", "torch", "r", "SECURITY.md")
    }
    unaccepted, stale = evaluate(findings, acceptances)
    assert unaccepted == [findings[1]]
    assert stale == []


# --- parse_lockfile_packages / filter_in_scope -------------------------------------


def test_parse_lockfile_packages_reads_exact_pins(tmp_path):
    lock = _write_toml(
        tmp_path / "requirements.lock",
        """\
        torch==2.13.0 \\
            --hash=sha256:deadbeef
        cryptography==50.0.0 \\
            --hash=sha256:deadbeef
        """,
    )
    assert parse_lockfile_packages(lock) == {"torch", "cryptography"}


def test_parse_lockfile_packages_normalizes_and_ignores_non_pin_lines(tmp_path):
    lock = _write_toml(
        tmp_path / "requirements.lock",
        """\
        # via -r requirements.in
        Torch_Geometric==2.7.0 \\
            --hash=sha256:deadbeef
        setuptools>=83.0.0
        """,
    )
    # torch-geometric: exact pin, normalized. setuptools: a floor (>=), not an exact
    # `==` pin, so it is not treated as an in-scope package by this parser - matching
    # check_lockfile_freshness.py's own distinction between floors and exact pins.
    assert parse_lockfile_packages(lock) == {"torch-geometric"}


def test_filter_in_scope_splits_by_lockfile_membership():
    findings = [
        Finding("torch", "2.12.0", "PYSEC-2025-194", ("2.13.0",)),
        Finding("pip", "24.0", "PYSEC-2026-196", ("26.1.2",)),
    ]
    in_scope, out_of_scope = filter_in_scope(findings, {"torch"})
    assert in_scope == [findings[0]]
    assert out_of_scope == [findings[1]]


# --- main (end-to-end via CLI) --------------------------------------------------


def _write_register(tmp_path, *entries: str):
    """A stand-in Risk-Acceptance Register.

    Tests that accept an advisory must supply one. Before the register check
    existed these tests passed no --register and so silently consulted the REAL
    SECURITY.md, which never contained the fixture's placeholder value: the string
    "SECURITY.md" appears 0 times inside SECURITY.md. They were hermetic only by
    accident of nothing reading it.
    """
    path = tmp_path / "REGISTER.md"
    path.write_text(
        "\n".join(("# Risk-Acceptance Register", *entries)) + "\n", encoding="utf-8"
    )
    return path


def _write_lockfile(tmp_path, *package_names: str):
    lines = "".join(f"{name}==1.0.0 \\\n    --hash=sha256:deadbeef\n" for name in package_names)
    lock = tmp_path / "requirements.lock"
    lock.write_text(lines, encoding="utf-8")
    return lock


def test_main_clean_report_no_acceptances_needed_returns_zero(tmp_path, capsys):
    report = tmp_path / "report.json"
    report.write_text(_report([{"name": "numpy", "version": "2.4.6", "vulns": []}]), encoding="utf-8")
    accept = tmp_path / "accepted.toml"
    accept.write_text("", encoding="utf-8")
    lockfile = _write_lockfile(tmp_path, "numpy")
    assert main([str(report), "--accept", str(accept), "--lockfile", str(lockfile)]) == 0
    assert "No unaccepted advisories" in capsys.readouterr().out


def test_main_unaccepted_finding_returns_one(tmp_path, capsys):
    report = tmp_path / "report.json"
    report.write_text(
        _report([{"name": "torch", "version": "2.12.0", "vulns": [{"id": "PYSEC-2025-194", "fix_versions": ["2.13.0"]}]}]),
        encoding="utf-8",
    )
    accept = tmp_path / "accepted.toml"
    accept.write_text("", encoding="utf-8")
    lockfile = _write_lockfile(tmp_path, "torch")
    exit_code = main([str(report), "--accept", str(accept), "--lockfile", str(lockfile)])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "::error::PYSEC-2025-194 affects torch==2.12.0" in out
    assert "fix: 2.13.0" in out


def test_main_accepted_finding_returns_zero(tmp_path, capsys):
    report = tmp_path / "report.json"
    report.write_text(
        _report([{"name": "torch", "version": "2.12.0", "vulns": [{"id": "PYSEC-2025-194", "fix_versions": ["2.13.0"]}]}]),
        encoding="utf-8",
    )
    accept = _write_toml(
        tmp_path / "accepted.toml",
        """\
        [[accepted]]
        id = "PYSEC-2025-194"
        package = "torch"
        reason = "temporary"
        register_entry = "SECURITY.md"
        """,
    )
    lockfile = _write_lockfile(tmp_path, "torch")
    register = _write_register(tmp_path, "SECURITY.md")
    # The tmp lockfile stands in for the production lock, which an entry with no
    # `lock` field covers; since per-lock scoping it has to say so (see
    # test_main_out_of_tree_lockfile_borrows_no_acceptances below).
    exit_code = main(
        [str(report), "--accept", str(accept), "--lockfile", str(lockfile),
         "--register", str(register), "--lock-id", "environments/requirements.lock"]
    )
    assert exit_code == 0
    assert "accepted: 1" in capsys.readouterr().out


def test_main_out_of_scope_finding_does_not_block_and_needs_no_acceptance(tmp_path, capsys):
    # The pip/setuptools case, reproduced from a real pip-audit run against a live
    # dev environment: a package with a live finding that is not a lockfile pin
    # (build-time tooling the CI runner provides, not this repo's dependency choice)
    # must never require an allowlist entry and must never fail the build.
    report = tmp_path / "report.json"
    report.write_text(
        _report([{"name": "pip", "version": "24.0", "vulns": [{"id": "PYSEC-2026-196", "fix_versions": ["26.1.2"]}]}]),
        encoding="utf-8",
    )
    accept = tmp_path / "accepted.toml"
    accept.write_text("", encoding="utf-8")
    lockfile = _write_lockfile(tmp_path, "torch")  # pip is NOT a pin here
    exit_code = main([str(report), "--accept", str(accept), "--lockfile", str(lockfile)])
    out = capsys.readouterr().out
    assert exit_code == 0
    assert "::notice::PYSEC-2026-196 affects pip==24.0" in out
    assert "not a pin" in out


def test_main_malformed_report_returns_two_not_zero(tmp_path):
    # Exit code 2 (tooling error) must be distinguishable from 0 (clean) and 1
    # (unaccepted findings) - a CI step checking `if: failure()` should not have to
    # guess which failure mode occurred.
    report = tmp_path / "report.json"
    report.write_text("{not json", encoding="utf-8")
    lockfile = _write_lockfile(tmp_path, "torch")
    assert main([str(report), "--lockfile", str(lockfile)]) == 2


def test_main_missing_report_file_returns_two(tmp_path):
    lockfile = _write_lockfile(tmp_path, "torch")
    assert main([str(tmp_path / "does_not_exist.json"), "--lockfile", str(lockfile)]) == 2


def test_main_missing_lockfile_returns_two(tmp_path):
    report = tmp_path / "report.json"
    report.write_text(_report([{"name": "numpy", "version": "2.4.6", "vulns": []}]), encoding="utf-8")
    exit_code = main([str(report), "--lockfile", str(tmp_path / "does_not_exist.lock")])
    assert exit_code == 2


def test_main_stale_acceptance_still_returns_zero_but_notices(tmp_path, capsys):
    report = tmp_path / "report.json"
    report.write_text(_report([{"name": "numpy", "version": "2.4.6", "vulns": []}]), encoding="utf-8")
    accept = _write_toml(
        tmp_path / "accepted.toml",
        """\
        [[accepted]]
        id = "PYSEC-2025-194"
        package = "torch"
        reason = "temporary"
        register_entry = "SECURITY.md"
        """,
    )
    lockfile = _write_lockfile(tmp_path, "numpy", "torch")
    register = _write_register(tmp_path, "SECURITY.md")
    exit_code = main(
        [str(report), "--accept", str(accept), "--lockfile", str(lockfile),
         "--register", str(register), "--lock-id", "environments/requirements.lock"]
    )
    out = capsys.readouterr().out
    assert exit_code == 0
    assert "::notice::accepted advisory PYSEC-2025-194" in out


def test_main_missing_accept_file_treated_as_empty_acceptances(tmp_path):
    # A missing acceptance file must fail closed on any real finding, not silently
    # pass everything - this is the same "no file means nothing is accepted" contract
    # as load_acceptances, exercised through the CLI entry point.
    report = tmp_path / "report.json"
    report.write_text(
        _report([{"name": "torch", "version": "2.12.0", "vulns": [{"id": "PYSEC-2025-194", "fix_versions": []}]}]),
        encoding="utf-8",
    )
    lockfile = _write_lockfile(tmp_path, "torch")
    exit_code = main(
        [str(report), "--accept", str(tmp_path / "missing.toml"), "--lockfile", str(lockfile)]
    )
    assert exit_code == 1


# ---------------------------------------------------------------------------
# The Risk-Acceptance Register requirement
# ---------------------------------------------------------------------------
#
# environments/accepted_advisories.toml states that every entry MUST have a
# matching Risk-Acceptance Register entry in SECURITY.md carrying a re-review
# trigger. Nothing checked it: register_entry was parsed into Acceptance and
# never read again, and the file's other SECURITY.md mentions are static strings
# in error messages. An unenforced MUST on the sole suppression mechanism for a
# security gate is the worst possible place for one.


def test_unregistered_acceptances_flags_an_entry_absent_from_the_register():
    acceptances = {
        ("PYSEC-1", "torch"): Acceptance("PYSEC-1", "torch", "r", "listed entry"),
        ("PYSEC-2", "numpy"): Acceptance("PYSEC-2", "numpy", "r", "absent entry"),
    }
    missing = unregistered_acceptances(acceptances, "register holds: listed entry")
    assert [a.advisory_id for a in missing] == ["PYSEC-2"]


def test_unregistered_acceptances_treats_an_empty_register_entry_as_missing():
    acceptances = {("PYSEC-1", "torch"): Acceptance("PYSEC-1", "torch", "r", "")}
    assert unregistered_acceptances(acceptances, "anything at all") != []


def test_main_acceptance_without_a_register_entry_fails(tmp_path, capsys):
    """The positive control. Without it the check could not be shown to fire."""
    report = tmp_path / "report.json"
    report.write_text(
        _report([{"name": "torch", "version": "2.12.0",
                  "vulns": [{"id": "PYSEC-2025-194", "fix_versions": ["2.13.0"]}]}]),
        encoding="utf-8",
    )
    accept = _write_toml(
        tmp_path / "accepted.toml",
        """        [[accepted]]
        id = "PYSEC-2025-194"
        package = "torch"
        reason = "temporary"
        register_entry = "PYSEC-2025-194 torch"
        """,
    )
    lockfile = _write_lockfile(tmp_path, "torch")
    register = _write_register(tmp_path, "some unrelated register entry")

    exit_code = main(
        [str(report), "--accept", str(accept), "--lockfile", str(lockfile),
         "--register", str(register)]
    )

    assert exit_code == 1
    out = capsys.readouterr().out
    assert "does not appear in" in out
    assert "PYSEC-2025-194" in out


def test_main_unreadable_register_with_acceptances_fails_closed(tmp_path, capsys):
    """Cannot verify is not the same as verified."""
    report = tmp_path / "report.json"
    report.write_text(
        _report([{"name": "torch", "version": "2.12.0",
                  "vulns": [{"id": "PYSEC-2025-194", "fix_versions": ["2.13.0"]}]}]),
        encoding="utf-8",
    )
    accept = _write_toml(
        tmp_path / "accepted.toml",
        """        [[accepted]]
        id = "PYSEC-2025-194"
        package = "torch"
        reason = "temporary"
        register_entry = "PYSEC-2025-194 torch"
        """,
    )
    lockfile = _write_lockfile(tmp_path, "torch")

    exit_code = main(
        [str(report), "--accept", str(accept), "--lockfile", str(lockfile),
         "--register", str(tmp_path / "no_such_register.md")]
    )

    assert exit_code == 2
    assert "cannot read" in capsys.readouterr().out


def test_main_with_no_acceptances_does_not_require_a_register(tmp_path, capsys):
    """An empty acceptance list must not make the gate depend on SECURITY.md."""
    report = tmp_path / "report.json"
    report.write_text(_report([{"name": "torch", "version": "2.12.0", "vulns": []}]),
                      encoding="utf-8")
    accept = _write_toml(tmp_path / "accepted.toml", "")
    lockfile = _write_lockfile(tmp_path, "torch")

    exit_code = main(
        [str(report), "--accept", str(accept), "--lockfile", str(lockfile),
         "--register", str(tmp_path / "no_such_register.md")]
    )

    assert exit_code == 0


def test_the_shipped_acceptance_list_is_fully_registered():
    """Live tree, and VACUOUS TODAY: the shipped list parses to 0 entries.

    Stated rather than hidden. A textual grep for "[[accepted]]" returns 1, from a
    commented example, so the count must be parsed and never grepped. This test
    becomes load-bearing the moment a real acceptance is added, which is exactly
    when the requirement matters.
    """
    import tomllib

    repo_root = pathlib.Path(__file__).resolve().parent.parent
    accept_path = repo_root / "environments" / "accepted_advisories.toml"
    entries = tomllib.loads(accept_path.read_text(encoding="utf-8")).get("accepted", [])

    register_text = (repo_root / "SECURITY.md").read_text(encoding="utf-8")
    missing = [e for e in entries if str(e["register_entry"]).strip() not in register_text]
    assert missing == [], f"acceptances with no SECURITY.md register entry: {missing}"


# ---------------------------------------------------------------------------
# Per-lock acceptance scoping (2026-10-17)
# ---------------------------------------------------------------------------
#
# tools/audit_all_locks.py applies this gate's policy to every tracked lock, so an
# acceptance has to say which lock it covers: the production lock's acceptance of an
# (id, package) pair was never an assessment of the same pin in a CI tool lock.
# Backward compatibility is the property most worth pinning: an entry with no `lock`
# field must keep meaning exactly what it meant before - environments/requirements.lock.

SEMGREP_LOCK = "environments/requirements-semgrep.txt"
_ENTRY = """\
[[accepted]]
id = "CVE-1"
package = "mcp"
reason = "r"
register_entry = "REG"
"""


def test_entry_without_a_lock_field_covers_the_production_lock_only(tmp_path):
    path = _write_toml(tmp_path / "accepted.toml", _ENTRY)
    everything = load_all_acceptances(path)
    assert list(everything) == [("CVE-1", "mcp", DEFAULT_LOCKFILE)]
    assert DEFAULT_LOCKFILE == "environments/requirements.lock"
    # The pre-scoping call, unchanged, still sees it ...
    assert ("CVE-1", "mcp") in load_acceptances(path)
    # ... and no other lock does.
    assert load_acceptances(path, SEMGREP_LOCK) == {}


def test_entry_with_a_lock_field_covers_that_lock_only(tmp_path):
    path = _write_toml(tmp_path / "accepted.toml", _ENTRY + f'lock = "{SEMGREP_LOCK}"\n')
    assert load_acceptances(path) == {}
    scoped = load_acceptances(path, SEMGREP_LOCK)
    assert scoped == {("CVE-1", "mcp"): Acceptance("CVE-1", "mcp", "r", "REG", lock=SEMGREP_LOCK)}


def test_the_same_pair_can_be_accepted_for_two_locks_independently(tmp_path):
    path = _write_toml(
        tmp_path / "accepted.toml",
        _ENTRY + f'lock = "{SEMGREP_LOCK}"\n\n' + _ENTRY.replace('"r"', '"prod reason"'),
    )
    everything = load_all_acceptances(path)
    assert len(everything) == 2
    assert acceptances_for_lock(everything, SEMGREP_LOCK)[("CVE-1", "mcp")].reason == "r"
    assert acceptances_for_lock(everything, DEFAULT_LOCKFILE)[("CVE-1", "mcp")].reason == (
        "prod reason"
    )


def test_lock_field_spellings_normalize_to_one_form(tmp_path):
    path = _write_toml(
        tmp_path / "accepted.toml", _ENTRY + 'lock = ".\\\\environments\\\\requirements-semgrep.txt"\n'
    )
    assert ("CVE-1", "mcp", SEMGREP_LOCK) in load_all_acceptances(path)
    assert normalize_lock("  ./environments/requirements.lock ") == DEFAULT_LOCKFILE


@pytest.mark.parametrize("bad", ['lock = ""', 'lock = "   "', "lock = 3"])
def test_present_but_empty_or_non_string_lock_is_an_error(tmp_path, bad):
    # Never a silent "covers nothing", and never "covers every lock".
    path = _write_toml(tmp_path / "accepted.toml", _ENTRY + bad + "\n")
    with pytest.raises(ValueError, match="invalid lock"):
        load_all_acceptances(path)


def test_lock_identity_is_repo_relative_inside_the_repo_and_absolute_outside(tmp_path):
    assert lock_identity(REPO_ROOT / "environments" / "requirements.lock") == DEFAULT_LOCKFILE
    outside = tmp_path / "requirements.lock"
    assert lock_identity(outside) == outside.resolve().as_posix()


def _mcp_report(tmp_path) -> pathlib.Path:
    report = tmp_path / "report.json"
    report.write_text(
        _report([{"name": "mcp", "version": "1.29.0",
                  "vulns": [{"id": "CVE-1", "fix_versions": ["1.30.0"]}]}]),
        encoding="utf-8",
    )
    return report


def test_main_production_acceptance_does_not_cover_a_tool_lock(tmp_path, capsys):
    """The positive control for scoping: same id, same package, different lock."""
    accept = _write_toml(tmp_path / "accepted.toml", _ENTRY)  # no lock: production only
    lockfile = _write_lockfile(tmp_path, "mcp")
    register = _write_register(tmp_path, "REG")
    common = [str(_mcp_report(tmp_path)), "--accept", str(accept), "--lockfile",
              str(lockfile), "--register", str(register)]

    assert main([*common, "--lock-id", SEMGREP_LOCK]) == 1
    out = capsys.readouterr().out
    assert f"is not accepted for {SEMGREP_LOCK}" in out
    assert f'lock = "{SEMGREP_LOCK}"' in out

    assert main([*common, "--lock-id", DEFAULT_LOCKFILE]) == 0


def test_main_tool_lock_acceptance_covers_its_lock(tmp_path):
    accept = _write_toml(tmp_path / "accepted.toml", _ENTRY + f'lock = "{SEMGREP_LOCK}"\n')
    exit_code = main(
        [str(_mcp_report(tmp_path)), "--accept", str(accept),
         "--lockfile", str(_write_lockfile(tmp_path, "mcp")),
         "--register", str(_write_register(tmp_path, "REG")), "--lock-id", SEMGREP_LOCK]
    )
    assert exit_code == 0


def test_main_in_repo_lockfile_is_judged_as_itself_by_default(tmp_path):
    # Without --lock-id, an in-repo --lockfile is its own identity, so the production
    # lock's acceptance does not leak onto the semgrep lock's report.
    accept = _write_toml(tmp_path / "accepted.toml", _ENTRY)
    exit_code = main(
        [str(_mcp_report(tmp_path)), "--accept", str(accept),
         "--lockfile", str(REPO_ROOT / SEMGREP_LOCK),
         "--register", str(_write_register(tmp_path, "REG"))]
    )
    assert exit_code == 1


def test_main_out_of_tree_lockfile_borrows_no_acceptances(tmp_path, capsys):
    # Fail closed: a copy of a lock outside the repository is nobody's lock, so it is
    # judged with nothing accepted rather than with the production lock's list.
    accept = _write_toml(tmp_path / "accepted.toml", _ENTRY)
    exit_code = main(
        [str(_mcp_report(tmp_path)), "--accept", str(accept),
         "--lockfile", str(_write_lockfile(tmp_path, "mcp")),
         "--register", str(_write_register(tmp_path, "REG"))]
    )
    assert exit_code == 1
    assert "accepted: 0" in capsys.readouterr().out


def test_main_register_check_covers_entries_for_other_locks(tmp_path, capsys):
    accept = _write_toml(
        tmp_path / "accepted.toml",
        _ENTRY.replace('"REG"', '"not in the register"') + f'lock = "{SEMGREP_LOCK}"\n',
    )
    report = tmp_path / "report.json"
    report.write_text(_report([{"name": "numpy", "version": "2.4.6", "vulns": []}]),
                      encoding="utf-8")
    exit_code = main(
        [str(report), "--accept", str(accept),
         "--lockfile", str(_write_lockfile(tmp_path, "numpy")),
         "--register", str(_write_register(tmp_path, "REG")),
         "--lock-id", DEFAULT_LOCKFILE]
    )
    assert exit_code == 1
    assert f"CVE-1 for mcp ({SEMGREP_LOCK}) is accepted" in capsys.readouterr().out


def test_package_names_compare_in_pep503_form(tmp_path):
    # pip-audit reports `zope-interface`; a lock may pin `zope.interface` or with
    # extras. Before 2026-10-17 only `_` folded, so such a finding read as out of scope.
    lock = _write_toml(
        tmp_path / "requirements.lock",
        """\
        zope.interface==7.0 \\
            --hash=sha256:deadbeef
        uvicorn[standard]==0.30.0 \\
            --hash=sha256:deadbeef
        """,
    )
    assert parse_lockfile_packages(lock) == {"zope-interface", "uvicorn"}
    findings = parse_report(_report([{"name": "Zope.Interface", "version": "7.0",
                                      "vulns": [{"id": "X-1"}]}]))
    in_scope, out_of_scope = filter_in_scope(findings, parse_lockfile_packages(lock))
    assert [f.package for f in in_scope] == ["zope-interface"]
    assert out_of_scope == []


# ---------------------------------------------------------------------------
# The three scoping rules, judged by the gate's exit code (2026-12-31)
# ---------------------------------------------------------------------------
#
# environments/accepted_advisories.toml is the only thing that can silence this gate, and
# its header says an entry covers one (id, package, lock) triple and nothing wider. Some
# tests above check one field of that at a time. These take the three fields together, on
# synthetic files, and judge by the exit code.
#
# A refusal proves scoping only if the gate would otherwise have accepted, so each test
# also shows an acceptance working, except the near-miss list, whose control is the exact
# triple. Every run checks the in-scope count where it can, because a finding on a package
# the lock does not pin exits 0 as well, without having been suppressed.

CI_LOCK = "environments/requirements-ci.txt"
SCOPED_ID = "CVE-2099-0001"


def _scoped_entry(
    advisory_id: str = SCOPED_ID, package: str = "alpha", lock: str | None = CI_LOCK
) -> str:
    """One [[accepted]] table. ``lock=None`` leaves the field out."""
    entry = (
        f'[[accepted]]\nid = "{advisory_id}"\npackage = "{package}"\n'
        'reason = "r"\nregister_entry = "REG"\n'
    )
    return entry if lock is None else entry + f'lock = "{lock}"\n'


def _scope_args(
    tmp_path,
    entries: list[str],
    judged: str = CI_LOCK,
    packages: tuple[str, ...] = ("alpha",),
    ids: tuple[str, ...] = (SCOPED_ID,),
) -> list[str]:
    """Arguments judging, as the lock ``judged``, a report of every id on every package.

    The synthetic lock pins all of ``packages``, so no finding can escape as out of scope.
    """
    report = tmp_path / "report.json"
    vulns = [{"id": advisory_id, "fix_versions": []} for advisory_id in ids]
    report.write_text(
        _report([{"name": name, "version": "1.0.0", "vulns": vulns} for name in packages]),
        encoding="utf-8",
    )
    accept = tmp_path / "accepted.toml"
    accept.write_text("\n".join(entries), encoding="utf-8")
    return [
        str(report), "--accept", str(accept),
        "--lockfile", str(_write_lockfile(tmp_path, *packages)),
        "--register", str(_write_register(tmp_path, "REG")), "--lock-id", judged,
    ]


@pytest.mark.parametrize(
    ("entry_lock", "judged"),
    [(CI_LOCK, CI_LOCK), (None, DEFAULT_LOCKFILE), (DEFAULT_LOCKFILE, DEFAULT_LOCKFILE)],
    ids=["named-lock", "omitted-means-production", "production-by-name"],
)
def test_scope_an_exact_triple_suppresses(tmp_path, capsys, entry_lock, judged):
    assert main(_scope_args(tmp_path, [_scoped_entry(lock=entry_lock)], judged)) == 0
    assert "in-scope: 1; accepted: 1" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("wrong", "judged"),
    [
        ({"package": "beta"}, CI_LOCK),
        ({"lock": SEMGREP_LOCK}, CI_LOCK),
        ({"lock": None}, CI_LOCK),
        ({"lock": CI_LOCK}, DEFAULT_LOCKFILE),
        ({"advisory_id": "CVE-2099-0002"}, CI_LOCK),
    ],
    ids=[
        "different-package",
        "different-named-lock",
        "omitted-lock-against-a-named-lock",
        "named-lock-against-production",
        "different-id",
    ],
)
def test_scope_one_wrong_field_leaves_the_finding_unaccepted(tmp_path, capsys, wrong, judged):
    right = {"lock": judged}
    assert main(_scope_args(tmp_path, [_scoped_entry(**(right | wrong))], judged)) == 1
    out = capsys.readouterr().out
    assert "in-scope: 1; accepted: 0" in out
    assert f"::error::{SCOPED_ID} affects alpha==1.0.0" in out
    assert f"is not accepted for {judged} in" in out

    assert main(_scope_args(tmp_path, [_scoped_entry(**right)], judged)) == 0
    assert "in-scope: 1; accepted: 1" in capsys.readouterr().out


def test_scope_one_id_through_two_packages_needs_an_entry_for_each(tmp_path, capsys):
    both = ("alpha", "beta")
    alpha, beta = _scoped_entry(package="alpha"), _scoped_entry(package="beta")
    assert main(_scope_args(tmp_path, [alpha], packages=both)) == 1
    out = capsys.readouterr().out
    assert "in-scope: 2; accepted: 1" in out
    assert f"::error::{SCOPED_ID} affects beta==1.0.0" in out
    assert f"::error::{SCOPED_ID} affects alpha" not in out

    assert main(_scope_args(tmp_path, [alpha, beta], packages=both)) == 0
    assert "in-scope: 2; accepted: 2" in capsys.readouterr().out


def test_scope_an_id_and_a_package_from_separate_entries_do_not_combine(tmp_path, capsys):
    """The id is accepted for alpha, and beta has an entry, but not the id for beta."""
    entries = [_scoped_entry(), _scoped_entry(advisory_id="CVE-2099-0002", package="beta")]
    assert main(_scope_args(tmp_path, entries, packages=("alpha", "beta"))) == 1
    out = capsys.readouterr().out
    assert "in-scope: 2; accepted: 1" in out
    assert f"::error::{SCOPED_ID} affects beta==1.0.0" in out


def test_scope_one_package_with_two_ids_needs_an_entry_for_each(tmp_path, capsys):
    """(id 1, CI) and (id 2, semgrep) on one package: each lock accepts only its own id."""
    second = "CVE-2099-0002"
    entries = [_scoped_entry(), _scoped_entry(advisory_id=second, lock=SEMGREP_LOCK)]
    for judged, accepted, refused in (
        (CI_LOCK, SCOPED_ID, second),
        (SEMGREP_LOCK, second, SCOPED_ID),
    ):
        assert main(_scope_args(tmp_path, entries, judged, ids=(SCOPED_ID, second))) == 1
        out = capsys.readouterr().out
        assert "in-scope: 2; accepted: 1" in out
        assert f"::error::{refused} affects alpha==1.0.0" in out
        assert f"::error::{accepted} affects" not in out


@pytest.mark.parametrize(
    ("other_field", "other_lock"),
    [(SEMGREP_LOCK, SEMGREP_LOCK), (None, DEFAULT_LOCKFILE)],
    ids=["two-named-locks", "named-and-omitted"],
)
def test_scope_a_package_and_a_lock_from_separate_entries_do_not_combine(
    tmp_path, capsys, other_field, other_lock
):
    """(alpha, CI) and (beta, other) share fields with (beta, CI); neither covers it."""
    entries = [
        _scoped_entry(package="alpha", lock=CI_LOCK),
        _scoped_entry(package="beta", lock=other_field),
        _scoped_entry(package="gamma", lock=other_field),  # matches nothing in the report
    ]
    for judged, accepted, refused in (
        (CI_LOCK, "alpha", "beta"),
        (other_lock, "beta", "alpha"),
    ):
        assert main(_scope_args(tmp_path, entries, judged, ("alpha", "beta"))) == 1
        out = capsys.readouterr().out
        assert "in-scope: 2; accepted: 1" in out
        assert f"::error::{SCOPED_ID} affects {refused}==1.0.0" in out
        assert f"::error::{SCOPED_ID} affects {accepted}" not in out
        # The other lock's entry is out of this run altogether, not stale in it.
        assert (f"for gamma ({judged}) no longer appears" in out) == (judged == other_lock)
        assert out.count("no longer appears in the audit") == (judged == other_lock)


@pytest.mark.parametrize(
    "near_miss",
    [
        {"lock": "*"},
        {"lock": "environments/*"},
        {"lock": "environments/"},
        {"lock": "requirements-ci.txt"},
        {"lock": "environments/requirements-ci"},
        {"lock": "environments/requirements-ci.txt.bak"},
        {"lock": "environments/requirements-ci-render.txt"},
        {"package": "*"},
        {"package": "alph"},
        {"package": "alpha-extra"},
        {"package": "pha"},
        {"package": "my-alpha"},
        {"lock": "sub/environments/requirements-ci.txt"},
        {"lock": "../environments/requirements-ci.txt"},
        {"advisory_id": "*"},
        {"advisory_id": SCOPED_ID[:-1]},
        {"advisory_id": SCOPED_ID + "0"},
    ],
    ids=lambda fields: "-".join(f"{name}={value}" for name, value in fields.items()),
)
def test_scope_fields_match_whole_never_by_pattern_or_prefix(tmp_path, capsys, near_miss):
    assert main(_scope_args(tmp_path, [_scoped_entry(**near_miss)])) == 1
    assert "in-scope: 1; accepted: 0" in capsys.readouterr().out


def test_scope_the_verdict_is_the_process_exit_code(tmp_path):
    """Run as a script: a verdict main() returns but the process does not exit with is no gate."""

    def gate(entry: str) -> int:
        script = REPO_ROOT / "tools" / "check_lockfile_advisories.py"
        run = subprocess.run(
            [sys.executable, str(script), *_scope_args(tmp_path, [entry])],
            capture_output=True,
            text=True,
            check=False,
        )
        # An uncaught exception exits 1 too, so a crash must not read as a refusal.
        assert "Traceback" not in run.stderr, run.stderr
        return run.returncode

    assert gate(_scoped_entry()) == 0
    assert gate(_scoped_entry(package="beta")) == 1
