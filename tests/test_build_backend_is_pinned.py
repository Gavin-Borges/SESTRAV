"""The release build runs pyproject.toml's build backend before any approval.

release.yml's `build` job runs `python -m build --no-isolation` on the tagged commit.
tests/test_built_distribution_contents.py builds a wheel with the same backend on every
pull request, but it asserts only that two data files are inside, and it copies `src/`
into its build tree: a wrapper backend kept there (`build-backend = "_x"` with
`backend-path = ["src"]`) still builds a correct-looking wheel and passes. This test
refuses any backend but setuptools' own, and any `backend-path`, in the required
`test (3.13)` check.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def _build_system() -> dict:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["build-system"]


def test_the_build_backend_is_setuptools_own() -> None:
    assert _build_system()["build-backend"] == "setuptools.build_meta"


def test_the_build_system_table_holds_only_the_reviewed_keys() -> None:
    # `backend-path` would load the backend from this repository; any new key is refused.
    assert set(_build_system()) == {"requires", "build-backend"}


def test_the_build_requires_only_setuptools_and_wheel() -> None:
    names = {
        r.split(">")[0].split("=")[0].split("<")[0].strip() for r in _build_system()["requires"]
    }
    assert names == {"setuptools", "wheel"}


def test_no_setup_script_runs_at_build_time() -> None:
    # setuptools.build_meta executes setup.py, and reads setup.cfg, when they exist.
    assert not (PYPROJECT.parent / "setup.py").exists()
    assert not (PYPROJECT.parent / "setup.cfg").exists()
