"""The tracked app/.streamlit/config.toml keeps a bare demo launch on loopback.

With server.address unset, streamlit 1.66.1 (the pin in
environments/requirements-demo.txt) binds the dual-stack wildcard "::", or
0.0.0.0 where IPv6 is unavailable, and either accepts connections on every
interface. docs/threat_model.md (section 1 and T7) rests on this file setting
the address to 127.0.0.1, so these tests fail if that value, or any of the
three quieter settings beside it, moves.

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

REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO_SCRIPT = REPO_ROOT / "app" / "demo.py"
SCRIPT_LEVEL_CONFIG = DEMO_SCRIPT.parent / ".streamlit" / "config.toml"

EXPECTED = {
    ("server", "address"): "127.0.0.1",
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


_GOOD = (
    '[server]\naddress = "127.0.0.1"\nshowEmailPrompt = false\n'
    '[client]\nshowErrorDetails = "none"\n'
    "[browser]\ngatherUsageStats = false\n"
)


@pytest.mark.parametrize(
    ("label", "text"),
    [
        ("all interfaces, IPv4", _GOOD.replace('"127.0.0.1"', '"0.0.0.0"')),
        ("all interfaces, dual-stack", _GOOD.replace('"127.0.0.1"', '"::"')),
        ("address absent", _GOOD.replace('address = "127.0.0.1"\n', "")),
        ("server table absent", _GOOD.replace('[server]\naddress = "127.0.0.1"\nshowEmailPrompt = false\n', "")),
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
