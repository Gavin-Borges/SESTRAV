"""Tests for tools/write_sbom.py, which lists the installed packages and their licenses."""

from __future__ import annotations

import json
from email.message import Message
from types import SimpleNamespace

import pytest

from tools import write_sbom
from tools.check_sbom_freshness import parse_artifact


def _dist(name: str, version: str = "1.0", *fields: tuple[str, str]):
    meta = Message()
    meta["Name"] = name
    for key, value in fields:
        meta[key] = value
    return SimpleNamespace(metadata=meta, version=version)


CLASSIFIER = ("Classifier", "License :: OSI Approved :: MIT License")


@pytest.mark.parametrize(("fields", "expected"), [
    ([("License-Expression", "MIT"), CLASSIFIER, ("License", "other")], "MIT"),
    ([CLASSIFIER, ("License", "a whole text")], "MIT License"),
    ([("Classifier", "License :: OSI Approved :: BSD License"),
      ("Classifier", "License :: OSI Approved :: Apache Software License")],
     "Apache Software License; BSD License"),
    ([("Classifier", "License :: OSI Approved"), ("License", "BSD-3-Clause")], "BSD-3-Clause"),
    ([("License", "Apache License\n    Version 2.0, January 2004\n")], "Apache License"),
    ([("Classifier", "Programming Language :: Python :: 3")], "UNKNOWN"),
    ([("License", "UNKNOWN")], "UNKNOWN"),
    ([], "UNKNOWN"),
])
def test_one_license_is_chosen_by_the_documented_rule(fields, expected):
    assert write_sbom.declared_license(_dist("p", "1", *fields).metadata) == expected


def test_versions_are_written_the_way_the_lock_writes_them():
    [row] = write_sbom.rows([_dist("python-dateutil", "2.9.0post0")])
    assert row["Version"] == "2.9.0.post0"
    assert write_sbom.normal_version("not a version") == "not a version"


def test_the_runners_own_tools_are_left_out_and_setuptools_is_not():
    table = write_sbom.rows([_dist("pip"), _dist("wheel"), _dist("setuptools"), _dist("numpy")])
    assert [row["Name"] for row in table] == ["numpy", "setuptools"]


def test_a_second_copy_later_on_the_path_does_not_replace_the_first():
    assert [r["Version"] for r in write_sbom.rows([_dist("a", "2"), _dist("A", "1")])] == ["2"]


def test_both_files_are_read_back_whole_by_the_freshness_gate():
    table = write_sbom.rows([
        _dist("numpy", "2.4.1", CLASSIFIER), _dist("a_b", "1.0rc1", ("License", "X | Y")),
    ])
    want = {"numpy": "2.4.1", "a-b": "1.0rc1"}
    assert parse_artifact(write_sbom.as_json(table), "x.json") == want
    markdown = write_sbom.as_markdown(table)
    assert parse_artifact(markdown, "x.md") == want
    assert len(markdown.splitlines()) == 2 + len(table), "one line per package"


def test_main_writes_both_files_and_never_an_empty_one(tmp_path, monkeypatch):
    args = ["--json", str(tmp_path / "s.json"), "--markdown", str(tmp_path / "l.md")]
    monkeypatch.setattr(write_sbom.metadata, "distributions", lambda: [])
    assert write_sbom.main(args) == 2
    assert not list(tmp_path.iterdir())
    monkeypatch.setattr(write_sbom.metadata, "distributions", lambda: [_dist("numpy", "2")])
    assert write_sbom.main(args) == 0
    assert json.loads((tmp_path / "s.json").read_text(encoding="utf-8")) == [
        {"License": "UNKNOWN", "Name": "numpy", "Version": "2"}
    ]
