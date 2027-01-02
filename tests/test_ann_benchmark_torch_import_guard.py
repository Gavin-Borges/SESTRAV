"""`src/ann_benchmark.py` must import without torch installed.

The module is not only the ANN trainer. It is also the home of
`planned_ann_artifact_paths`, `_ann_model_stem` and `_guard_output_dir`, which
the artifact-overwrite guards and their tests reach without fitting anything,
and `src/bias_skew_finalization.py` imports `train_ann` from it at module
scope. A module-scope `import torch` therefore made all of that unreachable
wherever the package is absent, and because pytest aborts the whole session on
a collection error, nothing in the suite ran.

Measured on 2027-01-01 in an environment without torch (xgboost present):
before, pytest reported "Interrupted: 41 errors during collection", two of
which traced to that single import, both arriving through
`src/bias_skew_finalization.py`. After, the same command reports 39, and the
two modules that could not be collected at all
(tests/test_bias_skew_finalization_results_guard.py and
tests/test_bias_skew_gate_status.py) collect 25 and 4 tests respectively.

What this file pins is narrow and deliberate:

  - nothing at module scope imports torch, checked statically so the guarantee
    holds in an environment that HAS the package (CI) as well as in one that
    does not;
  - nothing at module scope imports a first-party module that itself needs
    torch either. Deferring the direct `import torch` alone was not enough:
    `src.model` (the MLP, its CV loop and its device selection) imports torch
    at module scope, and this module imported seven names from it, one of them
    `N_FOLDS` as a parameter default evaluated at function-definition time;
  - the module really does import with torch unavailable, checked in a
    subprocess with the import blocked, so the check does not depend on
    whether this environment happens to have the package;
  - the overwrite guard still fires without torch, so the non-training surface
    is reachable and not merely importable;
  - reaching the training path without the package raises a named, actionable
    error rather than a bare ModuleNotFoundError at import time, and no import
    handler in the module swallows the failure into a None or a stub.

What it does NOT claim is that torch is optional to training. It is a declared
core dependency (torch>=2.13.0,!=2.14.* in pyproject.toml, pinned to 2.13.0 in
requirements.txt) and every network this module fits is a PyTorch MLP;
test_torch_accessor_refuses_by_name_when_absent and
test_model_accessor_refuses_by_name_when_absent below assert the refusal, not
a fallback. The standard they hold it to is the one
`src.features.get_esm_cls_token` already sets for this repository: a missing
dependency must not be papered over with a value the code did not really
compute.

Nor does it claim the collection abort is over. The 39 errors that remain are
outside this module's reach: 12 torch, 9 fastapi, 5 hypothesis, 5 mhcgnomes,
3 Bio, 2 ahocorasick, 2 pulp and 1 mhcflurry, each a module-scope import of a
package that environment does not install. The torch dozen stops at module-
scope torch imports elsewhere: 2 in `src/model.py` reached through
`src/ablation_study.py`, 1 each in `src/train_gnn.py`,
`src/verify/sestrav_evaluator.py` and `scripts/precompute_esm2_embeddings.py`,
and 7 in test modules that import torch themselves. All are untouched here:
none of them routes through this module. Clean collection needs those packages
present or guarded too; this file pins only the share that routed through
`src/ann_benchmark.py`.

The absence of a package is simulated two ways, for a measured reason. Putting
None in sys.modules is the CPython sentinel for "this import is blocked" and is
enough for a single guarded import statement, so the two accessor tests use it.
It is NOT enough for a whole module import, because third-party code probes
sys.modules for torch by name: measured 2027-01-01, importing src.ann_benchmark
with sys.modules['torch'] = None died inside scipy's array-api helper, which
does `sys.modules[modname]` expecting KeyError for an absent package and then
`getattr(mod, "Tensor")`, so None turned into "AttributeError: 'NoneType'
object has no attribute 'Tensor'" instead of a clean absence. A sys.meta_path
finder that raises ModuleNotFoundError is what being uninstalled actually looks
like, leaving no sys.modules key at all, so the two subprocess tests use that
and assert the block is live before they import anything.

Nothing here stubs, mocks or reimplements any torch behaviour: the only
behaviour this file touches is the identity of the module objects, checked
against the real torch when installed.
"""

from __future__ import annotations

import ast
import inspect
import pathlib
import subprocess
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULE_SOURCE = REPO_ROOT / "src" / "ann_benchmark.py"
TORCH_ACCESSOR = "_torch_module"
MODEL_ACCESSOR = "_model_module"

# Every name this module used to bind from src.model at module scope. Each one
# dragged torch in through src.model, N_FOLDS even before any call, as the
# literal default of run_architecture_search's n_folds parameter.
MODEL_SYMBOLS = (
    "set_seeds",
    "get_device",
    "compute_pos_weight",
    "run_cv",
    "train_final_model",
    "ARCH_CONFIGS",
    "N_FOLDS",
)


def _module_tree() -> ast.Module:
    return ast.parse(MODULE_SOURCE.read_text(encoding="utf-8"), filename=str(MODULE_SOURCE))


def _covers(imported: str, target: str) -> bool:
    """Whether importing `imported` also imports `target`."""
    return imported == target or imported.startswith(target + ".")


def _import_lines(body: list[ast.stmt], target: str) -> list[int]:
    """Line numbers of any import of `target` among the statements in `body`.

    Only the statements handed in, never their children, so passing a module
    body asks exactly "is `target` imported at module scope". `from src import
    model` is counted as well as `from src.model import ...`, since the two
    execute the same module.
    """
    lines = []
    for node in body:
        if isinstance(node, ast.Import):
            if any(_covers(alias.name, target) for alias in node.names):
                lines.append(node.lineno)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if _covers(module, target) or any(
                _covers(f"{module}.{alias.name}", target) for alias in node.names
            ):
                lines.append(node.lineno)
    return lines


def _handles_import_error(handler: ast.ExceptHandler) -> bool:
    caught = handler.type
    names = caught.elts if isinstance(caught, ast.Tuple) else [caught]
    return any(
        isinstance(node, ast.Name) and node.id in ("ImportError", "ModuleNotFoundError")
        for node in names
    )


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    matches = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    ]
    assert len(matches) == 1, f"expected exactly one {name} definition, found {len(matches)}"
    return matches[0]


# Prepended to every subprocess program below. A meta_path finder that raises
# ModuleNotFoundError is what an uninstalled package actually looks like: no
# sys.modules key, so third-party code that probes sys.modules by name sees a
# clean absence. See the module docstring for the measured failure that putting
# None there produced instead. The already-imported purge matters only in an
# environment that HAS the packages, where something earlier in the interpreter
# start-up could have pulled one in.
BLOCK_PREAMBLE = """
import sys


class _Blocked:
    def __init__(self, names):
        self.names = set(names)

    def find_spec(self, fullname, path=None, target=None):
        root = fullname.split('.')[0]
        if root in self.names:
            raise ModuleNotFoundError('No module named ' + repr(root), name=root)
        return None


_BLOCK = {'torch', 'xgboost'}
for _cached in [n for n in list(sys.modules) if n.split('.')[0] in _BLOCK]:
    del sys.modules[_cached]
sys.meta_path.insert(0, _Blocked(_BLOCK))

for _name in sorted(_BLOCK):
    try:
        __import__(_name)
    except ModuleNotFoundError:
        pass
    else:
        raise AssertionError('the block is not live: ' + _name + ' still imported')
"""


def _run_blocked(program: str) -> subprocess.CompletedProcess[str]:
    """Run `program` in a fresh interpreter with torch and xgboost blocked."""
    program = BLOCK_PREAMBLE + program
    return subprocess.run(
        [sys.executable, "-c", program],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_no_module_scope_torch_import() -> None:
    """The defect itself: a top-level torch import in this module."""
    found = _import_lines(_module_tree().body, "torch")
    assert found == [], (
        f"src/ann_benchmark.py imports torch at module scope (line(s) {found}). "
        "That makes the module, and src/bias_skew_finalization.py with it, "
        "unimportable wherever torch is absent, and aborts pytest collection "
        f"before any test runs. Import it inside {TORCH_ACCESSOR}() instead."
    )


def test_no_module_scope_import_of_a_torch_bearing_module() -> None:
    """Deferring the direct import is not enough if src.model is still pulled in.

    src.model imports torch at module scope, so a module-scope import of it
    here reintroduces exactly the defect above by one extra hop. The same goes
    for src.train_classifier, which imports xgboost at module scope: importing
    it here traded one absent heavy dependency for another.
    """
    body = _module_tree().body
    offenders = {
        name: lines
        for name in ("src.model", "src.train_classifier")
        if (lines := _import_lines(body, name))
    }
    assert offenders == {}, (
        "src/ann_benchmark.py imports a module that carries a heavy dependency "
        f"of its own at module scope: {offenders}. Reach it through "
        f"{MODEL_ACCESSOR}(), or import it inside the function that uses it."
    )


def test_the_scan_would_notice_a_module_scope_import() -> None:
    """The scan above is only worth having if it can fail."""
    offending = ast.parse("import os\nimport torch\nimport torch.nn as nn\n")
    assert _import_lines(offending.body, "torch") == [2, 3]
    nested = ast.parse("def f():\n    import torch\n")
    assert _import_lines(nested.body, "torch") == []
    from_form = ast.parse("from src.model import run_cv\n")
    assert _import_lines(from_form.body, "src.model") == [1]
    package_form = ast.parse("from src import model\n")
    assert _import_lines(package_form.body, "src.model") == [1]
    unrelated = ast.parse("from src.features import compute_features\n")
    assert _import_lines(unrelated.body, "src.model") == []


def test_module_imports_with_torch_unavailable() -> None:
    """Import the module in a subprocess with torch blocked.

    A subprocess rather than this interpreter because the module is already
    imported by the time this test runs in a full session, and because the
    guarantee being checked is about a FRESH import. xgboost is blocked as
    well: src/train_classifier.py imports it at module scope, so leaving it
    available would let this pass while the module was still unimportable on a
    machine with neither package. The preamble proves the block is live before
    this program imports anything, so the test cannot pass vacuously in an
    environment that does have the packages.
    """
    program = (
        "import src.ann_benchmark as ab\n"
        "assert ab.planned_ann_artifact_paths('d', 30)\n"
        "assert ab._ann_model_stem(21) == 'ann_21feature_legacy'\n"
        "assert callable(ab._guard_output_dir)\n"
        "assert callable(ab.train_ann)\n"
        "print('imported')\n"
    )
    result = _run_blocked(program)
    assert result.returncode == 0, (
        "importing src.ann_benchmark with torch unavailable failed:\n"
        f"{result.stdout}\n{result.stderr}"
    )
    assert "imported" in result.stdout


def test_overwrite_guard_still_fires_with_torch_unavailable() -> None:
    """Importable is not the point; the non-training surface has to WORK.

    tests/test_ann_benchmark_guard.py covers the guard, but every test in it
    sits behind a torch importorskip, so all of them skip in exactly the
    environment this repair is for. This one goes through the real entry point
    with torch blocked and pins the refusal that protects a published
    checkpoint.
    """
    program = (
        "import os\n"
        "import tempfile\n"
        "from src.ann_benchmark import train_ann\n"
        "model_dir = tempfile.mkdtemp()\n"
        "checkpoint = os.path.join(model_dir, 'ann_21feature_legacy.pt')\n"
        "with open(checkpoint, 'wb') as handle:\n"
        "    handle.write(b'published')\n"
        "try:\n"
        "    train_ann(\n"
        "        os.path.join(model_dir, 'does_not_exist.csv'),\n"
        "        model_dir=model_dir,\n"
        "        feature_mode=21,\n"
        "    )\n"
        "except FileExistsError as exc:\n"
        "    assert 'Refusing to overwrite' in str(exc), str(exc)\n"
        "    with open(checkpoint, 'rb') as handle:\n"
        "        assert handle.read() == b'published'\n"
        "    print('guard fired')\n"
        "else:\n"
        "    raise AssertionError('train_ann did not refuse to clobber the checkpoint')\n"
    )
    result = _run_blocked(program)
    assert result.returncode == 0, (
        "the overwrite guard did not fire with torch unavailable:\n"
        f"{result.stdout}\n{result.stderr}"
    )
    assert "guard fired" in result.stdout


def test_torch_accessor_refuses_by_name_when_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reaching the serialization path without torch must say so, actionably."""
    from src.ann_benchmark import _torch_module

    monkeypatch.setitem(sys.modules, "torch", None)
    with pytest.raises(ImportError) as excinfo:
        _torch_module()

    message = str(excinfo.value)
    assert "torch" in message
    # Actionable, not a bare "No module named 'torch'": it has to say what
    # needed it and how to get it.
    assert "torch>=2.13.0,!=2.14.*" in message
    assert "requirements.txt" in message
    assert "Refusing to continue" in message
    assert message != "No module named 'torch'"
    # Chained from the real import failure, so the original traceback survives.
    assert isinstance(excinfo.value.__cause__, ImportError)


def test_model_accessor_refuses_by_name_when_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Same contract for the hop through src.model, which is where CV lives."""
    from src.ann_benchmark import _model_module

    # Dropped from the cache as well as blocked: in an environment that HAS
    # torch, src.model is already imported and a cached module would be handed
    # back without re-running its own import of torch.
    monkeypatch.delitem(sys.modules, "src.model", raising=False)
    monkeypatch.setitem(sys.modules, "torch", None)
    with pytest.raises(ImportError) as excinfo:
        _model_module()

    message = str(excinfo.value)
    assert "src.model" in message
    assert "torch>=2.13.0,!=2.14.*" in message
    assert "requirements.txt" in message
    assert "Refusing to continue" in message
    assert isinstance(excinfo.value.__cause__, ImportError)


def test_no_import_handler_swallows_the_failure() -> None:
    """A blocked import must become an error, never a None or a stub.

    This is the standard src.features.get_esm_cls_token sets: refusing to
    substitute something the code did not compute, because a fabricated value
    is indistinguishable downstream from a real one. A handler that returned
    None here would make every later torch call die as an AttributeError with
    no trace of the real cause.
    """
    handlers = [
        node
        for node in ast.walk(_module_tree())
        if isinstance(node, ast.ExceptHandler) and _handles_import_error(node)
    ]
    assert handlers, "expected src/ann_benchmark.py to guard its deferred imports"
    for handler in handlers:
        assert any(isinstance(node, ast.Raise) for node in ast.walk(handler)), (
            "an ImportError handler in src/ann_benchmark.py does not re-raise. "
            "A missing heavy dependency has to surface as a named, actionable "
            "error, not as a silent None or a fabricated value."
        )


def test_accessors_return_the_real_modules_when_installed() -> None:
    """Where torch IS installed, nothing is substituted for it."""
    torch = pytest.importorskip("torch")
    import src.model as model

    from src.ann_benchmark import _model_module, _torch_module

    assert _torch_module() is torch
    assert _model_module() is model


def test_torch_is_reached_only_through_the_accessors() -> None:
    """No bare torch or src.model name survives outside the accessors.

    Guards the repair against being half-reverted: re-adding a module-scope
    import would be caught above, but a fresh `import torch` inside train_ann
    would not be, and it would move the refusal back to an unnamed failure
    deep in a run.
    """
    tree = _module_tree()
    torch_accessor = _function(tree, TORCH_ACCESSOR)
    model_accessor = _function(tree, MODEL_ACCESSOR)
    torch_lines = {
        child.lineno for child in ast.walk(torch_accessor) if hasattr(child, "lineno")
    }
    model_lines = {
        child.lineno for child in ast.walk(model_accessor) if hasattr(child, "lineno")
    }

    stray_torch = sorted(
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and node.id == "torch" and node.lineno not in torch_lines
    )
    assert stray_torch == [], (
        f"torch is referenced outside {TORCH_ACCESSOR}() at line(s) {stray_torch}; "
        f"call {TORCH_ACCESSOR}() and bind the result instead."
    )

    stray_model = sorted(
        (node.id, node.lineno)
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and node.id in MODEL_SYMBOLS
        and node.lineno not in model_lines
    )
    assert stray_model == [], (
        "these src.model symbols are used as bare names rather than through "
        f"{MODEL_ACCESSOR}(): {stray_model}. A bare name means something "
        "rebound them at module scope, which is the defect."
    )

    train_ann = _function(tree, "train_ann")
    calls = [
        node.func.id
        for node in ast.walk(train_ann)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    ]
    assert calls.count(MODEL_ACCESSOR) == 1, (
        f"train_ann should resolve src.model once through {MODEL_ACCESSOR}(); "
        f"found {calls.count(MODEL_ACCESSOR)} call(s)."
    )
    assert calls.count(TORCH_ACCESSOR) == 1, (
        f"train_ann should resolve torch once through {TORCH_ACCESSOR}(); "
        f"found {calls.count(TORCH_ACCESSOR)} call(s)."
    )


def test_n_folds_default_still_resolves_to_the_model_default() -> None:
    """Moving N_FOLDS out of the signature must not have dropped it.

    N_FOLDS was the literal default of run_architecture_search's n_folds
    parameter. A parameter default is evaluated when the function is defined,
    which is why it forced src.model, and through it torch, on every import of
    this module. The default is None now, and the same N_FOLDS has to be what
    an omitted n_folds still resolves to.
    """
    from src.ann_benchmark import run_architecture_search

    default = inspect.signature(run_architecture_search).parameters["n_folds"].default
    assert default is None, (
        "n_folds' default is evaluated at import time; it must not name a "
        f"src.model symbol. Found {default!r}."
    )

    search = _function(_module_tree(), "run_architecture_search")
    resolved = [
        node.attr
        for node in ast.walk(search)
        if isinstance(node, ast.Attribute) and node.attr == "N_FOLDS"
    ]
    assert resolved == ["N_FOLDS"], (
        "run_architecture_search no longer resolves N_FOLDS from src.model, so "
        "an omitted n_folds silently means something else than it used to."
    )
