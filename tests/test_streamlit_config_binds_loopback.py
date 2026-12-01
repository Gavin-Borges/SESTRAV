"""The tracked app/.streamlit/config.toml keeps a bare demo launch on loopback.

With server.address unset, streamlit 1.66.1 (the pin in
environments/requirements-demo.txt) binds the dual-stack wildcard "::", or
0.0.0.0 where IPv6 is unavailable, and either accepts connections on every
interface. docs/threat_model.md (section 1, T7 and T8) rests on this file setting
the address to 127.0.0.1, so these tests fail if that value, the Host
allow-list, any of the three quieter settings beside them, or any of the
settings pinned because a different value would widen what a page from another
origin can reach, moves.

Binding loopback does not stop a web page the local user visits whose own name
is re-pointed at 127.0.0.1 (DNS rebinding). server.allowedHosts, which streamlit
added in 1.61.0, lets only the listed Host names open the WebSocket that the
demo's browser sessions run over, so the pin is the exact list: an empty list (streamlit's
default) or "*" would admit a rebound page again, and each added name is one
more name a rebound page could carry where an attacker controls its DNS.

Streamlit 1.66.1 reads config.toml from ~/.streamlit, then from .streamlit/ in
the working directory, then from .streamlit/ beside the main script, and a
later file overrides an earlier one (streamlit/config.py, get_config_files).
This file is the one beside the main script, so it applies from any working
directory and wins over the other two for every key it sets, while a key it
leaves unset takes their value; so it sets each widening key to its safe value
rather than leaving it unset. Only command-line flags and STREAMLIT_*
environment variables override it, so no tracked file outside a few documents
may name those keys, the Host list or the address in either form, except the
address on the few lines that ADDRESS_LINES lists.
"""

from __future__ import annotations

import subprocess
import tomllib
from collections.abc import Collection
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO_SCRIPT = REPO_ROOT / "app" / "demo.py"
SCRIPT_LEVEL_CONFIG = DEMO_SCRIPT.parent / ".streamlit" / "config.toml"
SCRIPT_LEVEL_CONFIG_PATH = "app/.streamlit/config.toml"
THIS_FILE = Path(__file__).resolve().relative_to(REPO_ROOT).as_posix()

EXPECTED = {
    ("server", "address"): "127.0.0.1",
    ("server", "allowedHosts"): ["localhost", "127.0.0.1"],
    ("server", "enableCORS"): True,
    ("server", "corsAllowedOrigins"): [],
    ("server", "scriptHealthCheckEnabled"): False,
    ("server", "showEmailPrompt"): False,
    ("client", "showErrorDetails"): "none",
    ("browser", "serverAddress"): "127.0.0.1",
    ("browser", "gatherUsageStats"): False,
    ("global", "developmentMode"): False,
}


def _violations(text: str) -> list[str]:
    data = tomllib.loads(text)
    problems = []
    for (section, key), want in EXPECTED.items():
        table = data.get(section)
        if not isinstance(table, dict) or key not in table:
            problems.append(f"{section}.{key} is absent, want {want!r}")
            continue
        got = table[key]
        if type(got) is not type(want) or got != want:
            problems.append(f"{section}.{key} = {got!r}, want {want!r}")
    return problems


def test_config_beside_the_demo_script_binds_loopback_and_stays_quiet() -> None:
    assert DEMO_SCRIPT.is_file(), "app/demo.py moved; its config must sit in .streamlit/ beside it"
    assert SCRIPT_LEVEL_CONFIG.is_file(), "the tracked app/.streamlit/config.toml is missing"
    problems = _violations(SCRIPT_LEVEL_CONFIG.read_text(encoding="utf-8"))
    assert not problems, problems


_HOSTS = 'allowedHosts = ["localhost", "127.0.0.1"]\n'
_ORIGINS = "enableCORS = true\ncorsAllowedOrigins = []\nscriptHealthCheckEnabled = false\n"
_SERVER = '[server]\naddress = "127.0.0.1"\n' + _HOSTS + _ORIGINS + "showEmailPrompt = false\n"
_BROWSER = '[browser]\nserverAddress = "127.0.0.1"\ngatherUsageStats = false\n'
_GLOBAL = "[global]\ndevelopmentMode = false\n"
_GOOD = _SERVER + '[client]\nshowErrorDetails = "none"\n' + _BROWSER + _GLOBAL


@pytest.mark.parametrize(
    ("label", "text"),
    [
        ("all interfaces, IPv4", _GOOD.replace('address = "127.0.0.1"', 'address = "0.0.0.0"')),
        ("all interfaces, dual-stack", _GOOD.replace('address = "127.0.0.1"', 'address = "::"')),
        ("address absent", _GOOD.replace('address = "127.0.0.1"\n', "")),
        ("server table absent", _GOOD.replace(_SERVER, "")),
        ("host allow-list absent", _GOOD.replace(_HOSTS, "")),
        ("host allow-list empty", _GOOD.replace(_HOSTS, "allowedHosts = []\n")),
        ("host allow-list wildcard", _GOOD.replace(_HOSTS, 'allowedHosts = ["*"]\n')),
        (
            "host allow-list with a non-loopback name",
            _GOOD.replace(_HOSTS, 'allowedHosts = ["localhost", "127.0.0.1", "demo.example"]\n'),
        ),
        ("origin check off", _GOOD.replace("enableCORS = true", "enableCORS = false")),
        ("origin check absent", _GOOD.replace("enableCORS = true\n", "")),
        (
            "origin check as an env: reference",
            _GOOD.replace("enableCORS = true", 'enableCORS = "env:CORS"'),
        ),
        (
            "an allowed cross-origin",
            _GOOD.replace(
                "corsAllowedOrigins = []", 'corsAllowedOrigins = ["https://page.example"]'
            ),
        ),
        ("allowed origins absent", _GOOD.replace("corsAllowedOrigins = []\n", "")),
        (
            "script health route on",
            _GOOD.replace("scriptHealthCheckEnabled = false", "scriptHealthCheckEnabled = true"),
        ),
        ("script health route absent", _GOOD.replace("scriptHealthCheckEnabled = false\n", "")),
        (
            "server address names another host",
            _GOOD.replace('serverAddress = "127.0.0.1"', 'serverAddress = "demo.example"'),
        ),
        ("server address absent", _GOOD.replace('serverAddress = "127.0.0.1"\n', "")),
        ("development mode on", _GOOD.replace("developmentMode = false", "developmentMode = true")),
        ("development mode absent", _GOOD.replace(_GLOBAL, "")),
        ("email prompt on", _GOOD.replace("showEmailPrompt = false", "showEmailPrompt = true")),
        ("email prompt absent", _GOOD.replace("showEmailPrompt = false\n", "")),
        ("email prompt flag as a string", _GOOD.replace("showEmailPrompt = false", 'showEmailPrompt = "false"')),
        ("full tracebacks", _GOOD.replace('"none"', '"full"')),
        ("legacy boolean", _GOOD.replace('"none"', "true")),
        ("telemetry on", _GOOD.replace("gatherUsageStats = false", "gatherUsageStats = true")),
        ("telemetry flag as a string", _GOOD.replace("gatherUsageStats = false", 'gatherUsageStats = "false"')),
    ],
)
def test_the_check_rejects_each_weakened_setting(label: str, text: str) -> None:
    assert text != _GOOD, label
    assert _violations(text), label


def test_the_check_accepts_the_expected_settings() -> None:
    assert _violations(_GOOD) == []


def _tracked_files(root: Path = REPO_ROOT) -> list[str]:
    """Every path `git ls-files` reports, which is what a clone and CI have.

    Outside a git work tree (a `git archive` export) nothing can say what is
    tracked, so the tests that need it skip. Inside one, a failing `git` raises
    rather than returning an empty list, so a scan cannot pass by reading nothing.
    """
    inside = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        pytest.skip("not inside a git work tree, so `git ls-files` cannot report what is tracked")
    listing = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True)
    return [entry for entry in listing.stdout.decode("utf-8").split("\0") if entry]


def test_no_other_tracked_file_sits_in_a_streamlit_folder() -> None:
    # A tracked .streamlit/ anywhere else is the working directory's config
    # whenever streamlit is launched from that folder (the repository root, for
    # the documented `streamlit run app/demo.py`), and it sets every key the
    # demo's config leaves unset. Names are compared without case, since
    # Windows opens .Streamlit/ for .streamlit/.
    tracked = _tracked_files()
    assert SCRIPT_LEVEL_CONFIG_PATH in tracked
    others = [
        path
        for path in tracked
        if ".streamlit" in path.lower().split("/") and path != SCRIPT_LEVEL_CONFIG_PATH
    ]
    assert others == [], others


# Settings whose other values widen what a page from another origin can reach
# in streamlit 1.66.1, so EXPECTED pins each to its safe value.
# Three widen which origins may open the WebSocket
# (streamlit/web/server/server_util.py, is_url_from_allowed_origins):
# server.enableCORS = false admits any Origin, and each
# server.corsAllowedOrigins entry, or a browser.serverAddress set anywhere,
# admits one more hostname. server.scriptHealthCheckEnabled = true adds an HTTP
# route that runs the script without checking the Host. global.developmentMode
# = true leaves the WebSocket's origin check as it is, but makes the HTTP routes
# that set a CORS header send Access-Control-Allow-Origin: * (server_util.py,
# allow_all_cross_origin_requests) and lets a WebSocket message stop the runtime
# (streamlit/web/server/starlette/starlette_websocket.py).
WIDENING_KEYS = (
    ("server", "enableCORS"),
    ("server", "corsAllowedOrigins"),
    ("server", "scriptHealthCheckEnabled"),
    ("browser", "serverAddress"),
    ("global", "developmentMode"),
)


# Command-line flags and STREAMLIT_* environment variables outrank the tracked
# config, so no tracked file may set the address, the Host list or a widening
# key that way. Each setting has three spellings that streamlit 1.66.1 reads:
# the flag (--server.allowedHosts), its config environment name
# (STREAMLIT_SERVER_ALLOWED_HOSTS) and click's automatic one for the run
# command (STREAMLIT_RUN_SERVER_ALLOWEDHOSTS). Lowercasing a line and dropping
# its dots, dashes and underscores maps all three to one token. An env file
# (compose's env_file:, docker run --env-file) can set such a variable from a
# file the repository does not track, so naming one fails too. Comment lines
# are skipped so that a file may explain why it sets none of them.
#
# Every tracked file is read, not a list of launch files: a compose override
# file, a compose.yaml, a launch script that a CMD calls or a Makefile target
# would each sit outside any such list. Only this file and these documents,
# which name the settings to explain them and are read by no launch, are passed
# over; each document must stay tracked, so an entry cannot outlive its file.
DOCUMENTS_NAMING_THE_SETTINGS = {
    "CHANGELOG.md": "the entries for the changes that pinned them",
    "SECURITY.md": "the websockets risk acceptance's notes on the demo",
    "docs/threat_model.md": "section 1's note on DNS rebinding and the T7 and T8 rows",
}
# server.address is the loopback bind that T7 rests on, so its token is read
# too. A few tracked lines carry it on purpose or only because of the squash
# above; each is listed under its file, as the whole line with its outer
# whitespace stripped, with the reason. On such a line `serveraddress` alone is
# passed over, so another token on it still fails, and the same text in any
# other file still fails. Each line must stay in its file, so an entry cannot
# outlive the line it excuses.
ADDRESS_LINES = {
    "Dockerfile.demo": {
        '"--server.address=0.0.0.0", \\': (
            "the image's CMD: the container listens on every interface, and"
            " docker-compose.yml publishes the port on the host's 127.0.0.1 only"
        ),
    },
    "app/.streamlit/config.toml": {
        'serverAddress = "127.0.0.1"': "browser.serverAddress, which EXPECTED pins",
    },
    "app/demo.py": {
        "interface. A --server.address flag or STREAMLIT_SERVER_ADDRESS overrides the": (
            "its docstring names what overrides the config"
        ),
    },
    "tests/test_check_dismissal_justifications.py": {
        "landing_port = landing.server_address[1]": "http.server's attribute, not a setting",
        'request.full_url = f"http://127.0.0.1:{first.server_address[1]}/start"': (
            "http.server's attribute, not a setting"
        ),
    },
}
_ADDRESS = "serveraddress"
_OVERRIDE_TOKENS = (
    ("serverallowedhosts", _ADDRESS)
    + tuple((section + key).lower() for section, key in WIDENING_KEYS)
    + ("envfile",)
)


def _overrides(text: str, passed_over: Collection[str] = ()) -> list[str]:
    found: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        squashed = line.lower().replace(".", "").replace("-", "").replace("_", "")
        excused = line.strip() in passed_over
        found.extend(
            t for t in _OVERRIDE_TOKENS if t in squashed and not (excused and t == _ADDRESS)
        )
    return found


def _as_scanned(data: bytes) -> str:
    # latin-1 decodes every byte, so no file is passed over as unreadable, and
    # dropping NUL bytes first lets the ASCII text of a UTF-16 file through.
    return data.replace(b"\x00", b"").decode("latin-1")


def _scan(root: Path, paths: list[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for path in paths:
        full = root / path
        if not full.is_file():  # tracked, but deleted from this working tree
            continue
        hits = _overrides(_as_scanned(full.read_bytes()), ADDRESS_LINES.get(path, {}))
        if hits:
            found[path] = hits
    return found


def test_no_tracked_file_outside_the_documents_overrides_these_settings() -> None:
    tracked = _tracked_files()
    stale = [name for name in DOCUMENTS_NAMING_THE_SETTINGS if name not in tracked]
    assert stale == [], f"no longer tracked; drop from DOCUMENTS_NAMING_THE_SETTINGS: {stale}"
    scanned = [
        path for path in tracked if path not in DOCUMENTS_NAMING_THE_SETTINGS and path != THIS_FILE
    ]
    # The files that launch the demo today are among those read.
    assert {"Dockerfile.demo", "docker-compose.yml", "app/demo.py"} <= set(scanned)
    gone: dict[str, list[str]] = {}
    for path, lines in ADDRESS_LINES.items():
        full = REPO_ROOT / path
        present: set[str] = set()
        if path in scanned and full.is_file():
            present = {line.strip() for line in _as_scanned(full.read_bytes()).splitlines()}
        missing = [line for line in lines if line not in present]
        if missing:
            gone[path] = missing
    assert gone == {}, f"no longer in the file; drop from ADDRESS_LINES: {gone}"
    found = _scan(REPO_ROOT, scanned)
    assert found == {}, found


# Dockerfile.demo's CMD, line for line.
_CMD = (
    'CMD ["streamlit", "run", "app/demo.py", \\\n'
    '     "--server.port=8501", \\\n'
    '     "--server.address=0.0.0.0", \\\n'
    '     "--server.headless=true", \\\n'
    '     "--browser.gatherUsageStats=false"]\n'
)
_ENV = "    environment:\n      - STREAMLIT_BROWSER_GATHER_USAGE_STATS=false\n"


@pytest.mark.parametrize(
    "text",
    [
        _CMD.replace('"--server.headless=true"', '"--server.allowedHosts=*"'),
        _ENV + "      - STREAMLIT_SERVER_ALLOWED_HOSTS=*\n",
        _ENV + "      - STREAMLIT_RUN_SERVER_ALLOWEDHOSTS=*\n",
        _CMD.replace('"--server.headless=true"', '"--server.enableCORS=false"'),
        _ENV + "      - STREAMLIT_SERVER_ENABLE_CORS=false\n",
        _ENV + "      - STREAMLIT_SERVER_CORS_ALLOWED_ORIGINS=https://page.example\n",
        _CMD.replace('"--server.headless=true"', '"--server.scriptHealthCheckEnabled=true"'),
        _CMD.replace('"--server.headless=true"', '"--browser.serverAddress=demo.example"'),
        _ENV + "      - STREAMLIT_GLOBAL_DEVELOPMENT_MODE=true\n",
        _ENV.replace("    environment:\n", "    env_file:\n      - demo.env\n    environment:\n"),
        "docker run --env-file demo.env -p 127.0.0.1:8501:8501 sestrav-demo:2.0\n",
        "demo:\n\tstreamlit run app/demo.py --server.allowedHosts '*'\n",
        "streamlit run app/demo.py --server.address=0.0.0.0\n",
        _ENV + "      - STREAMLIT_SERVER_ADDRESS=0.0.0.0\n",
        _ENV + "      - STREAMLIT_RUN_SERVER_ADDRESS=0.0.0.0\n",
        _CMD.replace("--server.address=0.0.0.0", "--server.address=::"),
    ],
)
def test_the_override_check_rejects_each_spelling(text: str) -> None:
    # Dockerfile.demo's listed line is passed over here, so each case must fail
    # on a line of its own.
    assert _overrides(text, ADDRESS_LINES["Dockerfile.demo"]), text


def test_the_override_check_accepts_the_shipped_flags_and_comments() -> None:
    comment = "# Never pass --server.allowedHosts or STREAMLIT_SERVER_ENABLE_CORS here.\n"
    assert _overrides(_CMD + _ENV + comment, ADDRESS_LINES["Dockerfile.demo"]) == []
    # Without its listed line, the image's own address flag fails.
    assert _overrides(_CMD) == [_ADDRESS]


def test_the_scan_reads_a_utf16_file() -> None:
    text = "$env:STREAMLIT_SERVER_ENABLE_CORS = 'false'\r\n"
    for encoding in ("utf-16", "utf-16-le", "utf-16-be"):
        assert _overrides(_as_scanned(text.encode(encoding))), encoding


def test_the_scan_reads_every_tracked_file_in_a_planted_repository(tmp_path: Path) -> None:
    # The live-tree scan has no planted file of its own, so this plants some in
    # a throwaway repository and runs the same listing and reads over it.
    tracked = {
        "run_demo.sh": "streamlit run app/demo.py --server.address=0.0.0.0\n",
        "address.env": "STREAMLIT_SERVER_ADDRESS=0.0.0.0\n",
        "Dockerfile.demo": _CMD,
        "Dockerfile.copy": _CMD,
    }
    for name, text in {**tracked, "untracked.sh": tracked["run_demo.sh"]}.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    for args in (["init", "-q"], ["add", "--", *tracked]):
        subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, check=True)
    assert _scan(tmp_path, _tracked_files(tmp_path)) == {
        "run_demo.sh": [_ADDRESS],
        "address.env": [_ADDRESS],
        "Dockerfile.copy": [_ADDRESS],
    }


# Every streamlit release from 1.54.0 (the [demo] floor before 2026-11-29) to
# 1.60.0. Each tag's lib/streamlit/config.py was read and none defines
# server.allowedHosts, which 1.61.0's does; such a release ignores the key, so
# the [demo] extra in pyproject.toml must admit none of them.
RELEASES_WITHOUT_ALLOWED_HOSTS = (
    "1.54.0",
    "1.55.0",
    "1.56.0",
    "1.57.0",
    "1.58.0",
    "1.59.0",
    "1.59.1",
    "1.59.2",
    "1.60.0",
)


def _admitted_without_allowed_hosts(requirement: str) -> list[str]:
    spec = Requirement(requirement).specifier
    return [v for v in RELEASES_WITHOUT_ALLOWED_HOSTS if spec.contains(v, prereleases=True)]


def test_the_demo_extra_admits_no_streamlit_that_ignores_allowed_hosts() -> None:
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    demo = data["project"]["optional-dependencies"]["demo"]
    streamlit = [r for r in demo if canonicalize_name(Requirement(r).name) == "streamlit"]
    assert len(streamlit) == 1, streamlit
    assert _admitted_without_allowed_hosts(streamlit[0]) == [], streamlit[0]


@pytest.mark.parametrize(
    "requirement",
    ["streamlit>=1.54.0", "streamlit>=1.60.0", "streamlit>=1.54.0,!=1.60.0", "streamlit"],
)
def test_the_floor_check_rejects_each_weakened_floor(requirement: str) -> None:
    assert _admitted_without_allowed_hosts(requirement), requirement


def test_the_floor_check_accepts_the_expected_floor() -> None:
    assert _admitted_without_allowed_hosts("streamlit>=1.61.0") == []
