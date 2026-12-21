"""Scanner and pytest configuration is tracked only where CI's gates expect it.

Why this test exists
--------------------
bandit, pytest and ruff each discover configuration files by themselves, so a pull
request can weaken a gate by ADDING a file, without touching a workflow. The
2026-11-29 security audit reproduced each case below (G-01, G-04, G-20, G-11, G-02).
The bandit step now passes `--ini /dev/null` (see PINNED_BANDIT_COMMAND); the pytest
side (`pytest -c pytest.ini`) is separate work.
Each discovery rule here was read from the tool, at the version this repository runs:

* bandit 1.9.4, `_get_options_from_ini` in bandit/cli/main.py: with no `--ini`, it
  walks every target with os.walk for files named `.bandit` and loads the one it finds
  (two or more exit 2). The walk does not apply `-x`, so a `.bandit` under tests/
  counts. Given `--ini`, it skips the walk and reads the named file alone. CI's bandit
  step names /dev/null, which holds no [bandit] section, so bandit takes no option from
  any file. Measured 2026-12-03 with bandit 1.9.4 on Windows, an empty file standing in
  for /dev/null: a planted tests/.bandit skipping B307 let the scan exit 0 without
  `--ini` and not with it. The tracked-`.bandit` check below stays as a second layer.
  bandit reads pyproject.toml only when `-c` names it. Its exclusion is
  `-x`/`--exclude`, `action="store"`, on a parser that
  keeps argparse's default `allow_abbrev`, so `--excl`, `-x./src/` and `-llx` all set
  it and the last one given wins. The step's command line is therefore read back out
  of the workflow through a parser declaring bandit's options, and the value bandit
  would use is compared whole - see `bandit_exclusions` - as is every other option on
  that line, since `--exit-zero`, `-s` or `-c` silences the job with `-x` untouched -
  see `bandit_command_differences`. A line counts as running bandit only when `bandit`
  is its command word, the step and its job may carry no key outside a stated set,
  and the workflow may set no `defaults` or `env` - see `bandit_step_guards`, which
  also names what it does not read. No job but the one that runs bandit may carry the
  required check's name, and that one must - see `bandit_context_mismatches`.
* pytest 9.1.1, `locate_config` and `load_config_dict_from_file` in
  _pytest/config/findpaths.py, re-read at 9.2.0, which the locks now pin, where
  `locate_config` calls the per-name loaders in `CONFIG_LOADERS_BY_NAME` instead. The
  rules that follow hold at both, except that 9.2.0 stops the run when a pytest.toml or
  .pytest.toml it reaches has no [pytest] table and a top-level key that is not a table,
  such as an option outside any table. Starting at each argument (tests/ for CI's
  `python -m pytest tests/`) and moving up through its parents, the first directory
  holding a file from PYTEST_CONFIG_NAMES that counts wins, and the names are tried in
  that order. pytest.toml, .pytest.toml, pytest.ini and .pytest.ini always count, even
  when empty; tox.ini counts with a [pytest] section, setup.cfg with [tool:pytest] (a
  bare [pytest] there fails the run) and pyproject.toml with [tool.pytest] or
  [tool.pytest.ini_options]. So tests/pytest.toml, or a root pytest.toml beside
  pytest.ini, replaces pytest.ini. A conftest.py loads from every directory pytest
  collects, and a hook in any of them sees every collected item. pytest takes those
  hooks from the module's ATTRIBUTES, not from its `def` statements: `parse_hookimpl_opts`
  in _pytest/config/__init__.py registers any attribute named `pytest_*` that is a
  routine, so a lambda or an imported name installs one. `pytest_ignore_collect` in
  _pytest/main.py also reads `collect_ignore` and `collect_ignore_glob` out of the
  same namespace, through `Config._getconftest_pathlist`, and either drops files
  from collection outright. So one line in an allowlisted conftest.py can remove
  this module - see `conftest_hooks`.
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
replacement field, a single-quoted f-string whose replacement field spans lines, and a
conversion that is not followed immediately by `:` or `}`. It also accepts a third
level of format-spec nesting, which 3.11 refuses as "nested too deeply". So on 3.12
and later `syntax_newer_than_311` adds a replacement-field pass and an AST pass for
exactly those forms. It was checked against the 3.11.15 grammar on 7,690 generated
f-string sources that parse on 3.12 (3,470 of them refused by 3.11, 4,220 accepted),
and it disagreed with 3.11 on none, on each of the three interpreters. On 3.11 itself
`ast.parse` is the 3.11 grammar, so the extra passes are skipped. A form outside that
corpus is unmeasured.

That corpus was not wide enough. A 2026-11-30 differential run of 1,100 further
sources - every `{expression}` in a table not carried here, crossed with the four quote
styles, plus adjacency and conversion variants built on purpose - found FOUR distinct
forms the pass then used accepted while 3.11.15 refuses them, and they are now in
PEP701_SOURCES: `f'''{'a'''}'''` and its double-quoted twin, where two adjacent string
tokens merge into the closing quote and each token is clean read alone, and `f"{x!r }"`
and a conversion with the `}` on the next line. All four parse under
`feature_version=(3, 11)`, so the AST pass cannot see them either. The pass now reads
each replacement field as one span of source text, which is what catches a merge, and
checks a conversion's own text. Re-measured over those 1,100 sources: 156 disagreements
before, 0 after, identical on 3.13.15 and 3.14.7. On 3.11.15 the extra passes are
skipped, so the check reads 0 both before and after.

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

import argparse
import ast
import io
import posixpath
import re
import subprocess
import sys
import tokenize
import tomllib
import warnings
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any, NoReturn

import pytest
import yaml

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


# The names pytest reads straight out of a conftest module's namespace.
#
# `pytest_*` covers every hook: parse_hookimpl_opts in _pytest/config/__init__.py
# registers ANY attribute of the module whose name has that prefix and which is a
# routine, so `pytest_collection_modifyitems = lambda config, items: items.clear()`,
# `from tests._h import pytest_collection_modifyitems` and `import m as pytest_x` all
# install a hook without a `def`. collect_ignore and collect_ignore_glob are read by
# _pytest/main.py and drop paths from collection outright, which is the same power.
# So a binding under one of these names is reported, not only a `def`;
# `conftest_hooks` lists the statements it reads and what it cannot see.
CONFTEST_COLLECTION_NAMES = ("collect_ignore", "collect_ignore_glob")
# Reported for `from x import *`, which can bring in any of the above unseen.
STAR_IMPORT = "import *"
# Statements that define a name AND run their body in their own namespace.
_DEFINITION = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
_NESTED_SCOPE = (*_DEFINITION, ast.Lambda)


def _reaches_pytest(name: str) -> bool:
    return name.startswith("pytest_") or name in CONFTEST_COLLECTION_NAMES


def _module_scope_nodes(tree: ast.Module) -> list[ast.AST]:
    """Every node of `tree` that executes in the module's own namespace.

    Deliberately not `ast.walk`, which descends into nested `def` and `class` bodies:
    a helper named pytest_x inside another function binds no module attribute, while a
    binding inside a module-level `if`, `try` or `for` does, so the traversal has to
    prune by subtree. `ast.walk` plus `continue` cannot express that - `continue`
    skips the one node and still visits its children. A nested body is pruned; the
    decorators, defaults and annotations around it are kept, because those evaluate
    here and a walrus in one binds here.
    """
    nodes: list[ast.AST] = []
    pending: list[ast.AST] = [tree]
    while pending:
        node = pending.pop()
        nodes.append(node)
        for field, value in ast.iter_fields(node):
            if field == "body" and isinstance(node, _NESTED_SCOPE):
                continue
            for item in value if isinstance(value, list) else [value]:
                if isinstance(item, ast.AST):
                    pending.append(item)
    return nodes


def conftest_hooks(sources: Mapping[str, str]) -> list[tuple[str, str]]:
    """(path, name) of every module-level binding in a conftest that pytest would read.

    pytest reads the resulting ATTRIBUTE, not the statement, so the binding is what
    counts. Read at module level: a `def`, `async def` or `class`; any name in a store
    context, which is an assignment target (plain, annotated, augmented, unpacked or a
    walrus), a `for`, `with ... as` or comprehension target, or a `type` alias; an
    imported name or alias, and `import *`; and a `match` capture (`case pytest_x:`,
    `case [*pytest_x]:`, `case {**pytest_x}:`). Also read
    is a name declared `global` anywhere in the module, since the function or class
    body holding the declaration binds the module's attribute when it runs. Returned
    in path and line order. An `except ... as` name is not read: Python unbinds it
    when the handler ends.

    Not read: an attribute made at run time through the namespace rather than by a
    binding statement - `globals()[...]`, `setattr(sys.modules[__name__], ...)` and the
    like - and a module-level `__getattr__`, which answers for any name pytest asks for.
    pytest 9.1.1 honours all three.
    """
    found: set[tuple[str, int, str]] = set()
    for path, source in sources.items():
        tree = _parse(source)
        # A `global` statement inside a pruned body still binds at module scope.
        declared = [node for node in ast.walk(tree) if isinstance(node, ast.Global)]
        for node in [*_module_scope_nodes(tree), *declared]:
            if isinstance(node, _DEFINITION):
                names = [node.name]
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                names = [node.id]
            elif isinstance(node, ast.Global):
                names = node.names
            elif isinstance(node, (ast.MatchAs, ast.MatchStar)):
                names = [node.name] if node.name else []
            elif isinstance(node, ast.MatchMapping):
                names = [node.rest] if node.rest else []
            elif isinstance(node, ast.Import):
                names = [a.asname or a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [STAR_IMPORT if a.name == "*" else a.asname or a.name for a in node.names]
            else:
                continue
            found |= {
                (path, node.lineno, n) for n in names if n == STAR_IMPORT or _reaches_pytest(n)
            }
    return [(path, name) for path, _, name in sorted(found)]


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

# The value of the -x argument of the bandit step in .github/workflows/security.yml.
BANDIT_EXCLUDE_LIST = "./tests/,./.ci_test_venv/,./.venv/,./build/"
BANDIT_EXCLUDE_ARG = f"-x {BANDIT_EXCLUDE_LIST}"
# The step's `--ini`, which stops bandit loading a `.bandit` it finds under the target.
BANDIT_INI_ARG = "--ini /dev/null"
# That step's whole command line, which `bandit_command_differences` compares option by
# option, -x and --ini included. -x stays last, so a case can widen it by appending.
PINNED_BANDIT_COMMAND = f"bandit -r . -ll {BANDIT_INI_ARG} {BANDIT_EXCLUDE_ARG}"
# Its trees as path prefixes, less tests/, which is the suite itself.
UNSCANNED_TREES = tuple(
    entry[2:] for entry in BANDIT_EXCLUDE_LIST.split(",") if entry != "./tests/"
)
# The importable names of the unscanned trees; .venv and .ci_test_venv have none.
UNSCANNED_PACKAGES = ("tests", "build")

# bandit 1.9.4's options as `main` in bandit/cli/main.py declares them, grouped by how
# many values each takes, plus the -h/--help argparse adds. Option strings and arity
# are all argparse needs to split a command line the way bandit's parser does: to
# expand an abbreviation (`--excl` is --exclude, `--ex` is refused as ambiguous with
# --exit-zero), to read a value attached to a short flag (`-x./src/`) or a run of
# short flags (`-llx ./src/`), and to keep the LAST of several values, since -x is
# action="store". Types, choices and the mutually exclusive groups are left out: each
# can only make bandit refuse a command line, which fails the job, never narrows it.
BANDIT_SWITCHES = (
    ("-h", "--help"),
    ("-r", "--recursive"),
    ("-v", "--verbose"),
    ("-d", "--debug"),
    ("-q", "--quiet", "--silent"),
    ("--ignore-nosec",),
    ("--exit-zero",),
    ("--version",),
)
BANDIT_COUNTERS = (("-l", "--level"), ("-i", "--confidence"))
BANDIT_VALUED = (
    ("-a", "--aggregate"),
    ("-n", "--number"),
    ("-c", "--configfile"),
    ("-p", "--profile"),
    ("-t", "--tests"),
    ("-s", "--skip"),
    ("--severity-level",),
    ("--confidence-level",),
    ("-f", "--format"),
    ("--msg-template",),
    ("-x", "--exclude"),
    ("-b", "--baseline"),
    ("--ini",),
)
BANDIT_OPTIONAL_VALUE = (("-o", "--output"),)  # nargs="?"
# A word the shell hands to bandit unchanged: no quote, escape, expansion, comment,
# glob, brace, redirection or command separator can occur in one.
PLAIN_SHELL_WORD = re.compile(r"[A-Za-z0-9._,/=:+@%-]+")


class _BanditCommandLine(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ValueError(f"bandit would refuse this command line: {message}")


def _bandit_parser() -> argparse.ArgumentParser:
    parser = _BanditCommandLine(prog="bandit", add_help=False)  # -h is a switch above
    parser.add_argument("targets", nargs="*")
    for flags in BANDIT_SWITCHES:
        parser.add_argument(*flags, action="store_true")
    for flags in BANDIT_COUNTERS:
        parser.add_argument(*flags, action="count")
    for flags in BANDIT_VALUED:
        parser.add_argument(*flags)
    for flags in BANDIT_OPTIONAL_VALUE:
        parser.add_argument(*flags, nargs="?")
    return parser


def _run_scripts(node: object) -> Iterator[str]:
    """Every `run:` string in a loaded workflow: the scripts its steps hand to a shell."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "run" and isinstance(value, str):
                yield value
            else:
                yield from _run_scripts(value)
    elif isinstance(node, list):
        for item in node:
            yield from _run_scripts(item)


def bandit_exclusions(workflow: str) -> list[str | None]:
    """The exclusion bandit would use, for each bandit command in `workflow`'s steps.

    The workflow is loaded as YAML, so a `run:` value folded over several lines is one
    command, as GitHub runs it. Each script is then split the way bash splits it: a
    line ending in a backslash joins the next, and words break at spaces and tabs. A
    line whose first word, its command word, is `bandit` is a bandit command, and the
    words after it go through `_bandit_parser`, so the value is the one bandit ends up
    with - the last exclusion given, in any spelling its parser accepts - or None where
    none is given and bandit's built-in default applies.

    Returned so a caller can compare for EQUALITY. A substring test cannot: a WIDENED
    argument such as `-x ./tests/,./build/,./src/,./scripts/` CONTAINS the expected
    `-x ./tests/,./build/`, so `BANDIT_EXCLUDE_ARG in workflow` passes while src/ and
    scripts/ have silently left the scan.

    Fails closed. A bandit line with a word that is not a `PLAIN_SHELL_WORD` (a quote,
    a backslash, `$`, a backtick, `#`, `;`, `&`, `|`, a redirection, a glob or a brace)
    raises ValueError rather than guess what the shell passes on, and so does a command
    line bandit's parser would refuse, and so does a line holding the word `bandit`
    anywhere but first. A bandit run this cannot see - from a script file, from an
    action, or by a path such as `.venv/bin/bandit` - yields no value, which is not the
    pinned one.

    Only the exclusion is returned here. bandit's other options are compared by
    `bandit_command_differences`, the step's and job's `continue-on-error` by
    `bandit_step_failure_policy`, the rest of the step, its job and the workflow, as
    far as any of it is read, by `bandit_step_guards`, and the jobs' names by
    `bandit_context_mismatches`.
    """
    return [args.exclude for args in bandit_commands(workflow)]


def _logical_lines(script: str) -> list[str]:
    """The non-blank lines of one `run:` script as bash reads them, a line ending in a
    backslash joined to the next, each stripped of spaces and tabs."""
    lines = (line.strip(" \t") for line in script.replace("\\\n", "").split("\n"))
    return [line for line in lines if line]


def _bandit_command_lines(script: str) -> Iterator[list[str]]:
    """The words after `bandit` on each line of one `run:` script that runs bandit.

    A line runs bandit when `bandit` is its command word, its first word. A line that
    holds the word anywhere else raises ValueError rather than being skipped or read
    as a run: `echo bandit ...` and `true bandit ...` run no scan, and a word before it
    such as an assignment, `env`, `sudo` or `timeout` can change how, or whether,
    bandit runs. `python -m bandit` and `python3 -m bandit` are refused too, though they do
    run bandit: `-m` puts the working directory first on sys.path, so a `bandit`
    package, or a single `bandit.py` module, added at the root of the checkout would run
    in place of the installed one. Measured 2026-12-01 with bandit 1.9.4 on CPython
    3.11.15, over a planted B307: from a directory holding `bandit/__main__.py`, or one
    holding only `bandit.py`, `python -m bandit -r planted.py -ll` ran that file and
    exited 0, while bandit's entry point, run from a script in another directory as a
    POSIX console script runs, reported B307 and exited 1.
    """
    for line in _logical_lines(script):
        words = re.split(r"[ \t]+", line)
        if "bandit" not in words:
            continue
        if not all(PLAIN_SHELL_WORD.fullmatch(word) for word in words):
            raise ValueError(f"a bandit command line the shell would rewrite: {line!r}")
        if words[0] != "bandit":
            raise ValueError(f"a line naming bandit, not as its command: {line!r}")
        yield words[1:]


def bandit_commands(workflow: str) -> list[argparse.Namespace]:
    """Each bandit command in `workflow`'s steps, parsed as `bandit_exclusions` describes."""
    return [
        _bandit_parser().parse_args(words)
        for script in _run_scripts(yaml.safe_load(workflow))
        for words in _bandit_command_lines(script)
    ]


def bandit_command_differences(workflow: str) -> list[dict[str, tuple[object, object]]]:
    """For each bandit command in `workflow`, the options it sets otherwise than
    PINNED_BANDIT_COMMAND, as {option: (pinned value, workflow value)}.

    An empty dict is the pinned command, in any spelling bandit's parser reads the same
    way (`--recursive`, `-l -l`, `--exclude=`, options in another order). Every value
    the parser produces is compared - the targets, `-r`, the `-l` and `-i` counts, `-x`
    and every other option at its default - because `-x` is not the only way to pass a
    scan that should fail. Measured with bandit 1.9.4 on a planted B307 (MEDIUM
    severity) that the pinned command fails with rc 1: `--exit-zero` (or `--exi`) exits
    0 with the finding still reported; `-s`, `-t`, `-c` (its `skips`, or its
    `exclude_dirs`, which bandit adds to `-x`), `--ini`, `-lll`, a dropped `-r`, a
    narrowed target, and an extra target holding a `.bandit` each exit 0 with nothing
    reported; and `-h` and `--version` exit 0 without scanning. A planted B608 (LOW
    confidence) still fails under `-i` and exits 0 under `-ii`.

    One pair it cannot tell apart: a bare `-o` parses as None, as no `-o` does. bandit
    1.9.4 crashes on it with rc 1, so it fails the job rather than silencing it.
    """
    pinned = vars(_bandit_parser().parse_args(PINNED_BANDIT_COMMAND.split()[1:]))
    names = {
        action.dest: "/".join(action.option_strings) or action.dest
        for action in _bandit_parser()._actions
    }
    return [
        {
            names[dest]: (pinned[dest], value)
            for dest, value in vars(args).items()
            if value != pinned[dest]
        }
        for args in bandit_commands(workflow)
    ]


def _bandit_steps(
    workflow: str,
) -> Iterator[tuple[dict[str, Any], str, dict[str, Any], dict[str, Any]]]:
    """(the loaded workflow, job id, job, step) for each step whose `run:` holds a
    bandit command."""
    loaded = yaml.safe_load(workflow)
    for job_id, job in loaded["jobs"].items():
        for step in job.get("steps", []):
            run = step.get("run")
            if isinstance(run, str) and list(_bandit_command_lines(run)):
                yield loaded, job_id, job, step


# Separate from the command line: the step's and its job's `continue-on-error`, which
# let a failed scan pass. What else around the step is read is in `bandit_step_guards`.
def bandit_step_failure_policy(workflow: str) -> list[tuple[str, object, object]]:
    """For each step whose `run:` holds a bandit command: its job's id, then the job's
    and the step's `continue-on-error`, False where unset.

    A step with `continue-on-error: true` does not fail its job when its command exits
    non-zero (security.yml's advisory steps rely on exactly that), which passes a failed
    scan as `--exit-zero` would, without touching the command line. The job's own key is
    refused too. Compared as values, so an expression such as `${{ always() }}` differs,
    while a value PyYAML loads as equal to false passes, such as `0` and `0.0`, and `no`
    or `off` in lower, title or upper case, which it loads as False. How GitHub reads
    those was not measured.
    """
    return [
        (job_id, job.get("continue-on-error", False), step.get("continue-on-error", False))
        for _, job_id, job, step in _bandit_steps(workflow)
    ]


# The keys `bandit_step_guards` lets the bandit step and its job carry. The step's
# `continue-on-error` and the job's are read by `bandit_step_failure_policy`. The job
# may carry the keys security.yml's bandit job carries, and `permissions`, which only
# scopes the job's token.
BANDIT_STEP_KEYS = ("name", "run", "continue-on-error")
BANDIT_JOB_KEYS = (
    "name",
    "runs-on",
    "timeout-minutes",
    "steps",
    "continue-on-error",
    "permissions",
)
# The workflow keys that reach every job's steps.
WORKFLOW_STEP_KEYS = ("defaults", "env")


def bandit_step_guards(workflow: str) -> list[dict[str, object]]:
    """For each step whose `run:` holds a bandit command, every key of the step or its
    job outside the sets below, and each key in WORKFLOW_STEP_KEYS that the workflow
    sets, as {"step <key>" or "job <key>" or "workflow <key>": value}, plus
    {"run": [its lines]} where the script is more than one line.

    An empty dict is a step that runs its one bandit line, at the root of the checkout,
    under the runner's default shell, with nothing the workflow file adds to its
    environment. That is a stated policy, read by key and not by value, so
    `if: ${{ always() }}` is reported as `if: false` is:

    * The script is the bandit line alone. Under GitHub's default
      `bash --noprofile --norc -eo pipefail {0}`, `set +e` before it and any command
      after it make the step exit 0 when bandit exits 1, and a heredoc prints the line
      without running it. A command after it, with no `set +e`, is harmless under `-e`,
      which stops at bandit's exit 1, and is refused all the same: the rule is one
      line, not a list of bad ones.
    * The step carries no key outside BANDIT_STEP_KEYS. `if` can skip it,
      `working-directory` moves `bandit -r .` off the root, `shell` replaces the program
      that runs the script, and `env` can set BASH_ENV, a file bash runs first.
    * The job carries no key outside BANDIT_JOB_KEYS. `if` and `needs` can skip it,
      `defaults` sets the step's shell and working directory, `env` its environment,
      and `container` where it runs.
    * The workflow sets neither key in WORKFLOW_STEP_KEYS.

    Measured 2026-12-01 with GNU bash 5.3.15 under that argv, with a stand-in `bandit`
    that exits 1: the one-line script exits 1; with `echo done` after it, 1; with
    `set +e` before it and `true` after it, 0; inside a heredoc, 0; with BASH_ENV
    naming a file that defines a function `bandit`, 0.

    The job's `name`, which the required check matches, and the names of the
    workflow's other jobs are read by `bandit_context_mismatches`. Every `run:` value in
    the workflow, the other jobs' and the job's earlier steps' included, is read for the
    word `bandit` (see `_bandit_command_lines`). Apart from that, not read: the
    workflow's triggers, `runs-on`, the other jobs' keys but `name`, and the job's
    earlier steps - what they install as `bandit`, and what they write to $GITHUB_ENV
    or $GITHUB_PATH.
    """
    found: list[dict[str, object]] = []
    for loaded, _, job, step in _bandit_steps(workflow):
        guards: dict[str, object] = {}
        lines = _logical_lines(step["run"])
        if len(lines) != 1:
            guards["run"] = lines
        guards.update({f"step {k}": v for k, v in step.items() if k not in BANDIT_STEP_KEYS})
        guards.update({f"job {k}": v for k, v in job.items() if k not in BANDIT_JOB_KEYS})
        guards.update({f"workflow {k}": loaded[k] for k in WORKFLOW_STEP_KEYS if k in loaded})
        found.append(guards)
    return found


# The context of the required status check the bandit job reports, as
# tools/apply_protection.sh lists it for ruleset 16846770.
BANDIT_REQUIRED_CONTEXT = "Bandit Security Scan"


def bandit_context_mismatches(workflow: str) -> dict[str, object]:
    """Each job in `workflow` that breaks the rule below, as {job id: its `name`, or
    None where unset}.

    The required check is matched by the name its job reports, the job's `name` (see
    the comment in security.yml naming `Bandit Security Scan`), not by what the job
    runs. So a job that runs bandit must be named BANDIT_REQUIRED_CONTEXT exactly, and
    no other job may carry that name, or a name holding `${{`, whose value is not read
    here. An empty dict means every job that runs bandit carries the required check's
    name and no other job carries it or `${{`. Measured 2026-12-01: without this, the
    bandit job renamed and a job running `echo ok` given its name passed every other
    check here.

    Not read: the jobs of other workflow files, which can carry the same name.
    """
    bandit_jobs = {job_id for _, job_id, _, _ in _bandit_steps(workflow)}
    mismatches: dict[str, object] = {}
    for job_id, job in yaml.safe_load(workflow)["jobs"].items():
        name = job.get("name")
        if job_id in bandit_jobs:
            if name != BANDIT_REQUIRED_CONTEXT:
                mismatches[job_id] = name
        elif name == BANDIT_REQUIRED_CONTEXT or "${{" in str(name):
            mismatches[job_id] = name
    return mismatches


def tracked_in_unscanned_trees(paths: Iterable[str]) -> list[str]:
    return [p for p in paths if p.startswith(UNSCANNED_TREES)]


# The dynamic-import functions whose first argument is a module name.
DYNAMIC_IMPORT_NAMES = ("import_module", "__import__")


def _dynamic_import_aliases(tree: ast.AST) -> dict[str, str]:
    """Local name -> the dynamic-import function imported under it.

    `from importlib import import_module as im` makes a bare `im("tests.foo")` a
    dynamic import, which reading the call alone cannot see. Collected over the whole
    module, nested scopes included: a name bound inside a function still calls the
    same function, and over-collecting only widens what this guard flags.
    """
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in DYNAMIC_IMPORT_NAMES:
                    aliases[alias.asname or alias.name] = alias.name
    return aliases


def _dynamic_import_target(node: ast.Call, aliases: Mapping[str, str]) -> str | None:
    """The module named by a string-literal importlib.import_module or __import__ call."""
    func = node.func
    if isinstance(func, ast.Name):
        name = aliases.get(func.id, func.id)
    elif isinstance(func, ast.Attribute):
        name = func.attr
    else:
        return None
    if name not in DYNAMIC_IMPORT_NAMES:
        return None
    # Both functions take the module name as `name`, so a keyword call reaches the
    # same import: importlib.import_module(name="tests.foo") and __import__(name=...).
    first = node.args[0] if node.args else None
    if first is None:
        first = next((k.value for k in node.keywords if k.arg == "name"), None)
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

    Reads Import, absolute ImportFrom, and importlib.import_module and __import__
    calls whose module name is a string literal - through an import alias
    (`import_module as im`) and as the `name=` keyword as well as positionally. A
    module name built at run time, runpy, loading a file by path, and sys.path
    insertion are not read.
    """
    found = []
    for path, source in sources.items():
        if path.startswith("tests/"):
            continue
        tree = _parse(source)
        aliases = _dynamic_import_aliases(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                targets = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                targets = [node.module] if node.level == 0 and node.module else []
            elif isinstance(node, ast.Call):
                target = _dynamic_import_target(node, aliases)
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


def _is_tight_conversion(tokens: list[tokenize.TokenInfo], index: int) -> bool:
    """Whether the `!` at `index` is a conversion 3.11's f-string grammar would accept.

    3.11 required the conversion character and then `:` or `}` with NOTHING between,
    not a space and not a newline: `f"{x!r }"`, `f"{x!r :>5}"` and a `}` on the next
    line are all "f-string: expecting '}'" there and all parse from 3.12 on. `!=` is
    one OP token, so only a real conversion marker reaches here.
    """
    after = tokens[index + 1 : index + 3]
    return (
        len(after) == 2
        and after[0].start == tokens[index].end
        and after[1].start == after[0].end
        and after[1].type == tokenize.OP
        and after[1].string in ("}", ":")
    )


def pep701_fstring_lines(source: str) -> list[int]:
    """First lines of f-strings only the PEP 701 tokenizer accepts (Python 3.12 and later).

    3.11 lexed an f-string as one string literal, then parsed each replacement field
    with four extra refusals. So a field may not hold the enclosing quote (nested
    f-strings included), a backslash or a comment, a single-quoted f-string's field
    may not span lines, and a conversion must be followed immediately by `:` or `}`.

    Each field is checked as ONE span of source text, from just after its `{` to its
    matching `}`, against the quote of every f-string it sits inside. Checking token
    by token instead missed every case where ADJACENT tokens merge into the closing
    quote. In `f'''{'a'''}'''` the field holds the two string tokens `'a'` and `''`:
    neither is a triple quote on its own, and there is no source between them to
    check, while the field text `'a'''` does close the f-string. 3.11 reports
    "unmatched '}'" for it, and 3.12 on accept it.

    Brace depth is tracked so a dict, a slice or a nested format-spec field inside a
    replacement field does not end it early; `{{` and `}}` arrive as FSTRING_MIDDLE
    rather than OP, so an escaped brace cannot move the depth. The literal parts of an
    f-string are never inside a field and so are never checked, which is what keeps a
    quote or a backslash in the literal text from being flagged.
    """
    lines: list[str] = []
    buffer = io.StringIO(source)

    def readline() -> str:
        line = buffer.readline()
        lines.append(line)
        return line

    tokens = list(tokenize.generate_tokens(readline))
    # One frame per open f-string: [quote, first line, brace depth, start of its field].
    open_fstrings: list[list] = []
    flagged: set[int] = set()
    for index, tok in enumerate(tokens):
        if tok.type == FSTRING_START:
            open_fstrings.append([tok.string.lstrip("rRfFbBuU"), tok.start[0], 0, None])
            continue
        if not open_fstrings:
            continue
        if tok.type == FSTRING_END:
            open_fstrings.pop()
            continue
        # A COMMENT token can only be inside a replacement field: a `#` in the literal
        # text is FSTRING_MIDDLE. So this flags the field without reading `#` from the
        # text, which would wrongly flag `f"{'#'}"` - a nested string 3.11 accepts.
        if tok.type == tokenize.COMMENT or (
            tok.type == tokenize.OP
            and tok.string == "!"
            and not _is_tight_conversion(tokens, index)
        ):
            flagged.update(entry[1] for entry in open_fstrings)
        if tok.type != tokenize.OP or tok.string not in ("{", "}"):
            continue
        frame = open_fstrings[-1]
        if tok.string == "{":
            frame[2] += 1
            if frame[2] == 1:
                frame[3] = tok.end
        else:
            frame[2] -= 1
            if frame[2] == 0 and frame[3] is not None:
                field = _span(lines, frame[3], tok.start)
                flagged.update(e[1] for e in open_fstrings if _breaks_311(field, e[0]))
                frame[3] = None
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
    assert bandit_exclusions(workflow) == [BANDIT_EXCLUDE_LIST], (
        "the bandit step's exclusion list changed; update BANDIT_EXCLUDE_LIST. Compared "
        "for EQUALITY on purpose: a widened list CONTAINS the expected one, so a "
        "substring test passes while the added trees leave the scan."
    )
    assert UNSCANNED_TREES == (".ci_test_venv/", ".venv/", "build/")


def test_the_bandit_step_runs_the_pinned_command_whole() -> None:
    workflow = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    differences = bandit_command_differences(workflow)
    assert differences == [{}], (
        f"the bandit step's command line is not {PINNED_BANDIT_COMMAND!r}; per bandit "
        f"command, the options that differ as option: (pinned, workflow): {differences}"
    )


def test_neither_the_bandit_step_nor_its_job_continues_on_error() -> None:
    workflow = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    policy = bandit_step_failure_policy(workflow)
    assert policy == [("bandit", False, False)], (
        "expected one bandit step, in job `bandit`, with continue-on-error unset or false "
        f"on both the job and the step; found (job, job's, step's): {policy}"
    )


def test_nothing_around_the_bandit_step_skips_it_or_rewrites_its_script() -> None:
    workflow = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    guards = bandit_step_guards(workflow)
    assert guards == [{}], (
        "expected one bandit step whose run: is the bandit line alone, carrying no key but "
        "name, run and continue-on-error, in a job and a workflow that set nothing "
        f"`bandit_step_guards` reports; found, per bandit step: {guards}"
    )


def test_only_the_bandit_job_carries_the_required_checks_name() -> None:
    workflow = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    mismatches = bandit_context_mismatches(workflow)
    assert mismatches == {}, (
        f"expected the job that runs bandit to be named {BANDIT_REQUIRED_CONTEXT!r}, the "
        "required check's context, and no other job to carry that name or an expression "
        f"in its name; found, as job id: name: {mismatches}"
    )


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


# Binding shapes pytest honours that a `def`-and-plain-assignment check misses. Each
# was read off pytest 9.1.1: parse_hookimpl_opts takes any routine attribute named
# pytest_*, and _pytest/main.py reads collect_ignore and collect_ignore_glob. The check
# as first written returned [] for 13 of the first 14 (all but async_def_hook). The
# match captures and the `global` forms were added later; the check before them
# returned [] for each, and pytest 9.1.1 ran 0 of 2 tests under a conftest built from
# each one's shape.
HOOK_BINDING_FORMS = {
    "collect_ignore": ("collect_ignore = ['test_a.py']\n", "collect_ignore"),
    "collect_ignore_glob": ("collect_ignore_glob = ['test_*.py']\n", "collect_ignore_glob"),
    "augmented_assignment": ("collect_ignore += ['test_a.py']\n", "collect_ignore"),
    "annotated_assignment": ("collect_ignore: list = ['test_a.py']\n", "collect_ignore"),
    "lambda_hook": (
        "pytest_collection_modifyitems = lambda config, items: items.clear()\n",
        "pytest_collection_modifyitems",
    ),
    "imported_hook": (
        "from tests._h import pytest_collection_modifyitems\n",
        "pytest_collection_modifyitems",
    ),
    "import_aliased_to_a_hook_name": ("import tests._h as pytest_plugins\n", "pytest_plugins"),
    "star_import": ("from tests._h import *\n", STAR_IMPORT),
    "tuple_unpacking": ("pytest_plugins, _ = ['x'], 1\n", "pytest_plugins"),
    "walrus": ("print(pytest_plugins := ['x'])\n", "pytest_plugins"),
    "bound_inside_a_module_level_if": (
        "import os\nif os.environ.get('CI'):\n    collect_ignore = ['test_a.py']\n",
        "collect_ignore",
    ),
    "bound_inside_a_module_level_try": (
        "try:\n    import x\nexcept ImportError:\n    collect_ignore_glob = ['*']\n",
        "collect_ignore_glob",
    ),
    "bound_by_a_module_level_for": (
        "for collect_ignore in [['a']]:\n    pass\n",
        "collect_ignore",
    ),
    "async_def_hook": (
        "async def pytest_collection_modifyitems(config, items):\n    items.clear()\n",
        "pytest_collection_modifyitems",
    ),
    # A capture pattern binds in the enclosing scope, which here is the module's.
    "match_capture": (
        "match _clear:\n    case pytest_collection_modifyitems:\n        pass\n",
        "pytest_collection_modifyitems",
    ),
    "match_capture_with_a_pattern": (
        "match ['test_a.py']:\n    case list() as collect_ignore:\n        pass\n",
        "collect_ignore",
    ),
    "match_star": (
        "match ['test_*.py']:\n    case [*collect_ignore_glob]:\n        pass\n",
        "collect_ignore_glob",
    ),
    "match_mapping_rest": (
        "match {'test_*.py': 1}:\n    case {**collect_ignore_glob}:\n        pass\n",
        "collect_ignore_glob",
    ),
    # The assignment sits in a pruned body; the declaration is what reaches the module.
    "global_in_a_called_function": (
        "def _f():\n"
        "    global pytest_collection_modifyitems\n"
        "    pytest_collection_modifyitems = _clear\n"
        "_f()\n",
        "pytest_collection_modifyitems",
    ),
    "global_in_a_class_body": (
        "class _C:\n    global collect_ignore_glob\n    collect_ignore_glob = ['test_*.py']\n",
        "collect_ignore_glob",
    ),
}


@pytest.mark.parametrize(
    ("source", "name"), list(HOOK_BINDING_FORMS.values()), ids=list(HOOK_BINDING_FORMS)
)
def test_conftest_hook_check_flags_every_binding_shape_pytest_reads(
    source: str, name: str
) -> None:
    assert conftest_hooks({"tests/conftest.py": source}) == [("tests/conftest.py", name)]


@pytest.mark.parametrize(
    "source",
    [
        # A nested def binds nothing pytest can see, which is why the traversal prunes
        # a function body rather than walking every node.
        "def outer():\n    def pytest_collection_modifyitems(config, items):\n        pass\n",
        "class C:\n    def pytest_collection_modifyitems(self, config, items):\n        pass\n",
        "class C:\n    collect_ignore = ['test_a.py']\n",
        "def f(items=None):\n    collect_ignore = ['a']\n    return collect_ignore\n",
        # A capture inside a function binds a local; a `global` of another name is inert.
        "def f(h):\n    match h:\n        case pytest_collection_modifyitems:\n            pass\n",
        "def f():\n    global other\n    other = 1\n",
        # Names that only resemble one.
        "pytest = 1\npytestmark = []\ncollect_ignored = ['a']\nignore_collect = ['a']\n",
        "import pytest\nfrom pathlib import Path\n",
        "@pytest.fixture\ndef shared():\n    return 1\n",
    ],
)
def test_conftest_hook_check_passes_bindings_pytest_cannot_reach(source: str) -> None:
    assert conftest_hooks({"tests/conftest.py": source}) == []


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


BANDIT_STEP = f"        run: {PINNED_BANDIT_COMMAND}\n"


def test_bandit_exclusion_check_reads_a_widened_list_as_different() -> None:
    assert bandit_exclusions(BANDIT_STEP) == [BANDIT_EXCLUDE_LIST]
    widened = BANDIT_STEP.rstrip("\n") + ",./src/,./scripts/\n"
    # The substring test this replaced, kept as the demonstration: it PASSES on a list
    # that has dropped src/ and scripts/ from the scan.
    assert BANDIT_EXCLUDE_ARG in widened
    assert bandit_exclusions(widened) == [f"{BANDIT_EXCLUDE_LIST},./src/,./scripts/"]
    assert bandit_exclusions(widened) != [BANDIT_EXCLUDE_LIST]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("        run: bandit -r . --exclude=./build/\n", ["./build/"]),
        ("        run: bandit -r . --exclude ./build/\n", ["./build/"]),
        # -x is action="store", so bandit keeps the last one given.
        ("        run: bandit -r . -x ./build/ -x ./dist/\n", ["./dist/"]),
        # A narrowed list is a different value too, in the other direction.
        ("        run: bandit -r . -ll -x ./tests/\n", ["./tests/"]),
        # No exclusion at all: bandit's built-in default, still not the pinned value.
        ("        run: bandit -r . -ll\n", [None]),
        # Not bandit, so not bandit's exclusions.
        ("        run: ruff check . -x ./build/\n", []),
        # The job key and a YAML comment, which name bandit without running it.
        ("  bandit:\n", []),
        ("        # the `bandit` job declares -x ./src/\n", []),
        # No bandit flag merely starts with -x: argparse reads -xyz as -x yz.
        ("        run: bandit -r . -xyz\n", ["yz"]),
    ],
)
def test_bandit_exclusion_check_reads_only_a_bandit_command_line(
    line: str, expected: list[str | None]
) -> None:
    assert bandit_exclusions(line) == expected


# Spellings bandit's parser accepts after the pinned -x. For each, bandit 1.9.4's own
# parser on CPython 3.11.15 ends up excluding ./src/ alone, while the regex reader this
# replaced returned the pinned value alone, so the equality passed.
@pytest.mark.parametrize(
    "workflow",
    [
        pytest.param(f"run: {PINNED_BANDIT_COMMAND} --excl ./src/\n", id="abbreviated_flag"),
        pytest.param(f"run: {PINNED_BANDIT_COMMAND} --exc=./src/\n", id="abbreviated_flag_eq"),
        pytest.param(f"run: {PINNED_BANDIT_COMMAND} -x./src/\n", id="attached_value"),
        pytest.param(f"run: {PINNED_BANDIT_COMMAND} -llx ./src/\n", id="combined_short_flags"),
        pytest.param(f"run: {PINNED_BANDIT_COMMAND} -rx./src/\n", id="combined_and_attached"),
        # YAML folds these into one line before the shell sees them, and bash joins a
        # line that ends in a backslash to the next.
        pytest.param(f"run: {PINNED_BANDIT_COMMAND}\n  --excl ./src/\n", id="plain_scalar"),
        pytest.param(f"run: >\n  {PINNED_BANDIT_COMMAND}\n  --excl ./src/\n", id="folded"),
        pytest.param(
            f"run: |\n  {PINNED_BANDIT_COMMAND} \\\n    --excl ./src/\n", id="continued_line"
        ),
    ],
)
def test_bandit_exclusion_check_reads_the_value_bandit_would_use(workflow: str) -> None:
    assert bandit_exclusions(workflow) == ["./src/"]


# A command line whose words the shell would change before bandit sees them, or that
# bandit's parser refuses, raises rather than being read as the pinned value. The
# regex reader returned the pinned value alone for each.
SHELL_REWRITES = "the shell would rewrite"
BANDIT_REFUSES = "bandit would refuse"


@pytest.mark.parametrize(
    ("workflow", "reason"),
    [
        pytest.param(
            f'run: {PINNED_BANDIT_COMMAND} "--excl" ./src/\n', SHELL_REWRITES, id="quoted_flag"
        ),
        # bash splits an unquoted variable into words, so with SKIPS set to
        # `B101 --excl ./src/` bandit receives `-s B101 --excl ./src/`. Read as words
        # the parser would take `$SKIPS` as -s's value and keep the pinned -x.
        pytest.param(
            f"run: {PINNED_BANDIT_COMMAND} -s $SKIPS\n", SHELL_REWRITES, id="shell_variable"
        ),
        pytest.param(f"run: {PINNED_BANDIT_COMMAND} || true\n", SHELL_REWRITES, id="or_true"),
        # bandit itself exits 2 here: `--ex` could be --exclude or --exit-zero.
        pytest.param(
            f"run: {PINNED_BANDIT_COMMAND} --ex ./src/\n", BANDIT_REFUSES, id="ambiguous_prefix"
        ),
    ],
)
def test_bandit_exclusion_check_refuses_a_command_line_it_cannot_read(
    workflow: str, reason: str
) -> None:
    with pytest.raises(ValueError, match=reason):
        bandit_exclusions(workflow)


# Command lines that keep the pinned -x, so `bandit_exclusions` returns the pinned value
# and the -x check alone passes them, each with the one option the whole comparison
# names. What bandit 1.9.4 does with each is in `bandit_command_differences`.
@pytest.mark.parametrize(
    ("command", "option"),
    [
        pytest.param(f"{PINNED_BANDIT_COMMAND} --exit-zero", "--exit-zero", id="exit_zero"),
        pytest.param(f"{PINNED_BANDIT_COMMAND} --exi", "--exit-zero", id="exit_zero_abbrev"),
        pytest.param(f"{PINNED_BANDIT_COMMAND} -s B602", "-s/--skip", id="skip"),
        pytest.param(f"{PINNED_BANDIT_COMMAND} -t B101", "-t/--tests", id="tests"),
        pytest.param(f"{PINNED_BANDIT_COMMAND} -c b.yaml", "-c/--configfile", id="configfile"),
        # --ini is action="store": a later --ini replaces /dev/null.
        pytest.param(f"{PINNED_BANDIT_COMMAND} --ini x.ini", "--ini", id="ini"),
        pytest.param(f"{PINNED_BANDIT_COMMAND} --in x.ini", "--ini", id="ini_abbrev"),
        # The step as it stood before --ini /dev/null: bandit loads a planted .bandit.
        pytest.param(f"bandit -r . -ll {BANDIT_EXCLUDE_ARG}", "--ini", id="dropped_ini"),
        pytest.param(
            f"bandit -r . other -ll {BANDIT_INI_ARG} {BANDIT_EXCLUDE_ARG}",
            "targets",
            id="extra_target",
        ),
        pytest.param(
            f"bandit -r src -ll {BANDIT_INI_ARG} {BANDIT_EXCLUDE_ARG}",
            "targets",
            id="narrowed_target",
        ),
        pytest.param(
            f"bandit . -ll {BANDIT_INI_ARG} {BANDIT_EXCLUDE_ARG}", "-r/--recursive", id="dropped_r"
        ),
        pytest.param(
            f"bandit -r . -lll {BANDIT_INI_ARG} {BANDIT_EXCLUDE_ARG}", "-l/--level", id="extra_l"
        ),
        pytest.param(
            f"bandit -r . -l {BANDIT_INI_ARG} {BANDIT_EXCLUDE_ARG}", "-l/--level", id="dropped_l"
        ),
        pytest.param(f"{PINNED_BANDIT_COMMAND} -i", "-i/--confidence", id="confidence"),
        pytest.param(f"{PINNED_BANDIT_COMMAND} -ii", "-i/--confidence", id="confidence_twice"),
        pytest.param(f"{PINNED_BANDIT_COMMAND} --version", "--version", id="version"),
        pytest.param(f"{PINNED_BANDIT_COMMAND} -h", "-h/--help", id="help"),
    ],
)
def test_bandit_command_check_names_an_option_the_exclusion_check_misses(
    command: str, option: str
) -> None:
    workflow = f"run: {command}\n"
    assert bandit_exclusions(workflow) == [BANDIT_EXCLUDE_LIST]
    assert [list(found) for found in bandit_command_differences(workflow)] == [[option]]


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(PINNED_BANDIT_COMMAND, id="pinned"),
        pytest.param(
            f"bandit --recursive . --level --level --ini=/dev/null --exclude={BANDIT_EXCLUDE_LIST}",
            id="long_spellings",
        ),
        pytest.param(f"bandit -r . -l -l {BANDIT_INI_ARG} {BANDIT_EXCLUDE_ARG}", id="split_level"),
        pytest.param(f"bandit {BANDIT_EXCLUDE_ARG} {BANDIT_INI_ARG} -ll -r .", id="reordered"),
        # -x is action="store": the last one given is the one bandit uses.
        pytest.param(
            f"bandit -r . -ll {BANDIT_INI_ARG} -x ./src/ {BANDIT_EXCLUDE_ARG}", id="overridden_x"
        ),
        # So is --ini.
        pytest.param(
            f"bandit -r . -ll --ini x.ini {BANDIT_INI_ARG} {BANDIT_EXCLUDE_ARG}",
            id="overridden_ini",
        ),
    ],
)
def test_bandit_command_check_reads_equivalent_spellings_as_the_pinned_command(
    command: str,
) -> None:
    assert bandit_command_differences(f"run: {command}\n") == [{}]


def test_bandit_command_check_names_a_changed_exclusion_with_both_values() -> None:
    widened = f"run: {PINNED_BANDIT_COMMAND},./src/\n"
    assert bandit_command_differences(widened) == [
        {"-x/--exclude": (BANDIT_EXCLUDE_LIST, f"{BANDIT_EXCLUDE_LIST},./src/")}
    ]


def _bandit_job(job_extra: str = "", step_extra: str = "") -> str:
    return (
        "jobs:\n"
        "  bandit:\n"
        f"{job_extra}"
        "    steps:\n"
        "      - name: Run Bandit\n"
        f"{step_extra}"
        f"        run: {PINNED_BANDIT_COMMAND}\n"
    )


# The command line is the pinned one in every case; only continue-on-error moves.
@pytest.mark.parametrize(
    ("workflow", "expected"),
    [
        pytest.param(_bandit_job(), [("bandit", False, False)], id="unset"),
        pytest.param(
            _bandit_job(step_extra="        continue-on-error: false\n"),
            [("bandit", False, False)],
            id="step_false",
        ),
        pytest.param(
            _bandit_job(step_extra="        continue-on-error: true\n"),
            [("bandit", False, True)],
            id="step_true",
        ),
        pytest.param(
            _bandit_job(job_extra="    continue-on-error: true\n"),
            [("bandit", True, False)],
            id="job_true",
        ),
        pytest.param(
            _bandit_job(step_extra="        continue-on-error: ${{ always() }}\n"),
            [("bandit", False, "${{ always() }}")],
            id="step_expression",
        ),
    ],
)
def test_bandit_failure_policy_check_reads_continue_on_error_on_step_and_job(
    workflow: str, expected: list[tuple[str, object, object]]
) -> None:
    assert bandit_exclusions(workflow) == [BANDIT_EXCLUDE_LIST]
    assert bandit_command_differences(workflow) == [{}]
    assert bandit_step_failure_policy(workflow) == expected


# Plants on a copy of the live security.yml. Each anchor is a line, or two, of its
# bandit job, and must occur in the file exactly once.
BANDIT_RUN_LINE = f"        run: {PINNED_BANDIT_COMMAND}\n"
BANDIT_STEP_NAME = "      - name: Run Bandit\n"
BANDIT_JOB_HEADER = "  bandit:\n    name: Bandit Security Scan\n"
WORKFLOW_JOBS = "\njobs:\n"
NOT_THE_COMMAND = "not as its command"


def _planted(anchor: str, replacement: str) -> str:
    live = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    assert live.count(anchor) == 1, f"plant anchor not found once in security.yml: {anchor!r}"
    return live.replace(anchor, replacement)


# The bandit step's line with a word before `bandit`. Until 2026-12-01 every live check
# passed each of these, reading the words after `bandit` wherever it stood, while
# `echo` and `true` run no scan at all. Why the rest are refused is in
# `_bandit_command_lines`.
NOT_A_BANDIT_RUN = [
    pytest.param(f"echo {PINNED_BANDIT_COMMAND}", id="echo"),
    pytest.param(f"true {PINNED_BANDIT_COMMAND}", id="true"),
    pytest.param(f"python -m {PINNED_BANDIT_COMMAND}", id="python_m"),
    pytest.param(f"python3 -m {PINNED_BANDIT_COMMAND}", id="python3_m"),
    pytest.param(f"PYTHONPATH=. {PINNED_BANDIT_COMMAND}", id="assignment_prefix"),
]


@pytest.mark.parametrize("line", NOT_A_BANDIT_RUN)
def test_bandit_checks_refuse_a_line_naming_bandit_but_not_as_its_command(line: str) -> None:
    workflow = _planted(BANDIT_RUN_LINE, f"        run: {line}\n")
    for check in (bandit_exclusions, bandit_command_differences, bandit_step_failure_policy):
        with pytest.raises(ValueError, match=NOT_THE_COMMAND):
            check(workflow)
    for check in (bandit_step_guards, bandit_context_mismatches):
        with pytest.raises(ValueError, match=NOT_THE_COMMAND):
            check(workflow)


# Plants that keep the pinned command line, and continue-on-error unset, so every
# check before `bandit_step_guards` passes them. Until 2026-12-01 every live check
# passed each of these. All but `line_after` can skip the scan, move it off the root,
# run the script under another program or environment, or exit 0 over a failed scan;
# `line_after` cannot under the default `bash -e`, and is refused because the rule is
# the bandit line alone (see `bandit_step_guards`).
STEP_GUARD_PLANTS = [
    pytest.param(
        BANDIT_STEP_NAME,
        f"{BANDIT_STEP_NAME}        if: false\n",
        {"step if": False},
        id="step_if",
    ),
    pytest.param(
        BANDIT_JOB_HEADER,
        f"{BANDIT_JOB_HEADER}    if: false\n",
        {"job if": False},
        id="job_if",
    ),
    pytest.param(
        BANDIT_STEP_NAME,
        f"{BANDIT_STEP_NAME}        working-directory: tests\n",
        {"step working-directory": "tests"},
        id="step_working_directory",
    ),
    # GitHub's custom-shell form: a command, then {0} where the script's path goes.
    pytest.param(
        BANDIT_STEP_NAME,
        f"{BANDIT_STEP_NAME}        shell: true {{0}}\n",
        {"step shell": "true {0}"},
        id="step_shell",
    ),
    pytest.param(
        BANDIT_STEP_NAME,
        f"{BANDIT_STEP_NAME}        env:\n          BASH_ENV: ./x.sh\n",
        {"step env": {"BASH_ENV": "./x.sh"}},
        id="step_env",
    ),
    pytest.param(
        BANDIT_JOB_HEADER,
        f"{BANDIT_JOB_HEADER}    defaults:\n      run:\n        working-directory: tests\n",
        {"job defaults": {"run": {"working-directory": "tests"}}},
        id="job_defaults",
    ),
    pytest.param(
        WORKFLOW_JOBS,
        f"\ndefaults:\n  run:\n    working-directory: tests\n{WORKFLOW_JOBS}",
        {"workflow defaults": {"run": {"working-directory": "tests"}}},
        id="workflow_defaults",
    ),
    pytest.param(
        WORKFLOW_JOBS,
        f"\nenv:\n  BASH_ENV: ./x.sh\n{WORKFLOW_JOBS}",
        {"workflow env": {"BASH_ENV": "./x.sh"}},
        id="workflow_env",
    ),
    pytest.param(
        BANDIT_RUN_LINE,
        f"        run: |\n          set +e\n          {PINNED_BANDIT_COMMAND}\n          true\n",
        {"run": ["set +e", PINNED_BANDIT_COMMAND, "true"]},
        id="set_plus_e",
    ),
    pytest.param(
        BANDIT_RUN_LINE,
        f"        run: |\n          {PINNED_BANDIT_COMMAND}\n          echo done\n",
        {"run": [PINNED_BANDIT_COMMAND, "echo done"]},
        id="line_after",
    ),
    # bash reads the bandit line as text for `cat` to print, and never runs it.
    pytest.param(
        BANDIT_RUN_LINE,
        f"        run: |\n          cat <<EOF\n          {PINNED_BANDIT_COMMAND}\n          EOF\n",
        {"run": ["cat <<EOF", PINNED_BANDIT_COMMAND, "EOF"]},
        id="heredoc",
    ),
]


@pytest.mark.parametrize(("anchor", "replacement", "expected"), STEP_GUARD_PLANTS)
def test_bandit_step_guard_check_names_what_the_other_checks_pass(
    anchor: str, replacement: str, expected: dict[str, object]
) -> None:
    workflow = _planted(anchor, replacement)
    assert bandit_exclusions(workflow) == [BANDIT_EXCLUDE_LIST]
    assert bandit_command_differences(workflow) == [{}]
    assert bandit_step_failure_policy(workflow) == [("bandit", False, False)]
    assert bandit_step_guards(workflow) == [expected]


# The required check is matched by a job's name, not by what the job runs. Until
# 2026-12-01 every live check passed each of these: the bandit job renamed, a job
# that scans nothing given the context as its name, both at once (the case the
# 2026-12-01 outside review planted), and that job named by an expression.
BANDIT_JOB_RENAMED = "  bandit:\n    name: Bandit (informational)\n"
CONTEXT_EXPRESSION = "${{ 'Bandit Security Scan' }}"


def _decoy_job(name: str) -> str:
    return (
        f"{WORKFLOW_JOBS}  bandit-decoy:\n    name: {name}\n    runs-on: ubuntu-latest\n"
        "    steps:\n      - run: echo ok\n"
    )


CONTEXT_PLANTS = [
    pytest.param(
        [
            (BANDIT_JOB_HEADER, BANDIT_JOB_RENAMED),
            (WORKFLOW_JOBS, _decoy_job(BANDIT_REQUIRED_CONTEXT)),
        ],
        {"bandit-decoy": BANDIT_REQUIRED_CONTEXT, "bandit": "Bandit (informational)"},
        id="renamed_and_decoy",
    ),
    pytest.param(
        [(BANDIT_JOB_HEADER, BANDIT_JOB_RENAMED)],
        {"bandit": "Bandit (informational)"},
        id="renamed",
    ),
    pytest.param(
        [(WORKFLOW_JOBS, _decoy_job(BANDIT_REQUIRED_CONTEXT))],
        {"bandit-decoy": BANDIT_REQUIRED_CONTEXT},
        id="decoy",
    ),
    pytest.param(
        [(WORKFLOW_JOBS, _decoy_job(CONTEXT_EXPRESSION))],
        {"bandit-decoy": CONTEXT_EXPRESSION},
        id="decoy_named_by_expression",
    ),
]


@pytest.mark.parametrize(("plants", "expected"), CONTEXT_PLANTS)
def test_bandit_context_check_names_what_the_other_checks_pass(
    plants: list[tuple[str, str]], expected: dict[str, object]
) -> None:
    workflow = (ROOT / ".github" / "workflows" / "security.yml").read_text(encoding="utf-8")
    for anchor, replacement in plants:
        assert workflow.count(anchor) == 1, f"plant anchor not found once: {anchor!r}"
        workflow = workflow.replace(anchor, replacement)
    assert bandit_exclusions(workflow) == [BANDIT_EXCLUDE_LIST]
    assert bandit_command_differences(workflow) == [{}]
    assert bandit_step_failure_policy(workflow) == [("bandit", False, False)]
    assert bandit_step_guards(workflow) == [{}]
    assert bandit_context_mismatches(workflow) == expected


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
        # Through an import alias: the call alone says only that `im` was called, so
        # the module's ImportFrom statements are read first. Returned [] before
        # 2026-11-30.
        ("from importlib import import_module as im\nim('tests.foo')\n", "tests.foo"),
        (
            "from importlib import import_module as _im\n_im('.run', 'tests')\n",
            "tests.run",
        ),
        # As the `name=` keyword, which both functions accept.
        ("import importlib\nimportlib.import_module(name='tests.foo')\n", "tests.foo"),
        ("__import__(name='tests')\n", "tests"),
        (
            "import importlib\nimportlib.import_module(name='.x', package='build')\n",
            "build.x",
        ),
        (
            "from importlib import import_module as im\nim(name='build.lib')\n",
            "build.lib",
        ),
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
        "src/c.py": (
            # A `name=` keyword whose value is not a literal, and a keyword that is
            # not the module name at all.
            "import importlib\n"
            "target = 'tests.helper'\n"
            "importlib.import_module(name=target)\n"
            "__import__(name=target)\n"
            "__import__('os', fromlist=['tests'])\n"
            # An alias of something else entirely, called with an unscanned name.
            "from json import loads as im\n"
            "im('tests.helper')\n"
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
    # The four forms a 2026-11-30 differential fuzz found the TOKEN-BY-TOKEN check
    # missing. The first two merge two adjacent string tokens into the closing quote,
    # so each token and the empty source between them is clean while the field text is
    # not; 3.11 reports "unmatched '}'". The last two put a space and a newline between
    # the conversion and the `}`, which 3.11 refuses with "f-string: expecting '}'".
    "adjacent_tokens_merge_into_triple_dq": 'y = f"""{"a"""}"""\n',
    "adjacent_tokens_merge_into_triple_sq": "y = f'''{'a'''}'''\n",
    "conversion_then_space": 'x = 1\ny = f"{x!r }"\n',
    "conversion_then_newline": 'x = 1\ny = f"""{x!r\n}"""\n',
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
    # Forms 3.11 ACCEPTS that sit one character from the four refusals added above, so
    # the conversion rule and the whole-field span cannot be widened without failing
    # one of them. Each was confirmed against CPython 3.11.15 on 2026-11-30.
    pytest.param("x = 1\ny = f'{x!r}'\n", True, id="conversion_then_brace"),
    pytest.param("x = 1\ny = f'{x!r:>5}'\n", True, id="conversion_then_spec"),
    pytest.param("x = 1\ny = f'{x !r}'\n", True, id="space_before_conversion"),
    pytest.param('y = f"{1 != 2}"\n', True, id="not_equal_is_not_a_conversion"),
    pytest.param("w = 1\nx = 1\ny = f'{x:>{w!r}}'\n", True, id="conversion_in_a_nested_spec"),
    pytest.param('x = 1\ny = f"""{x:>\n5}"""\n', True, id="triple_quoted_spec_spans_lines"),
    pytest.param("y = f\"{ {'a': 1}['a'] }\"\n", True, id="dict_literal_inside_a_field"),
    pytest.param("x = 1\ny = f'{x:\"}'\n", True, id="other_quote_in_the_spec"),
    pytest.param("y = f\"{'a' 'b'}\"\n", True, id="adjacent_tokens_that_do_not_merge"),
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
