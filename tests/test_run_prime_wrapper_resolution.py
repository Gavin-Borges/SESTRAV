"""The PRIME wrapper must run only the binary the installer placed at its own root.

Until 2026-11-30 the wrapper searched, in order, the CURRENT DIRECTORY, `./`,
`../PRIME2.1/` and `~/PRIME2.1/`, and then asked `where`/`which PRIME` for the first
PRIME on PATH, and executed whatever that found. It is reached from a plain `snakemake`
run through standardize_outputs.smk, so a file planted at `../PRIME2.1/PRIME` or
`~/PRIME2.1/PRIME`, a `PRIME.exe` in the working directory on Windows, or a PRIME on any
PATH entry ahead of the real tool could be executed in its place (the wrapper's own
comment says which working-directory files the operating system did and did not run).
Note what the first candidate actually produced: `PRIME`, a BARE
RELATIVE NAME, measured as argv[0] against an export of that tree with a placeholder file
in the working directory. The wrapper handed the choice of file to the operating system's
own search, which is why the assertions below resolve argv[0] against the current
directory rather than comparing strings.

Every test here plants HARMLESS PLACEHOLDER files under pytest's tmp_path and stubs
`subprocess.run` and `subprocess.Popen` before `main()` is called, so no planted file is
ever executed, no real PRIME is run, and `wsl` is never invoked. What is checked is the
argv the wrapper would have handed the operating system.

PRIME is not installed on this workstation, so the behaviour of a real PRIME run is
UNMEASURED here and none is claimed.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

import run_prime_wrapper  # noqa: E402


PLACEHOLDER = "placeholder, never executed\n"


def _plant(path: Path) -> Path:
    """Create one harmless placeholder file named like a PRIME binary."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(PLACEHOLDER, encoding="utf-8")
    return path


def _binding(tmp_path: Path) -> Path:
    binding = tmp_path / "binding.csv"
    binding.write_text("peptide,presentation_score\nSIINFEKL,0.9\n", encoding="utf-8")
    return binding


class _Recorder:
    """Stub for subprocess.run / subprocess.Popen that records argv and runs nothing."""

    def __init__(self, probe_returncode: int = 1) -> None:
        self.calls: list[list[str]] = []
        self.probe_returncode = probe_returncode

    def run(self, argv, *args, **kwargs):
        self.calls.append([str(part) for part in argv])
        if list(argv)[:1] == ["wsl"]:
            return subprocess.CompletedProcess(argv, self.probe_returncode)
        return subprocess.CompletedProcess(argv, 0)

    def popen(self, argv, *args, **kwargs):  # pragma: no cover - must never be reached
        self.calls.append([str(part) for part in argv])
        raise AssertionError(f"the wrapper must not use Popen: {argv!r}")


def _drive_main(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    platform: str,
    tool_root: Path | None,
    plant: str,
) -> tuple[_Recorder, list[Path], Path]:
    """Point home and cwd into tmp_path, optionally plant decoys, then run main().

    Returns the recorder, the list of planted placeholder files, and the output path.
    """
    work = tmp_path / "work"
    work.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    path_dir = tmp_path / "path_dir"
    path_dir.mkdir()

    monkeypatch.chdir(work)
    # posixpath.expanduser reads HOME; ntpath.expanduser reads USERPROFILE first and
    # falls back to HOMEDRIVE + HOMEPATH, so all four are pinned into tmp_path.
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("HOMEDRIVE", raising=False)
    monkeypatch.delenv("HOMEPATH", raising=False)
    monkeypatch.setenv("PATH", str(path_dir) + os.pathsep + os.environ.get("PATH", ""))

    # `plant` selects which retired search locations get a decoy: "all" every one of
    # them, "path" only the first PATH entry (so the PATH lookup leg is the only one
    # reachable), "none" nothing at all.
    assert plant in ("all", "path", "none"), plant
    planted: list[Path] = []
    if plant == "all":
        planted = [
            # The bare relative candidate, and `./PRIME`, both resolve here.
            _plant(work / "PRIME"),
            _plant(work / "PRIME.exe"),
            # `../PRIME2.1/PRIME`
            _plant(tmp_path / "PRIME2.1" / "PRIME"),
            # `~/PRIME2.1/PRIME`
            _plant(home / "PRIME2.1" / "PRIME"),
            # First entry on PATH, both spellings a lookup would accept.
            _plant(path_dir / "PRIME"),
            _plant(path_dir / "PRIME.exe"),
        ]
    elif plant == "path":
        planted = [
            _plant(path_dir / "PRIME"),
            _plant(path_dir / "PRIME.exe"),
        ]

    if tool_root is None:
        # An installer root that exists but holds no PRIME, so the only way a call can
        # happen is through one of the retired search locations.
        empty_root = tmp_path / "empty_tool_root"
        (empty_root / "PRIME2.1").mkdir(parents=True)
        monkeypatch.setenv("SESTRAV_TOOL_ROOT", str(empty_root))
    else:
        monkeypatch.setenv("SESTRAV_TOOL_ROOT", str(tool_root))

    recorder = _Recorder()
    monkeypatch.setattr(run_prime_wrapper.subprocess, "run", recorder.run)
    monkeypatch.setattr(run_prime_wrapper.subprocess, "Popen", recorder.popen)
    monkeypatch.setattr(run_prime_wrapper.sys, "platform", platform)

    output = tmp_path / "out" / "prime_raw.txt"
    # The wrapper opens `<output>.pep_temp` before it makedirs the output directory.
    # Pre-existing ordering quirk, untouched here.
    output.parent.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        run_prime_wrapper.sys,
        "argv",
        [
            "run_prime_wrapper.py",
            "--binding-csv",
            str(_binding(tmp_path)),
            "--output",
            str(output),
            "--alleles",
            "A0201",
        ],
    )

    try:
        run_prime_wrapper.main()
    except SystemExit as exc:
        # The native and WSL success paths both exit 0; the simulation path returns.
        assert exc.code == 0, exc.code

    return recorder, planted, output


def _non_wsl_argv0(recorder: _Recorder) -> list[str]:
    return [call[0] for call in recorder.calls if call[0] != "wsl"]


# --------------------------------------------------------------------------------------
# The retired search locations
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_no_planted_prime_is_ever_argv0_of_any_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    """A PRIME in cwd, its parent, the home directory or on PATH must never be run.

    Resolution is compared by realpath against the current directory, so the bare
    relative name `PRIME` and the spelling `./PRIME` are both caught, not just the
    absolute paths.
    """
    recorder, planted, _ = _drive_main(
        tmp_path,
        monkeypatch,
        platform=platform,
        tool_root=None,
        plant="all",
    )
    assert planted, "the decoys must actually have been planted"
    forbidden = {os.path.realpath(p) for p in planted}

    for call in recorder.calls:
        if call[0] == "wsl":
            continue
        resolved = os.path.realpath(call[0])
        assert resolved not in forbidden, (
            f"the wrapper would have executed a planted placeholder: {call!r}"
        )

    # And nothing was handed to the OS to resolve through PATH either.
    assert "PRIME" not in _non_wsl_argv0(recorder), recorder.calls
    assert "./PRIME" not in _non_wsl_argv0(recorder), recorder.calls


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_no_path_lookup_is_attempted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    """`where`/`which PRIME` is gone, so nothing on PATH can be selected.

    Only the PATH entry carries a decoy here, deliberately: with a decoy in the working
    directory as well, the retired code selected that one first and never reached the
    lookup, so this assertion would have held for the wrong reason.
    """
    recorder, planted, _ = _drive_main(
        tmp_path,
        monkeypatch,
        platform=platform,
        tool_root=None,
        plant="path",
    )
    assert planted, "the PATH decoy must actually have been planted"
    for call in recorder.calls:
        assert call[0] not in ("where", "which"), recorder.calls
        assert call[:2] != ["wsl", "which"], recorder.calls
    # The bare name is what a PATH lookup leaves behind as argv[0].
    assert "PRIME" not in _non_wsl_argv0(recorder), recorder.calls
    assert _non_wsl_argv0(recorder) == [], recorder.calls


def test_with_decoys_planted_and_no_installed_prime_the_output_is_simulated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Absent case, unchanged: the simulation fallback still writes simulated=1 rows."""
    _, _, output = _drive_main(
        tmp_path,
        monkeypatch,
        platform="linux",
        tool_root=None,
        plant="all",
    )
    assert output.is_file(), "the simulation fallback must still produce its output"
    header, first = output.read_text(encoding="utf-8").splitlines()[:2]
    assert "simulated" in header.split("\t"), header
    assert first.split("\t")[header.split("\t").index("simulated")] == "1", first


def test_the_absent_case_with_nothing_planted_anywhere_also_simulates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative control for the test above: the decoys are not what causes simulation."""
    recorder, _, output = _drive_main(
        tmp_path,
        monkeypatch,
        platform="linux",
        tool_root=None,
        plant="none",
    )
    assert recorder.calls == [], recorder.calls
    assert output.is_file()
    assert "simulated" in output.read_text(encoding="utf-8").splitlines()[0]


# --------------------------------------------------------------------------------------
# The installer root, which is the one location that may be run
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_the_installer_root_binary_is_used_when_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    """Positive control: the installer's own PRIME2.1/PRIME is run, by absolute path."""
    tool_root = tmp_path / "tools" / "sestrav_external"
    installed = _plant(tool_root / "PRIME2.1" / "PRIME")

    recorder, planted, _ = _drive_main(
        tmp_path,
        monkeypatch,
        platform=platform,
        tool_root=tool_root,
        plant="all",
    )
    runs = [call for call in recorder.calls if call[0] != "wsl"]
    assert len(runs) == 1, recorder.calls
    assert runs[0][0] == str(installed), runs[0]
    assert os.path.isabs(runs[0][0]), runs[0]
    # The decoys were present the whole time and still lost.
    assert os.path.realpath(runs[0][0]) not in {os.path.realpath(p) for p in planted}


def test_the_installer_root_wins_over_a_decoy_in_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ordering is not relied on: the decoy is no longer a candidate at all."""
    tool_root = tmp_path / "tools" / "sestrav_external"
    installed = _plant(tool_root / "PRIME2.1" / "PRIME")
    recorder, _, _ = _drive_main(
        tmp_path,
        monkeypatch,
        platform="linux",
        tool_root=tool_root,
        plant="all",
    )
    assert [call[0] for call in recorder.calls] == [str(installed)], recorder.calls


# --------------------------------------------------------------------------------------
# The candidate list itself
# --------------------------------------------------------------------------------------


def test_the_candidate_list_is_the_installer_root_and_nothing_else(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "declared_root"
    monkeypatch.setenv("SESTRAV_TOOL_ROOT", str(root))
    candidates = run_prime_wrapper.prime_native_candidates()
    expected = os.path.join(str(root), "PRIME2.1", "PRIME")
    assert candidates == [expected, expected + ".exe"], candidates


def test_an_unset_tool_root_falls_back_to_the_installers_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The default must be the installers' own `$HOME/tools/sestrav_external`."""
    home = tmp_path / "home"
    monkeypatch.delenv("SESTRAV_TOOL_ROOT", raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("HOMEDRIVE", raising=False)
    monkeypatch.delenv("HOMEPATH", raising=False)
    candidates = run_prime_wrapper.prime_native_candidates()
    expected = os.path.join(str(home), "tools", "sestrav_external", "PRIME2.1", "PRIME")
    assert candidates[0] == expected, candidates
    assert "~" not in candidates[0], candidates[0]


def test_an_empty_tool_root_falls_back_the_way_the_shell_does(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """install_prime_wsl.sh uses `${SESTRAV_TOOL_ROOT:-...}`, which replaces an empty value."""
    home = tmp_path / "home"
    monkeypatch.setenv("SESTRAV_TOOL_ROOT", "")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("HOMEDRIVE", raising=False)
    monkeypatch.delenv("HOMEPATH", raising=False)
    candidates = run_prime_wrapper.prime_native_candidates()
    assert candidates[0] == os.path.join(
        str(home), "tools", "sestrav_external", "PRIME2.1", "PRIME"
    ), candidates


def test_no_candidate_is_relative_or_names_a_retired_location(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Stated as a property, so a future widening cannot quietly re-admit a search."""
    monkeypatch.setenv("SESTRAV_TOOL_ROOT", str(tmp_path / "declared_root"))
    for candidate in run_prime_wrapper.prime_native_candidates():
        assert os.path.isabs(candidate), candidate
        assert candidate not in ("PRIME", "PRIME.exe", "./PRIME", "./PRIME.exe")
        assert ".." not in Path(candidate).parts, candidate


def test_the_native_and_wsl_routes_name_the_same_layout() -> None:
    """Detection, native execution and WSL execution must not drift apart."""
    assert run_prime_wrapper.PRIME_INSTALL_SUBDIR == "PRIME2.1"
    assert run_prime_wrapper.PRIME_BIN_NAME == "PRIME"
    suffix = f"/{run_prime_wrapper.PRIME_INSTALL_SUBDIR}/{run_prime_wrapper.PRIME_BIN_NAME}"
    assert suffix in run_prime_wrapper.PRIME_WSL_BIN, run_prime_wrapper.PRIME_WSL_BIN
    assert run_prime_wrapper.PRIME_TOOL_ROOT_ENV in run_prime_wrapper.PRIME_WSL_BIN
    # Compared as path parts, because the native default uses the running platform's
    # separator while the WSL constant is always a POSIX string.
    assert Path(run_prime_wrapper.PRIME_DEFAULT_TOOL_ROOT).parts == (
        "~",
        "tools",
        "sestrav_external",
    ), run_prime_wrapper.PRIME_DEFAULT_TOOL_ROOT
    # The WSL constant's own default, with `$HOME` where the native side uses `~`.
    assert "$HOME/tools/sestrav_external" in run_prime_wrapper.PRIME_WSL_BIN


def test_the_retired_search_literals_are_gone_from_the_module() -> None:
    """A direct read of the shipped source, so a reintroduction is caught as source."""
    source = Path(run_prime_wrapper.__file__).read_text(encoding="utf-8")
    code = "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("#"))
    for literal in ['"../PRIME2.1/"', '"~/PRIME2.1/"', '"./"', '"where"', '"which"']:
        assert literal not in code, f"{literal} is back in executable code"
