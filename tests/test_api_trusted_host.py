"""api/main.py answers 400 to a request whose Host header is not a loopback name.

The service binds to 127.0.0.1, which keeps other machines out but not a web page
the local user visits. A page that re-resolves its own hostname to 127.0.0.1
(DNS rebinding) would have its requests to the API's port treated as same-origin
by the browser, and before this check could read every route; that a browser
completes such an attack was not measured. What was measured is the server's
half: started on 127.0.0.1 with the locked fastapi, starlette and uvicorn, the
API answered 200 to `Host: attacker.example:<port>` on /health, /model-card and
/openapi.json. A rebound request still carries the page's own hostname in Host,
so the app now runs TrustedHostMiddleware with api_main._ALLOWED_HOSTS.

Requests are driven through api_main.app as raw ASGI calls, as in
tests/test_api_readiness.py and for the reason it gives: what is asserted is the
status a client sees. The middleware wraps the whole app, so it answers before
routing and before any handler runs; no model is loaded. The last test checks the
one Host the repository itself sends to a running API, docker-compose.yml's
healthcheck URL, against the list: a probe by another name would get 400, fail
`curl -f` on every attempt, and keep the demo, which waits on that check, from
ever starting.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator, MutableMapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
import yaml
from fastapi.middleware.trustedhost import TrustedHostMiddleware

import api.main as api_main

REPO_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"
REJECTED_BODY = b"Invalid host header"


def _asgi_request(method: str, path: str, host: str | None) -> tuple[int, bytes]:
    """Sends one request through the real ASGI app; returns (status, body)."""
    messages: list[MutableMapping[str, Any]] = []

    async def _receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"{}", "more_body": False}

    async def _send(message: MutableMapping[str, Any]) -> None:
        messages.append(message)

    headers = [(b"content-type", b"application/json")]
    if host is not None:
        headers.append((b"host", host.encode("latin-1")))
    scope = {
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
    asyncio.run(api_main.app(scope, _receive, _send))

    starts = [m for m in messages if m["type"] == "http.response.start"]
    assert len(starts) == 1, f"expected one response start for {method} {path}, got {messages!r}"
    body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
    return starts[0]["status"], body


def _app_routes() -> list[tuple[str, str]]:
    """(method, path) for every route the app registers, FastAPI's own docs routes included."""
    found = set()
    for route in api_main.app.routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None) or set()
        if path is None or not methods:
            continue
        found.add(("GET" if "GET" in methods else sorted(methods)[0], path))
    return sorted(found)


@pytest.fixture
def model_state() -> Iterator[None]:
    """Restores the singleton's loaded flag, load error and cached MHCflurry failure."""
    manager = api_main._manager
    saved = (manager._loaded, manager._load_error, manager._presentation_load_error)
    yield
    manager._loaded, manager._load_error, manager._presentation_load_error = saved


def test_the_allow_list_is_exactly_the_loopback_names() -> None:
    """Pinned so that widening it, to a LAN name or to "*", is a visible change here."""
    assert api_main._ALLOWED_HOSTS == ("localhost", "127.0.0.1")


def test_the_middleware_is_given_exactly_the_loopback_names() -> None:
    """Pins the call site as well, so a name added inline to add_middleware fails."""
    installed = [m for m in api_main.app.user_middleware if m.cls is TrustedHostMiddleware]
    assert len(installed) == 1, api_main.app.user_middleware
    assert installed[0].kwargs == {"allowed_hosts": ["localhost", "127.0.0.1"]}


@pytest.mark.parametrize(
    "host",
    [
        "attacker.example",
        "attacker.example:8000",
        "localhost.attacker.example:8000",
        "127.0.0.1.attacker.example:8000",
        "0.0.0.0:8000",
        "[::1]:8000",
        "api:8000",
        "",
    ],
)
def test_a_foreign_host_gets_400(host: str) -> None:
    status, body = _asgi_request("GET", "/health", host)
    assert status == 400, f"Host {host!r} answered {status}: {body!r}"
    assert body == REJECTED_BODY


def test_a_request_with_no_host_header_gets_400() -> None:
    """uvicorn's h11 parser refuses an HTTP/1.1 request with no Host before the app
    sees it, but an HTTP/1.0 request may leave Host out and does reach the app, which
    then answers this 400 itself."""
    status, body = _asgi_request("GET", "/health", None)
    assert status == 400
    assert body == REJECTED_BODY


ROUTES = _app_routes()


def test_the_route_census_is_not_vacuous() -> None:
    assert ("POST", "/score") in ROUTES
    assert ("GET", "/provenance") in ROUTES
    assert ("GET", "/openapi.json") in ROUTES
    assert len(ROUTES) >= 8, ROUTES


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_every_route_refuses_a_rebound_host(method: str, path: str) -> None:
    status, body = _asgi_request(method, path, "attacker.example:8000")
    assert status == 400, f"{method} {path} answered {status} to a foreign Host: {body!r}"
    assert body == REJECTED_BODY


@pytest.mark.parametrize(
    "host",
    ["localhost", "localhost:8000", "127.0.0.1", "127.0.0.1:8000", "127.0.0.1:8913"],
)
def test_a_loopback_host_reaches_the_route(host: str) -> None:
    status, body = _asgi_request("GET", "/health", host)
    assert status == 200, f"Host {host!r} answered {status}: {body!r}"
    assert json.loads(body)["status"] in {"healthy", "degraded"}


def test_the_compose_healthcheck_host_is_allowed(model_state: None) -> None:
    check = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))["services"]["api"][
        "healthcheck"
    ]["test"]
    urls = [arg for arg in check if arg.startswith("http")]
    assert len(urls) == 1, f"expected exactly one probe URL in {check!r}"
    parts = urlsplit(urls[0])

    api_main._manager._loaded = True
    api_main._manager._load_error = None
    api_main._manager._presentation_load_error = None
    status, body = _asgi_request("GET", parts.path, parts.netloc)
    assert status == 200, (
        f"the compose healthcheck sends Host {parts.netloc!r} to {parts.path} and got "
        f"{status} ({body!r}) from a ready API, so it could never pass"
    )
