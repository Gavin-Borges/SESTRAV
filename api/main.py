"""
SESTRAV 2.0 - FastAPI Microservice

Endpoints
---------
POST /score         Score a single peptide-allele pair.
GET  /health        Liveness probe; 200 even when no model is loaded (degraded). Also
                    degraded once the MHCflurry presentation predictor failed to load.
GET  /ready         Readiness probe; same body as /health, 503 until the model loads.
GET  /model-card    Version metadata and training parameters.
GET  /provenance    Dataset checksums and Zenodo DOI.

Security
--------
- Pydantic schemas enforce IUPAC amino acid regex and length 8-11.
- HLA allele validated against the canonical NetMHCpan 4.1 format.
- Models loaded once via the ModelManager singleton: the RF model, feature config and
  binding panel at startup, and the MHCflurry presentation predictor on the first /score
  that needs it. No request reloads a model from disk, and a failed load is not retried,
  even a transient one. After a failed MHCflurry load, binding_score stays null, and
  /health reports the failure, until the server restarts, so restart it after installing
  MHCflurry or its model data by the verified route in README.md ("MHCflurry model data").
- No shell=True, no eval()/exec(), no arbitrary code paths.
- A request whose Host header is not on _ALLOWED_HOSTS gets 400 (DNS rebinding).
- A request body over _MAX_REQUEST_BODY_BYTES gets 413 with Connection: close, so the
  server closes the connection once the 413 is sent instead of reading on.
- Any response the app's own middleware starts before the request body has been received
  in full, the Host check's 400 included, carries Connection: close for the same reason.
- A 422 names what was wrong and never repeats the rejected value, which JSON can hold
  but a JSON response cannot always carry (see _request_validation_error).

Performance
-----------
- Singleton pattern ensures the RF model is deserialized exactly once.
- Feature extraction is vectorised through src.features.compute_features.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Awaitable, Callable, MutableMapping
from contextlib import asynccontextmanager
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

logger = logging.getLogger("sestrav-api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# ---------------------------------------------------------------------------
# Log hygiene (CWE-117 log injection; CodeQL py/log-injection)
# ---------------------------------------------------------------------------
# This module is the project's only HTTP entrypoint, so every request-derived
# value that reaches a log record reaches it from here. The record format is
# "%(asctime)s [%(levelname)s] %(message)s" - one line per record - so a CR or
# LF inside an interpolated field lets a caller append a second, fully-formed
# line to the log. That is how a fabricated ERROR gets into an audit trail, or
# how a real one gets pushed out of view.
#
# On reachability, honestly: this is NOT exploitable today. Both request fields
# carry anchored Pydantic patterns (_IUPAC_PATTERN, _ALLELE_PATTERN below), and
# pydantic 2.13.4 compiles them with the Rust regex engine, which rejected every
# CR/LF payload tested against them. But that protection is incidental rather
# than designed, and it is engine-dependent: the identical anchored pattern
# under Python's own `re.match` ACCEPTS a trailing newline (`re.fullmatch` does
# not). Widening _ALLELE_PATTERN to admit HLA-C or three-field alleles like
# 02:01:01 is a routine change that would not obviously look like re-opening a
# log-forging hole. This sanitizer exists so that day stays a non-event.
#
# Truncation is a second, independent control: it bounds one record so an
# oversized field cannot flood the log or push older lines out of retention.

_LOG_FIELD_MAX_CHARS = 200


def _sanitize_for_log(value: object) -> str:
    """Renders a request-derived value safe to interpolate into a log record.

    Strips CRLF, bare LF and bare CR, then truncates. The bare CR is deliberate:
    CodeQL's published remediation for this rule strips only "\\r\\n" and "\\n",
    yet a lone CR still opens a new line in many log viewers and terminals.
    """
    text = str(value).replace("\r\n", "").replace("\n", "").replace("\r", "")
    if len(text) > _LOG_FIELD_MAX_CHARS:
        text = text[:_LOG_FIELD_MAX_CHARS] + "...[truncated]"
    return text


# ---------------------------------------------------------------------------
# Paths (relative to project root; mount the repo root as the working dir)
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_CHECKSUM_FILE = _PROJECT_ROOT / "models" / "model_artifact_checksums.json"
_CONFIG_PATH = _PROJECT_ROOT / "config.yaml"
# Tracked v5 corpus. The historical root filename immunogenicity_dataset.csv
# is reserved for scripts/verify_tier_a_provenance.py, which git-shows it at
# 69e0e5c on purpose and must not be "fixed" to this path.
_TRAINING_DATASET_PATH = _PROJECT_ROOT / "data" / "immunogenicity_dataset_v5.csv"

# No archival DOI has been minted yet; the API reports null rather than a fake
# placeholder. Set this to the real DOI (e.g. "10.5281/zenodo.NNNNNNN") once the
# Zenodo record exists.
_ZENODO_DOI: str | None = None

# Single source of truth for the served version: the installed package metadata
# (pyproject [project].version), with a fallback for uninstalled/source runs.
try:
    _APP_VERSION = version("sestrav")
except PackageNotFoundError:  # pragma: no cover - only when run from an uninstalled tree
    _APP_VERSION = "2.0.3"


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

_IUPAC_PATTERN = r"^[ACDEFGHIKLMNPQRSTVWY]{8,11}$"
# [0-9], never \d: pydantic's pattern check and Python's re both read \d as any
# Unicode decimal digit, so an allele spelled with Arabic-Indic or fullwidth
# digits validated, reached MHCflurry unchanged and was echoed in the response.
_ALLELE_PATTERN = r"^HLA-[AB]\*[0-9]{2}:[0-9]{2}$"


class PeptideInput(BaseModel):
    sequence: str = Field(
        ...,
        pattern=_IUPAC_PATTERN,
        description="Peptide sequence - 8 to 11 uppercase IUPAC amino acids.",
        examples=["GILGFVFTL"],
    )
    allele: str = Field(
        ...,
        pattern=_ALLELE_PATTERN,
        description="HLA allele in NetMHCpan format, e.g. HLA-A*02:01.",
        examples=["HLA-A*02:01"],
    )


class ScoreResponse(BaseModel):
    sequence: str
    allele: str
    immunogenicity_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="SESTRAV immunogenicity probability [0, 1].",
    )
    binding_score: float | None = Field(
        None,
        description="MHCflurry presentation_score [0, 1]; None when MHCflurry unavailable.",
    )
    rank: str = Field(..., description="Qualitative rank: HIGH / MEDIUM / LOW.")
    model_version: str
    calibration_note: str = Field(
        (
            "immunogenicity_score is the raw RF predict_proba output. It is NOT passed "
            "through the isotonic calibrator (models/isotonic_calibrator.joblib) or the "
            "per-virus calibration path that the CLI (`sestrav predict`) and pipeline.py "
            "apply. The HIGH/MEDIUM/LOW thresholds (0.70 / 0.40) are applied to this "
            "uncalibrated score, so the same peptide can rank differently here than "
            "through the CLI."
        ),
        description="Discloses that this endpoint returns uncalibrated probabilities (NEW-CAL).",
    )


class ModelCard(BaseModel):
    name: str
    version: str
    feature_mode: str
    training_dataset: str
    cv_folds: int
    contamination_disclosure: str


class ProvenanceInfo(BaseModel):
    dataset_sha256: str | None
    zenodo_doi: str | None
    checksum_manifest: dict[str, Any]


# ---------------------------------------------------------------------------
# Model singleton
# ---------------------------------------------------------------------------

from src.core.config import SestravConfig
from src.core.model_registry import ModelRegistry


def _registry_model_name(configured_path: Path) -> str:
    """Return a models/-relative name while preserving nested directories."""
    models_dir = (_PROJECT_ROOT / "models").resolve()
    if configured_path.is_absolute():
        try:
            return str(configured_path.resolve().relative_to(models_dir))
        except ValueError as exc:
            raise ValueError(
                f"Configured model path escapes models/ directory: {configured_path!s}"
            ) from exc

    try:
        return str(configured_path.relative_to("models"))
    except ValueError:
        return str(configured_path)


class ModelManager:
    """Loads and holds the RF model and feature config exactly once."""

    _instance: "ModelManager | None" = None
    _loaded: bool = False
    _configured_model_path: Path | None = None
    _load_error: str | None = None
    _presentation_lock: threading.Lock
    _presentation_predictor: Any = None
    _presentation_load_error: str | None = None
    _presentation_load_error_type: str | None = None

    def __new__(cls) -> "ModelManager":
        if cls._instance is None:
            obj = super().__new__(cls)
            obj._loaded = False
            obj._configured_model_path = None
            obj._load_error = None
            obj._presentation_lock = threading.Lock()
            obj._presentation_predictor = None
            obj._presentation_load_error = None
            obj._presentation_load_error_type = None
            cls._instance = obj
        return cls._instance

    def load(self) -> None:
        if self._loaded:
            return
        self._configured_model_path = None
        self._load_error = None
        import sys

        # Ensure the project root is importable as a package source
        project_root = str(_PROJECT_ROOT)
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        # Initialize config and registry. _CONFIG_PATH, not the bare SestravConfig.load(),
        # whose default "config.yaml" resolves against the current working directory: this
        # call runs BEFORE the model load below, so a wrong cwd failed here first and the
        # registry fix alone would not have made startup cwd-independent.
        self.config = SestravConfig.load(_CONFIG_PATH)
        self._configured_model_path = self.config.model_path
        self.registry = ModelRegistry(self.config)

        logger.info("Loading RF model ...")
        # Load verified model from registry - the canonical model_path from config.yaml
        # (rf_31feature_integrated.joblib for the v5 production scorer).
        self.rf_model = self.registry.load(_registry_model_name(self.config.model_path))
        logger.info("RF model loaded successfully.")

        # Load feature config for column ordering
        feat_config_path = self.registry.resolve_model("feature_config.json")
        if feat_config_path.exists():
            with feat_config_path.open("r", encoding="utf-8") as fh:
                self.feature_config: dict[str, Any] = json.load(fh)
        else:
            self.feature_config = {}

        # Load the ten-allele binding panel once (D31 fix). This is the ONLY
        # mechanism that populates the model's bind_* feature block: the panel
        # is FIXED (docs/paper.md Section 2.2, "Ten MHC binding affinity features"), so this is a lookup keyed by
        # peptide alone, not by the caller's requested allele.
        logger.info("Loading binding panel matrix ...")
        binding_matrix_path = _PROJECT_ROOT / "models" / "peptide_binding_matrix_v5.csv"
        import pandas as pd

        binding_df = pd.read_csv(binding_matrix_path)
        from src.features import BINDING_ALLELE_COLUMNS

        self.binding_matrix: dict[str, dict[str, float]] = (
            binding_df.set_index("peptide")[BINDING_ALLELE_COLUMNS].to_dict(orient="index")
        )
        logger.info(f"Binding panel matrix loaded: {len(self.binding_matrix)} peptides.")

        self._loaded = True

    @property
    def is_ready(self) -> bool:
        return self._loaded

    @property
    def configured_model_path(self) -> str | None:
        if self._configured_model_path is None:
            return None
        return self._configured_model_path.as_posix()

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def record_load_failure(self, exc: Exception) -> None:
        self._loaded = False
        path = self.configured_model_path
        if path is None:
            self._load_error = f"{type(exc).__name__} before the model path was loaded"
        else:
            self._load_error = (
                f"{type(exc).__name__} while loading configured model path {path!r}"
            )

    @property
    def presentation_failure_reason(self) -> str | None:
        """/health's reason once the one-time MHCflurry load has failed, else None.

        None also covers a load not yet attempted: the predictor loads on the first
        /score that reaches it, so until then its state is unknown, not failed. Checked
        with `is not None`, since a failure's message can be empty. Names the exception
        type only, as the RF load reason does: mhcflurry's message for missing model
        data quotes the local downloads path.
        """
        if self._presentation_load_error is None:
            return None
        return (
            f"{self._presentation_load_error_type or 'Exception'} while loading the "
            "MHCflurry presentation predictor; binding_score stays null until the "
            "server restarts."
        )

    def presentation_score(self, sequence: str, allele: str) -> float:
        """MHCflurry presentation_score for one peptide-allele pair.

        Class1PresentationPredictor.load() deserializes the predictor from MHCflurry's
        downloaded models directory, so it runs on the first call only and the predictor
        is reused. A failed import or load is not retried: every later call re-raises its
        message, so the caller logs the same line without touching the disk again. That is
        the expected path in the container, since Dockerfile.api never fetches the weights.
        A transient failure is cached the same way, so only a restart picks up a repaired
        install. An error from predict() itself is not cached: it fails that call only.

        The lock also serializes predict(), because predict() mutates the shared
        predictor: in mhcflurry 2.2.1 it builds each network on first use, publishing
        it before its weights are set, and rewrites the allele embedding on every call.
        """
        with self._presentation_lock:
            if self._presentation_load_error is not None:
                raise PresentationPredictorUnavailable(self._presentation_load_error)
            if self._presentation_predictor is None:
                try:
                    from mhcflurry import Class1PresentationPredictor

                    self._presentation_predictor = Class1PresentationPredictor.load()
                except Exception as exc:
                    self._presentation_load_error = str(exc)
                    self._presentation_load_error_type = type(exc).__name__
                    raise
            result = self._presentation_predictor.predict(
                peptides=[sequence],
                alleles=[allele],
                include_affinity_percentile=False,
            )
        return float(result["presentation_score"].iloc[0])


class PresentationPredictorUnavailable(RuntimeError):
    """Re-raised, with the original message, after the one-time MHCflurry load failed."""


_manager = ModelManager()


class PeptideNotInPanelError(Exception):
    """Raised when a peptide has no row in the ten-allele binding panel.

    docs/claims_register.md D31: the panel is a FIXED ten-allele set and the
    bind_* features are defined as a precomputed per-peptide lookup over it
    (docs/paper.md Section 2.2, "Ten MHC binding affinity features"), with
    peptides absent from the matrix receiving zero. Populating the block by
    any other route - broadcasting one live MHCflurry call across the ten
    columns, or one-hotting the requested allele - would fabricate values the
    model was never trained on, so a panel miss cannot be repaired at request
    time and is reported explicitly instead of silently zero-filled, which
    would be indistinguishable from a genuine all-low-affinity panel match.

    Note this does NOT rest on MHCflurry being unavailable: it is declared in
    [project].dependencies, so `pip install ".[api]"` does install it. What
    Dockerfile.api never does is fetch its model weights
    (`mhcflurry-downloads fetch`), which is why the informational call in
    _score_peptide is still expected to fail in the shipped container.
    """


# ---------------------------------------------------------------------------
# Helper: compute features and score
# ---------------------------------------------------------------------------


def _score_peptide(sequence: str, allele: str) -> tuple[float, float | None]:
    """Returns (immunogenicity_score, binding_score | None).

    binding_score is a best-effort, informational MHCflurry call for the
    caller's specific allele - it is NOT what feeds the model. The model's
    bind_* feature block is always populated from the fixed ten-allele panel
    matrix (see PeptideNotInPanelError), independent of whether this call
    succeeds. Raises PeptideNotInPanelError if the peptide has no panel row.
    """
    import sys

    project_root = str(_PROJECT_ROOT)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    from src.features import compute_features, FEATURE_COLUMNS_31

    panel_row = _manager.binding_matrix.get(sequence)
    if panel_row is None:
        raise PeptideNotInPanelError(sequence)

    # Best-effort informational value for ScoreResponse.binding_score. Failure
    # here does not affect the feature vector below.
    binding_score: float | None = None
    try:
        binding_score = _manager.presentation_score(sequence, allele)
    except Exception as exc:
        # Same CWE-117 path as the /score handler: `sequence` and `allele` are
        # this call's arguments, so a predictor error message can quote them
        # back into the record. Sanitized for the same reason.
        logger.info(
            "MHCflurry unavailable for the informational binding_score field: %s",
            _sanitize_for_log(exc),
        )

    feat_dict = compute_features(sequence, binding_score=0.0)
    feat_dict.update(panel_row)

    # rf_31feature_integrated.joblib expects FEATURE_COLUMNS_31:
    # 20 physicochemical (p4-p8 x 4 properties) + 10 per-allele binding columns
    # (from the fixed panel lookup above) + peptide_length.
    feature_vector = np.array(
        [feat_dict.get(col, 0.0) for col in FEATURE_COLUMNS_31],
        dtype=np.float64,
    ).reshape(1, -1)

    proba = float(_manager.rf_model.predict_proba(feature_vector)[0, 1])
    return proba, binding_score


def _rank_label(score: float) -> str:
    """Buckets a RAW (uncalibrated) predict_proba score. Unlike the CLI/pipeline
    path, this endpoint never applies models/isotonic_calibrator.joblib or a
    per-virus calibrator - see ScoreResponse.calibration_note (NEW-CAL)."""
    if score >= 0.70:
        return "HIGH"
    if score >= 0.40:
        return "MEDIUM"
    return "LOW"


# ---------------------------------------------------------------------------
# App lifespan (startup / shutdown)
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        _manager.load()
    except Exception as exc:
        _manager.record_load_failure(exc)
        logger.error(
            "Model startup load failed; API is serving in degraded mode: %s",
            _sanitize_for_log(exc),
        )
    yield


# ---------------------------------------------------------------------------
# Request body size cap
# ---------------------------------------------------------------------------
# Nothing else bounds a request body: uvicorn sets no body-size limit and
# Starlette's Request.body() reads every chunk. Measured on fastapi 0.163.2,
# starlette 1.3.1 and uvicorn 0.54.0, the versions locked before this cap, a
# 64 MiB /score body with an oversized "sequence" was read in full, sent with or
# without Content-Length, and answered 422 with that value echoed, 64.0 MiB
# long. fastapi 0.165.0, locked since, has a max_body_size option that is off
# unless set, and this app does not set it: on those pins, with this cap taken
# out, a 4 MiB body was still read in full and echoed.
#
# PeptideInput bounds what the model reads, not the body: unknown keys are
# ignored, whitespace is free and a key may repeat. The longest body carrying
# only the two fields is 229 bytes, every character of both keys and values
# written as a JSON escape; the README example is 47 bytes. 16 KiB is more
# than 64 times those 229 bytes. No setting widens it.
_MAX_REQUEST_BODY_BYTES = 16 * 1024

# ASGI types as starlette.types spells them, written out because starlette is
# not a declared dependency (see the TrustedHostMiddleware import above).
_ASGIScope = MutableMapping[str, Any]
_ASGIMessage = MutableMapping[str, Any]
_ASGIReceive = Callable[[], Awaitable[_ASGIMessage]]
_ASGISend = Callable[[_ASGIMessage], Awaitable[None]]
_ASGIApp = Callable[[_ASGIScope, _ASGIReceive, _ASGISend], Awaitable[None]]


async def _send_plain_text(send: _ASGISend, status_code: int, text: str) -> None:
    """Sends a refusal that closes the connection.

    Every caller answers before the request body has been read in full, or on its
    final chunk. On a keep-alive connection uvicorn otherwise goes on reading and
    discarding whatever body the client still sends, with no limit; given
    Connection: close, it closes the connection once the response is sent. A
    client still uploading may then see the connection reset instead of reading
    the response. CloseOnUnreadBodyMiddleware would add the header to most of
    these refusals anyway, but not to a 413 sent on the final chunk, which has by
    then been received; the header is set here so every refusal carries it.
    """
    body = text.encode("ascii")
    await send(
        {
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"connection", b"close"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class BodySizeLimitMiddleware:
    """Answers 413 to an HTTP request whose body is larger than max_body_bytes.

    A Content-Length over the cap is refused before any body is read, and a
    Content-Length that is repeated or not all digits gets 400. Otherwise the
    body is read here, counted chunk by chunk, and 413 is sent as soon as the
    count passes the cap, whatever Content-Length said or whether it was sent.
    The app is called only with a complete body within the cap, replayed as
    one message, so it has never started a response when a 413 is sent. Each
    refusal closes the connection (see _send_plain_text).
    """

    def __init__(self, app: _ASGIApp, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: _ASGIScope, receive: _ASGIReceive, send: _ASGISend) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = [value for name, value in scope["headers"] if name.lower() == b"content-length"]
        if declared:
            if len(declared) > 1 or not declared[0].isdigit():
                await _send_plain_text(send, 400, "Invalid Content-Length header")
                return
            digits = declared[0].lstrip(b"0") or b"0"
            if len(digits) > len(str(self.max_body_bytes)) or int(digits) > self.max_body_bytes:
                await _send_plain_text(send, 413, self._too_large())
                return

        chunks: list[bytes] = []
        received = 0
        more_body = True
        while more_body:
            message = await receive()
            if message["type"] != "http.request":
                return  # http.disconnect: the client has gone, so nothing is sent.
            chunk = message.get("body", b"")
            received += len(chunk)
            if received > self.max_body_bytes:
                await _send_plain_text(send, 413, self._too_large())
                return
            chunks.append(chunk)
            more_body = message.get("more_body", False)

        replayed = False

        async def replay() -> _ASGIMessage:
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        await self.app(scope, replay, send)

    def _too_large(self) -> str:
        return f"Request body is larger than {self.max_body_bytes} bytes"


def _says_close(headers: list[Any]) -> bool:
    """True if a Connection header among `headers` already carries the close token."""
    for name, value in headers:
        if bytes(name).lower() == b"connection":
            if b"close" in (token.strip().lower() for token in bytes(value).split(b",")):
                return True
    return False


class CloseOnUnreadBodyMiddleware:
    """Adds Connection: close to a response that starts before the request body has
    been received in full.

    On a keep-alive connection uvicorn goes on reading and discarding whatever body
    the client still sends after such a response, with no limit; given Connection:
    close, it closes the connection once the response is sent. "Received in full"
    means the server has handed over the request's final http.request message
    (more_body false), so a response sent before that closes even a request that
    had no body. Nothing else changes: a response that starts after that message, a
    start whose Connection header already says close, every message other than
    http.response.start, and every scope other than http pass through as they are.
    """

    def __init__(self, app: _ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: _ASGIScope, receive: _ASGIReceive, send: _ASGISend) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        body_received = False

        async def tracking_receive() -> _ASGIMessage:
            nonlocal body_received
            message = await receive()
            if message["type"] == "http.request" and not message.get("more_body", False):
                body_received = True
            return message

        async def closing_send(message: _ASGIMessage) -> None:
            if message["type"] == "http.response.start" and not body_received:
                headers = list(message.get("headers", []))
                if not _says_close(headers):
                    message = {**message, "headers": [*headers, (b"connection", b"close")]}
            await send(message)

        await self.app(scope, tracking_receive, closing_send)


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="SESTRAV 2.0 Immunogenicity Scoring API",
    version=_APP_VERSION,
    description=(
        "T-cell epitope immunogenicity prediction pipeline. "
        "**Research use only - not for clinical decision-making.** "
        "See /model-card for contamination disclosure."
    ),
    lifespan=lifespan,
)

# Added before TrustedHostMiddleware on purpose: add_middleware puts each new
# middleware outside those already added, so the Host check below runs first.
# A foreign Host gets 400 before the app reads any of its body, whatever its
# size, and only a loopback Host's body is counted here. That 400 is
# Starlette's and sets no Connection header; CloseOnUnreadBodyMiddleware, added
# last below, closes the connection after it.
app.add_middleware(BodySizeLimitMiddleware, max_body_bytes=_MAX_REQUEST_BODY_BYTES)

# Host header allow-list (DNS rebinding). Binding to 127.0.0.1 keeps other
# machines out, not a web page the local user visits: a page on
# attacker.example that re-resolves its own name to 127.0.0.1 would have its
# requests to this port treated as same-origin by the browser, and could read
# every route. That a browser completes such an attack was not measured; what
# was measured is that, without this check, the server answered 200 to such a
# Host. A rebound request still carries `Host: attacker.example`, so anything
# but the names a local client uses gets 400 here.
#
# Starlette's TrustedHostMiddleware (which fastapi.middleware.trustedhost
# re-exports) reads the Host, in starlette 1.11.2, the locked version, as a
# name and an optional all-digit port, lowercases the name and compares it
# exactly with each listed name. So any all-digit port passes and so does
# "LOCALHOST", while "localhost:evil", an empty or missing Host and any other
# malformed one get 400. An IPv6 literal keeps its brackets and could be listed
# as "[::1]"; it is not, because the service listens on IPv4 only (see
# __main__ below and docker-compose.yml's 127.0.0.1 port). Starlette 1.3.1,
# locked before, cut the Host at its first ":" and matched case-sensitively,
# so it took "localhost:evil", refused "LOCALHOST" and could not list "[::1]".
#
# Every Host this repository sends to a running API is listed: the Compose
# healthcheck probes http://localhost:8000/ready and README.md documents
# http://localhost:8000. Nothing calls the API by its Compose service name (the
# demo makes no HTTP call), so a caller on sestrav_net using api:8000 gets 400:
# add its name here in the change that adds the call.
_ALLOWED_HOSTS = ("localhost", "127.0.0.1")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(_ALLOWED_HOSTS))

# Added last, so it is the outermost of the three and sees every response the
# Host check and the cap send. Without it, after the Host check's 400 to a
# foreign Host, uvicorn kept a keep-alive connection open and read and
# discarded whatever body the client went on sending, without limit.
app.add_middleware(CloseOnUnreadBodyMiddleware)


@app.exception_handler(RequestValidationError)
async def _request_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's own 422 body, without each error's `input`.

    FastAPI's default handler copies the rejected value into the response, and
    Python's JSON parser accepts values the response encoder then refuses: a lone
    surrogate escape, NaN or Infinity, or a deeply nested array. Measured on Python
    3.13 with the locked fastapi 0.165.0, starlette 1.11.2 and uvicorn 0.54.0, a
    lone surrogate, a NaN and a nested array in a /score body each raised inside
    that handler, so a bad request was answered 500 and wrote 83 or more lines to
    the server log, where any other invalid body is a 422 and one access-log line.
    """
    errors = [
        {key: value for key, value in error.items() if key != "input"} for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


@app.get("/health", tags=["Operations"])
def health_check():
    if _manager.is_ready:
        # /score still answers 200 after a failed MHCflurry load, but with binding_score
        # null until a restart, so a cached failure is reported here. /ready reads only
        # model_loaded, so it keeps answering 200 in that state.
        presentation_failure = _manager.presentation_failure_reason
        if presentation_failure is not None:
            return {"status": "degraded", "model_loaded": True, "reason": presentation_failure}
        return {"status": "healthy", "model_loaded": True, "reason": None}
    return {
        "status": "degraded",
        "model_loaded": False,
        "reason": _manager.load_error or "Model has not been loaded.",
    }


@app.get(
    "/ready",
    tags=["Operations"],
    responses={503: {"description": "No model is loaded, so /score would answer 503."}},
)
def readiness_check(response: Response) -> dict[str, Any]:
    """Readiness probe: /health's body, but HTTP 503 until the model is loaded.

    /health is a liveness probe and answers 200 in degraded mode, so a gate on
    it (docker-compose.yml's api healthcheck, which the demo service waits on)
    passed while /score answered 503. Gate on this route instead.
    """
    body = health_check()
    if not body["model_loaded"]:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return body


@app.post(
    "/score",
    response_model=ScoreResponse,
    tags=["Prediction"],
    summary="Score a single peptide-allele pair for immunogenicity.",
)
def score_peptide(body: PeptideInput) -> ScoreResponse:
    if not _manager.is_ready:
        configured_path = _manager.configured_model_path
        path_detail = (
            f" at configured path {configured_path!r}" if configured_path is not None else ""
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"Model unavailable{path_detail}: "
                f"{_manager.load_error or 'model has not been loaded'}. Check /health."
            ),
        )
    try:
        imm_score, bind_score = _score_peptide(body.sequence, body.allele)
    except PeptideNotInPanelError as exc:
        raise HTTPException(
            # The integer, not a status name: starlette 0.48.0 renamed
            # HTTP_422_UNPROCESSABLE_ENTITY to HTTP_422_UNPROCESSABLE_CONTENT, and the
            # fastapi floor in pyproject.toml admits starlette on both sides of that.
            status_code=422,
            detail=(
                f"Peptide {body.sequence!r} has no row in the ten-allele binding panel "
                "(models/peptide_binding_matrix_v5.csv), so its immunogenicity score "
                "cannot be computed by this deployment. The panel is fixed and keyed by "
                "peptide, not by the requested allele, and the binding features are "
                "defined as a lookup over it, so an out-of-panel peptide has no "
                "substitute the model was trained on. See docs/claims_register.md D31."
            ),
        ) from exc
    except Exception as exc:
        # All three interpolated values are request-derived. body.sequence and
        # body.allele obviously so; `exc` less obviously, because it is raised
        # inside _score_peptide from the caller's own peptide and allele and can
        # therefore echo them back verbatim (PeptideNotInPanelError(sequence) is
        # the in-repo proof that an exception here carries the request payload as
        # its message). Sanitizing only the two named fields would leave the
        # taint path through `exc` open. Lazy %s args are the logging idiom and
        # are used here, but the newline stripping is the security control - %s
        # alone still renders a CR/LF straight into the record.
        logger.error(
            "Scoring error for %s/%s: %s",
            _sanitize_for_log(body.sequence),
            _sanitize_for_log(body.allele),
            _sanitize_for_log(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Feature extraction failed. Check server logs.",
        ) from exc

    return ScoreResponse(
        sequence=body.sequence,
        allele=body.allele,
        immunogenicity_score=round(imm_score, 4),
        binding_score=round(bind_score, 4) if bind_score is not None else None,
        rank=_rank_label(imm_score),
        model_version="rf_31feature_integrated",
    )


@app.get(
    "/model-card",
    response_model=ModelCard,
    tags=["Metadata"],
    summary="Model card: version, training details, and contamination disclosure.",
)
def model_card() -> ModelCard:
    return ModelCard(
        name="SESTRAV Random Forest",
        version=_APP_VERSION,
        feature_mode="31-feature integrated (20 physicochemical + 10 per-allele MHCflurry + peptide_length)",
        training_dataset=(
            "immunogenicity_dataset_v5.csv (IEDB + VDJdb; 35,597 active rows / 51,185 total). "
            "The 5,000 self-proteome central-tolerance decoys in the file are quarantined and "
            "absent from this model's training pool (docs/claims_register.md D19)."
        ),
        cv_folds=5,
        contamination_disclosure=(
            "SARS-CoV-2 and Influenza A are among the nine viruses this model is TRAINED on; "
            "they are not a held-out cohort. Only 16 named gold-standard epitopes are excluded "
            "from the training manifold. Cross-validation folds ARE peptide-grouped as of "
            "2026-08-10, so no peptide appears on both sides of a fold boundary: certified "
            "pooled AUC-PR 0.6055, per-virus within-CV mean AUC-ROC 0.658. Cross-validation "
            "metrics published before that date were computed under an ungrouped splitter in "
            "which 71.1% of held-out rows shared their exact peptide with the training fold, "
            "and are retracted as inflated (pooled AUC-PR 0.8347 ungrouped vs 0.6092 grouped). "
            "See docs/claims_register.md D15 for the full remediation record."
        ),
    )


@app.get(
    "/provenance",
    response_model=ProvenanceInfo,
    tags=["Metadata"],
    summary="Dataset checksums and Zenodo DOI for reproducibility.",
)
def provenance() -> ProvenanceInfo:
    manifest: dict[str, Any] = {}
    if _CHECKSUM_FILE.exists():
        with _CHECKSUM_FILE.open("r", encoding="utf-8") as fh:
            manifest = json.load(fh)

    dataset_sha: str | None = None
    if _TRAINING_DATASET_PATH.exists():
        from src.artifact_integrity import sha256_file

        dataset_sha = sha256_file(_TRAINING_DATASET_PATH)

    return ProvenanceInfo(
        dataset_sha256=dataset_sha,
        zenodo_doi=_ZENODO_DOI,
        checksum_manifest=manifest,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api.main:app", host="127.0.0.1", port=8000, reload=False)
