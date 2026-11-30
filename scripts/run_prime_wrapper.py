"""
SESTRAV PRIME Snakemake Rule Wrapper.
Invokes the PRIME binary the SESTRAV installer placed at its own root, if that file is
there, else generates simulated output based on binding scores. No other location is
searched: see the prime_native_candidates note below for what used to be searched and why it
was removed.
"""

import os
import sys
import argparse
import subprocess
import pandas as pd
import numpy as np
import re


# PRIME is resolved inside WSL by ABSOLUTE PATH and run through an explicit exec.
#
# `wsl.exe CMD ARG...` with no `-e`/`--exec` does not exec CMD. It joins the whole
# thing into a command line and hands it to the default Linux shell, which re-parses
# it, so a Python list and `shell=False` buy nothing on the Linux side. Measured on
# this workstation: `wsl printf "[%s]" "a;b"` prints `[a]` and then fails with
# `/bin/bash: line 1: b: command not found`, and `wsl printf "[%s]" "$(id -u)"`
# prints the expanded uid. The same two argv with `-e` inserted print `[a;b]` and
# `[$(id -u)]` literally. `--output` is not pattern-checked at all and reaches that
# argv, so the missing `-e` was the whole exposure.
#
# A PATH lookup cannot replace it. scripts/install_prime_wsl.sh appends its
# `export PATH=...` to the END of ~/.bashrc, and Ubuntu's stock ~/.bashrc returns
# early when the shell is not interactive, so that line is never reached: the shell
# that `wsl` picks with no `-e` was measured NON-INTERACTIVE, with a PATH
# byte-identical to the `-e` PATH. Hence the installer's own root, with the same
# `SESTRAV_TOOL_ROOT` default the installer uses.
#
# PRIME_WSL_SCRIPT is a CONSTANT. Every caller-controlled value is passed as a
# positional argument after it and read back through "$@", so no input is ever
# interpolated into shell source. PRIME_WSL_PROBE tests the identical path, so
# detection and execution cannot disagree about which file they mean.
PRIME_WSL_BIN = '"${SESTRAV_TOOL_ROOT:-$HOME/tools/sestrav_external}/PRIME2.1/PRIME"'
PRIME_WSL_SCRIPT = f"exec {PRIME_WSL_BIN} " + '"$@"'
PRIME_WSL_PROBE = f"test -x {PRIME_WSL_BIN}"

# Alleles arrive as a comma-separated list of tokens like `HLA-A*02:01` or `A0201`.
# Explicit allowlist, and NO whitespace of any kind. The previous class included
# `\s`, so a bare newline was accepted; Python's `$` also matches just before a
# trailing newline, so `"A0201\nid -u"` got in two separate ways. `\A`/`\Z` closes
# the second. Per-token repetition also rejects an empty token, a leading or
# trailing comma, and a bare comma.
MAX_ALLELES_CHARS = 500
ALLELES_RE = re.compile(r"\A[A-Za-z0-9*:_-]+(?:,[A-Za-z0-9*:_-]+)*\Z")

# The NATIVE (non-WSL) PRIME is resolved at the installer's own root and nowhere else,
# the same location PRIME_WSL_BIN above names: `SESTRAV_TOOL_ROOT`, defaulting to
# `~/tools/sestrav_external`, then `PRIME2.1/PRIME`. Both installers write exactly that
# layout: scripts/install_prime_wsl.sh sets
# `INSTALL_DIR="${SESTRAV_TOOL_ROOT:-$HOME/tools/sestrav_external}"`, extracts the
# archive to `PRIME2.1` and writes `PRIME2.1/PRIME`, and scripts/install_prime_wsl.py
# reads the same variable with the same default and renames the archive root to
# `PRIME2.1`. `os.environ.get(...) or` reproduces the .sh's `:-`, which also falls
# back when the variable is set but empty. The .py does not: its
# `os.environ.get(name, default)` turns a set but empty value into the current
# directory, so the two installers agree on the default only.
#
# Until 2026-11-30 this wrapper instead searched, in order, the CURRENT DIRECTORY, `./`,
# `../PRIME2.1/` and `~/PRIME2.1/`, and then asked `where`/`which PRIME` for the first
# PRIME on PATH, and ran whatever that found. The wrapper is reached from a plain
# `snakemake` run through standardize_outputs.smk, so a file planted at
# `../PRIME2.1/PRIME` or `~/PRIME2.1/PRIME`, a `PRIME.exe` in the working directory on
# Windows (whose search for a bare name includes the working directory unless
# NoDefaultCurrentDirectoryInExePath is set), or a PRIME on any PATH entry ahead of the
# real tool could be executed in its place. A plain `PRIME` in the working directory
# was not itself run: on Linux a bare name is looked up on PATH only, and on Windows
# the extensionless file is not run by its bare name.
#
# Under the installers' default root, none of the four removed directory locations is
# one they write. The PATH lookup is different, and dropping it has a cost. On Windows,
# `where` could not have found a PRIME installed inside WSL: the installers' only
# lasting PATH change is a line appended to `~/.bashrc` inside WSL, and neither touches
# the Windows PATH. But `which` ran on Linux and inside WSL, where a pipeline started
# from an INTERACTIVE shell inherits that line's PATH, because the early return in the
# PRIME_WSL_BIN note above fires only for a non-interactive shell. So a Linux or WSL
# user who installed under a non-default SESTRAV_TOOL_ROOT, and runs the pipeline from
# an interactive shell without exporting that variable, used to get real PRIME through
# `which` and now gets simulated scores (simulated=1, exit 0). Neither installer
# records the variable anywhere, so such an install has to export SESTRAV_TOOL_ROOT at
# run time.
#
# The `.exe` spelling is kept, but only at this one root. Neither installer produces one
# (`PRIME2.1/PRIME` is upstream's bash wrapper, and install_prime_wsl.sh asserts its
# first line names bash), and there is no native Windows installer in this repository,
# so this is the pre-existing affordance narrowed rather than a new search.
PRIME_TOOL_ROOT_ENV = "SESTRAV_TOOL_ROOT"
# Joined rather than written as a literal so the separator is the running platform's:
# `os.path.expanduser` substitutes the home directory and leaves the rest of the string
# alone, so a hard-coded `~/tools/...` would leave a forward slash inside an otherwise
# native Windows path.
PRIME_DEFAULT_TOOL_ROOT = os.path.join("~", "tools", "sestrav_external")
PRIME_INSTALL_SUBDIR = "PRIME2.1"
PRIME_BIN_NAME = "PRIME"


def prime_native_candidates():
    """Return the only paths a native PRIME may be run from, most specific first."""
    root = os.environ.get(PRIME_TOOL_ROOT_ENV) or PRIME_DEFAULT_TOOL_ROOT
    base = os.path.join(os.path.expanduser(root), PRIME_INSTALL_SUBDIR, PRIME_BIN_NAME)
    return [base, base + ".exe"]


def main():
    parser = argparse.ArgumentParser(description="Run PRIME or mock it if missing")
    parser.add_argument("--binding-csv", required=True, help="Input MHC binding stage CSV")
    parser.add_argument("--output", required=True, help="Output PRIME raw txt file")
    parser.add_argument("--alleles", required=True, help="Comma-separated alleles list")
    args = parser.parse_args()

    if not ALLELES_RE.match(args.alleles) or len(args.alleles) > MAX_ALLELES_CHARS:
        sys.exit(
            f"Error: --alleles contains invalid characters or exceeds "
            f"{MAX_ALLELES_CHARS} chars: {args.alleles!r}"
        )

    # 1. Parse peptides from binding file
    if not os.path.isfile(args.binding_csv):
        print(f"Error: binding file not found: {args.binding_csv}")
        sys.exit(1)

    df = pd.read_csv(args.binding_csv)
    peptides = sorted(df["peptide"].dropna().unique())

    # Write temporary peptides file
    temp_peptides_file = args.output + ".pep_temp"
    with open(temp_peptides_file, "w") as f:
        f.write("\n".join(peptides) + "\n")

    # Translate standard alleles to PRIME compact format (e.g. HLA-A*02:01 -> A0201)
    raw_alleles = args.alleles.split(",")
    prime_alleles = []
    for a in raw_alleles:
        clean = a.replace("HLA-", "").replace("*", "").replace(":", "")
        prime_alleles.append(clean)
    alleles_arg = ",".join(prime_alleles)

    # Check whether PRIME is available, at the installer's root ONLY. No relative
    # path, no home-directory guess and no PATH lookup: see the prime_native_candidates
    # note above for the five locations this used to accept, and for the one install
    # the PATH lookup did serve (a non-default root not exported at run time).
    prime_bin = PRIME_BIN_NAME
    prime_found = False
    for candidate in prime_native_candidates():
        if os.path.isfile(candidate):
            prime_bin = candidate
            prime_found = True
            break

    # Check if we can run via WSL on windows
    run_via_wsl = False
    if sys.platform == "win32" and not prime_found:
        try:
            # Probe the exact file the run below will exec, through the same `-e`
            # exec form. The old probe was `wsl which PRIME`, which could not
            # succeed for an installer-placed PRIME: see the PRIME_WSL_BIN note.
            res = subprocess.run(
                ["wsl", "-e", "bash", "-c", PRIME_WSL_PROBE],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if res.returncode == 0:
                prime_bin = "PRIME"
                prime_found = True
                run_via_wsl = True
        except (OSError, subprocess.SubprocessError):
            pass

    if prime_found:
        print(f"[PRIME Wrapper] Running executable: {prime_bin} (WSL={run_via_wsl})")
        # Ensure output directory exists
        os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)

        # Translate paths for WSL if running via WSL
        if run_via_wsl:
            # Convert paths to wsl paths
            def to_wsl(p):
                abs_p = os.path.abspath(p).replace("\\", "/")
                drive = abs_p[0].lower()
                return f"/mnt/{drive}{abs_p[2:]}"

            wsl_pep = to_wsl(temp_peptides_file)
            wsl_out = to_wsl(args.output)
            # Positional arguments only. `prime` is argv[0] for the exec'd binary.
            cmd = [
                "wsl",
                "-e",
                "bash",
                "-c",
                PRIME_WSL_SCRIPT,
                "prime",
                "-i",
                wsl_pep,
                "-o",
                wsl_out,
                "-a",
                alleles_arg,
            ]
        else:
            cmd = [prime_bin, "-i", temp_peptides_file, "-o", args.output, "-a", alleles_arg]

        try:
            print(f"[PRIME Wrapper] Executing: {' '.join(cmd)}")
            # CORRECTED: this note used to read "cmd is a LIST and shell=False, so no
            # shell interpretation occurs". That was FALSE for the WSL branch, which
            # is the only branch that reaches a shell. `shell=False` stops cmd.exe
            # from parsing anything, but `wsl.exe` with no `-e` handed its argv to a
            # Linux shell that re-parsed it, measured above the PRIME_WSL_BIN
            # constant. What is true now: the native branch execs a list with
            # shell=False, and the WSL branch passes `-e bash -c` a CONSTANT script
            # and supplies every caller-controlled value positionally through "$@",
            # so neither branch lets input reach a shell parser. The alleles are
            # additionally pattern-checked and length-capped; researcher-only CLI
            # tool, no web exposure.
            # The bare inline `# nosemgrep` below is deliberate - see the fuller note in
            # run_predig_wrapper.py. The form used here until 2026-08-16 was inert both for its
            # preceding-line placement and for naming the rule path rather than its real id, so
            # this finding surfaced on every scan despite looking suppressed.
            subprocess.run(cmd, check=True)  # nosemgrep
            print("[PRIME Wrapper] Execution completed successfully.")
            # Cleanup temp file
            if os.path.isfile(temp_peptides_file):
                os.remove(temp_peptides_file)
            sys.exit(0)
        # Only a real execution failure falls back to simulation. sys.exit(0)
        # above raises SystemExit, a BaseException, and is unaffected.
        except (OSError, subprocess.SubprocessError) as e:
            print(
                f"[PRIME Wrapper] Executable failed: {e}. Falling back to simulation.",
                file=sys.stderr,
            )

    # Fallback to simulation. The scores below are the binding input plus seeded
    # noise, not PRIME output, and this script still exits 0, so the Snakemake
    # default target is satisfied either way. Every simulated row therefore
    # carries simulated=1, which scripts/standardize_outputs.py turns into
    # prime_simulated in the standardized CSV; real PRIME output has no such column.
    print(
        "[PRIME Wrapper] WARNING: PRIME executable not found or failed. Writing SIMULATED "
        "scores (binding-derived plus seeded noise), not PRIME output.",
        file=sys.stderr,
    )
    np.random.seed(42)

    # We want mock scores that correlate slightly with the presentation_score/affinity if available in binding_csv
    # Look for binding columns (or presentation_score)
    bind_map = {}
    if "presentation_score" in df.columns:
        bind_map = df.groupby("peptide")["presentation_score"].max().to_dict()
    elif "affinity" in df.columns:
        # lower affinity is better, so invert it
        bind_map = (
            df.groupby("peptide")["affinity"]
            .min()
            .apply(lambda x: 1.0 - min(x, 5000) / 5000)
            .to_dict()
        )

    mock_rows = []
    # Write standard PRIME headers
    # columns: peptide, MixMHCpred_score, PRIME_score, pctrank, simulated
    for pep in peptides:
        bind_val = bind_map.get(pep, 0.5)
        # add some noise
        prime_score = max(0.0, min(1.0, bind_val * 0.7 + np.random.normal(0, 0.15)))
        mix_score = max(0.0, min(1.0, bind_val * 0.8 + np.random.normal(0, 0.1)))
        pctrank = max(0.0, min(100.0, (1.0 - mix_score) * 100.0))

        mock_rows.append(
            {
                "peptide": pep,
                "MixMHCpred_score": mix_score,
                "PRIME_score": prime_score,
                "pctrank": pctrank,
                "simulated": 1,
            }
        )

    mock_df = pd.DataFrame(mock_rows)
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    mock_df.to_csv(args.output, sep="\t", index=False)
    print(f"[PRIME Wrapper] Saved simulated PRIME output ({len(mock_df)} rows) to {args.output}")

    # Cleanup temp file
    if os.path.isfile(temp_peptides_file):
        os.remove(temp_peptides_file)


if __name__ == "__main__":
    main()
