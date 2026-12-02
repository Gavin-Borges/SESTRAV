r"""The /score allele pattern must admit ASCII digits only.

api/main.py validated the allele with r"^HLA-[AB]\*\d{2}:\d{2}$". Pydantic's pattern
check and Python's re both read \d as any Unicode decimal digit (category Nd), so an
allele such as HLA-A* followed by Arabic-Indic, extended Arabic-Indic, Devanagari,
fullwidth or mathematical bold digits passed validation, in a full run or with one
such digit among ASCII ones. It then reached the MHCflurry presentation predictor
unchanged and was echoed in the response. The pattern now spells the class [0-9].

Every non-ASCII codepoint here is built with chr(), never written as a string
literal: the AST gate in tests/test_encoding_ascii_output.py fails on a non-ASCII
string literal VALUE, whether it is written as a glyph or as an escape. POSTs go
through api_main.app as raw ASGI calls, not fastapi.testclient (tests/test_api_main.py
says why), and the ModelManager singleton is seeded with a fake RF model, a one-row
binding panel and a recording stand-in for the presentation predictor, so nothing
reads model files.
"""

from __future__ import annotations

import asyncio
import json
import re
import unicodedata
from collections.abc import Iterator, MutableMapping
from typing import Any

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

import api.main as api_main
from src.features import BINDING_ALLELE_COLUMNS

PINNED_PATTERN = r"^HLA-[AB]\*[0-9]{2}:[0-9]{2}$"
PANEL_PEPTIDE = "GILGFVFTL"
README_EXAMPLE_ALLELE = "HLA-A*02:01"

# The DIGIT ZERO of five Nd blocks; each block's digits one to nine follow it.
NON_ASCII_DIGIT_ZEROS = {
    "arabic_indic": 0x0660,
    "extended_arabic_indic": 0x06F0,
    "devanagari": 0x0966,
    "fullwidth": 0xFF10,
    "mathematical_bold": 0x1D7CE,
}


def _non_ascii_allele(zero: int, shape: str) -> str:
    """HLA-A*02:01 with every digit, only the 2 ("mixed") or only the final 1
    ("mixed_second") taken from the block at `zero`. The last shape keeps the check
    on the second digit pair from going untested."""
    d0, d1, d2 = chr(zero), chr(zero + 1), chr(zero + 2)
    if shape == "full":
        return "HLA-A*" + d0 + d2 + ":" + d0 + d1
    if shape == "mixed_second":
        return "HLA-A*02:0" + d1
    return "HLA-A*0" + d2 + ":01"


SHAPES = ("full", "mixed", "mixed_second")

NON_ASCII_CASES = [
    pytest.param(zero, shape, id=f"{name}-{shape}")
    for name, zero in NON_ASCII_DIGIT_ZEROS.items()
    for shape in SHAPES
]

# The README's /score example, then the ten alleles of the fixed binding panel,
# spelled from their bind_* column names (bind_A0201 is HLA-A*02:01).
CANONICAL_ALLELES = [README_EXAMPLE_ALLELE] + [
    f"HLA-{col[5]}*{col[6:8]}:{col[8:10]}" for col in BINDING_ALLELE_COLUMNS
]


def _validates(allele: str) -> bool:
    try:
        api_main.PeptideInput.model_validate({"sequence": PANEL_PEPTIDE, "allele": allele})
    except ValidationError as exc:
        assert [err["loc"] for err in exc.errors()] == [("allele",)], exc.errors()
        return False
    return True


def test_the_allele_pattern_is_pinned() -> None:
    assert api_main._ALLELE_PATTERN == PINNED_PATTERN


@pytest.mark.parametrize(("zero", "shape"), NON_ASCII_CASES)
def test_the_fixture_really_is_a_non_ascii_decimal_digit(zero: int, shape: str) -> None:
    """Guards the tests below against passing on an ASCII or non-digit fixture."""
    allele = _non_ascii_allele(zero, shape)
    assert not allele.isascii()
    assert unicodedata.category(chr(zero)) == "Nd"
    assert unicodedata.decimal(chr(zero + 2)) == 2
    assert (
        allele.replace(chr(zero), "0").replace(chr(zero + 1), "1").replace(chr(zero + 2), "2")
        == README_EXAMPLE_ALLELE
    )


@pytest.mark.parametrize(("zero", "shape"), NON_ASCII_CASES)
def test_pydantic_rejects_a_non_ascii_digit(zero: int, shape: str) -> None:
    assert not _validates(_non_ascii_allele(zero, shape))


@pytest.mark.parametrize(("zero", "shape"), NON_ASCII_CASES)
def test_python_re_rejects_a_non_ascii_digit(zero: int, shape: str) -> None:
    assert re.fullmatch(api_main._ALLELE_PATTERN, _non_ascii_allele(zero, shape)) is None


@pytest.mark.parametrize("allele", CANONICAL_ALLELES)
def test_canonical_alleles_are_still_accepted(allele: str) -> None:
    assert _validates(allele)
    assert re.fullmatch(api_main._ALLELE_PATTERN, allele) is not None


@pytest.mark.parametrize(
    "allele",
    CANONICAL_ALLELES
    + [
        _non_ascii_allele(zero, shape)
        for zero in NON_ASCII_DIGIT_ZEROS.values()
        for shape in SHAPES
    ],
)
def test_pydantic_and_python_re_give_the_same_verdict(allele: str) -> None:
    """The guard must not depend on which regex engine evaluates the pattern."""
    assert _validates(allele) == (re.fullmatch(api_main._ALLELE_PATTERN, allele) is not None)


class _RecordingRFModel:
    def __init__(self) -> None:
        self.calls = 0

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        self.calls += 1
        return np.array([[0.2, 0.8]])


class _RecordingPresentationPredictor:
    def __init__(self) -> None:
        self.alleles: list[str] = []

    def predict(
        self, peptides: list[str], alleles: list[str], include_affinity_percentile: bool
    ) -> pd.DataFrame:
        self.alleles.extend(alleles)
        return pd.DataFrame({"presentation_score": [0.5] * len(peptides)})


@pytest.fixture
def seeded_manager(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[_RecordingRFModel, _RecordingPresentationPredictor]]:
    """A loaded fake RF model and a recording predictor; monkeypatch restores both."""
    rf_model = _RecordingRFModel()
    predictor = _RecordingPresentationPredictor()
    manager = api_main._manager
    monkeypatch.setattr(manager, "_loaded", True)
    monkeypatch.setattr(manager, "_load_error", None)
    monkeypatch.setattr(manager, "rf_model", rf_model, raising=False)
    monkeypatch.setattr(
        manager,
        "binding_matrix",
        {PANEL_PEPTIDE: dict.fromkeys(BINDING_ALLELE_COLUMNS, 0.5)},
        raising=False,
    )
    monkeypatch.setattr(manager, "_presentation_predictor", predictor, raising=False)
    monkeypatch.setattr(manager, "_presentation_load_error", None, raising=False)
    monkeypatch.setattr(manager, "_presentation_load_error_type", None, raising=False)
    yield rf_model, predictor


def _asgi_post_score(body: bytes) -> tuple[int, Any]:
    """Sends one POST /score through the real ASGI app; returns (status, parsed JSON)."""
    messages: list[MutableMapping[str, Any]] = []
    delivered = False

    async def _receive() -> MutableMapping[str, Any]:
        nonlocal delivered
        if delivered:
            return {"type": "http.disconnect"}
        delivered = True
        return {"type": "http.request", "body": body, "more_body": False}

    async def _send(message: MutableMapping[str, Any]) -> None:
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/score",
        "raw_path": b"/score",
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"localhost:8000"),
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode("ascii")),
        ],
        "client": ("127.0.0.1", 50000),
        "server": ("localhost", 8000),
    }
    asyncio.run(api_main.app(scope, _receive, _send))
    starts = [m for m in messages if m["type"] == "http.response.start"]
    assert len(starts) == 1, f"expected one response start, got {messages!r}"
    payload = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
    return starts[0]["status"], json.loads(payload)


def _request_body(allele: str, ensure_ascii: bool) -> bytes:
    return json.dumps(
        {"sequence": PANEL_PEPTIDE, "allele": allele}, ensure_ascii=ensure_ascii
    ).encode("utf-8")


def test_a_canonical_allele_reaches_the_scorer_through_the_app(
    seeded_manager: tuple[_RecordingRFModel, _RecordingPresentationPredictor],
) -> None:
    """The control for the test below: the recorders do see a request that validates."""
    rf_model, predictor = seeded_manager
    status, body = _asgi_post_score(_request_body(README_EXAMPLE_ALLELE, ensure_ascii=True))
    assert status == 200, body
    assert body["allele"] == README_EXAMPLE_ALLELE
    assert predictor.alleles == [README_EXAMPLE_ALLELE]
    assert rf_model.calls == 1


@pytest.mark.parametrize("ensure_ascii", [True, False], ids=["json-escaped", "raw-utf8"])
@pytest.mark.parametrize(("zero", "shape"), NON_ASCII_CASES)
def test_a_non_ascii_digit_allele_gets_422_and_never_reaches_the_scorer(
    seeded_manager: tuple[_RecordingRFModel, _RecordingPresentationPredictor],
    zero: int,
    shape: str,
    ensure_ascii: bool,
) -> None:
    rf_model, predictor = seeded_manager
    status, body = _asgi_post_score(_request_body(_non_ascii_allele(zero, shape), ensure_ascii))
    assert status == 422, body
    assert [err["loc"] for err in body["detail"]] == [["body", "allele"]]
    assert predictor.alleles == []
    assert rf_model.calls == 0
