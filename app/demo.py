"""
SESTRAV 2.0 - Streamlit Interactive Demo

Run locally:
    streamlit run app/demo.py

Streamlit reads app/.streamlit/config.toml, beside this script, whatever the
working directory, and that file keeps the server on 127.0.0.1. With no
address set anywhere, streamlit 1.66.1 (the demo lock's pin) binds every
interface. A --server.address flag or STREAMLIT_SERVER_ADDRESS overrides the
file.

This interface targets single-peptide exploration.  Batch scoring is reserved
for the FastAPI /score endpoint and the CLI pipeline.

Headless-server safety:
    matplotlib.use('Agg') is set before any pyplot import so the demo renders
    correctly on WSL2, Linux CI, and Docker environments without a display server.

Research disclaimer:
    SESTRAV is a research-grade immunogenicity predictor.  Predictions are for
    hypothesis generation only and must not drive clinical decisions.
"""

from __future__ import annotations

import io
import sys
import threading
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # non-interactive backend - headless safe
import matplotlib.pyplot as plt
import numpy as np

import streamlit as st

# Ensure the project root is on sys.path so src.* imports resolve
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# ---------------------------------------------------------------------------
# Page config (must be first Streamlit call)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="SESTRAV 2.0 - Immunogenicity Predictor",
    page_icon="🧬",
    layout="centered",
)


# ---------------------------------------------------------------------------
# Model singleton (cached across user interactions)
# ---------------------------------------------------------------------------


@st.cache_resource(show_spinner="Loading SESTRAV model...")
def _load_model():
    from src.artifact_integrity import load_verified_joblib

    model_path = _ROOT / "models" / "rf_31feature_integrated.joblib"
    if not model_path.exists():
        raise FileNotFoundError(
            f"RF model not found at {model_path}. Run the SESTRAV training pipeline first."
        )
    return load_verified_joblib(model_path, required_checksum=True)


@st.cache_resource(show_spinner="Loading SHAP explainer...")
def _load_explainer(model):
    import shap

    return shap.TreeExplainer(model)


@st.cache_resource(show_spinner="Loading binding panel...")
def _load_binding_matrix() -> dict[str, dict[str, float]]:
    """The fixed ten-allele binding panel (D31 fix). See _build_feature_vector."""
    import pandas as pd

    from src.features import BINDING_ALLELE_COLUMNS

    matrix_path = _ROOT / "models" / "peptide_binding_matrix_v5.csv"
    binding_df = pd.read_csv(matrix_path)
    return binding_df.set_index("peptide")[BINDING_ALLELE_COLUMNS].to_dict(orient="index")


class _PresentationPredictorUnavailable(RuntimeError):
    """Re-raised, with the original message, after the one-time MHCflurry load failed."""


class _PresentationPredictor:
    """The MHCflurry presentation predictor, loaded on first use and then reused.

    Class1PresentationPredictor.load() reads the predictor's model files from
    MHCflurry's downloaded models directory, so it runs on the first score only.
    A failed import or load is not retried: later calls re-raise its message
    without touching the disk, until the Streamlit server restarts or its
    resource cache is cleared. That is the expected path in the demo image,
    since Dockerfile.demo never fetches MHCflurry's model data. An error from
    predict() itself is not cached: it fails that call only.

    One instance serves every session (see _presentation_predictor), and
    Streamlit runs each session's script on its own thread. predict() is not
    safe to run concurrently on one predictor, since in mhcflurry 2.2.1 it
    rewrites the network's allele embedding on each call, so the lock
    serializes every predict() as well as the load.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._predictor: Any = None
        self._load_error: str | None = None

    def score(self, sequence: str, allele: str) -> float:
        with self._lock:
            if self._load_error is not None:
                raise _PresentationPredictorUnavailable(self._load_error)
            if self._predictor is None:
                try:
                    from mhcflurry import Class1PresentationPredictor

                    self._predictor = Class1PresentationPredictor.load()
                except Exception as exc:
                    self._load_error = str(exc)
                    raise
            result = self._predictor.predict(
                peptides=[sequence],
                alleles=[allele],
                include_affinity_percentile=False,
            )
        return float(result["presentation_score"].iloc[0])


@st.cache_resource(show_spinner=False)
def _presentation_predictor() -> _PresentationPredictor:
    """One holder for every session and rerun.

    Streamlit re-executes this script in a fresh module on each rerun, so a
    module-level holder would be rebuilt on every rerun. st.cache_resource
    stores nothing when the function raises, which is why the load and its
    failure live in the holder rather than in this function.
    """
    return _PresentationPredictor()


# ---------------------------------------------------------------------------
# Feature computation helpers
# ---------------------------------------------------------------------------


def _get_binding_score(sequence: str, allele: str) -> float | None:
    try:
        return _presentation_predictor().score(sequence, allele)
    except Exception:
        return None


def _build_feature_vector(sequence: str) -> tuple[np.ndarray, list[str]] | None:
    """Build a 31-feature vector matching rf_31feature_integrated.joblib.

    FEATURE_COLUMNS_31 = 20 physicochemical (p4-p8 x 4 properties) +
                          10 per-allele binding scores (bind_A0101 ... bind_B4402) +
                          peptide_length.

    The ten binding columns come from the fixed ten-allele panel matrix
    (models/peptide_binding_matrix_v5.csv), looked up by peptide - the same
    mechanism training uses (src/train_classifier.py prepare_features_30).
    This is NOT keyed by the caller's selected allele (docs/claims_register.md
    D31): the panel is fixed, so the allele dropdown does not change the
    binding block. Returns None if the peptide has no panel row.
    """
    from src.features import compute_features, FEATURE_COLUMNS_31

    panel_row = _load_binding_matrix().get(sequence)
    if panel_row is None:
        return None

    feat_dict = compute_features(sequence, binding_score=0.0)
    feat_dict.update(panel_row)

    cols = FEATURE_COLUMNS_31
    vec = np.array([feat_dict.get(c, 0.0) for c in cols], dtype=np.float64).reshape(1, -1)
    return vec, cols


# ---------------------------------------------------------------------------
# SHAP waterfall (Matplotlib / Agg)
# ---------------------------------------------------------------------------


def _shap_waterfall_figure(
    shap_values,
    feature_names: list[str],
    feature_values: np.ndarray,
    base_value: float,
    peptide: str,
    top_n: int = 12,
) -> plt.Figure:
    """Render a waterfall chart using pure Matplotlib (no shap.plots.waterfall)
    so that the Agg backend is the sole rendering path - no Qt/Tcl dependency."""

    vals = shap_values if shap_values.ndim == 1 else shap_values[0]

    # Keep top_n features by |SHAP| magnitude
    order = np.argsort(np.abs(vals))[::-1][:top_n]
    sel_vals = vals[order]
    sel_names = [feature_names[i] for i in order]
    sel_feats = feature_values[order]

    # Sort ascending for visual waterfall (low → high)
    sort_idx = np.argsort(sel_vals)
    sel_vals = sel_vals[sort_idx]
    sel_names = [sel_names[i] for i in sort_idx]
    sel_feats = sel_feats[sort_idx]

    colors = ["#e05c5c" if v < 0 else "#4a9e7f" for v in sel_vals]

    fig, ax = plt.subplots(figsize=(8, max(4, top_n * 0.42)), dpi=120)
    y_pos = np.arange(len(sel_vals))
    bars = ax.barh(y_pos, sel_vals, color=colors, edgecolor="white", linewidth=0.4)

    for bar, name, fval, sv in zip(bars, sel_names, sel_feats, sel_vals):
        label = f"{name} = {fval:.3g}"
        x_off = 0.003 if sv >= 0 else -0.003
        ha = "left" if sv >= 0 else "right"
        ax.text(
            sv + x_off,
            bar.get_y() + bar.get_height() / 2,
            label,
            va="center",
            ha=ha,
            fontsize=7.5,
            color="#1a1a1a",
        )

    ax.axvline(0, color="#333333", linewidth=0.8, linestyle="--")
    ax.set_yticks(y_pos)
    ax.set_yticklabels([""] * len(y_pos))  # labels embedded in bars
    ax.set_xlabel("SHAP value  (contribution to P(immunogenic))", fontsize=9)
    ax.set_title(f"Feature contributions - {peptide}", fontsize=11, pad=10)
    ax.text(
        0.98,
        0.02,
        f"Base: {base_value:.3f}",
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=8,
        color="#555555",
    )
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# PDF scorecard
# ---------------------------------------------------------------------------


def _build_pdf_scorecard(
    peptide: str,
    allele: str,
    imm_score: float,
    bind_score: float | None,
    rank: str,
    shap_fig: plt.Figure,
) -> bytes:
    """Assemble a single-page PDF scorecard using Matplotlib as the PDF backend."""
    from matplotlib.backends.backend_pdf import PdfPages

    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig, axes = plt.subplots(2, 1, figsize=(8.5, 11), gridspec_kw={"height_ratios": [1, 3]})

        # --- Header panel ---
        ax_hdr = axes[0]
        ax_hdr.axis("off")
        ax_hdr.text(
            0.0,
            0.95,
            "SESTRAV 2.0 - Immunogenicity Scorecard",
            fontsize=15,
            fontweight="bold",
            va="top",
        )
        ax_hdr.text(0.0, 0.72, f"Peptide:   {peptide}", fontsize=11, va="top", family="monospace")
        ax_hdr.text(0.0, 0.55, f"Allele:    {allele}", fontsize=11, va="top")
        score_color = (
            "#c0392b" if rank == "HIGH" else ("#f39c12" if rank == "MEDIUM" else "#27ae60")
        )
        ax_hdr.text(
            0.0,
            0.38,
            f"Immunogenicity Score: {imm_score:.3f}   [{rank}]",
            fontsize=12,
            va="top",
            color=score_color,
            fontweight="bold",
        )
        bind_txt = f"{bind_score:.3f}" if bind_score is not None else "N/A (no MHCflurry score)"
        ax_hdr.text(0.0, 0.20, f"Binding Score:  {bind_txt}", fontsize=10, va="top")
        ax_hdr.text(
            0.0,
            0.04,
            "⚠ Research use only - not for clinical decision-making.",
            fontsize=8,
            va="top",
            color="#777777",
        )

        # --- SHAP waterfall panel ---
        ax_shap = axes[1]
        ax_shap.axis("off")
        # Draw the SHAP figure onto the PDF axes via a canvas draw call
        shap_fig.canvas.draw()
        # buffer_rgba() carries its own (h, w, 4) shape, so the alpha channel is
        # dropped deliberately here rather than reshaped away against a separately
        # queried width/height, which disagrees with the buffer on HiDPI canvases.
        img = np.asarray(shap_fig.canvas.buffer_rgba())[..., :3]
        ax_shap.imshow(img, aspect="auto", extent=[0, 1, 0, 1])
        ax_shap.set_xlim(0, 1)
        ax_shap.set_ylim(0, 1)

        fig.suptitle("", y=1.0)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

    buf.seek(0)
    return buf.read()


# ---------------------------------------------------------------------------
# HLA allele catalogue (subset from NetMHCpan 4.1 trained set)
# ---------------------------------------------------------------------------

ALLELE_OPTIONS = [
    "HLA-A*01:01",
    "HLA-A*02:01",
    "HLA-A*03:01",
    "HLA-A*11:01",
    "HLA-A*24:02",
    "HLA-B*07:02",
    "HLA-B*08:01",
    "HLA-B*27:05",
    "HLA-B*35:01",
    "HLA-B*44:02",
]


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------


def main() -> None:
    # Header
    st.markdown(
        """
        <h1 style='font-size:2rem; margin-bottom:0.2rem;'>
            🧬 SESTRAV 2.0
        </h1>
        <p style='color:#666; margin-top:0;'>
            T-cell epitope immunogenicity predictor &nbsp;|&nbsp;
            <em>Research use only - not for clinical decision-making</em>
        </p>
        <hr style='margin:0.5rem 0 1.5rem 0;'>
        """,
        unsafe_allow_html=True,
    )

    # Input form
    with st.form("score_form"):
        col1, col2 = st.columns([2, 1])
        with col1:
            sequence = st.text_input(
                "Peptide sequence (8-11 IUPAC amino acids)",
                value="GILGFVFTL",
                max_chars=11,
                placeholder="e.g. GILGFVFTL",
            )
        with col2:
            allele = st.selectbox("HLA allele", ALLELE_OPTIONS, index=1)

        submitted = st.form_submit_button("🔬 Score peptide", use_container_width=True)

    if not submitted:
        st.info("Enter a peptide sequence and click **Score peptide** to begin.")
        return

    # Input validation
    import re

    sequence = sequence.strip().upper()
    if not re.fullmatch(r"[ACDEFGHIKLMNPQRSTVWY]{8,11}", sequence):
        st.error(
            "Invalid sequence. Use 8-11 uppercase standard amino acid letters "
            "(no B, J, O, U, X, Z)."
        )
        return

    # Load model
    try:
        model = _load_model()
    except FileNotFoundError as exc:
        st.error(str(exc))
        return

    with st.spinner("Computing..."):
        # Binding score (informational only - see _build_feature_vector docstring
        # for what actually feeds the model)
        bind_score = _get_binding_score(sequence, allele)
        if bind_score is None:
            # _get_binding_score returns None on ANY exception, so this text
            # cannot name which cause it was.
            st.warning(
                "No MHCflurry binding prediction could be computed, so the Binding "
                "Score metric below is N/A. Possible causes include MHCflurry not "
                "being installed, its downloadable model data not being present, "
                "or the prediction call failing. The immunogenicity score does not "
                "use this value. A failed MHCflurry load is not retried, so restart "
                "the demo after installing MHCflurry or its model data."
            )

        # Feature vector (31-feature aligned to rf_31feature_integrated)
        built = _build_feature_vector(sequence)
        if built is None:
            st.error(
                f"Peptide {sequence!r} has no row in the ten-allele binding panel "
                "(models/peptide_binding_matrix_v5.csv), so SESTRAV cannot score it "
                "in this deployment. See docs/claims_register.md D31."
            )
            return
        feat_vec, feat_cols = built

        # Predict
        imm_score = float(model.predict_proba(feat_vec)[0, 1])
        rank = "HIGH" if imm_score >= 0.70 else ("MEDIUM" if imm_score >= 0.40 else "LOW")
        rank_color = {"HIGH": "#c0392b", "MEDIUM": "#e67e22", "LOW": "#27ae60"}[rank]

        # SHAP
        try:
            explainer = _load_explainer(model)
            shap_raw = explainer.shap_values(feat_vec)
            # RF returns list of 2 arrays [class0, class1]
            shap_vals = shap_raw[1][0] if isinstance(shap_raw, list) else shap_raw[0]
            base_val = (
                float(explainer.expected_value[1])
                if isinstance(explainer.expected_value, (list, np.ndarray))
                else float(explainer.expected_value)
            )
            shap_ok = True
        except Exception as exc:
            st.warning(f"SHAP computation unavailable: {exc}")
            shap_ok = False

    # --- Results ---
    st.markdown("---")
    st.subheader("Prediction results")

    m1, m2, m3 = st.columns(3)
    m1.metric("Immunogenicity Score", f"{imm_score:.3f}")
    m2.metric("Binding Score", f"{bind_score:.3f}" if bind_score is not None else "N/A")
    m3.metric(
        "Rank",
        rank,
        delta=None,
        help="HIGH ≥ 0.70 | MEDIUM 0.40-0.69 | LOW < 0.40",
    )
    st.markdown(
        f"<p style='font-size:0.85rem; color:{rank_color}; font-weight:600;'>"
        f"Prediction rank: {rank}</p>",
        unsafe_allow_html=True,
    )
    st.caption(
        "This score is the raw model probability, not passed through the isotonic or "
        "per-virus calibrator that `sestrav predict` (CLI) and the pipeline apply. The "
        "same peptide can rank differently through the CLI (NEW-CAL)."
    )

    # --- SHAP waterfall ---
    if shap_ok:
        st.markdown("---")
        st.subheader("Feature contributions (SHAP)")
        st.caption(
            "Positive (green) bars push the prediction toward *immunogenic*; "
            "negative (red) bars push toward *non-immunogenic*."
        )
        shap_fig = _shap_waterfall_figure(shap_vals, feat_cols, feat_vec[0], base_val, sequence)
        st.pyplot(shap_fig, clear_figure=True)

        # PDF download
        st.markdown("---")
        pdf_bytes = _build_pdf_scorecard(sequence, allele, imm_score, bind_score, rank, shap_fig)
        st.download_button(
            label="⬇ Download PDF scorecard",
            data=pdf_bytes,
            file_name=f"SESTRAV_{sequence}_{allele.replace('*', '').replace(':', '')}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

    # --- Contamination disclosure ---
    with st.expander("ℹ️ Contamination disclosure & caveats"):
        st.markdown(
            """
            **Training-set scope, and a corrected cross-validation baseline**

            SARS-CoV-2 and Influenza A are among the nine viruses this model is **trained**
            on - they are not a held-out cohort. Only 16 named gold-standard epitopes are
            excluded from the training manifold.

            Cross-validation folds **are peptide-grouped** as of 2026-08-10, so no peptide
            appears on both sides of the train/test boundary. Certified figures: pooled
            AUC-PR **0.6055**, per-virus within-CV mean AUC-ROC **0.658**.

            Metrics published before that date were computed under an ungrouped splitter in
            which 71.1% of held-out rows shared their exact peptide with the training fold,
            and are **retracted as inflated** (pooled AUC-PR 0.8347 ungrouped vs 0.6092
            grouped). See `docs/claims_register.md` D15.

            The leave-one-virus-out results were never affected by this - each held-out
            virus is scored by a model trained without it.

            **Usage limits**
            - Predictions are for research hypothesis generation only.
            - Do not use SESTRAV as a clinical decision engine.
            - Peptides outside the 8-11-mer MHC-I binding length range are not supported.

            See `docs/claims_register.md` (D15) for the measured effect on each metric.
            """
        )


if __name__ == "__main__":
    main()
