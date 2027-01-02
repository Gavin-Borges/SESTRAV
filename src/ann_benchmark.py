"""
SESTRAV ANN Benchmark - CMB 523 Neural Network Comparison

Trains feedforward neural networks (MLPs) on the SESTRAV immunogenicity dataset,
enabling direct comparison with RF and XGBoost classifiers.

Supports two modes:
  1. Single architecture (default): trains the specified architecture with k-fold CV
  2. Architecture search (--search): evaluates all 14 Project 2 configurations

Feature modes:
  --feature-mode 21  Legacy: 21 sequence-only features (binding_score excluded)
  --feature-mode 30  Canonical: 20 physico + 10 multi-allele binding features

Default architecture for --feature-mode 30: 256-128-64 ReLU dropout 0.2.
  No accuracy figure is quoted for it. This line read "AUC-PR=0.8252 +/- 0.0248"
  until 2026-08-17; that pair is RETRACTED as unbound, its only cited source being
  an external course export absent from this repo. The tracked artifact
  models/ann_cv_summary.csv reports AUC-PR 0.7820 +/- 0.0239, but for the LEGACY
  64-32 dropout 0.3 network over 704 peptides (720 minus 16 gold-standard
  holdouts), so it does not describe the architecture named above.

Usage:
    # Single architecture (default: 256-128-64)
    python -m src.ann_benchmark --data immunogenicity_dataset.csv --feature-mode 30 \\
        --model-dir models/scratch/ann_mode30

    # Architecture search
    python -m src.ann_benchmark --data immunogenicity_dataset.csv --feature-mode 30 --search \\
        --model-dir models/scratch/ann_search

    # Legacy 21-feature mode (backward compatible)
    python -m src.ann_benchmark --data immunogenicity_dataset.csv --feature-mode 21 \\
        --model-dir models/scratch/ann_mode21

--model-dir is required and has no default. Existing artifacts there are never
replaced unless --allow-overwrite is passed, so a benchmark run cannot silently
rewrite the published artifacts under models/.
"""

import os
import argparse
from types import ModuleType

import numpy as np
import pandas as pd

from src.artifact_guard import guard_planned_paths
from src.artifact_integrity import MODEL_CHECKSUM_MANIFEST, update_checksum_manifest
from src.features import (
    compute_features,
    TRAIN_FEATURE_COLUMNS,
    FEATURE_COLUMNS_30,
)
from src.evaluate_metrics import summarize_fold_metrics
from src.iedb_data_loader import GOLD_STANDARD_EPITOPES


def _torch_module() -> ModuleType:
    """Return the torch module, importing torch at the point of use.

    Deferred rather than imported at module scope so that importing this module
    does not require torch to be installed. This module is not only the ANN
    trainer: it is also the home of planned_ann_artifact_paths, _ann_model_stem
    and _guard_output_dir, which the artifact-overwrite guards and their tests
    reach without fitting anything, and src/bias_skew_finalization.py imports
    train_ann from it at module scope. A module-scope ``import torch``
    therefore made all of that unreachable wherever the package is absent:
    measured 2027-01-01 on an environment without torch, 2 of pytest's 41
    collection errors traced to that one import, both of them arriving through
    src/bias_skew_finalization.py, and because pytest aborts the session on a
    collection error ("Interrupted: 41 errors during collection") nothing in
    the suite ran at all.

    This does NOT make torch optional to training. It stays a declared core
    dependency (``torch>=2.13.0,!=2.14.*`` in pyproject.toml) because every
    network this module fits and serializes is a PyTorch MLP, and the only
    caller of this function is on the training path: a run that reaches it
    without the package is refused here, by name and with the install route,
    instead of dying at import time before argparse has validated a single
    argument.
    """
    try:
        import torch
    except ImportError as exc:
        raise ImportError(
            "torch is required to serialize the trained SESTRAV ANN and is not "
            "installed. It is a declared core dependency "
            "(torch>=2.13.0,!=2.14.* in pyproject.toml, pinned to 2.13.0 in "
            "requirements.txt); install it with: pip install --no-deps "
            "--require-hashes -r requirements.txt. Refusing to continue with a "
            "stand-in, since a checkpoint this module did not actually write "
            "would be indistinguishable downstream from a trained one. The "
            "rest of this module (planned_ann_artifact_paths, _ann_model_stem, "
            "_guard_output_dir) needs no torch and is unaffected."
        ) from exc
    return torch


def _model_module() -> ModuleType:
    """Return the src.model module, importing it at the point of use.

    Deferred for the same reason as _torch_module and measured in the same run:
    src.model is where the MLP, its CV loop and its device selection live, and
    it imports torch at module scope, so a module-scope ``from src.model
    import ...`` here kept this module unimportable without torch even after
    the direct ``import torch`` above was deferred. The src.model symbols are
    reached through the returned module rather than rebound at module scope so
    that the deferral cannot be half-reverted.

    N_FOLDS was this module's only module-scope USE of a src.model symbol, as
    the literal default of run_architecture_search's n_folds parameter, which
    is evaluated when the function is defined. That default is now None and
    resolves to the same N_FOLDS on every call that omits it.

    Like _torch_module this does NOT make torch optional to training: both
    callers are on the training path, and a run that reaches either without the
    package is refused by name rather than dying at import time.
    """
    try:
        import src.model as model
    except ImportError as exc:
        raise ImportError(
            "src.model (the SESTRAV PyTorch MLP, its cross-validation loop and "
            f"its device selection) could not be imported: {exc}. It imports "
            "torch, a declared core dependency "
            "(torch>=2.13.0,!=2.14.* in pyproject.toml, pinned to 2.13.0 in "
            "requirements.txt); install it with: pip install --no-deps "
            "--require-hashes -r requirements.txt. Refusing to continue with a "
            "stand-in architecture or a fabricated fold metric, since either "
            "would silently corrupt the benchmark this module exists to "
            "report. The rest of this module (planned_ann_artifact_paths, "
            "_ann_model_stem, _guard_output_dir) needs neither and is "
            "unaffected."
        ) from exc
    return model


def _prepare_features_21(df):
    """Compute 21-feature matrix from peptide sequences (legacy mode)."""
    records = []
    for _, row in df.iterrows():
        feats = compute_features(row["peptide"], binding_score=0.0)
        records.append(feats)
    return pd.DataFrame(records)[TRAIN_FEATURE_COLUMNS]


def _prepare_features_30(df, binding_matrix_path):
    """Compute 30-feature matrix (20 physico + 10 binding)."""
    from src.train_classifier import prepare_features_30

    return prepare_features_30(df, binding_matrix_path)


def _parse_architecture(arch_string):
    """Parse architecture string like '256-128-64' into a list of ints."""
    return [int(x) for x in arch_string.split("-")]


def run_architecture_search(
    X, y, strat_key, pos_weight, configs=None, n_folds=None, device=None
):
    """Evaluate multiple architectures via k-fold CV.

    Args:
        X:          np.ndarray feature matrix.
        y:          np.ndarray binary labels.
        strat_key:  stratification keys.
        pos_weight: class imbalance weight.
        configs:    list of architecture config dicts (default: ARCH_CONFIGS).
        n_folds:    CV folds (default: None, resolved to src.model.N_FOLDS).
        device:     torch.device.

    Returns:
        pd.DataFrame of results sorted by AUC-PR, and the best config dict.
    """
    # Resolved here rather than at module scope (see _model_module), and before
    # the defaults below because every one of them comes from src.model.
    model_api = _model_module()
    if configs is None:
        configs = model_api.ARCH_CONFIGS
    if n_folds is None:
        n_folds = model_api.N_FOLDS
    if device is None:
        device = model_api.get_device()

    results = []
    for config in configs:
        name = config.get("name", str(config["hidden"]))
        print(f"\n  {name}...", end="", flush=True)

        fold_metrics = model_api.run_cv(
            X, y, strat_key, config, pos_weight, n_folds=n_folds, device=device
        )
        avg, std = summarize_fold_metrics(fold_metrics)

        print(f" AUC-PR={avg['auc_pr']:.4f} +/- {std['auc_pr']:.4f}")

        results.append(
            {
                "config": name,
                "auc_roc_mean": avg["auc_roc"],
                "auc_roc_std": std["auc_roc"],
                "auc_pr_mean": avg["auc_pr"],
                "auc_pr_std": std["auc_pr"],
                "issr_10_mean": avg["issr_10"],
                "issr_25_mean": avg["issr_25"],
                **config,  # Include hidden, dropout, activation for reference
            }
        )

    df = pd.DataFrame(results).sort_values("auc_pr_mean", ascending=False)
    best_row = df.iloc[0]
    best_config = {
        "hidden": best_row["hidden"],
        "dropout": best_row["dropout"],
        "activation": best_row["activation"],
    }
    print(f"\n  Best: {best_row['config']} (AUC-PR={best_row['auc_pr_mean']:.4f})")

    return df, best_config


def _ann_model_stem(feature_mode: int | str) -> str:
    """Return the filename stem this feature mode serializes under."""
    return "ann_30feature_integrated" if feature_mode == 30 else "ann_21feature_legacy"


def planned_ann_artifact_paths(
    model_dir: str, feature_mode: int | str, search: bool = False
) -> list[str]:
    """Every path a train_ann run writes wholesale into model_dir.

    Excludes two files that are merged into rather than replaced:
    the checksum manifest (upserted), and training_results.csv, which this
    run adds ann_cv_mean/ann_cv_std columns to. That file is normally
    produced by the train_classifier step of the same run, so guarding it
    would make every legitimate RF-then-ANN run into one directory fail.
    """
    names = [f"{_ann_model_stem(feature_mode)}.pt"]
    if search:
        names.append("ann_architecture_search.csv")
    return [os.path.join(model_dir, name) for name in names]


def _guard_output_dir(
    model_dir: str, feature_mode: int | str, search: bool, allow_overwrite: bool
) -> None:
    """Refuse to clobber artifacts already on disk unless overwrite is explicit."""
    guard_planned_paths(
        model_dir,
        planned_ann_artifact_paths(model_dir, feature_mode, search),
        allow_overwrite,
        flag="--model-dir",
        api_hint="train_ann(..., allow_overwrite=True)",
        remedy="Point --model-dir at a fresh directory (for example models/scratch/<run-name>), ",
    )


def train_ann(
    data_path,
    model_dir: str,
    n_cv_folds=5,
    random_state=42,
    feature_mode=21,
    binding_matrix_path=None,
    architecture=None,
    search=False,
    allow_overwrite: bool = False,
):
    """Full ANN training pipeline with CV and final model serialization.

    Args:
        data_path:           Path to immunogenicity_dataset.csv.
        model_dir:           Output directory for model artifacts. No default:
                             the destination of a training run must be a
                             deliberate choice, because the repo's published
                             artifacts live in models/.
        n_cv_folds:          Number of CV folds.
        random_state:        Random seed.
        feature_mode:        21 (legacy) or 30 (canonical).
        binding_matrix_path: Required for feature_mode=30.
        architecture:        Hidden layer sizes (list of ints or dash-separated string).
        search:              If True, run architecture search.
        allow_overwrite:     Replace existing artifacts in model_dir instead of
                             aborting before any training work is done.
    """
    _guard_output_dir(model_dir, feature_mode, search, allow_overwrite)

    # Resolved here rather than at module scope (see _model_module) and
    # deliberately at this point in the function: the artifact-overwrite guard
    # above keeps raising its own FileExistsError first, so a run without the
    # package is refused before model_dir is created and before any artifact is
    # written. set_seeds needs torch and so moved below that guard with it; the
    # guard consumes no randomness, and nothing else sits between the two, so
    # the seeding a run actually performs is unchanged.
    model_api = _model_module()
    model_api.set_seeds(random_state)

    os.makedirs(model_dir, exist_ok=True)
    device = model_api.get_device()
    print(f"Device: {device}")

    # --- Load data ---
    # Imported at the point of use, matching the deferred import in
    # _prepare_features_30 above: src/train_classifier.py imports xgboost at
    # module scope, so a module-scope import here would have traded one absent
    # heavy dependency for another and left this module uncollectable anyway.
    from src.train_classifier import _filter_quarantined

    df = pd.read_csv(data_path)
    df = _filter_quarantined(df)
    print(f"Loaded {len(df)} records from {data_path}")

    gs_mask = df["peptide"].isin(GOLD_STANDARD_EPITOPES)
    train_pool = df[~gs_mask].copy()
    print(f"Held out {gs_mask.sum()} gold-standard records")
    print(f"Training pool: {len(train_pool)} records")

    # --- Prepare features ---
    if feature_mode == 30:
        if binding_matrix_path is None:
            raise ValueError("--binding-matrix is required for feature-mode 30")
        X_df = _prepare_features_30(train_pool, binding_matrix_path)
        feature_cols = FEATURE_COLUMNS_30
        mode_label = "30-feature multi-allele"
    else:
        X_df = _prepare_features_21(train_pool)
        feature_cols = TRAIN_FEATURE_COLUMNS
        mode_label = "21-feature sequence-only"

    X = X_df.values
    y = train_pool["label"].values

    print(f"Features: {X.shape[1]} ({mode_label})")
    print(f"Class balance: {np.mean(y):.2%} positive, {1 - np.mean(y):.2%} negative")

    pos_weight = model_api.compute_pos_weight(y)
    virus = (
        train_pool["virus"].values if "virus" in train_pool.columns else np.zeros(len(train_pool))
    )
    strat_key = np.array([f"{l}_{v}" for l, v in zip(y, virus)])

    # --- Architecture search or single-architecture CV ---
    if search:
        print(f"\n{'=' * 60}")
        print(f"Architecture Search: {len(model_api.ARCH_CONFIGS)} configs x {n_cv_folds}-fold CV")
        print(f"{'=' * 60}")

        search_df, best_config = run_architecture_search(
            X,
            y,
            strat_key,
            pos_weight,
            n_folds=n_cv_folds,
            device=device,
        )

        search_path = os.path.join(model_dir, "ann_architecture_search.csv")
        search_df.to_csv(search_path, index=False)
        print(f"  Architecture search results saved to {search_path}")

        config = best_config
    else:
        # Use specified architecture or default
        if architecture is None:
            if feature_mode == 30:
                # Project 2 best: 256-128-64
                hidden = [256, 128, 64]
            else:
                # Legacy default: 64-32
                hidden = [64, 32]
        elif isinstance(architecture, str):
            hidden = _parse_architecture(architecture)
        else:
            hidden = architecture

        config = {"hidden": hidden, "dropout": 0.2, "activation": "relu"}

    config_name = "-".join(str(h) for h in config["hidden"])
    print(f"\n{'=' * 60}")
    print(
        f"ANN ({config_name} {config['activation']} d{config['dropout']}) "
        f"{n_cv_folds}-fold cross-validation:"
    )
    print(f"{'=' * 60}")

    fold_metrics = model_api.run_cv(
        X, y, strat_key, config, pos_weight, n_folds=n_cv_folds, device=device
    )

    # Print fold results
    for i, m in enumerate(fold_metrics, 1):
        print(
            f"    Fold {i}: AUC-ROC={m['auc_roc']:.4f}  "
            f"AUC-PR={m['auc_pr']:.4f}  "
            f"ISSR@10={m['issr_10']:.4f}  "
            f"ISSR@25={m['issr_25']:.4f}"
        )

    avg, std = summarize_fold_metrics(fold_metrics)
    print(
        "  Mean:  "
        + "  ".join(
            f"{k}={v:.4f}"
            for k, v in avg.items()
            if k in ("auc_roc", "auc_pr", "issr_10", "issr_25")
        )
    )
    print(
        "  Stdev: "
        + "  ".join(
            f"{k}={v:.4f}"
            for k, v in std.items()
            if k in ("auc_roc", "auc_pr", "issr_10", "issr_25")
        )
    )

    # --- Final model training ---
    print(f"\n{'=' * 60}")
    print("Retraining final ANN on full training pool...")
    print(f"{'=' * 60}")

    half = len(X) // 5
    final_model, final_scaler = model_api.train_final_model(
        X,
        y,
        X[:half],
        y[:half],
        config,
        pos_weight,
        device=device,
    )

    # --- Save model ---
    model_stem = _ann_model_stem(feature_mode)

    model_path = os.path.join(model_dir, f"{model_stem}.pt")
    # Resolved here rather than at module scope (see _torch_module), and bound
    # under a name of its own so that a re-added bare `torch` anywhere in this
    # module stays visible to tests/test_ann_benchmark_torch_import_guard.py.
    # This is the only place that reaches torch by name; every torch call
    # before it went through src.model.
    torch_mod = _torch_module()
    torch_mod.save(
        {
            "model_state_dict": final_model.state_dict(),
            "scaler_mean": torch_mod.tensor(final_scaler.mean_),
            "scaler_scale": torch_mod.tensor(final_scaler.scale_),
            "n_features": X.shape[1],
            "architecture": {
                "hidden": config["hidden"],
                "activation": config["activation"],
                "dropout": config["dropout"],
            },
        },
        model_path,
    )
    print(f"  ANN saved to {model_path}")

    # --- Save CV results ---
    results_path = os.path.join(model_dir, "training_results.csv")
    if os.path.isfile(results_path):
        results_df = pd.read_csv(results_path)
        results_df["ann_cv_mean"] = [avg.get(m, None) for m in results_df["metric"]]
        results_df["ann_cv_std"] = [std.get(m, None) for m in results_df["metric"]]
    else:
        rows = []
        for key in avg:
            rows.append(
                {
                    "metric": key,
                    "ann_cv_mean": avg[key],
                    "ann_cv_std": std[key],
                }
            )
        results_df = pd.DataFrame(rows)

    results_df.to_csv(results_path, index=False)
    print(f"  CV results appended to {results_path}")

    checksum_manifest = os.path.join(model_dir, MODEL_CHECKSUM_MANIFEST)
    update_checksum_manifest(
        checksum_manifest,
        [
            model_path,
            results_path,
            *([search_path] if search else []),
        ],
    )
    print(f"  Artifact checksums updated in {checksum_manifest}")

    return final_model, final_scaler, avg, std


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train SESTRAV ANN benchmark")
    parser.add_argument("--data", required=True, help="Path to immunogenicity_dataset.csv")
    parser.add_argument(
        "--model-dir",
        required=True,
        help="Output directory for serialized models and metrics. No default: pass "
        "models/ only when you intend to replace the published artifacts, otherwise "
        "use a scratch directory",
    )
    parser.add_argument("--cv-folds", type=int, default=5)
    parser.add_argument(
        "--feature-mode",
        type=int,
        default=30,
        choices=[21, 30],
        help="Feature mode: 21 (legacy) or 30 (canonical, default)",
    )
    parser.add_argument(
        "--binding-matrix",
        default="models/peptide_binding_matrix.csv",
        help="Path to peptide_binding_matrix.csv (required for mode 30)",
    )
    parser.add_argument(
        "--architecture",
        default=None,
        help='Hidden layer sizes, e.g., "256-128-64" (default: auto)',
    )
    parser.add_argument(
        "--search", action="store_true", help="Run architecture search over 14 configurations"
    )
    parser.add_argument(
        "--allow-overwrite",
        action="store_true",
        help="Replace existing artifacts in --model-dir instead of aborting before training",
    )
    args = parser.parse_args()

    train_ann(
        args.data,
        model_dir=args.model_dir,
        n_cv_folds=args.cv_folds,
        feature_mode=args.feature_mode,
        binding_matrix_path=args.binding_matrix,
        architecture=args.architecture,
        search=args.search,
        allow_overwrite=args.allow_overwrite,
    )
