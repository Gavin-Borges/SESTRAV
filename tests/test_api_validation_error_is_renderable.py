"""POST /score answers a 4xx, not 500, to a rejected value its response cannot carry.

FastAPI's default handler for a failed request validation copies the rejected value
into the response body. Python's JSON parser accepts values that body cannot be
encoded with: a lone surrogate escape has no UTF-8 form, NaN and Infinity are refused
by the response's allow_nan=False, and a deeply nested array exhausts the recursion
limit. Each raised inside the handler, so a malformed request was answered 500 with a
traceback in the server log. api/main.py now leaves the rejected value out.

Requests are raw ASGI calls through api_main.app, for the reason
tests/test_api_readiness.py gives: what is asserted is the status a client sees, and
fastapi.testclient needs an httpx package CI's hash-pinned lockfiles do not carry.
No model is loaded: validation runs before the handler does.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import MutableMapping
from typing import Any

import pytest

import api.main as api_main

_NESTED = b"[" * 7000 + b"]" * 7000

UNRENDERABLE = {
    "lone-surrogate": (b'{"sequence": "\\ud800", "allele": "HLA-A*02:01"}', {422}),
    "nan": (b'{"sequence": NaN, "allele": "HLA-A*02:01"}', {422}),
    "infinity": (b'{"sequence": "GILGFVFTL", "allele": -Infinity}', {422}),
    # Python 3.13's JSON parser reads this depth, so validation answers 422. Python
    # 3.11's refuses it, and FastAPI answers 400 before validation. Either is right.
    "nested-body": (_NESTED, {400, 422}),
    "nested-field": (b'{"sequence": ' + _NESTED + b', "allele": "HLA-A*02:01"}', {400, 422}),
}


def _post_score(body: bytes) -> tuple[int, bytes]:
    """Sends one POST /score through the real ASGI app; returns (status, body)."""
    messages: list[MutableMapping[str, Any]] = []

    async def _receive() -> dict[str, Any]:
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
            (b"host", b"localhost"),
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode("ascii")),
        ],
        "client": ("127.0.0.1", 1),
        "server": ("127.0.0.1", 8000),
    }
    try:
        asyncio.run(api_main.app(scope, _receive, _send))
    except Exception:
        # Starlette sends the 500 and then re-raises for the server to log. The
        # status it sent is what the client saw, so report that and not the raise.
        assert messages, "the app raised before it sent any response"
    status = next(m["status"] for m in messages if m["type"] == "http.response.start")
    sent = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
    return status, sent


@pytest.mark.parametrize(("body", "allowed"), UNRENDERABLE.values(), ids=UNRENDERABLE.keys())
def test_a_value_the_response_cannot_encode_is_a_4xx(body: bytes, allowed: set[int]) -> None:
    assert len(body) <= api_main._MAX_REQUEST_BODY_BYTES, "the size cap would answer first"
    status, sent = _post_score(body)
    assert status in allowed, sent
    assert json.loads(sent)["detail"], "the refusal must still say what was wrong"


def test_a_422_names_the_field_and_rule_but_not_the_value() -> None:
    status, sent = _post_score(b'{"sequence": "not-a-peptide", "allele": "HLA-A*02:01"}')
    assert status == 422
    (error,) = json.loads(sent)["detail"]
    assert error["loc"] == ["body", "sequence"]
    assert error["type"] == "string_pattern_mismatch"
    assert "input" not in error
    assert b"not-a-peptide" not in sent
