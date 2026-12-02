"""The PRIME wrapper's WSL probe must wait a BOUNDED time, and treat a timeout as absent.

The probe `subprocess.run(["wsl", "-e", "bash", "-c", PRIME_WSL_PROBE], ...)` carried no
`timeout=`, so on a machine where WSL is installed but unresponsive it blocked forever.
When this change was built, on 2026-11-30, `wsl.exe -e true` was observed not to return
on the workstation it was built on, and a pre-push run of the full test suite was
recorded blocking for 22 minutes on this call.

A timeout further out does not substitute for one here. Measured on this workstation with
no `wsl` involved: a parent calling `subprocess.run(..., capture_output=True, timeout=2)`
on a child that spawns a 6-second grandchild and exits raises `TimeoutExpired` only after
6.1 seconds, because `run` keeps waiting on the inherited pipe the grandchild holds. So
an outer timeout bounds the process it names, not the descendants holding its pipes.

Every test here stubs `subprocess.run` before `main()` is called. `wsl` is never
invoked in any form, no real PRIME is run, and no planted file is executed: what is
checked is the kwargs the wrapper passes and the branch it then takes. The one
exception is `test_a_real_probe_that_hangs_returns_near_the_bound`, whose stub hands the
probe's own kwargs to the real `subprocess.run` with a stand-in Python script, written
to tmp_path, in place of the `wsl` argv.
"""

import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

import run_prime_wrapper  # noqa: E402


# Generous enough that a real hang would blow it, tight enough to fail the test rather
# than the session. The stubbed probe raises immediately, so a passing run is near zero.
MAX_SECONDS_FOR_A_STUBBED_RUN = 30.0


def _binding(tmp_path: Path) -> Path:
    binding = tmp_path / "binding.csv"
    binding.write_text("peptide,presentation_score\nSIINFEKL,0.9\n", encoding="utf-8")
    return binding


def _drive_main(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_run,
) -> tuple[Path, float]:
    """Run main() on win32 with no native PRIME, returning the output path and elapsed s."""
    monkeypatch.setattr(run_prime_wrapper.sys, "platform", "win32")
    # No native PRIME anywhere, so the WSL probe is reached; the binding CSV and the
    # temp peptides file must still be found.
    real_isfile = run_prime_wrapper.os.path.isfile
    monkeypatch.setattr(
        run_prime_wrapper.os.path,
        "isfile",
        lambda p: False if "PRIME" in str(p) else real_isfile(p),
    )
    monkeypatch.setattr(run_prime_wrapper.subprocess, "run", fake_run)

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

    started = time.monotonic()
    run_prime_wrapper.main()
    return output, time.monotonic() - started


def _probe_recorder(raise_timeout: bool):
    """Return (fake_run, calls). The probe either times out or reports PRIME absent."""
    calls: list[tuple[list[str], dict]] = []

    def fake_run(argv, *args, **kwargs):
        calls.append(([str(part) for part in argv], dict(kwargs)))
        if argv[0] in ("where", "which"):
            # No native PRIME on PATH. The real call passes check=True, and this leg
            # exists only on a tree that still carries the PATH lookup.
            raise subprocess.CalledProcessError(1, argv)
        if list(argv)[:1] == ["wsl"]:
            if raise_timeout:
                raise subprocess.TimeoutExpired(list(argv), kwargs.get("timeout"))
            return subprocess.CompletedProcess(argv, 1)
        return subprocess.CompletedProcess(argv, 0)

    return fake_run, calls


def _probe_calls(calls):
    return [(argv, kwargs) for argv, kwargs in calls if argv[:1] == ["wsl"]]


# --------------------------------------------------------------------------------------
# The bound itself
# --------------------------------------------------------------------------------------


def test_the_probe_is_called_with_a_finite_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_run, calls = _probe_recorder(raise_timeout=False)
    _drive_main(tmp_path, monkeypatch, fake_run)

    probes = _probe_calls(calls)
    assert len(probes) == 1, calls
    argv, kwargs = probes[0]
    assert argv[:4] == ["wsl", "-e", "bash", "-c"], argv
    assert "timeout" in kwargs, f"the probe must pass a timeout: {kwargs!r}"
    timeout = kwargs["timeout"]
    assert timeout is not None, "timeout=None is an unbounded wait"
    assert isinstance(timeout, (int, float)), repr(timeout)
    assert timeout > 0, timeout
    # A bound only counts if it is one a person would wait out. The upper limit is the
    # 180-second timeout tests/test_snakemake_shell_quoting.py's `_run` helper puts on
    # the snakemake process that reaches this wrapper.
    assert timeout <= 180, timeout


def test_the_timeout_constant_is_the_value_passed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The constant is what the module documents, so it must be what is actually used."""
    fake_run, calls = _probe_recorder(raise_timeout=False)
    _drive_main(tmp_path, monkeypatch, fake_run)
    _, kwargs = _probe_calls(calls)[0]
    assert kwargs["timeout"] == run_prime_wrapper.PRIME_WSL_PROBE_TIMEOUT_SECONDS


def test_the_timeout_constant_is_bounded_and_not_generous() -> None:
    value = run_prime_wrapper.PRIME_WSL_PROBE_TIMEOUT_SECONDS
    assert isinstance(value, (int, float)), repr(value)
    assert 0 < value <= 180, value


# --------------------------------------------------------------------------------------
# What the bound waits for
# --------------------------------------------------------------------------------------


def test_the_probe_discards_its_output_rather_than_capturing_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A captured pipe lets any process holding it outlast the bound on Windows.

    `subprocess.run`'s timeout path on Windows kills the child and then calls
    `communicate()` with no timeout, which waits for end-of-file on every captured pipe.
    The probe reads only the return code, so both streams go to DEVNULL. Checked on the
    kwargs, so it holds on every platform; the real-process test below shows the wait.
    """
    fake_run, calls = _probe_recorder(raise_timeout=False)
    _drive_main(tmp_path, monkeypatch, fake_run)

    _, kwargs = _probe_calls(calls)[0]
    assert kwargs.get("stdout") == subprocess.DEVNULL, kwargs
    assert kwargs.get("stderr") == subprocess.DEVNULL, kwargs
    assert not kwargs.get("capture_output"), kwargs
    for stream in ("stdin", "stdout", "stderr"):
        assert kwargs.get(stream) != subprocess.PIPE, (stream, kwargs)


# The stand-in that replaces `wsl`: it starts a grandchild that inherits its stdout and
# stderr and sleeps for a BOUNDED time, then hangs until it is killed. The grandchild is
# the process that would hold a captured pipe open after the kill.
WSL_STAND_IN = """\
import subprocess
import sys
import time

subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep({grandchild_seconds})"],
    stdout=1,
    stderr=2,
)
time.sleep({hang_seconds})
"""
GRANDCHILD_SECONDS = 10
STAND_IN_HANG_SECONDS = 30
# Patched in place of the 20-second bound, so the test is quick.
PATCHED_PROBE_TIMEOUT_SECONDS = 2
# Room for interpreter start-up and the simulation fallback, and still well short of
# the grandchild's lifetime, so a wait on the grandchild cannot pass.
REAL_PROBE_MARGIN_SECONDS = 4.0


def test_a_real_probe_that_hangs_returns_near_the_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A real child that hangs, with a grandchild holding its output, stays bounded.

    The stub hands the wrapper's own probe kwargs to the real `subprocess.run`, with
    `[sys.executable, <stand-in>]` in place of the `wsl` argv, so the timeout, the kill
    and the wait after it are the standard library's own. `kill()` terminates the
    stand-in only; the grandchild survives it and exits on its own.

    This DISCRIMINATES ON WINDOWS ONLY. There, a captured pipe makes `run` wait after
    the kill until the grandchild exits, about GRANDCHILD_SECONDS, and the test fails.
    On POSIX, CPython's timeout path raises at the deadline and then waits for the
    killed child alone, not for its pipes, so the test passes with or without a
    captured pipe and proves only that the bound holds there.
    """
    stand_in = tmp_path / "wsl_stand_in.py"
    stand_in.write_text(
        WSL_STAND_IN.format(
            grandchild_seconds=GRANDCHILD_SECONDS, hang_seconds=STAND_IN_HANG_SECONDS
        ),
        encoding="utf-8",
    )
    # Taken before _drive_main patches subprocess.run, so this is the real function.
    real_run = subprocess.run
    calls: list[tuple[list[str], dict]] = []

    def swap_the_probe_for_the_stand_in(argv, *args, **kwargs):
        calls.append(([str(part) for part in argv], dict(kwargs)))
        if argv[0] in ("where", "which"):
            # No native PRIME on PATH; this leg exists only on a tree that still has it.
            raise subprocess.CalledProcessError(1, argv)
        if list(argv)[:1] == ["wsl"]:
            assert argv[4] == run_prime_wrapper.PRIME_WSL_PROBE, argv
            return real_run([sys.executable, str(stand_in)], *args, **kwargs)
        raise AssertionError(f"nothing may run after a probe that timed out: {argv!r}")

    monkeypatch.setattr(
        run_prime_wrapper, "PRIME_WSL_PROBE_TIMEOUT_SECONDS", PATCHED_PROBE_TIMEOUT_SECONDS
    )
    output, elapsed = _drive_main(tmp_path, monkeypatch, swap_the_probe_for_the_stand_in)

    assert len(_probe_calls(calls)) == 1, calls
    # Positive control: the probe really timed out, rather than the stand-in failing fast.
    err = capsys.readouterr().err
    assert "did not answer within" in err, err
    assert elapsed < PATCHED_PROBE_TIMEOUT_SECONDS + REAL_PROBE_MARGIN_SECONDS, (
        f"main() took {elapsed:.1f}s against a {PATCHED_PROBE_TIMEOUT_SECONDS}s bound"
    )
    assert output.is_file(), "the simulation fallback must still produce its output"
    assert "simulated" in output.read_text(encoding="utf-8").splitlines()[0]


# --------------------------------------------------------------------------------------
# What a timeout means
# --------------------------------------------------------------------------------------


def test_a_probe_timeout_is_treated_as_wsl_prime_not_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """main() must return through the simulation fallback, not raise and not hang."""
    fake_run, calls = _probe_recorder(raise_timeout=True)
    output, elapsed = _drive_main(tmp_path, monkeypatch, fake_run)

    assert elapsed < MAX_SECONDS_FOR_A_STUBBED_RUN, elapsed
    # Exactly one probe, and nothing at all after it: no PRIME was executed.
    assert len(_probe_calls(calls)) == 1, calls
    assert calls[-1][0][:1] == ["wsl"], calls

    assert output.is_file(), "the simulation fallback must still produce its output"
    lines = output.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    assert "simulated" in header, header
    assert lines[1].split("\t")[header.index("simulated")] == "1", lines[1]


def test_a_probe_timeout_prints_a_message_naming_the_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A silent fallback to simulated scores is the failure mode worth announcing."""
    fake_run, _ = _probe_recorder(raise_timeout=True)
    _drive_main(tmp_path, monkeypatch, fake_run)

    err = capsys.readouterr().err
    assert "WSL PRIME probe" in err, err
    assert str(run_prime_wrapper.PRIME_WSL_PROBE_TIMEOUT_SECONDS) in err, err
    # The pre-existing simulation warning must still be there as well.
    assert "SIMULATED" in err, err


def test_timeoutexpired_is_a_subprocesserror_so_the_old_handler_also_caught_it() -> None:
    """The explicit clause is for intent and for the message, not to fix a leak.

    Recorded as a test because the claim is load-bearing for the change being small: if
    this inheritance ever stopped holding, the explicit clause would be the only thing
    standing between a probe timeout and a traceback.
    """
    assert issubclass(subprocess.TimeoutExpired, subprocess.SubprocessError)
    assert not issubclass(subprocess.TimeoutExpired, OSError)


def test_a_probe_that_answers_no_still_falls_back_the_way_it_did(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative control: a plain non-zero probe is not the timeout path."""
    fake_run, calls = _probe_recorder(raise_timeout=False)
    output, _ = _drive_main(tmp_path, monkeypatch, fake_run)
    assert len(_probe_calls(calls)) == 1, calls
    assert output.is_file()
    assert "simulated" in output.read_text(encoding="utf-8").splitlines()[0]


def test_a_probe_that_answers_yes_still_reaches_the_wsl_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Positive control: the bound must not have closed the route it guards."""
    calls: list[tuple[list[str], dict]] = []

    def fake_run(argv, *args, **kwargs):
        calls.append(([str(part) for part in argv], dict(kwargs)))
        if argv[0] in ("where", "which"):
            raise subprocess.CalledProcessError(1, argv)
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(run_prime_wrapper.sys, "platform", "win32")
    real_isfile = run_prime_wrapper.os.path.isfile
    monkeypatch.setattr(
        run_prime_wrapper.os.path,
        "isfile",
        lambda p: False if "PRIME" in str(p) else real_isfile(p),
    )
    monkeypatch.setattr(run_prime_wrapper.subprocess, "run", fake_run)
    output = tmp_path / "out" / "prime_raw.txt"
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

    with pytest.raises(SystemExit) as excinfo:
        run_prime_wrapper.main()
    assert excinfo.value.code == 0, calls

    wsl_calls = [(argv, kwargs) for argv, kwargs in calls if argv[:1] == ["wsl"]]
    assert len(wsl_calls) == 2, calls
    probe_argv, probe_kwargs = wsl_calls[0]
    run_argv, run_kwargs = wsl_calls[1]
    assert probe_argv[4] == run_prime_wrapper.PRIME_WSL_PROBE, probe_argv
    assert probe_kwargs.get("timeout") == run_prime_wrapper.PRIME_WSL_PROBE_TIMEOUT_SECONDS
    # The real run keeps no timeout: a bound there would turn a slow but working PRIME
    # run into silently simulated output. Recorded so a later addition is a decision.
    assert run_argv[4] == run_prime_wrapper.PRIME_WSL_SCRIPT, run_argv
    assert run_kwargs.get("timeout") is None, run_kwargs


def test_the_probe_timeout_does_not_leak_into_the_native_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a non-win32 platform there is no probe at all, so nothing is waited on."""
    fake_run, calls = _probe_recorder(raise_timeout=True)
    monkeypatch.setattr(run_prime_wrapper.sys, "platform", "linux")
    real_isfile = run_prime_wrapper.os.path.isfile
    monkeypatch.setattr(
        run_prime_wrapper.os.path,
        "isfile",
        lambda p: False if "PRIME" in str(p) else real_isfile(p),
    )
    monkeypatch.setattr(run_prime_wrapper.subprocess, "run", fake_run)
    output = tmp_path / "out" / "prime_raw.txt"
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
    run_prime_wrapper.main()
    assert _probe_calls(calls) == [], calls
    assert output.is_file()
