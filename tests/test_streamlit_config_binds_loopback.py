"""The tracked app/.streamlit/config.toml keeps a bare demo launch on loopback.

With server.address unset, streamlit 1.66.1 (the pin in
environments/requirements-demo.txt) binds the dual-stack wildcard "::", or
0.0.0.0 where IPv6 is unavailable, and either accepts connections on every
interface. docs/threat_model.md (section 1, T7 and T8) rests on this file setting
the address to 127.0.0.1, so these tests fail if that value, the Host
allow-list or any of the three quieter settings beside them, moves.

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
directory and wins over the other two for every key it sets. Only command-line
flags and STREAMLIT_* environment variables override it.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO_SCRIPT = REPO_ROOT / "app" / "demo.py"
SCRIPT_LEVEL_CONFIG = DEMO_SCRIPT.parent / ".streamlit" / "config.toml"

EXPECTED = {
    ("server", "address"): "127.0.0.1",
    ("server", "allowedHosts"): ["localhost", "127.0.0.1"],
    ("server", "showEmailPrompt"): False,
    ("client", "showErrorDetails"): "none",
    ("browser", "gatherUsageStats"): False,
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
_SERVER = '[server]\naddress = "127.0.0.1"\n' + _HOSTS + "showEmailPrompt = false\n"
_GOOD = _SERVER + '[client]\nshowErrorDetails = "none"\n' + "[browser]\ngatherUsageStats = false\n"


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


# Settings that, in streamlit 1.66.1, widen which pages may open the demo's
# WebSocket. server.enableCORS = false admits any Origin, as does
# global.developmentMode = true; browser.serverAddress and
# server.corsAllowedOrigins add allowed Origins
# (streamlit/web/server/server_util.py); server.scriptHealthCheckEnabled = true
# adds an HTTP route that runs the script without checking the Host. The
# defaults are safe, so the tracked config must not set any of them.
WIDENING_KEYS = (
    ("server", "enableCORS"),
    ("server", "corsAllowedOrigins"),
    ("server", "scriptHealthCheckEnabled"),
    ("browser", "serverAddress"),
    ("global", "developmentMode"),
)


def _widening_keys_set(text: str) -> list[str]:
    data = tomllib.loads(text)
    return [
        f"{section}.{key}"
        for section, key in WIDENING_KEYS
        if isinstance(data.get(section), dict) and key in data[section]
    ]


def test_config_beside_the_demo_script_sets_no_widening_key() -> None:
    assert _widening_keys_set(SCRIPT_LEVEL_CONFIG.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    "text",
    [
        _GOOD.replace(_HOSTS, _HOSTS + "enableCORS = false\n"),
        _GOOD.replace(_HOSTS, _HOSTS + 'corsAllowedOrigins = ["https://page.example"]\n'),
        _GOOD.replace(_HOSTS, _HOSTS + "scriptHealthCheckEnabled = true\n"),
        _GOOD + 'serverAddress = "demo.example"\n',
        _GOOD + "[global]\ndevelopmentMode = true\n",
    ],
)
def test_the_widening_check_rejects_each_key(text: str) -> None:
    assert _widening_keys_set(text), text


# Command-line flags and STREAMLIT_* environment variables outrank the tracked
# config, so the container launch files must not set the Host list or any
# widening key either. Each setting has three spellings that streamlit 1.66.1
# reads: the flag (--server.allowedHosts), its config environment name
# (STREAMLIT_SERVER_ALLOWED_HOSTS) and click's automatic one for the run
# command (STREAMLIT_RUN_SERVER_ALLOWEDHOSTS). Lowercasing a line and dropping
# its dots, dashes and underscores maps all three to one token. Comment lines
# are skipped so that a file may explain why it sets none of them.
LAUNCH_FILES = ("Dockerfile.demo", "docker-compose.yml")
_OVERRIDE_TOKENS = ("serverallowedhosts",) + tuple(
    (section + key).lower() for section, key in WIDENING_KEYS
)


def _overrides(text: str) -> list[str]:
    found: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        squashed = line.lower().replace(".", "").replace("-", "").replace("_", "")
        found.extend(t for t in _OVERRIDE_TOKENS if t in squashed)
    return found


@pytest.mark.parametrize("name", LAUNCH_FILES)
def test_the_container_launch_files_override_none_of_these_settings(name: str) -> None:
    path = REPO_ROOT / name
    assert path.is_file(), f"{name} moved; point LAUNCH_FILES at its new path"
    assert _overrides(path.read_text(encoding="utf-8")) == [], name


_CMD = (
    'CMD ["streamlit", "run", "app/demo.py", "--server.port=8501",\n'
    '     "--server.address=0.0.0.0", "--server.headless=true",\n'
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
    ],
)
def test_the_override_check_rejects_each_spelling(text: str) -> None:
    assert _overrides(text), text


def test_the_override_check_accepts_the_shipped_flags_and_comments() -> None:
    comment = "# Never pass --server.allowedHosts or STREAMLIT_SERVER_ENABLE_CORS here.\n"
    assert _overrides(_CMD + _ENV + comment) == []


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
