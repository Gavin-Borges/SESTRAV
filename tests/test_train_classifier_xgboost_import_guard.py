"""`src/train_classifier.py` must import without xgboost installed.

The module is not only the trainer. It also holds the prepare_features_*
builders, planned_artifact_paths and training_provenance_fields, which the
read-only verifiers and the results guards reach without fitting anything, and
22 non-test modules import it. A module-scope `from xgboost import
XGBClassifier` therefore made all of that unreachable wherever the package is
absent: measured on an environment without xgboost, 20 of pytest's 56
collection errors traced to that single line, and pytest reported
"Interrupted: 56 errors during collection" and executed nothing at all, so the
pre-push fast test gate had no way to run clean.

What this file pins is narrow and deliberate:

  - nothing at module scope imports xgboost, checked statically so the
    guarantee holds in an environment that HAS the package (CI) as well as in
    one that does not;
  - the module really does import with xgboost unavailable, checked in a
    subprocess with the import blocked, so the check is independent of whether
    this environment happens to have the package;
  - reaching the training path without the package raises a named, actionable
    error rather than a bare ModuleNotFoundError at import time.

What it does NOT claim is that xgboost is optional to training. It is a
declared core dependency (xgboost>=2.0.0 in pyproject.toml) and the production
model is an RF/XGB ensemble; test_training_path_refuses_by_name_when_absent
below asserts the refusal, not a fallback.

Nor does it claim the collection abort is over. Two xgboost collection errors
of the same class are outside this module's reach and survive: tests/
test_ml_utils.py imports XGBClassifier itself, and tests/
test_compute_mode51_allele_identity_discriminator.py reaches a module-scope
import in scripts/compute_mode51_allele_identity_discriminator.py. The
measured post-guard count is therefore 36, not the 34 that 56 minus all 22
xgboost errors would give, and collection still reports "Interrupted" because
14 torch, 9 fastapi, 5 mhcgnomes, 3 Bio, 2 ahocorasick and 1 mhcflurry error
remain. Clean collection needs those packages present or guarded too; this
file pins only the xgboost share that routed through src/train_classifier.py.

The absence of xgboost is simulated by putting None in sys.modules, which is
the CPython sentinel for "this import is blocked" and makes the import
statement raise ImportError. Nothing here stubs, mocks or reimplements any
XGBoost behaviour: the only fitted-model behaviour this file touches is the
identity of the class object, checked against the real xgboost when installed.
"""

from __future__ import annotations

import ast
import pathlib
import subprocess
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULE_SOURCE = REPO_ROOT / "src" / "train_classifier.py"
ACCESSOR = "_xgb_classifier_cls"


def _module_tree() -> ast.Module:
    return ast.parse(MODULE_SOURCE.read_text(encoding="utf-8"), filename=str(MODULE_SOURCE))


def _xgboost_import_lines(body: list[ast.stmt]) -> list[int]:
    """Line numbers of any `import xgboost` / `from xgboost import ...` in `body`.

    Only the statements handed in, never their children, so passing a module
    body asks exactly "is xgboost imported at module scope".
    """
    lines = []
    for node in body:
        if isinstance(node, ast.Import):
            if any(alias.name.split(".")[0] == "xgboost" for alias in node.names):
                lines.append(node.lineno)
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] == "xgboost":
                lines.append(node.lineno)
    return lines


def test_no_module_scope_xgboost_import() -> None:
    """The defect itself: a top-level xgboost import in this module."""
    found = _xgboost_import_lines(_module_tree().body)
    assert found == [], (
        f"src/train_classifier.py imports xgboost at module scope (line(s) {found}). "
        "That makes the module, and the 22 non-test modules importing it, "
        "unimportable wherever xgboost is absent, and aborts pytest collection "
        f"before any test runs. Import it inside {ACCESSOR}() instead."
    )


def test_the_scan_would_notice_a_module_scope_import() -> None:
    """The scan above is only worth having if it can fail."""
    offending = ast.parse("import os\nfrom xgboost import XGBClassifier\n")
    assert _xgboost_import_lines(offending.body) == [2]
    nested = ast.parse("def f():\n    from xgboost import XGBClassifier\n")
    assert _xgboost_import_lines(nested.body) == []


def test_module_imports_with_xgboost_unavailable() -> None:
    """Import the module in a subprocess with xgboost blocked.

    A subprocess rather than this interpreter because the module is already
    imported by the time this test runs in a full session, and because the
    guarantee being checked is about a FRESH import.
    """
    program = (
        "import sys\n"
        "sys.modules['xgboost'] = None\n"
        "import src.train_classifier as tc\n"
        "assert tc.planned_artifact_paths('d', 31)\n"
        "assert callable(tc.prepare_features_31)\n"
        "print('imported')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", program],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, (
        "importing src.train_classifier with xgboost unavailable failed:\n"
        f"{result.stdout}\n{result.stderr}"
    )
    assert "imported" in result.stdout


def test_training_path_refuses_by_name_when_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reaching the XGBoost path without the package must say so, actionably."""
    from src.train_classifier import _xgb_classifier_cls

    monkeypatch.setitem(sys.modules, "xgboost", None)
    with pytest.raises(ImportError) as excinfo:
        _xgb_classifier_cls()

    message = str(excinfo.value)
    assert "xgboost" in message
    # Actionable, not a bare "No module named 'xgboost'": it has to say what
    # needed it and how to get it.
    assert "xgboost>=2.0.0" in message
    assert "requirements.txt" in message
    assert message != "No module named 'xgboost'"
    # Chained from the real import failure, so the original traceback survives.
    assert isinstance(excinfo.value.__cause__, ImportError)


def test_accessor_returns_the_real_class_when_installed() -> None:
    """Where xgboost IS installed, nothing is substituted for it."""
    xgboost = pytest.importorskip("xgboost")
    from src.train_classifier import _xgb_classifier_cls

    assert _xgb_classifier_cls() is xgboost.XGBClassifier


def test_train_models_reaches_xgboost_only_through_the_accessor() -> None:
    """No bare `XGBClassifier` name survives outside the accessor.

    Guards the repair against being half-reverted: re-adding the module-scope
    import would be caught by test_no_module_scope_xgboost_import, but a fresh
    `from xgboost import XGBClassifier` inside train_models would not be, and it
    would move the refusal back to an unnamed failure deep in a run.
    """
    tree = _module_tree()
    accessor_nodes = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == ACCESSOR
    ]
    assert len(accessor_nodes) == 1, f"expected exactly one {ACCESSOR} definition"
    accessor_lines = {
        child.lineno for child in ast.walk(accessor_nodes[0]) if hasattr(child, "lineno")
    }

    stray = sorted(
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and node.id == "XGBClassifier"
        and node.lineno not in accessor_lines
    )
    assert stray == [], (
        f"XGBClassifier is referenced outside {ACCESSOR}() at line(s) {stray}; "
        f"call {ACCESSOR}() and bind the result instead."
    )

    train_models = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "train_models"
    )
    calls = [
        node.func.id
        for node in ast.walk(train_models)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    ]
    assert calls.count(ACCESSOR) == 1, (
        f"train_models should resolve the class once through {ACCESSOR}(); "
        f"found {calls.count(ACCESSOR)} call(s)."
    )
