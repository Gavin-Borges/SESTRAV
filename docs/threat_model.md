# SESTRAV Threat Model & Assurance Case

This document is SESTRAV's **assurance case**: it states the project's security
requirements, the threat model and trust boundaries they are defined against, and
a reasoned argument - backed by concrete evidence in the repository - for why the
requirements are met. It satisfies the OpenSSF Best Practices `assurance_case`
criterion (Silver) and supports `security_review` (Gold).

Companion documents: `SECURITY.md` (reporting & response), `docs/security_compliance.md`
(control inventory).

## 1. What SESTRAV is (scope)

SESTRAV is an **offline, locally executed scientific pipeline** that predicts the
immunogenicity of viral peptide epitopes. It is run by researchers on their own
machines or CI. It is **not** a hosted multi-tenant service, stores no user
accounts or credentials, and transmits no user data off the host. An optional
FastAPI microservice and Streamlit demo are developer tools meant for clients on
the same host. `python api/main.py` binds `127.0.0.1`. `streamlit run app/demo.py`
binds `127.0.0.1` from any working directory: streamlit reads the tracked
`app/.streamlit/config.toml` from beside the script it runs, after the user's and
the working directory's config files, so that file's address wins over theirs. A
command-line flag or `STREAMLIT_SERVER_ADDRESS` overrides it. Without that
setting, streamlit 1.66.1 (the demo lock's pin) binds `::`, or `0.0.0.0` where
IPv6 is unavailable, and either accepts connections on every interface. Under
Docker Compose both services bind `0.0.0.0` inside their containers (the demo
image carries the config file, but its `--server.address=0.0.0.0` flag outranks
it), and `docker-compose.yml` publishes their ports on the host's `127.0.0.1`
only.

**Added 2026-11-29: loopback binding does not stop DNS rebinding.** Binding
`127.0.0.1` stops other hosts from connecting, but not a web page the local user
visits. If that page's own name is re-pointed at `127.0.0.1` (DNS rebinding),
the browser connects to the loopback port and sends that name as the `Host`
header. Measured on loopback with streamlit 1.66.1: with `server.allowedHosts`
empty, streamlit's default, a WebSocket handshake shaped that way was accepted,
given a session and sent the script's output; that a browser completes such an
attack is inference. `app/.streamlit/config.toml` now sets
`server.allowedHosts = ["localhost", "127.0.0.1"]`, and the same handshake is
refused with HTTP 403 while `localhost` and `127.0.0.1` still connect. The
option exists from streamlit 1.61.0, the `[demo]` floor in `pyproject.toml`. In
streamlit 1.66.1, the demo lock's pin, it covers the WebSocket only: the demo's
HTTP routes (the page itself and its health endpoint, for example) check no
`Host` and stay readable by such a page, though, with
`server.scriptHealthCheckEnabled` off (its default), none runs a session or the
script.
streamlit 1.67.0, which the floor admits, adds agent API routes under
`/_stcore/agent/`; with `server.enableAgentApi` on (off by default), its
interact and MCP routes run a session over HTTP and refuse a `Host` outside the
list. The WebSocket of a page whose origin streamlit allows is still accepted
on any port: one served from `localhost`, `127.0.0.1` or `0.0.0.0`, from the
hostname of a manually set `browser.serverAddress`, from the machine's internal
or external IP address, or from a `server.corsAllowedOrigins` entry; with
`server.enableCORS` off, any origin. The list stops browsers only: a
client that is not a browser, on this host or on any host that can reach the
port, sends whatever `Host` it likes. The demo image reads the same list, so a
browser that reaches the container by any other name gets no session unless
`--server.allowedHosts`, or the environment variable
`STREAMLIT_SERVER_ALLOWED_HOSTS` (space-separated) or
`STREAMLIT_RUN_SERVER_ALLOWEDHOSTS`, replaces it. The FastAPI service
answers 400 to any `Host` other than `localhost` or `127.0.0.1` (T9).

## 2. Security requirements

1. **Integrity of inputs/outputs.** Untrusted input files (FASTA/CSV/YAML) must
   not be able to corrupt execution or cause unsafe behavior.
2. **Safe deserialization.** Loading model artifacts must not allow arbitrary code
   execution.
3. **No code/command injection.** No execution path may pass untrusted data to a
   shell or to `eval`/`exec`.
4. **Supply-chain integrity.** Dependencies must be pinned and verified; new
   vulnerable dependencies must be blocked and known ones remediated on an SLA.
5. **No secret/PII leakage.** No credentials, keys, or PII/PHI in the repository
   or outputs.
6. **Release integrity.** Released artifacts must be verifiable by consumers.

## 3. Trust boundaries

| Boundary | Trusted | Untrusted |
| --- | --- | --- |
| Input files | the operator running the tool | the *content* of FASTA/CSV/YAML files |
| Model artifacts | artifacts produced by the project's own training | arbitrary pickles from third parties |
| Dependencies | hash-pinned versions in the lockfiles | any unpinned/unknown package version |
| Network | GitHub/PyPI over TLS | any other inbound/outbound connection (none made by the tool) |
| Optional service | loopback clients on the same host | any remote network client (not reachable on the loopback launch paths in section 1); a web page the local user's browser loads, which can reach loopback by DNS rebinding (section 1, T8 and T9) |

## 4. Threats and mitigations (the argument)

| # | Threat (STRIDE) | Mitigation | Evidence |
| --- | --- | --- | --- |
| T1 | **Tampering** - malformed FASTA/CSV/config corrupts a run | Pydantic schema validation (`SestravConfig`); length/alphabet validation of peptides; property-based fuzzing of parsers | `docs/security_compliance.md` §4-5; `tests/test_fuzz.py`; `fuzzing.yml` |
| T2 | **Elevation of privilege** - arbitrary code execution via malicious model file | joblib models: `load_verified_joblib` reads the file once and, under its default `required_checksum=True`, unpickles those bytes only if their SHA-256 matches the artifact's entry in its checksum manifest; the ERROR-severity semgrep rule `sestrav-require-verified-joblib-load`, run on pull requests to `main` by the `Semgrep Custom Rules (blocking)` job (not a required status check), flags a direct `joblib.load(...)` call and both spellings of the opt-out, `load_verified_joblib(..., required_checksum=False)` and `read_verified_bytes(..., required=False)`, with any flag other than the literal `True` (a name or expression, the third positional argument, or an unpacked mapping), in the code it scans (`.semgrepignore` leaves out `tests/`). Not covered: the manifest is unsigned and by default sits beside the artifact, so this detects a corrupted or replaced model file, not an attacker who can write both. Torch checkpoints: `torch.load(..., weights_only=True)`; they do not get the single read yet (where their checksum is verified, `torch.load` reopens the path afterwards, and `ModelRegistry.load` verifies none). `ModelRegistry`'s expected-feature check runs after the model is deserialized, so it is no defence against code execution | `src/artifact_integrity.py`; `tests/test_load_verified_joblib_reads_once.py`; `semgrep-rules/sestrav-custom.yml`; `tests/test_torch_load_weights_only.py`; Bandit B614 fix in `CHANGELOG.md` |
| T3 | **Elevation of privilege** - command/shell injection | No `shell=True`; no `eval`/`exec`; external-tool wrappers use argv-list form with constant/CLI-sourced args | `SECURITY.md` Risk-Acceptance Register; `security.yml` (Bandit/Semgrep) |
| T4 | **Tampering** - compromised dependency | Hash-pinned lockfiles (`--require-hashes`); `dependency-review.yml` flags vulnerable deps in PRs (advisory - it fails its own job but is not a required status check, so it does not gate the merge button); Dependabot + `pip-audit` monitor; SLA in `SECURITY.md` | `.github/workflows/dependency-review.yml`; `.github/dependabot.yml`; `environments/requirements.lock` |
| T5 | **Information disclosure** - secret/PII leak | No credential store; `pii_scan.yml` has two halves: a diff-scoped pre-merge gate over added lines, and a content-scoped weekly sweep that checks tracked CONTENT for workstation absolute paths and for AI-footprint files. The sweep fetches `refs/heads/main`, `refs/heads/release/*` and `refs/tags/*`, so it reaches main, the release branches and every tag, not every published branch; its AI-footprint list mirrors the AI-assistant, session-state and prompt entries of `BLOCKED_PATTERNS` in `scripts/hooks/pre-commit` and its exemptions mirror that hook's `PATH_SCAN_EXEMPT`, but it does not carry the hook's credential-file entries (`.key`, `.pem`, `.p12`, `.pfx`, `.env`). The sweep is a detection control: it prevents and detects the next leak, it does not un-publish one that is already public; `.gitignore` catch-alls for key/cert/db files | `.github/workflows/pii_scan.yml`; `scripts/hooks/pre-commit`; `SECURITY.md` (PII/PHI section) |
| T6 | **Spoofing/Tampering** - tampered release | SHA-256 integrity manifests today; cryptographic signing of releases/tags (in progress, see `ROADMAP.md`) | `src/release_bundle.py`; `SECURITY.md` |
| T7 | **Information disclosure** - accidental network exposure of the optional service | `python api/main.py` binds `127.0.0.1`; `streamlit run app/demo.py` binds `127.0.0.1` from any working directory through the tracked `app/.streamlit/config.toml`, which streamlit reads beside the script and which also sets `server.allowedHosts = ["localhost", "127.0.0.1"]` (T8), `server.enableCORS = true`, `server.corsAllowedOrigins = []`, `browser.serverAddress = "127.0.0.1"`, `server.scriptHealthCheckEnabled = false`, `global.developmentMode = false`, `client.showErrorDetails = "none"`, `browser.gatherUsageStats = false` and `server.showEmailPrompt = false`, and `tests/test_streamlit_config_binds_loopback.py` fails if the address or any of those values moves; a command-line flag or `STREAMLIT_SERVER_ADDRESS` overrides that file; Docker Compose publishes both ports on the host's `127.0.0.1` only | `app/.streamlit/config.toml`; `tests/test_streamlit_config_binds_loopback.py`; `api/main.py`; `docker-compose.yml` |
| T8 | **Spoofing/Information disclosure** - a web page the local user visits reaches a loopback-bound service by DNS rebinding (section 1) | Demo: `server.allowedHosts = ["localhost", "127.0.0.1"]` in `app/.streamlit/config.toml` refuses the session WebSocket for any other `Host` (streamlit 1.61.0 or later, the `[demo]` floor); in streamlit 1.66.1, the demo lock's pin, its HTTP routes check no `Host` (1.67.0's agent API interact and MCP routes refuse a `Host` outside the list when that API is on), and the list stops browsers only, not a client that sets its own `Host`. FastAPI service: T9 | `app/.streamlit/config.toml`; `tests/test_streamlit_config_binds_loopback.py`; `pyproject.toml` |
| T9 | **Information disclosure** - a web page the local user visits reads the FastAPI service by DNS rebinding (section 1): once its own hostname resolves to `127.0.0.1`, its requests to the service would be same-origin to the browser. Binding to loopback stops other hosts, not pages in the local user's browser | Since 2026-11-29 the FastAPI service answers 400 to any request whose `Host` header does not name `localhost` or `127.0.0.1` (with or without a port), using Starlette's `TrustedHostMiddleware`: a rebound request still carries the page's own hostname. Started on `127.0.0.1` with fastapi 0.163.2, starlette 1.3.1 and uvicorn 0.54.0, the versions locked then, the service answered 200 to a foreign `Host` before the change and 400 after it, while `localhost` and `127.0.0.1` still got 200, and it answered the same on fastapi 0.165.0 with starlette 1.10.0, locked next, and with starlette 1.11.2, locked since; that a browser completes such an attack was not measured. Starlette 1.10.0 and 1.11.2 compare the name lowercased and require an all-digit port, so they allow `LOCALHOST` and refuse `localhost:evil`, both the reverse of 1.3.1. The list is not access control: a client that sends `localhost` or `127.0.0.1` as its `Host` is served. This covers `api/main.py` only; the demo's WebSocket is T8 | `api/main.py` (`_ALLOWED_HOSTS`); `tests/test_api_trusted_host.py` |

## 5. Residual risks (accepted)

- Complex upstream dependencies may carry advisories that are unreachable from SESTRAV
  or have no available patch; these are risk-assessed and logged in the
  **Risk-Acceptance Register** in `SECURITY.md` (e.g. the `mcp` SDK transport
  advisories, which reach the dependency closure only as a transitive dev/CI dependency
  of `semgrep` and are unreachable because SESTRAV never starts an MCP server).
  CVE-2025-3000 in PyTorch JIT was previously the example here; it was **resolved on
  2026-08-05** by upgrading to `torch 2.13.0`, the first patched release, and is no
  longer risk-accepted.
- Release **signing** (authenticity) is being added; until then, integrity is
  provided by SHA-256 manifests over TLS-delivered GitHub Releases.

## 6. Verification

The argument above is continuously checked: static analysis (Bandit, CodeQL,
Semgrep) and dynamic analysis (Hypothesis fuzzing) run in CI on every push to
`main`, and dependency monitoring runs continuously. See `security.yml`,
`fuzzing.yml`, and `scorecard.yml`.
