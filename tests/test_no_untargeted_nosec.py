"""Every bandit suppression in scanned code names the tests it suppresses.

A bare `# nosec` silences EVERY bandit test on its line, including tests added
after it was written, so it hides future findings rather than one reviewed
finding. The one bare `# nosec` that stood in scanned code, on a `torch.save`
call in `src/ann_benchmark.py`, suppressed nothing: measured 2026-10-08 with
bandit 1.9.4, that file reports 0 issues and 0 skipped lines both with and
without `--ignore-nosec`. It was removed rather than scoped.

A comment can also be a blanket without looking like one. Bandit finds a
suppression with its own regex, which has no word boundary after `nosec`, and
it drops any test id it does not know with only a logged warning. Measured
2026-11-30 (UTC) with bandit 1.9.4's own parser, `_parse_nosec_comment` in
`bandit/core/manager.py`, each of these resolves to the empty set, which bandit
reads as "skip every test on this line": `# nosecurity`, `# nosec B999`,
`# nosec b602` and `# nosec B602,B999`. The last is a blanket because the
parser's repeated group keeps only the final id of a comma-joined run, so
`# nosec B602,B603` suppresses B603 alone. The earlier form of this guard
accepted every one of those except `b602`.

A word after the ids can widen a comment too. Bandit tries each word as a test
id and then as a test name (`_find_test_id_from_nosec_string` in
`bandit/core/manager.py`, calling `get_test_id` in
`bandit/core/extension_loader.py`), so `# nosec B602 exec_used` suppresses
B602 and B102, and `# nosec B602 - assert_used is fine` suppresses B602 and
B101. A frozen copy of the ids alone cannot see that, and a test that asks
bandit itself skips in CI's test job, which does not install bandit.

So the guard reads each comment the way bandit's parser does, with bandit's two
regexes copied verbatim and frozen copies of bandit's test ids and of the test
names it resolves to them, and accepts a comment only when bandit reads exactly
the ids it names, at least one. A comment that names a test only by its name is
refused. Where bandit is installed at the pinned version, the frozen copies and
this reading are compared with bandit's own.

The scope is the tree CI's bandit job scans: every tracked `.py` and `.pyw`
file, bandit's default include when no config file is given, outside the
directories its `-x` list excludes. Comments are read with `tokenize`, so the
word inside a string literal does not count, and a comment that merely quotes
the directive in prose is outside scope only because `tests/` is.
"""

from __future__ import annotations

import io
import re
import subprocess
import tokenize
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]

# The -x list of the bandit step in .github/workflows/security.yml.
EXCLUDED_PREFIXES = ("tests/", ".ci_test_venv/", ".venv/", "build/")

# Bandit's default include, which applies because that step passes no config file.
SCANNED_GLOBS = ("*.py", "*.pyw")

# The bandit release the bandit step installs, from this lock.
BANDIT_VERSION = "1.9.4"
BANDIT_LOCK = ROOT / "environments" / "requirements-security.txt"

# Copied verbatim from bandit 1.9.4, bandit/core/manager.py. NOSEC_COMMENT finds
# the directive, and NOSEC_COMMENT_TESTS splits the text after it into the ids
# or names bandit looks up, one per match, taking each match's group 1.
NOSEC_COMMENT = re.compile(r"#\s*nosec:?\s*(?P<tests>[^#]+)?#?")
NOSEC_COMMENT_TESTS = re.compile(r"(?:(B\d+|[a-z\d_]+),?)+", re.IGNORECASE)

# Every word a reader takes for a test id, in either case.
WRITTEN_ID = re.compile(r"\bB\d+\b", re.IGNORECASE)

# Bandit 1.9.4's test ids: its plugins, its blacklist calls and imports, and
# the built-in B001, which is everything its extension manager's check_id
# accepts. One row per hundred; REGENERATE prints these rows.
VALID_TEST_ID_ROWS = (
    "B001",
    "B101 B102 B103 B104 B105 B106 B107 B108 B110 B112 B113",
    "B201 B202",
    "B301 B302 B303 B304 B305 B306 B307 B308 B310 B311 B312 B313 B314 B315 B316 B317 B318 B319 B321 B323 B324",
    "B401 B402 B403 B404 B405 B406 B407 B408 B409 B411 B412 B413 B415",
    "B501 B502 B503 B504 B505 B506 B507 B508 B509",
    "B601 B602 B603 B604 B605 B606 B607 B608 B609 B610 B611 B612 B613 B614 B615",
    "B701 B702 B703 B704",
)
VALID_TEST_IDS = frozenset(" ".join(VALID_TEST_ID_ROWS).split())

# Bandit 1.9.4's test names and the id each resolves to: the keys of its
# extension manager's plugins_by_name and blacklist_by_name, through its
# get_test_id. REGENERATE prints these entries after the id rows.
TEST_ID_BY_NAME = {
    "assert_used": "B101",
    "exec_used": "B102",
    "set_bad_file_permissions": "B103",
    "hardcoded_bind_all_interfaces": "B104",
    "hardcoded_password_string": "B105",
    "hardcoded_password_funcarg": "B106",
    "hardcoded_password_default": "B107",
    "hardcoded_tmp_directory": "B108",
    "try_except_pass": "B110",
    "try_except_continue": "B112",
    "request_without_timeout": "B113",
    "flask_debug_true": "B201",
    "tarfile_unsafe_members": "B202",
    "pickle": "B301",
    "marshal": "B302",
    "md5": "B303",
    "ciphers": "B304",
    "cipher_modes": "B305",
    "mktemp_q": "B306",
    "eval": "B307",
    "mark_safe": "B308",
    "urllib_urlopen": "B310",
    "random": "B311",
    "telnetlib": "B312",
    "xml_bad_cElementTree": "B313",
    "xml_bad_ElementTree": "B314",
    "xml_bad_expatreader": "B315",
    "xml_bad_expatbuilder": "B316",
    "xml_bad_sax": "B317",
    "xml_bad_minidom": "B318",
    "xml_bad_pulldom": "B319",
    "ftplib": "B321",
    "unverified_context": "B323",
    "hashlib_insecure_functions": "B324",
    "import_telnetlib": "B401",
    "import_ftplib": "B402",
    "import_pickle": "B403",
    "import_subprocess": "B404",
    "import_xml_etree": "B405",
    "import_xml_sax": "B406",
    "import_xml_expat": "B407",
    "import_xml_minidom": "B408",
    "import_xml_pulldom": "B409",
    "import_xmlrpclib": "B411",
    "import_httpoxy": "B412",
    "import_pycrypto": "B413",
    "import_pyghmi": "B415",
    "request_with_no_cert_validation": "B501",
    "ssl_with_bad_version": "B502",
    "ssl_with_bad_defaults": "B503",
    "ssl_with_no_version": "B504",
    "weak_cryptographic_key": "B505",
    "yaml_load": "B506",
    "ssh_no_host_key_verification": "B507",
    "snmp_insecure_version": "B508",
    "snmp_weak_cryptography": "B509",
    "paramiko_calls": "B601",
    "subprocess_popen_with_shell_equals_true": "B602",
    "subprocess_without_shell_equals_true": "B603",
    "any_other_function_with_shell_equals_true": "B604",
    "start_process_with_a_shell": "B605",
    "start_process_with_no_shell": "B606",
    "start_process_with_partial_path": "B607",
    "hardcoded_sql_expressions": "B608",
    "linux_commands_wildcard_injection": "B609",
    "django_extra_used": "B610",
    "django_rawsql_used": "B611",
    "logging_config_insecure_listen": "B612",
    "trojansource": "B613",
    "pytorch_load": "B614",
    "huggingface_unsafe_download": "B615",
    "jinja2_autoescape_false": "B701",
    "use_of_mako_templates": "B702",
    "django_mark_safe": "B703",
    "markupsafe_markup_xss": "B704",
}

REGENERATE = (
    'python -c "from itertools import groupby; from bandit.core import extension_loader as e; '
    "m = e.MANAGER; ids = sorted(set(m.plugins_by_id) | set(m.blacklist_by_id) | set(m.builtin)); "
    "print(*(chr(34) + ' '.join(g) + chr(34) + ',' for _, g in groupby(ids, key=lambda i: i[:2])), "
    "sep=chr(10)); print(); names = set(m.plugins_by_name) | set(m.blacklist_by_name); "
    "print(*(chr(34) + n + chr(34) + ': ' + chr(34) + m.get_test_id(n) + chr(34) + ',' "
    'for n in sorted(names, key=lambda n: (m.get_test_id(n), n))), sep=chr(10))"'
)

# Each is refused: bandit reads it as a blanket, or reads fewer ids than it names.
REFUSED = (
    "# nosec",
    "# nosec:",
    "#nosec",
    "# nosecurity",
    "# nosecret",
    "# nosec B999",
    "# nosec b602",
    "# nosec B602,B999",
    "# nosec B999,B602",
    "# nosec B602,B603",
    "# nosec subprocess_without_shell_equals_true",
    "# nosec B602 exec_used",
    "# nosec B602 - assert_used is fine",
)

# Each is accepted: it names real ids, and bandit reads exactly those.
ACCEPTED = (
    "# nosec B603",
    "# nosec: B310",
    "#nosec B404 - fixed argv",
    "# nosec B603 B607",
    "# nosec B602, B603",
    "# noqa: S301  # nosec B301",
    # The live form in scripts/run_predig_batched.py. Built from two fragments: written whole,
    # the literal would itself suppress semgrep on this line, because semgrep honours the
    # directive after a space even inside a string, and the live-suppression test fails.
    "# nosec B603  # " + "nosemgrep",
    "# nosec B614 - own precomputed matrix; weights_only=True enforced",
    # pickle is B301's test name, so bandit reads B301 alone from this comment.
    "# nosec B301 - pickle of our own cache",
)

# Comments that are not suppressions at all.
NOT_SUPPRESSIONS = ("# noqa: S310", "# see the nosec rule above", "# B602 is reviewed below")


def bandit_reads(comment: str) -> set[str] | None:
    """The ids bandit's `_parse_nosec_comment` returns for this comment, else None.

    None when the comment is not a suppression. Each word the second regex
    yields is kept if it is a test id, replaced by its id if it is a test name,
    and otherwise dropped, which bandit does with only a logged warning.
    """
    match = NOSEC_COMMENT.search(comment)
    if match is None:
        return None
    read = set()
    for found in NOSEC_COMMENT_TESTS.finditer(match.group("tests") or ""):
        word = found.group(1)
        test_id = word if word in VALID_TEST_IDS else TEST_ID_BY_NAME.get(word)
        if test_id is not None:
            read.add(test_id)
    return read


def untargeted_reason(comment: str) -> str | None:
    """Why bandit would read this comment as other than it says, else None.

    None also when the comment is not a bandit suppression at all.
    """
    read = bandit_reads(comment)
    if read is None:
        return None
    if not read:
        return f"bandit {BANDIT_VERSION} reads no test it knows from it, so it is a blanket"
    written = _written_ids(comment)
    unread = sorted(written - read)
    if unread:
        return f"bandit {BANDIT_VERSION} does not read {', '.join(unread)} from it"
    added = sorted(read - written)
    if added:
        return (
            f"bandit {BANDIT_VERSION} reads {', '.join(added)} from it "
            "through a test name, not a written id"
        )
    return None


def _written_ids(comment: str) -> set[str]:
    match = NOSEC_COMMENT.search(comment)
    return set(WRITTEN_ID.findall(match.group("tests") or "")) if match else set()


def _comments(text: str) -> list[tuple[int, str]]:
    return [
        (tok.start[0], tok.string)
        for tok in tokenize.generate_tokens(io.StringIO(text).readline)
        if tok.type == tokenize.COMMENT
    ]


def _untargeted_nosec(text: str) -> list[tuple[int, str]]:
    found = []
    for line, comment in _comments(text):
        reason = untargeted_reason(comment)
        if reason is not None:
            found.append((line, f"{comment!r}: {reason}"))
    return found


def _scanned_files() -> list[str]:
    if not (ROOT / ".git").exists():
        pytest.skip("not a git work tree, so the tracked file set cannot be read")
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z", "--", *SCANNED_GLOBS],
        capture_output=True,
        check=True,
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p and not p.startswith(EXCLUDED_PREFIXES)]


def _pinned_bandit_manager() -> ModuleType:
    """bandit.core.manager, skipping unless bandit is installed at BANDIT_VERSION.

    Only the comparisons against bandit itself skip. Every other test reads
    VALID_TEST_IDS and TEST_ID_BY_NAME and runs without bandit, as CI's test
    job does.
    """
    bandit = pytest.importorskip("bandit")
    if bandit.__version__ != BANDIT_VERSION:
        pytest.skip(f"bandit {bandit.__version__} is installed, not {BANDIT_VERSION}")
    from bandit.core import manager

    return manager


def test_every_nosec_in_scanned_code_names_only_tests_bandit_reads() -> None:
    files = _scanned_files()
    assert files, "git ls-files returned no Python files, so this test would pass vacuously"
    bad = [
        (path, line, why)
        for path in files
        for line, why in _untargeted_nosec((ROOT / path).read_text(encoding="utf-8"))
    ]
    assert bad == [], (
        "these # nosec comments do not suppress exactly the bandit test IDs they name; "
        "write each ID in upper case, separated by spaces (for example `# nosec B603 B607`), "
        f"or delete the comment if it suppresses nothing: {bad}"
    )


@pytest.mark.parametrize("comment", REFUSED)
def test_each_blanket_or_unread_form_gives_one_finding(comment: str) -> None:
    assert len(_untargeted_nosec(f"x = 1  {comment}\n")) == 1, comment


@pytest.mark.parametrize("comment", ACCEPTED + NOT_SUPPRESSIONS)
def test_each_targeted_form_and_each_plain_comment_gives_none(comment: str) -> None:
    assert _untargeted_nosec(f"x = 1  {comment}\n") == [], comment


def test_a_directive_inside_a_string_literal_is_not_a_comment() -> None:
    assert _untargeted_nosec('x = "# nosec"\n') == []


def test_the_bandit_version_is_the_one_ci_installs() -> None:
    """Never skips, so a bandit bump in the lock fails here until the ids are regenerated."""
    pins = re.findall(r"^bandit==([^\s\\]+)", BANDIT_LOCK.read_text(encoding="utf-8"), re.M)
    assert pins == [BANDIT_VERSION], (
        f"{BANDIT_LOCK.name} pins bandit {pins}, while this test froze {BANDIT_VERSION}. "
        "With the new bandit installed, set BANDIT_VERSION, then replace VALID_TEST_ID_ROWS "
        f"and TEST_ID_BY_NAME with the two blocks printed by: {REGENERATE}"
    )


def test_the_frozen_names_give_every_id_but_the_builtin_one_name() -> None:
    """Never skips, so a dropped or mistyped TEST_ID_BY_NAME row fails without bandit.

    True of bandit 1.9.4, where only the built-in B001 has no test name.
    """
    assert sorted(TEST_ID_BY_NAME.values()) == sorted(VALID_TEST_IDS - {"B001"})


def test_the_copied_regexes_are_bandits_own() -> None:
    manager = _pinned_bandit_manager()
    for ours, theirs in (
        (NOSEC_COMMENT, manager.NOSEC_COMMENT),
        (NOSEC_COMMENT_TESTS, manager.NOSEC_COMMENT_TESTS),
    ):
        assert (ours.pattern, ours.flags) == (theirs.pattern, theirs.flags)


def test_the_frozen_ids_are_bandits_registry() -> None:
    _pinned_bandit_manager()
    from bandit.core import extension_loader

    mgr = extension_loader.MANAGER
    live = set(mgr.plugins_by_id) | set(mgr.blacklist_by_id) | set(mgr.builtin)
    assert live == VALID_TEST_IDS, (
        f"added {sorted(live - VALID_TEST_IDS)}, removed {sorted(VALID_TEST_IDS - live)}; "
        f"replace VALID_TEST_ID_ROWS with the first block printed by: {REGENERATE}"
    )


def test_the_frozen_names_are_bandits_registry() -> None:
    _pinned_bandit_manager()
    from bandit.core import extension_loader

    mgr = extension_loader.MANAGER
    names = set(mgr.plugins_by_name) | set(mgr.blacklist_by_name)
    live = {name: mgr.get_test_id(name) for name in names}
    changed = sorted(
        n for n in live.keys() & TEST_ID_BY_NAME.keys() if live[n] != TEST_ID_BY_NAME[n]
    )
    assert live == TEST_ID_BY_NAME, (
        f"added {sorted(live.keys() - TEST_ID_BY_NAME.keys())}, "
        f"removed {sorted(TEST_ID_BY_NAME.keys() - live.keys())}, changed {changed}; "
        f"replace TEST_ID_BY_NAME with the second block printed by: {REGENERATE}"
    )


def test_the_scanned_globs_are_bandits_default_include() -> None:
    _pinned_bandit_manager()
    from bandit.core import config

    assert list(SCANNED_GLOBS) == config.BanditConfig().get_option("include")


@pytest.mark.parametrize(
    ("comment", "accepted"),
    [(c, False) for c in REFUSED] + [(c, True) for c in ACCEPTED],
)
def test_bandit_itself_agrees_with_each_form(comment: str, accepted: bool) -> None:
    manager = _pinned_bandit_manager()
    got = manager._parse_nosec_comment(comment)
    assert bandit_reads(comment) == got
    written = _written_ids(comment)
    assert (bool(written) and got == written) is accepted


def test_bandit_reads_each_scanned_suppression_as_exactly_the_ids_it_names() -> None:
    manager = _pinned_bandit_manager()
    wrong = []
    for path in _scanned_files():
        for line, comment in _comments((ROOT / path).read_text(encoding="utf-8")):
            if NOSEC_COMMENT.search(comment) is None:
                continue
            got = manager._parse_nosec_comment(comment)
            written = _written_ids(comment)
            if not written or got != written:
                wrong.append((path, line, comment, sorted(got)))
    assert wrong == [], f"bandit suppresses other tests than these comments name: {wrong}"
