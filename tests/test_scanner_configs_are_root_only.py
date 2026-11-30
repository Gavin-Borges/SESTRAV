"""Scanner and pytest configuration is tracked only where CI's gates expect it.

Why this test exists
--------------------
bandit, pytest and ruff each discover configuration files by themselves, so a pull
request can weaken a gate by ADDING a file, without touching a workflow. The
2026-11-29 security audit reproduced each case below (G-01, G-04, G-20, G-11, G-02).
The workflow-side fixes (`bandit --ini`, `pytest -c pytest.ini`) are separate work.
Each discovery rule here was read from the tool, at the version this repository runs:

* bandit 1.9.4, `_get_options_from_ini` in bandit/cli/main.py: with no `--ini`, it
  walks every target with os.walk for files named `.bandit` and loads the one it finds
  (two or more exit 2). The walk does not apply `-x`, so a `.bandit` under tests/
  counts. CI's bandit step passes no `--ini`. bandit reads pyproject.toml only when
  `-c` names it.
* pytest 9.1.1, `locate_config` and `load_config_dict_from_file` in
  _pytest/config/findpaths.py: starting at each argument (tests/ for CI's
  `python -m pytest tests/`) and moving up through its parents, the first directory
  holding a file from PYTEST_CONFIG_NAMES that counts wins, and the names are tried in
  that order. pytest.toml, .pytest.toml, pytest.ini and .pytest.ini always count, even
  when empty; tox.ini counts with a [pytest] section, setup.cfg with [tool:pytest] (a
  bare [pytest] there fails the run) and pyproject.toml with [tool.pytest] or
  [tool.pytest.ini_options]. So tests/pytest.toml, or a root pytest.toml beside
  pytest.ini, replaces pytest.ini. A conftest.py loads from every directory pytest
  collects, and a hook in any of them sees every collected item.
* ruff, "Config file discovery" in docs/configuration.md, the same text at 0.16.1 and
  at 0.17.1 (CI's pin): every file uses its closest pyproject.toml, ruff.toml or
  .ruff.toml, settings are not merged across files, .ruff.toml outranks ruff.toml,
  which outranks pyproject.toml, in one directory, and a pyproject.toml without a
  [tool.ruff] table is skipped. So src/ruff.toml selecting only E9 drops the S rules
  for everything under src/.
* Unscanned trees: the bandit step's `-x` list (matched as a substring of each path by
  `_is_file_included` in bandit/core/manager.py) and .semgrepignore's `tests/` keep
  both blocking SAST layers out of tests/ and build/, so scanned code that imports
  from there runs code neither layer read.
* Parse floor: the bandit job runs on Python 3.11, `requires-python` is `>=3.11`, and
  bandit skips a file it cannot parse and still exits 0.

What `feature_version` catches, and what it does not
----------------------------------------------------
Measured 2026-11-29 on CPython 3.12.14, 3.13.15 and 3.14.7:
`ast.parse(source, feature_version=(3, 11))` rejects PEP 695 type parameters and
`type` statements, PEP 696 type parameter defaults (3.13 and later) and the PEP 758
and PEP 750 forms (3.14). It ACCEPTS every PEP 701 f-string that 3.11 refuses: a
nested string that reuses the enclosing quote, a backslash or a comment inside a
replacement field, and a single-quoted f-string whose replacement field spans lines.
It also accepts a third level of format-spec nesting, which 3.11 refuses as "nested
too deeply". So on 3.12 and later `syntax_newer_than_311` adds a token pass and an
AST pass for exactly those forms. It was checked against the 3.11.15 grammar on 7,690
generated f-string sources that parse on 3.12 (3,470 of them refused by 3.11, 4,220
accepted), and it disagreed with 3.11 on none, on each of the three interpreters. On
3.11 itself `ast.parse` is the 3.11 grammar, so the extra passes are skipped. A form
outside that corpus is unmeasured.

Limits
------
These checks run inside pytest, so they cannot outvote the pytest configuration they
guard: by the discovery rules above, a tests/pytest.toml whose addopts deselect this
module, or a collection hook in a new conftest.py that drops its items, would remove
every check here along with its own evidence. That follows from pytest's source; it
was not run here. What this module catches is such a file added on its own, or a
scanner-only change (bandit, ruff, an import from an unscanned tree, newer syntax)
made without one. The unlanded tests/test_pre_push_guardrail_paths.py makes pre-push
refuse a push that CHANGES pytest's configuration files; this module asserts that no
such file EXISTS in the tracked tree.
"""

from __future__ import annotations

import ast
import io
import posixpath
import subprocess
import sys
import tokenize
import tomllib
import warnings
from collections.abc import Iterable, Mapping
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

HAS_FSTRING_TOKENS = sys.version_info >= (3, 12)
# The token types the PEP 701 tokenizer emits for f-strings; 3.11 has none of them.
FSTRING_START = getattr(tokenize, "FSTRING_START", None)
FSTRING_MIDDLE = getattr(tokenize, "FSTRING_MIDDLE", None)
FSTRING_END = getattr(tokenize, "FSTRING_END", None)


def _parse(source: str, feature_version: tuple[int, int] | None = None) -> ast.Module:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        return ast.parse(source, feature_version=feature_version)


# ---------------------------------------------------------------------------
# bandit (G-01)
# ---------------------------------------------------------------------------

BANDIT_CONFIG_NAME = ".bandit"


def stray_bandit_configs(paths: Iterable[str]) -> list[str]:
    """Tracked files bandit would load as its `.bandit`, at any depth.

    Compared case-insensitively: bandit's fnmatch folds case wherever the filesystem
    does, so a mixed-case name is a config on Windows and macOS.
    """
    return [p for p in paths if posixpath.basename(p).lower() == BANDIT_CONFIG_NAME]


# ---------------------------------------------------------------------------
# pytest (G-04)
# ---------------------------------------------------------------------------

# locate_config's config_names, in the order it tries them in each directory.
PYTEST_CONFIG_NAMES = (
    "pytest.toml",
    ".pytest.toml",
    "pytest.ini",
    ".pytest.ini",
    "pyproject.toml",
    "tox.ini",
    "setup.cfg",
)
ROOT_PYTEST_CONFIG = "pytest.ini"
# At the root these come after pytest.ini, so pytest reads none of them while
# pytest.ini exists. They are still refused a pytest section, so that the suite's
# configuration has one home and deleting pytest.ini cannot hand it to another file.
SECTION_GATED = ("pyproject.toml", "tox.ini", "setup.cfg")


def _carries_pytest_section(name: str, text: str) -> bool:
    """Whether load_config_dict_from_file could take pytest's configuration from it."""
    if name == "pyproject.toml":
        try:
            return "pytest" in tomllib.loads(text).get("tool", {})
        except tomllib.TOMLDecodeError:
            return True  # unreadable: refuse it rather than guess what pytest would do
    # iniconfig is the INI parser pytest itself uses, and pytest requires it. The dev
    # extra declares pytest, not iniconfig, so it is imported here rather than at
    # module scope, which tests/test_dev_extra_runs_the_test_suite.py checks.
    import iniconfig

    try:
        sections = iniconfig.IniConfig(name, data=text).sections
    except iniconfig.ParseError:
        return True
    if name == "setup.cfg":
        return "tool:pytest" in sections or "pytest" in sections
    return "pytest" in sections


def stray_pytest_configs(paths: Iterable[str], contents: Mapping[str, str]) -> list[str]:
    """Tracked files pytest could read its configuration from, besides the root pytest.ini.

    A candidate name below the root is refused whatever it holds: four of the seven
    count even when empty, and none has a reason to exist there.
    """
    stray = []
    for path in paths:
        name = posixpath.basename(path).lower()
        if name not in PYTEST_CONFIG_NAMES or path == ROOT_PYTEST_CONFIG:
            continue
        if path == name and name in SECTION_GATED:
            if not _carries_pytest_section(name, contents[path]):
                continue
        stray.append(path)
    return stray


CONFTEST_ALLOWLIST = {
    "conftest.py": "puts the repository root on sys.path and scrubs inherited GIT_* "
    "variables before anything is collected",
    "tests/conftest.py": "holds the fixtures shared across test modules",
}


def conftest_drift(paths: Iterable[str]) -> tuple[list[str], list[str]]:
    """(tracked conftest.py files off the allowlist, allowlist entries no longer tracked)."""
    found = sorted(p for p in paths if posixpath.basename(p).lower() == "conftest.py")
    unexpected = [p for p in found if p not in CONFTEST_ALLOWLIST]
    return unexpected, sorted(set(CONFTEST_ALLOWLIST) - set(found))


def conftest_hooks(sources: Mapping[str, str]) -> list[tuple[str, str]]:
    """(path, name) of every pytest hook function or pytest_plugins assignment."""
    found = []
    for path, source in sources.items():
        for node in ast.walk(_parse(source)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.startswith("pytest_"):
                    found.append((path, node.name))
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                found += [
                    (path, "pytest_plugins")
                    for t in targets
                    if isinstance(t, ast.Name) and t.id == "pytest_plugins"
                ]
    return found


# ---------------------------------------------------------------------------
# ruff (G-20)
# ---------------------------------------------------------------------------

RUFF_ONLY_CONFIG_NAMES = (".ruff.toml", "ruff.toml")


def _has_ruff_table(text: str) -> bool:
    try:
        return "ruff" in tomllib.loads(text).get("tool", {})
    except tomllib.TOMLDecodeError:
        return True  # unreadable: refuse it rather than guess what ruff would do


def stray_ruff_configs(paths: Iterable[str], contents: Mapping[str, str]) -> list[str]:
    """Tracked files ruff would use as a config, besides the root pyproject.toml.

    A ruff.toml or .ruff.toml is refused at the root too, where it outranks
    pyproject.toml.
    """
    stray = []
    for path in paths:
        name = posixpath.basename(path).lower()
        if name in RUFF_ONLY_CONFIG_NAMES:
            stray.append(path)
        elif name == "pyproject.toml" and path != "pyproject.toml":
            if _has_ruff_table(contents[path]):
                stray.append(path)
    return stray


# ---------------------------------------------------------------------------
# Unscanned trees (G-11)
# ---------------------------------------------------------------------------

# The -x argument of the bandit step in .github/workflows/security.yml, verbatim.
BANDIT_EXCLUDE_ARG = "-x ./tests/,./.ci_test_venv/,./.venv/,./build/"
# Its trees as path prefixes, less tests/, which is the suite itself.
UNSCANNED_TREES = tuple(
    entry[2:] for entry in BANDIT_EXCLUDE_ARG.split(" ", 1)[1].split(",") if entry != "./tests/"
)
# The importable names of the unscanned trees; .venv and .ci_test_venv have none.
UNSCANNED_PACKAGES = ("tests", "build")


def tracked_in_unscanned_trees(paths: Iterable[str]) -> list[str]:
    return [p for p in paths if p.startswith(UNSCANNED_TREES)]


def _dynamic_import_target(node: ast.Call) -> str | None:
    """The module named by a string-literal importlib.import_module or __import__ call."""
    func = node.func
    if isinstance(func, ast.Name):
        name = func.id
    elif isinstance(func, ast.Attribute):
        name = func.attr
    else:
        return None
    if name not in ("import_module", "__import__") or not node.args:
        return None
    first = node.args[0]
    if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
        return None
    target = first.value
    if target.startswith(".") and name == "import_module":
        package = node.args[1] if len(node.args) > 1 else None
        package = next((k.value for k in node.keywords if k.arg == "package"), package)
        if isinstance(package, ast.Constant) and isinstance(package.value, str):
            target = package.value + target
    return target


def imports_of_unscanned_packages(sources: Mapping[str, str]) -> list[tuple[str, int, str]]:
    """(path, line, module) for each import of tests or build from outside tests/.

    Reads Import, absolute ImportFrom, and string-literal importlib.import_module and
    __import__ calls. A module name built at run time, runpy, and loading a file by
    path are not read.
    """
    found = []
    for path, source in sources.items():
        if path.startswith("tests/"):
            continue
        for node in ast.walk(_parse(source)):
            if isinstance(node, ast.Import):
                targets = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                targets = [node.module] if node.level == 0 and node.module else []
            elif isinstance(node, ast.Call):
                target = _dynamic_import_target(node)
                targets = [target] if target else []
            else:
                continue
            found += [
                (path, node.lineno, t) for t in targets if t.split(".")[0] in UNSCANNED_PACKAGES
            ]
    return found


# ---------------------------------------------------------------------------
# Parse floor (G-02)
# ---------------------------------------------------------------------------


def _span(lines: list[str], start: tuple[int, int], end: tuple[int, int]) -> str:
    (r1, c1), (r2, c2) = start, end
    if r1 == r2:
        return lines[r1 - 1][c1:c2]
    return lines[r1 - 1][c1:] + "".join(lines[r1 : r2 - 1]) + lines[r2 - 1][:c2]


def _breaks_311(text: str, quote: str) -> bool:
    """Whether text inside a replacement field is something 3.11's f-strings refuse."""
    if quote in text or "\\" in text:
        return True
    return len(quote) == 1 and ("\n" in text or "\r" in text)


def pep701_fstring_lines(source: str) -> list[int]:
    """First lines of f-strings only the PEP 701 tokenizer accepts (Python 3.12 and later).

    3.11 lexed an f-string as one string literal, then parsed each replacement field
    with three extra refusals. So a field may not hold the enclosing quote (in any
    token, nested f-strings included), a backslash or a comment, and a single-quoted
    f-string may not span lines. Each field token, and the source between two field
    tokens, is checked against the quote of every f-string it sits inside.
    """
    lines: list[str] = []
    buffer = io.StringIO(source)

    def readline() -> str:
        line = buffer.readline()
        lines.append(line)
        return line

    # One entry per open f-string: [quote, first line, end of its last field token].
    open_fstrings: list[list] = []
    flagged: set[int] = set()
    for tok in tokenize.generate_tokens(readline):
        if tok.type == FSTRING_END:
            open_fstrings.pop()
        literal = tok.type == FSTRING_MIDDLE
        if literal and open_fstrings:
            open_fstrings[-1][2] = None
        for entry in open_fstrings[:-1] if literal else open_fstrings:
            quote, first_line, last_end = entry
            if (
                tok.type == tokenize.COMMENT
                or _breaks_311(tok.string, quote)
                or (last_end is not None and _breaks_311(_span(lines, last_end, tok.start), quote))
            ):
                flagged.add(first_line)
            entry[2] = tok.end
        if tok.type == FSTRING_START:
            open_fstrings.append([tok.string.lstrip("rRfFbBuU"), tok.start[0], None])
    return sorted(flagged)


def deep_format_spec_lines(tree: ast.AST) -> list[int]:
    """Lines with a replacement field in a format spec inside a format spec."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FormattedValue) and isinstance(node.format_spec, ast.JoinedStr):
            for inner in node.format_spec.values:
                if (
                    isinstance(inner, ast.FormattedValue)
                    and isinstance(inner.format_spec, ast.JoinedStr)
                    and any(isinstance(v, ast.FormattedValue) for v in inner.format_spec.values)
                ):
                    found.add(node.lineno)
    return sorted(found)


def syntax_newer_than_311(source: str) -> str | None:
    """Why Python 3.11 could not parse `source`, or None if it could."""
    try:
        tree = _parse(source, feature_version=(3, 11))
    except SyntaxError as exc:
        return f"line {exc.lineno}: {exc.msg}"
    if not HAS_FSTRING_TOKENS:
        return None  # on 3.11 the parse above was the 3.11 grammar itself
    lines = sorted(set(pep701_fstring_lines(source)) | set(deep_format_spec_lines(tree)))
    return f"f-strings Python 3.11 refuses, starting on lines {lines}" if lines else None


# ---------------------------------------------------------------------------
# The live tree
# ---------------------------------------------------------------------------


def _decode(data: bytes) -> str:
    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    return data.decode(encoding)


@pytest.fixture(scope="module")
def tracked() -> list[str]:
    if not (ROOT / ".git").exists():
        pytest.skip("not a git work tree, so the tracked file set cannot be read")
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True
    ).stdout
    paths = [p for p in out.decode("utf-8").split("\0") if p]
    assert ROOT_PYTEST_CONFIG in paths, "git ls-files lists no pytest.ini; nothing to anchor on"
    return paths


@pytest.fixture(scope="module")
def python_sources(tracked: list[str]) -> dict[str, str]:
    sources = {p: _decode((ROOT / p).read_bytes()) for p in tracked if p.endswith(".py")}
    assert len(sources) > 100, f"only {len(sources)} tracked .py files; would pass vacuously"
    return sources


@pytest.fixture(scope="module")
def config_contents(tracked: list[str]) -> dict[str, str]:
    return {
        p: (ROOT / p).read_text(encoding="utf-8", errors="replace")
        for p in tracked
        if posixpath.basename(p).lower() in PYTEST_CONFIG_NAMES
    }


def test_the_live_tree_tracks_no_bandit_config(tracked: list[str]) -> None:
    stray = stray_bandit_configs(tracked)
    assert stray == [], f"bandit loads a .bandit found anywhere under its target: {stray}"


def test_the_live_tree_tracks_no_pytest_config_but_the_root_pytest_ini(
    tracked: list[str], config_contents: dict[str, str]
) -> None:
    stray = stray_pytest_configs(tracked, config_contents)
    assert stray == [], f"pytest could read its configuration from these instead: {stray}"


def test_the_live_tree_tracks_conftest_files_only_on_the_allowlist(
    tracked: list[str], python_sources: dict[str, str]
) -> None:
    unexpected, missing = conftest_drift(tracked)
    assert unexpected == [], f"a conftest.py hook sees every collected test: {unexpected}"
    assert missing == [], f"CONFTEST_ALLOWLIST names files no longer tracked: {missing}"
    hooks = conftest_hooks({p: python_sources[p] for p in CONFTEST_ALLOWLIST})
    assert hooks == [], f"an allowlisted conftest.py now defines hooks or plugins: {hooks}"


def test_the_live_tree_tracks_no_ruff_config_but_the_root_pyproject(
    tracked: list[str], config_contents: dict[str, str]
) -> None:
    assert _has_ruff_table(config_contents["pyproject.toml"]), "the root config is gone"
    stray = stray_ruff_configs(tracked, config_contents)
    assert stray == [], f"ruff would lint these subtrees with another config: {stray}"


def test_the_excluded_trees_are_the_bandit_steps_own() -> None:
    workflow = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    assert BANDIT_EXCLUDE_ARG in workflow, "the bandit step's -x list moved; update this test"
    assert UNSCANNED_TREES == (".ci_test_venv/", ".venv/", "build/")


def test_the_live_tree_tracks_nothing_in_an_unscanned_tree(tracked: list[str]) -> None:
    stray = tracked_in_unscanned_trees(tracked)
    assert stray == [], f"bandit's -x list keeps these out of the scan: {stray}"


def test_no_scanned_module_imports_from_an_unscanned_tree(
    python_sources: dict[str, str],
) -> None:
    found = imports_of_unscanned_packages(python_sources)
    assert found == [], f"scanned code imports code no SAST layer reads: {found}"


def test_every_tracked_python_file_parses_as_python_311(python_sources: dict[str, str]) -> None:
    refused = {p: why for p, s in python_sources.items() if (why := syntax_newer_than_311(s))}
    assert refused == {}, f"the 3.11 bandit job would skip these files with rc 0: {refused}"


# ---------------------------------------------------------------------------
# Controls: each check fires on a planted input and passes a clean one
# ---------------------------------------------------------------------------


def test_bandit_check_flags_a_dot_bandit_at_any_depth() -> None:
    planted = [".bandit", "src/sub/deep/.bandit", "tests/.bandit", "build/.BANDIT"]
    assert stray_bandit_configs(["src/a.py", *planted]) == planted


def test_bandit_check_passes_names_that_only_resemble_one() -> None:
    paths = ["src/bandit.py", "docs/.bandit.md", "src/x.bandit", "bandit/.banditrc"]
    assert stray_bandit_configs(paths) == []


ROOT_FILES = {"pytest.ini": "[pytest]\naddopts = -q\n", "pyproject.toml": "[tool.ruff]\n"}


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("tests/pytest.toml", ""),
        ("tests/pytest.ini", "[pytest]\naddopts = --no-cov\n"),
        ("tests/.pytest.toml", ""),
        ("tests/.pytest.ini", ""),
        ("pytest.toml", "[pytest]\naddopts = ['-k', 'not gate']\n"),
        (".pytest.toml", ""),
        (".pytest.ini", ""),
        ("tests/fixtures/tox.ini", "[tox]\n"),
        ("src/setup.cfg", "[metadata]\n"),
        ("tests/pyproject.toml", "[project]\nname = 'x'\n"),
        ("tox.ini", "[pytest]\naddopts = -k 'not gate'\n"),
        ("setup.cfg", "[tool:pytest]\naddopts = -q\n"),
        ("setup.cfg", "[pytest]\n"),
        ("setup.cfg", "not an ini line\n"),
    ],
)
def test_pytest_check_flags_a_planted_config(path: str, text: str) -> None:
    contents = {**ROOT_FILES, path: text}
    assert stray_pytest_configs(list(contents), contents) == [path]


@pytest.mark.parametrize(
    "text",
    [
        "[tool.pytest.ini_options]\naddopts = '-q'\n",
        "[tool.pytest]\naddopts = ['-q']\n",
        "[tool.pytest\n",
    ],
)
def test_pytest_check_flags_a_pytest_table_in_the_root_pyproject(text: str) -> None:
    contents = {**ROOT_FILES, "pyproject.toml": text}
    assert stray_pytest_configs(list(contents), contents) == ["pyproject.toml"]


def test_pytest_check_passes_the_root_pytest_ini_and_section_free_root_files() -> None:
    contents = {
        **ROOT_FILES,
        "tox.ini": "[tox]\nenvlist = py311\n",
        "setup.cfg": "[metadata]\nname = x\n",
        "tests/test_pytest_ini_parsing.py": "",
        "docs/pytest.ini.md": "",
    }
    assert stray_pytest_configs(list(contents), contents) == []


def test_conftest_check_flags_one_off_the_allowlist_and_one_gone_from_it() -> None:
    planted = ["src/conftest.py", "tests/fixtures/conftest.py"]
    assert conftest_drift([*CONFTEST_ALLOWLIST, *planted]) == (planted, [])
    assert conftest_drift(["conftest.py"]) == ([], ["tests/conftest.py"])


def test_conftest_check_passes_exactly_the_allowlist() -> None:
    assert conftest_drift([*CONFTEST_ALLOWLIST, "tests/test_conftest_env.py"]) == ([], [])


def test_conftest_hook_check_flags_hooks_and_plugins_but_not_fixtures() -> None:
    sources = {
        "tests/conftest.py": (
            "import pytest\n"
            "@pytest.fixture\n"
            "def shared():\n"
            "    return 1\n"
            "def pytest_collection_modifyitems(config, items):\n"
            "    items.clear()\n"
            "pytest_plugins = ['x']\n"
        ),
        "conftest.py": "import os\nos.environ.pop('GIT_DIR', None)\n",
    }
    assert conftest_hooks(sources) == [
        ("tests/conftest.py", "pytest_collection_modifyitems"),
        ("tests/conftest.py", "pytest_plugins"),
    ]


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("src/ruff.toml", '[lint]\nselect = ["E9"]\n'),
        ("src/sub/.ruff.toml", ""),
        ("ruff.toml", ""),
        (".ruff.toml", ""),
        ("src/pyproject.toml", '[tool.ruff.lint]\nselect = ["E9"]\n'),
        ("src/pyproject.toml", "[tool.ruff\n"),
    ],
)
def test_ruff_check_flags_a_planted_config(path: str, text: str) -> None:
    contents = {**ROOT_FILES, path: text}
    assert stray_ruff_configs(list(contents), contents) == [path]


def test_ruff_check_passes_the_root_pyproject_and_a_nested_one_without_ruff() -> None:
    contents = {
        **ROOT_FILES,
        "tools/pyproject.toml": "[project]\nname = 'x'\n",
        "src/ruff_helpers.py": "",
    }
    assert stray_ruff_configs(list(contents), contents) == []


def test_unscanned_tree_check_flags_files_tracked_there() -> None:
    planted = ["build/lib/helper.py", ".venv/lib/site.py", ".ci_test_venv/x.py"]
    assert tracked_in_unscanned_trees(["src/a.py", *planted]) == planted


def test_unscanned_tree_check_passes_lookalikes() -> None:
    paths = ["src/build_info.py", "docs/build/index.md", "tests/test_build.py", "venv.md"]
    assert tracked_in_unscanned_trees(paths) == []


@pytest.mark.parametrize(
    ("source", "module"),
    [
        ("from tests.helper import run\n", "tests.helper"),
        ("import tests\n", "tests"),
        ("import build.lib as b\n", "build.lib"),
        ("from build import x\n", "build"),
        ("def f():\n    from tests import x\n", "tests"),
        ("import importlib\nimportlib.import_module('tests.helper')\n", "tests.helper"),
        ("from importlib import import_module\nimport_module('.run', 'tests')\n", "tests.run"),
        ("import importlib\nimportlib.import_module('.x', package='build')\n", "build.x"),
        ("__import__('build')\n", "build"),
    ],
)
def test_import_check_flags_scanned_code_importing_an_unscanned_tree(
    source: str, module: str
) -> None:
    line = source.count("\n")
    assert imports_of_unscanned_packages({"src/mod.py": source}) == [("src/mod.py", line, module)]


def test_import_check_passes_lookalikes_relative_imports_and_the_suite_itself() -> None:
    sources = {
        "src/a.py": "import testsuite\nfrom src.tests_util import x\nfrom .tests import y\n",
        "src/b.py": (
            "import importlib\n"
            "name = 'tests.helper'\n"
            "importlib.import_module(name)\n"
            "importlib.import_module('.helper')\n"
            "import buildtools\n"
        ),
        "tests/test_c.py": "from tests.helper import run\n",
    }
    assert imports_of_unscanned_packages(sources) == []


PEP701_SOURCES = {
    "same_quote_nested": 'x = {"a": 1}\ny = f"{x["a"]}"\n',
    "same_quote_fstring": 'y = f"{f"{1}"}"\n',
    "backslash_in_field": "a = ['x']\ny = f\"{'\\n'.join(a)}\"\n",
    "comment_in_field": 'y = f"""{1 # note\n}"""\n',
    "single_quoted_field_spans_lines": 'y = f"{1 +\n 2}"\n',
    "single_quoted_field_continued": 'y = f"{1 + \\\n 2}"\n',
    "third_format_spec_level": "w = 1\ny = f'{3:{w:{w}}}'\n",
    "same_quote_nested_crlf": 'x = {"a": 1}\r\ny = f"{x["a"]}"\r\n',
}

SYNTAX_CASES = [
    pytest.param("def f[T](x: T) -> T:\n    return x\n", False, id="pep695_def"),
    pytest.param("class C[T]:\n    pass\n", False, id="pep695_class"),
    pytest.param("type Alias = int\n", False, id="pep695_type_statement"),
    pytest.param("def f[T = int](x: T) -> T:\n    return x\n", False, id="pep696_default"),
    *(pytest.param(src, False, id=f"pep701_{name}") for name, src in PEP701_SOURCES.items()),
    pytest.param("x = {'a': 1}\ny = f\"{x['a']}\"\n", True, id="other_quote_nested"),
    pytest.param('x = {"a": 1}\ny = f"""{x["a"]}"""\n', True, id="single_in_triple"),
    pytest.param("w = 5\ny = f'{3:>{w}}'\n", True, id="one_format_spec_level"),
    pytest.param("x = 1\ny = f'{x=}'\n", True, id="debug_specifier"),
    pytest.param("y = f\"{'#'}\"\n", True, id="hash_in_nested_string"),
    pytest.param('y = f"a\\"b{1}"\n', True, id="escaped_quote_in_literal"),
    pytest.param("y = f'a\\\nb{1}'\n", True, id="continued_literal"),
    pytest.param("type = 1\nprint(type)\n", True, id="type_as_a_name"),
    pytest.param("try:\n    pass\nexcept* ValueError:\n    pass\n", True, id="except_star"),
]


@pytest.mark.parametrize(("source", "parses_on_311"), SYNTAX_CASES)
def test_parse_check_matches_the_311_grammar(source: str, parses_on_311: bool) -> None:
    """On 3.11 this checks the labels against the real grammar; on 3.12+, the check."""
    assert (syntax_newer_than_311(source) is None) is parses_on_311


@pytest.mark.skipif(not HAS_FSTRING_TOKENS, reason="these sources parse only on Python 3.12+")
@pytest.mark.parametrize("source", list(PEP701_SOURCES.values()), ids=list(PEP701_SOURCES))
def test_feature_version_alone_accepts_these_so_the_extra_passes_are_needed(source: str) -> None:
    tree = _parse(source, feature_version=(3, 11))  # does not raise: the gap being closed
    assert pep701_fstring_lines(source) or deep_format_spec_lines(tree)
