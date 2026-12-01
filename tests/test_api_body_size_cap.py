"""api/main.py answers 413 to a request body over _MAX_REQUEST_BODY_BYTES.

Nothing else in the stack bounds a request body: uvicorn has no body-size option
and Starlette's Request.body() reads every chunk. Measured on fastapi 0.163.2,
starlette 1.3.1 and uvicorn 0.54.0, the versions locked before the cap, a 64 MiB
/score body whose "sequence" was the oversized field was read in full, with or
without Content-Length, and answered 422 with that value echoed back, 64.0 MiB long.
fastapi 0.165.0, locked since, has a max_body_size option that is off unless set,
and the app does not set it.

PeptideInput bounds what the model reads, not the body: unknown keys are ignored,
whitespace is free and a key may repeat. The longest body that carries only the two
fields is 229 bytes (every character escaped), so the 16 KiB cap refuses nothing a
valid request needs. BodySizeLimitMiddleware refuses a declared Content-Length over
the cap before reading anything, counts the body otherwise, and calls the app only
with a complete body within the cap, so a 413 can never follow a response the app
had started. Each of its refusals carries Connection: close, so uvicorn closes the
connection instead of reading on. It sits inside TrustedHostMiddleware, so a foreign
Host still gets 400.

Requests are driven through api_main.app as raw ASGI calls, as in
tests/test_api_trusted_host.py; no model is loaded, so a request that passes the cap
and validation reaches the /score handler and gets its 503. The middleware is also
driven directly, around a stub app, to see what the app receives and when.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator, MutableMapping
from typing import Any

import pytest
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import ValidationError

import api.main as api_main

CAP = api_main._MAX_REQUEST_BODY_BYTES
TOO_LARGE_BODY = f"Request body is larger than {CAP} bytes".encode("ascii")
BAD_LENGTH_BODY = b"Invalid Content-Length header"
README_BODY = b'{"sequence":"GILGFVFTL","allele":"HLA-A*02:01"}'


def _valid_body(size: int) -> bytes:
    """A body PeptideInput accepts, padded to exactly `size` bytes with an ignored key."""
    head = b'{"sequence":"GILGFVFTL","allele":"HLA-A*02:01","pad":"'
    tail = b'"}'
    body = head + b"x" * (size - len(head) - len(tail)) + tail
    assert len(body) == size
    return body


def _chunks(body: bytes, size: int) -> list[bytes]:
    return [body[i : i + size] for i in range(0, len(body), size)]


class _Server:
    """Plays the server's side of one ASGI HTTP request: hands out the body chunks in
    order, then http.disconnect, and records every response message and receive call."""

    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = chunks
        self.receive_calls = 0
        self.messages: list[MutableMapping[str, Any]] = []

    async def receive(self) -> dict[str, Any]:
        self.receive_calls += 1
        if self.receive_calls > len(self.chunks):
            return {"type": "http.disconnect"}
        return {
            "type": "http.request",
            "body": self.chunks[self.receive_calls - 1],
            "more_body": self.receive_calls < len(self.chunks),
        }

    async def send(self, message: MutableMapping[str, Any]) -> None:
        self.messages.append(message)

    def response(self) -> tuple[int, bytes]:
        starts = [m for m in self.messages if m["type"] == "http.response.start"]
        assert len(starts) == 1, f"expected one response start, got {self.messages!r}"
        body = b"".join(
            m.get("body", b"") for m in self.messages if m["type"] == "http.response.body"
        )
        return starts[0]["status"], body


def _scope(
    content_length: list[bytes] | None,
    host: str = "localhost:8000",
    method: str = "POST",
    path: str = "/score",
) -> dict[str, Any]:
    headers = [(b"host", host.encode("latin-1")), (b"content-type", b"application/json")]
    for value in content_length or []:
        headers.append((b"content-length", value))
    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "root_path": "",
        "headers": headers,
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
    }


def _through_app(scope: dict[str, Any], chunks: list[bytes]) -> tuple[int, bytes, _Server]:
    server = _Server(chunks)
    asyncio.run(api_main.app(scope, server.receive, server.send))
    status, body = server.response()
    return status, body, server


def _declared(body: bytes) -> list[bytes]:
    return [str(len(body)).encode("ascii")]


@pytest.fixture
def model_unloaded() -> Iterator[None]:
    """No model, so a request that reaches the /score handler gets its 503."""
    manager = api_main._manager
    saved = (manager._loaded, manager._load_error)
    manager._loaded, manager._load_error = False, None
    yield
    manager._loaded, manager._load_error = saved


HANDLER_503 = {"detail": "Model unavailable: model has not been loaded. Check /health."}


# --- what is installed -------------------------------------------------------------


def test_the_cap_is_16_kib() -> None:
    """Pinned so that raising it is a visible change here, not a silent one."""
    assert api_main._MAX_REQUEST_BODY_BYTES == 16 * 1024


def test_the_cap_runs_inside_the_host_check_with_the_module_constant() -> None:
    """user_middleware[0] is the outermost: the Host check must run before the cap."""
    installed = [(m.cls, m.kwargs) for m in api_main.app.user_middleware]
    assert installed == [
        (TrustedHostMiddleware, {"allowed_hosts": ["localhost", "127.0.0.1"]}),
        (api_main.BodySizeLimitMiddleware, {"max_body_bytes": CAP}),
    ]


def _escaped_two_field_body(sequence: str, allele: str) -> bytes:
    """Both keys and both values with every character written as a JSON escape, a
    character outside the BMP as a surrogate pair."""

    def escaped(text: str) -> str:
        out = []
        for ch in text:
            cp = ord(ch)
            if cp > 0xFFFF:
                cp -= 0x10000
                out.append("\\u%04x\\u%04x" % (0xD800 + (cp >> 10), 0xDC00 + (cp & 0x3FF)))
            else:
                out.append("\\u%04x" % cp)
        return '"' + "".join(out) + '"'

    fields = [("sequence", sequence), ("allele", allele)]
    return ("{" + ",".join(escaped(k) + ":" + escaped(v) for k, v in fields) + "}").encode("ascii")


def test_the_cap_is_far_above_the_longest_body_the_model_can_validate() -> None:
    """The derivation next to the constant. Both keys and both values PeptideInput
    accepts are ASCII, so each character is at most a six-byte JSON escape, and the
    longest such body holds an 11-residue peptide and an allele, every character
    escaped.

    It was 253 bytes while the allele pattern's digit class admitted digits outside
    the BMP, each a twelve-byte surrogate pair; that body must now be refused, so the
    figure here and the pattern in tests/test_api_allele_ascii_digits.py cannot drift
    apart unnoticed."""
    longest = _escaped_two_field_body("GILGFVFTLAA", "HLA-A*02:01")
    api_main.PeptideInput.model_validate(json.loads(longest))
    assert len(longest) == 229
    assert len(README_BODY) == 47
    assert CAP > 64 * len(longest)

    digit = chr(0x1D7CE)
    old_longest = _escaped_two_field_body("GILGFVFTLAA", "HLA-A*" + digit * 2 + ":" + digit * 2)
    assert len(old_longest) == 253
    with pytest.raises(ValidationError) as excinfo:
        api_main.PeptideInput.model_validate(json.loads(old_longest))
    assert [err["loc"] for err in excinfo.value.errors()] == [("allele",)]


# --- through the app ---------------------------------------------------------------


@pytest.mark.parametrize("framing", ["content-length", "chunked"])
def test_a_body_exactly_at_the_cap_reaches_the_route(model_unloaded: None, framing: str) -> None:
    body = _valid_body(CAP)
    declared = _declared(body) if framing == "content-length" else None
    status, response, _ = _through_app(_scope(declared), _chunks(body, 4096))
    assert (status, json.loads(response)) == (503, HANDLER_503)


def test_one_byte_over_the_cap_by_content_length_gets_413_unread(model_unloaded: None) -> None:
    body = _valid_body(CAP + 1)
    status, response, server = _through_app(_scope(_declared(body)), [body])
    assert (status, response) == (413, TOO_LARGE_BODY)
    assert server.receive_calls == 0, "the body was read although its declared length was over"


@pytest.mark.parametrize("size", [CAP + 1, 2 * CAP])
def test_a_chunked_body_over_the_cap_gets_413_at_the_crossing_chunk(
    model_unloaded: None, size: int
) -> None:
    """In 4 KiB chunks the cap is crossed by the fifth, so nothing after it is read."""
    status, response, server = _through_app(_scope(None), _chunks(_valid_body(size), 4096))
    assert (status, response) == (413, TOO_LARGE_BODY)
    assert server.receive_calls == CAP // 4096 + 1 == 5


def test_an_under_declared_content_length_does_not_lift_the_cap(model_unloaded: None) -> None:
    """A server that delivers more than Content-Length said is still stopped at the cap."""
    body = _valid_body(4 * CAP)
    chunks = _chunks(body, 4096)
    status, response, server = _through_app(_scope([b"10"]), chunks)
    assert (status, response) == (413, TOO_LARGE_BODY)
    assert server.receive_calls == CAP // 4096 + 1 < len(chunks)


@pytest.mark.parametrize(
    "content_length",
    [
        [b"abc"],
        [b""],
        [b"-1"],
        [b"1.5"],
        [b" 47"],
        [b"0x2f"],
        [(chr(0x0664) + chr(0x0667)).encode("utf-8")],
        [b"47", b"47"],
    ],
    ids=["letters", "empty", "negative", "decimal", "space", "hex", "non-ascii-digits", "repeated"],
)
def test_a_malformed_content_length_gets_400_unread(
    model_unloaded: None, content_length: list[bytes]
) -> None:
    status, response, server = _through_app(_scope(content_length), [README_BODY])
    assert (status, response) == (400, BAD_LENGTH_BODY)
    assert server.receive_calls == 0


def test_a_content_length_with_more_digits_than_int_takes_is_still_413() -> None:
    """int() refuses a string over 4,300 digits; the check strips zeros and counts digits."""
    status, response, server = _through_app(_scope([b"9" * 5000]), [b"{}"])
    assert (status, response) == (413, TOO_LARGE_BODY)
    assert server.receive_calls == 0


def test_leading_zeros_do_not_make_a_small_length_large(model_unloaded: None) -> None:
    status, response, _ = _through_app(_scope([b"0" * 5000 + b"47"]), [README_BODY])
    assert (status, json.loads(response)) == (503, HANDLER_503)


@pytest.mark.parametrize("framing", ["content-length", "chunked"])
def test_a_foreign_host_with_a_huge_body_still_gets_400_unread(framing: str) -> None:
    declared = [str(64 * 2**20).encode("ascii")] if framing == "content-length" else None
    status, response, server = _through_app(
        _scope(declared, host="attacker.example:8000"), [b"x" * 65536] * 4
    )
    assert (status, response) == (400, b"Invalid host header")
    assert server.receive_calls == 0


@pytest.mark.parametrize("framing", ["content-length", "chunked"])
def test_the_response_to_a_large_body_is_small(model_unloaded: None, framing: str) -> None:
    """Before the cap this body came back as a 422 at least as long as itself."""
    body = b'{"sequence":"' + b"A" * 2**20 + b'","allele":"HLA-A*02:01"}'
    declared = _declared(body) if framing == "content-length" else None
    status, response, _ = _through_app(_scope(declared), _chunks(body, 65536))
    assert status == 413
    assert len(response) < 100


def _response_headers(server: _Server) -> list[tuple[bytes, bytes]]:
    starts = [m for m in server.messages if m["type"] == "http.response.start"]
    assert len(starts) == 1, server.messages
    return [(bytes(name).lower(), bytes(value)) for name, value in starts[0]["headers"]]


@pytest.mark.parametrize(
    ("declared", "chunks", "expected"),
    [
        ([str(CAP + 1).encode("ascii")], [b"x" * (CAP + 1)], 413),
        (None, [b"x" * 4096] * 5, 413),
        ([b"abc"], [README_BODY], 400),
    ],
    ids=["declared-over-the-cap", "streamed-over-the-cap", "malformed-content-length"],
)
def test_every_refusal_closes_the_connection(
    model_unloaded: None, declared: list[bytes] | None, chunks: list[bytes], expected: int
) -> None:
    """Each refusal is sent before the body has been read in full. Without
    `connection: close`, uvicorn keeps a keep-alive connection open after it and reads
    and discards whatever body the client goes on sending, with no limit; given the
    header, it closes the connection once the response is sent."""
    status, _, server = _through_app(_scope(declared), chunks)
    assert status == expected
    assert (b"connection", b"close") in _response_headers(server)


def test_a_normal_request_is_unaffected(model_unloaded: None) -> None:
    status, response, server = _through_app(_scope(_declared(README_BODY)), [README_BODY])
    assert (status, json.loads(response)) == (503, HANDLER_503)
    assert server.receive_calls == 1
    assert all(name != b"connection" for name, _ in _response_headers(server)), (
        "a response the app sends must leave the connection to the server"
    )


def test_a_get_without_a_body_is_unaffected(model_unloaded: None) -> None:
    status, response, _ = _through_app(_scope(None, method="GET", path="/health"), [b""])
    assert status == 200
    assert json.loads(response)["model_loaded"] is False


# --- the middleware around a stub app ------------------------------------------------


class _StubApp:
    """Records when it was called and what it received, then answers 204."""

    def __init__(self, server: _Server) -> None:
        self.server = server
        self.calls_seen_at_entry: int | None = None
        self.received: list[MutableMapping[str, Any]] = []

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        self.calls_seen_at_entry = self.server.receive_calls
        self.received.append(await receive())
        self.received.append(await receive())
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})


def _around_stub(chunks: list[bytes], content_length: list[bytes] | None, cap: int = CAP):
    server = _Server(chunks)
    stub = _StubApp(server)
    middleware = api_main.BodySizeLimitMiddleware(stub, max_body_bytes=cap)
    asyncio.run(middleware(_scope(content_length), server.receive, server.send))
    return server, stub


def test_the_app_gets_the_whole_body_unchanged_as_one_message() -> None:
    chunks = [b"ab", b"", b"cd", b"e" * 100]
    server, stub = _around_stub(chunks, None)
    assert stub.received[0] == {
        "type": "http.request",
        "body": b"".join(chunks),
        "more_body": False,
    }
    assert stub.received[1] == {"type": "http.disconnect"}, (
        "a second receive() must reach the server"
    )
    assert server.response() == (204, b"")


def test_the_app_is_called_only_after_the_whole_body_is_in() -> None:
    """So the app cannot have started a response when the cap is crossed."""
    chunks = _chunks(b"x" * CAP, 1000)
    _, stub = _around_stub(chunks, None)
    assert stub.calls_seen_at_entry == len(chunks)


def test_over_the_cap_the_app_is_never_called() -> None:
    server, stub = _around_stub(_chunks(b"x" * (CAP + 1), 1000), None)
    assert stub.calls_seen_at_entry is None
    assert server.response() == (413, TOO_LARGE_BODY)


def test_a_disconnect_mid_body_sends_nothing_and_skips_the_app() -> None:
    server = _Server([b"partial"])

    async def receive() -> dict[str, Any]:
        server.receive_calls += 1
        if server.receive_calls == 1:
            return {"type": "http.request", "body": b"partial", "more_body": True}
        return {"type": "http.disconnect"}

    stub = _StubApp(server)
    middleware = api_main.BodySizeLimitMiddleware(stub, max_body_bytes=CAP)
    asyncio.run(middleware(_scope(None), receive, server.send))
    assert stub.calls_seen_at_entry is None
    assert server.messages == []


def test_a_non_http_scope_passes_through_untouched() -> None:
    seen: list[tuple[Any, Any, Any]] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        seen.append((scope, receive, send))

    async def receive() -> dict[str, Any]:
        raise AssertionError("the middleware must not read a lifespan scope")

    async def send(message: Any) -> None:
        raise AssertionError("the middleware must not answer a lifespan scope")

    scope = {"type": "lifespan", "asgi": {"version": "3.0"}}
    asyncio.run(api_main.BodySizeLimitMiddleware(app, max_body_bytes=1)(scope, receive, send))
    assert seen == [(scope, receive, send)]
