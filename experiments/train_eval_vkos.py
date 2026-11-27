"""
Phase D2 — Isolated VKOS Classifier Training, Cross-Validation & Baseline Evaluation Runner.

Strict Scientific & Safety Guardrails:
  1. Read-only access to D:/My Drive/Visual2Script and production data/models/vkos_baseline_pipeline.joblib.
  2. ZERO modifications to production scriptify/, tests/, or live weights.
  3. Candidate models & reports are saved EXCLUSIVELY under experiments/results/ (gitignored).
  4. Programmatic anti-leakage checks:
     - Exact 13 canonical CORE VKOS features ONLY in X (zero metadata/target/label columns).
     - Zero duplicate sample_ids.
     - Zero overlap with the 1,500 sealed TEST split IDs in master_manifest.json for ALL
       newly added DEV labels and ALL merged Phase D training runs.
     - Historical N=30 pilot audit transparently reports BOTH the exact historical Step 13C
       reproduction (N=30, flagging its 5 pre-seal TEST IDs) AND the clean DEV-only subset
       (N=25, strictly 0 sealed TEST overlap).
  5. All imputation, scaling, and encoding are fitted strictly INSIDE each CV fold via
     scikit-learn Pipeline + ColumnTransformer (zero preprocessing leakage).

Usage:
  # Audit & reproduce historical pilot baseline (N=30 + clean N=25 DEV-only):
  .\\.venv\\Scripts\\python.exe experiments/train_eval_vkos.py --pilot-only

  # Train & evaluate expanded human-labeled DEV dataset (clean DEV pilot + v2 JSONL):
  .\\.venv\\Scripts\\python.exe experiments/train_eval_vkos.py
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Set, Tuple
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# Ensure project root is importable without modifying scriptify/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scriptify.core.config import settings

# Exact 13 canonical CORE VKOS features (frozen schema)
CORE_NUMERIC_FEATURES: List[str] = [
    "visual_verification_score",
    "object_prominence",
    "detection_confidence",
    "modality",
    "resolution_score_best",
    "resolution_margin",
    "knowledge_candidate_count",
    "has_wikidata_match",
    "description_length",
    "ocr_evidence_present",
    "ocr_evidence_count",
    "num_objects_in_scene",
]
CORE_CATEGORICAL_FEATURES: List[str] = ["entity_type"]
CORE_13_FEATURES: List[str] = [
    "visual_verification_score",
    "object_prominence",
    "detection_confidence",
    "modality",
    "resolution_score_best",
    "resolution_margin",
    "knowledge_candidate_count",
    "entity_type",
    "has_wikidata_match",
    "description_length",
    "ocr_evidence_present",
    "ocr_evidence_count",
    "num_objects_in_scene",
]

# 11 entity-specific features legitimately withheld for unverified video track alignment (Step 13B)
VIDEO_ENTITY_SPECIFIC_FEATURES: List[str] = [
    "visual_verification_score",
    "object_prominence",
    "detection_confidence",
    "resolution_score_best",
    "resolution_margin",
    "knowledge_candidate_count",
    "entity_type",
    "has_wikidata_match",
    "description_length",
    "ocr_evidence_present",
    "ocr_evidence_count",
]

FORBIDDEN_FEATURE_TERMS = (
    "target",
    "enrich",
    "skip",
    "abstain",
    "quarantine",
    "human",
    "annotator",
    "adjudicat",
    "label",
    "feedback",
    "script_quality",
    "usefulness",
)

DEFAULT_V2_LABELS_PATH = PROJECT_ROOT / "experiments" / "data" / "vkos_human_labels_v2.jsonl"
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"


def _configure_console_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_json_bom_safe(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_manifest_splits(manifest_path: Path) -> Tuple[Set[str], Dict[str, str]]:
    """Load sealed TEST IDs and sample_id -> split mapping from master_manifest.json."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"master_manifest.json not found: {manifest_path}")
    raw = _load_json_bom_safe(manifest_path)
    records = raw.get("records") if isinstance(raw, dict) else raw
    split_map: Dict[str, str] = {}
    sealed_test_ids: Set[str] = set()
    for r in records:
        sid = str(r.get("sample_id") or r.get("id"))
        sp = str(r.get("split", "")).upper()
        split_map[sid] = sp
        if sp == "TEST":
            sealed_test_ids.add(sid)
    assert len(sealed_test_ids) == 1500, (
        f"Expected 1,500 sealed TEST IDs in master_manifest.json, found {len(sealed_test_ids)}"
    )
    return sealed_test_ids, split_map


def load_pilot_dataset(
    ref_root: Path,
    manifest_split_map: Dict[str, str],
) -> pd.DataFrame:
    """
    Load the authoritative N=30 Step 13C human-labeled pilot dataset in exact
    vkos_pilot_training_records.json order, applying canonical Step 13B withholding
    for unverified video records.
    """
    pilot_dir = ref_root / "data" / "processed" / "vkos" / "training_pilot"
    records_json = pilot_dir / "vkos_pilot_training_records.json"
    matrix_csv = pilot_dir / "step13c_feature_matrix.csv"

    if not records_json.exists() or not matrix_csv.exists():
        raise FileNotFoundError(f"Pilot files missing under {pilot_dir}")

    pilot_meta = _load_json_bom_safe(records_json)["records"]
    order_ids = [str(r["sample_id"]) for r in pilot_meta]
    target_map = {str(r["sample_id"]): int(r["binary_target"]) for r in pilot_meta}

    df_mat = pd.read_csv(matrix_csv)
    df_mat["sample_id"] = df_mat["sample_id"].astype(str)
    df_mat = df_mat.set_index("sample_id").loc[order_ids].reset_index()

    # Verify target consistency
    for _, row in df_mat.iterrows():
        sid = str(row["sample_id"])
        assert int(row["target_enrich"]) == target_map[sid], f"Target mismatch for {sid}"

    # Apply canonical Step 13B alignment rule: unverified videos legitimately withhold
    # all 11 entity-specific CORE features as NaN (zero imputation strictly forbidden).
    if "object_track_mapping_status" in df_mat.columns:
        unverified_vid_mask = (df_mat["modality"] == 1) & (
            df_mat["object_track_mapping_status"].astype(str).str.upper() != "VERIFIED"
        )
    else:
        unverified_vid_mask = df_mat["modality"] == 1

    for col in VIDEO_ENTITY_SPECIFIC_FEATURES:
        if col in df_mat.columns:
            if col == "entity_type":
                df_mat.loc[unverified_vid_mask, col] = np.nan
            else:
                df_mat[col] = pd.to_numeric(df_mat[col], errors="coerce")
                df_mat.loc[unverified_vid_mask, col] = np.nan

    out = pd.DataFrame()
    out["sample_id"] = df_mat["sample_id"].astype(str)
    out["manifest_split"] = out["sample_id"].map(lambda s: manifest_split_map.get(s, "UNKNOWN"))
    out["dataset"] = df_mat["dataset"].astype(str)
    out["modality_raw"] = np.where(df_mat["modality"] == 1, "video", "image")
    out["source"] = "historical_pilot_step13c"
    out["binary_target"] = df_mat["target_enrich"].astype(int)
    for col in CORE_13_FEATURES:
        out[col] = df_mat[col]
    return out


def load_v2_human_labels(
    v2_path: Path,
    sealed_test_ids: Set[str],
    manifest_split_map: Dict[str, str],
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """
    Load newly annotated human DEV labels from JSONL.
    Hard-asserts ZERO overlap with sealed TEST split and skips AMBIGUOUS records transparently.
    """
    stats = {"total_rows": 0, "binary_kept": 0, "ambiguous_skipped": 0, "invalid_skipped": 0}
    if not v2_path.exists():
        return pd.DataFrame(), stats

    rows: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    for line_no, raw_line in enumerate(v2_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        stats["total_rows"] += 1
        rec = json.loads(line)
        sid = str(rec["sample_id"])
        assert sid not in sealed_test_ids, (
            f"SEALED TEST LEAKAGE VIOLATION in {v2_path} line {line_no}: {sid}"
        )
        assert manifest_split_map.get(sid, "UNKNOWN") != "TEST", (
            f"SEALED TEST SPLIT VIOLATION for {sid}"
        )
        assert sid not in seen, f"Duplicate sample_id '{sid}' in {v2_path} line {line_no}"
        seen.add(sid)

        hlabel = str(rec.get("human_label", "")).upper()
        btarget = rec.get("binary_target")
        if hlabel == "AMBIGUOUS_SKIP_REVIEW" or btarget is None:
            stats["ambiguous_skipped"] += 1
            continue
        if btarget not in (0, 1):
            stats["invalid_skipped"] += 1
            continue

        feats = rec.get("core_features") or {}
        missing = [c for c in CORE_13_FEATURES if c not in feats]
        if missing:
            raise ValueError(f"Record {sid} missing CORE features: {missing}")

        row_dict: Dict[str, Any] = {
            "sample_id": sid,
            "manifest_split": manifest_split_map.get(sid, str(rec.get("split", "UNKNOWN")).upper()),
            "dataset": str(rec.get("dataset", "UNKNOWN")),
            "modality_raw": str(rec.get("modality_raw", "video" if feats["modality"] == 1 else "image")),
            "source": str(rec.get("label_source", "human_cli_v2")),
            "binary_target": int(btarget),
        }
        for col in CORE_13_FEATURES:
            val = feats[col]
            row_dict[col] = np.nan if val is None else val
        rows.append(row_dict)
        stats["binary_kept"] += 1

    return pd.DataFrame(rows), stats


def audit_feature_matrix(X: pd.DataFrame) -> None:
    """Enforce strict 13 CORE feature schema & zero target/metadata leakage."""
    assert list(X.columns) == CORE_13_FEATURES, (
        f"Feature columns mismatch! Expected {CORE_13_FEATURES}, got {list(X.columns)}"
    )
    for col in X.columns:
        low = col.lower()
        for term in FORBIDDEN_FEATURE_TERMS:
            assert term not in low, f"LEAKAGE DETECTED: forbidden term '{term}' in column '{col}'"


# ============================================================================
# Rule-Based Baselines (scikit-learn compatible Estimators for identical CV)
# ============================================================================

class AlwaysEnrichBaseline(BaseEstimator, ClassifierMixin):
    """Rule Baseline A: Always predicts ENRICH (1) with probability 1.0."""

    def fit(self, X: pd.DataFrame, y: Any = None) -> "AlwaysEnrichBaseline":
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        n = len(X)
        return np.column_stack([np.zeros(n, dtype=float), np.ones(n, dtype=float)])

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return np.ones(len(X), dtype=int)


class ConfidenceThresholdBaseline(BaseEstimator, ClassifierMixin):
    """
    Rule Baseline B: Fixed heuristic confidence threshold.
    Predicts ENRICH (1) iff has_wikidata_match == 1, resolution_score_best >= res_thresh,
    and visual_verification_score >= vv_thresh (missing/null evidence safely predicts SKIP).
    """

    def __init__(self, res_thresh: float = 0.50, vv_thresh: float = 0.25):
        self.res_thresh = res_thresh
        self.vv_thresh = vv_thresh

    def fit(self, X: pd.DataFrame, y: Any = None) -> "ConfidenceThresholdBaseline":
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        has_m = pd.to_numeric(X["has_wikidata_match"], errors="coerce").fillna(0.0).to_numpy()
        res = pd.to_numeric(X["resolution_score_best"], errors="coerce").fillna(0.0).to_numpy()
        vv = pd.to_numeric(X["visual_verification_score"], errors="coerce").fillna(0.0).to_numpy()
        # Continuous heuristic score bounded in [0, 1], zeroed when match absent
        score = np.where(has_m >= 1.0, np.clip(0.5 * res + 0.5 * (vv / max(self.vv_thresh * 2.0, 1e-6)), 0.0, 1.0), 0.0)
        return np.column_stack([1.0 - score, score])

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        has_m = pd.to_numeric(X["has_wikidata_match"], errors="coerce").fillna(0.0).to_numpy()
        res = pd.to_numeric(X["resolution_score_best"], errors="coerce").fillna(0.0).to_numpy()
        vv = pd.to_numeric(X["visual_verification_score"], errors="coerce").fillna(0.0).to_numpy()
        return ((has_m >= 1.0) & (res >= self.res_thresh) & (vv >= self.vv_thresh)).astype(int)


def build_preprocessor(scale_numeric: bool = True) -> ColumnTransformer:
    """Build leak-free in-fold preprocessor matching Step 13C missing-value discipline."""
    num_steps: List[Tuple[str, Any]] = [
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
    ]
    if scale_numeric:
        num_steps.append(("scaler", StandardScaler()))

    cat_pipe = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    return ColumnTransformer(
        transformers=[
            ("num", Pipeline(steps=num_steps), CORE_NUMERIC_FEATURES),
            ("cat", cat_pipe, CORE_CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def build_model_registry(seed: int = 42) -> Dict[str, Any]:
    """Return all candidate ML pipelines and rule baselines."""
    return {
        "LogisticRegression": Pipeline(steps=[
            ("preprocessor", build_preprocessor(scale_numeric=True)),
            ("classifier", LogisticRegression(class_weight="balanced", random_state=seed, max_iter=1000)),
        ]),
        "RandomForest": Pipeline(steps=[
            ("preprocessor", build_preprocessor(scale_numeric=False)),
            ("classifier", RandomForestClassifier(
                n_estimators=200,
                max_depth=5,
                min_samples_leaf=2,
                class_weight="balanced",
                random_state=seed,
            )),
        ]),
        "HistGradientBoosting": Pipeline(steps=[
            ("preprocessor", build_preprocessor(scale_numeric=False)),
            ("classifier", HistGradientBoostingClassifier(
                max_iter=100,
                max_depth=3,
                min_samples_leaf=5,
                class_weight="balanced",
                random_state=seed,
            )),
        ]),
        "RuleBaseline_AlwaysEnrich": AlwaysEnrichBaseline(),
        "RuleBaseline_ConfidenceThreshold": ConfidenceThresholdBaseline(res_thresh=0.50, vv_thresh=0.25),
    }


def compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray,
) -> Dict[str, Any]:
    """Compute standardized binary classification, ranking, calibration, and confusion metrics."""
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)
    y_prob = np.clip(np.asarray(y_prob, dtype=float), 0.0, 1.0)

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))

    both_classes = len(np.unique(y_true)) == 2
    roc_auc = float(roc_auc_score(y_true, y_prob)) if both_classes else None
    pr_auc = float(average_precision_score(y_true, y_prob)) if both_classes else None

    return {
        "n_samples": int(len(y_true)),
        "n_enrich": int((y_true == 1).sum()),
        "n_skip": int((y_true == 0).sum()),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "pr_auc": round(pr_auc, 4) if pr_auc is not None else None,
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
    }


def evaluate_suite(
    df: pd.DataFrame,
    suite_name: str,
    seed: int = 42,
    n_splits: int = 5,
) -> Dict[str, Any]:
    """
    Evaluate all models & rule baselines on df using:
      1. 5-fold Stratified CV (strictly in-fold preprocessing)
      2. 80/20 Stratified Held-Out Split
    """
    X = df[CORE_13_FEATURES].copy()
    audit_feature_matrix(X)
    y = df["binary_target"].astype(int).to_numpy()

    min_class_count = int(min((y == 0).sum(), (y == 1).sum()))
    effective_splits = min(n_splits, min_class_count)
    if effective_splits < 2:
        raise ValueError(f"Insufficient minority class count ({min_class_count}) for Stratified CV in {suite_name}.")

    skf = StratifiedKFold(n_splits=effective_splits, shuffle=True, random_state=seed)
    models = build_model_registry(seed=seed)

    cv_results: Dict[str, Any] = {}
    holdout_results: Dict[str, Any] = {}
    oof_predictions: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}

    # 80/20 Stratified Holdout Split
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=seed
    )

    for model_name, estimator in models.items():
        oof_pred = np.zeros(len(y), dtype=int)
        oof_prob = np.zeros(len(y), dtype=float)
        per_fold: List[Dict[str, Any]] = []

        for fold_idx, (tr_idx, va_idx) in enumerate(skf.split(X, y)):
            est_fold = clone(estimator)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                est_fold.fit(X.iloc[tr_idx], y[tr_idx])
                va_prob = est_fold.predict_proba(X.iloc[va_idx])[:, 1]
                va_pred = est_fold.predict(X.iloc[va_idx])
            oof_prob[va_idx] = va_prob
            oof_pred[va_idx] = va_pred
            fold_m = compute_classification_metrics(y[va_idx], va_pred, va_prob)
            fold_m["fold"] = fold_idx
            fold_m["train_size"] = int(len(tr_idx))
            per_fold.append(fold_m)

        oof_overall = compute_classification_metrics(y, oof_pred, oof_prob)
        fold_f1s = [f["f1"] for f in per_fold]
        fold_aucs = [f["roc_auc"] for f in per_fold if f["roc_auc"] is not None]
        oof_overall["fold_f1_mean"] = round(float(np.mean(fold_f1s)), 4)
        oof_overall["fold_f1_std"] = round(float(np.std(fold_f1s)), 4)
        oof_overall["fold_roc_auc_mean"] = round(float(np.mean(fold_aucs)), 4) if fold_aucs else None
        oof_overall["fold_roc_auc_std"] = round(float(np.std(fold_aucs)), 4) if fold_aucs else None
        oof_overall["per_fold"] = per_fold
        cv_results[model_name] = oof_overall
        oof_predictions[model_name] = (oof_pred, oof_prob)

        # Held-out 80/20 split
        est_ho = clone(estimator)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            est_ho.fit(X_tr, y_tr)
            te_prob = est_ho.predict_proba(X_te)[:, 1]
            te_pred = est_ho.predict(X_te)
        ho_m = compute_classification_metrics(y_te, te_pred, te_prob)
        ho_m["train_size"] = int(len(y_tr))
        ho_m["test_size"] = int(len(y_te))
        holdout_results[model_name] = ho_m

    # Modality subgroup OOF diagnostics for canonical LogisticRegression
    subgroups: Dict[str, Any] = {}
    lr_pred, lr_prob = oof_predictions["LogisticRegression"]
    for mod_label, mod_code in (("image_only", 0), ("video_only", 1)):
        mask = (df["modality"].to_numpy() == mod_code)
        if mask.sum() > 0:
            subgroups[mod_label] = compute_classification_metrics(y[mask], lr_pred[mask], lr_prob[mask])

    return {
        "suite_name": suite_name,
        "n_samples": int(len(df)),
        "n_enrich": int((y == 1).sum()),
        "n_skip": int((y == 0).sum()),
        "n_splits": int(effective_splits),
        "dataset_breakdown": df["dataset"].astype(str).value_counts().to_dict(),
        "modality_breakdown": df["modality_raw"].astype(str).value_counts().to_dict(),
        "manifest_split_breakdown": df["manifest_split"].astype(str).value_counts().to_dict(),
        "calibration_status": (
            "UNCALIBRATED_PILOT_ESTIMATE" if len(df) < 150 else "RAW_UNSPECIFIED_POSTHOC_CALIBRATION_REQUIRED"
        ),
        "cv_5fold_oof": cv_results,
        "holdout_80_20": holdout_results,
        "lr_oof_subgroups": subgroups,
    }


def evaluate_frozen_production_joblib_insample(
    df_pilot_30: pd.DataFrame,
    prod_joblib_path: Path,
) -> Dict[str, Any]:
    """
    Read-only inspection of the frozen production vkos_baseline_pipeline.joblib on N=30.
    EXPLICITLY labeled as IN-SAMPLE (optimistic/contaminated) because the serialized
    artifact was fitted on all 30 pilot records.
    """
    if not prod_joblib_path.exists():
        return {"available": False, "path": str(prod_joblib_path)}
    X = df_pilot_30[CORE_13_FEATURES].copy()
    y = df_pilot_30["binary_target"].astype(int).to_numpy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pipe = joblib.load(prod_joblib_path)
        probs = pipe.predict_proba(X)[:, 1]
        preds = pipe.predict(X)
    m = compute_classification_metrics(y, preds, probs)
    m["available"] = True
    m["path"] = str(prod_joblib_path)
    m["sha256"] = _sha256_file(prod_joblib_path)
    m["warning"] = (
        "IN_SAMPLE_REFERENCE_ONLY: Serialized vkos_baseline_pipeline.joblib was fitted on all 30 "
        "pilot records after CV; this score reflects training fit, NOT generalization."
    )
    return m


def _fmt_opt(val: Any) -> str:
    if val is None:
        return "N/A"
    if isinstance(val, float):
        return f"{val:.4f}"
    return str(val)


def render_markdown_summary(report: Dict[str, Any]) -> str:
    lines: List[str] = [
        "# VKOS Isolated Evaluation Summary",
        "",
        f"- **Generated (UTC):** `{report['generated_at_utc']}`",
        f"- **Mode:** `{report['mode']}`",
        f"- **Sealed TEST Manifest Count:** `{report['sealed_test_manifest_count']}`",
        f"- **Active Training Cohort Sealed TEST Overlap:** `{report['active_cohort_sealed_test_overlap']}`",
        f"- **Calibration Status:** `{report['primary_suite']['calibration_status']}`",
        f"- **Candidate Model Saved (Isolated):** `{report['candidate_model_path']}`",
        f"- **Production Model Untouched:** `{report['production_model_path']}` (SHA-256 `{report['production_model_sha256']}`)",
        "",
    ]

    for suite_key in ("primary_suite", "historical_pilot_30_reference"):
        suite = report.get(suite_key)
        if not suite:
            continue
        title = (
            f"## {suite['suite_name']} (N={suite['n_samples']}: "
            f"{suite['n_enrich']} ENRICH / {suite['n_skip']} SKIP)"
        )
        lines.extend([
            title,
            "",
            f"- **Splits:** `{suite['manifest_split_breakdown']}` · **Modality:** `{suite['modality_breakdown']}` · **Datasets:** `{suite['dataset_breakdown']}`",
            "",
            "### 5-Fold Stratified CV (Out-of-Fold Pooled)",
            "",
            "| Model / Baseline | Acc | BalAcc | Prec | Rec | F1 (Fold Mean±SD) | ROC-AUC | PR-AUC | Brier | CM (TN/FP/FN/TP) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ])
        for mname, m in suite["cv_5fold_oof"].items():
            f1_str = f"{m['f1']:.4f} ({m['fold_f1_mean']:.3f}±{m['fold_f1_std']:.3f})"
            cm_str = f"{m['tn']}/{m['fp']}/{m['fn']}/{m['tp']}"
            lines.append(
                f"| `{mname}` | {m['accuracy']:.4f} | {m['balanced_accuracy']:.4f} | "
                f"{m['precision']:.4f} | {m['recall']:.4f} | {f1_str} | "
                f"{_fmt_opt(m['roc_auc'])} | {_fmt_opt(m['pr_auc'])} | {m['brier_score']:.4f} | {cm_str} |"
            )

        lines.extend([
            "",
            "### 80/20 Stratified Held-Out Split",
            "",
            "| Model / Baseline | Train/Test | Acc | BalAcc | Prec | Rec | F1 | ROC-AUC | PR-AUC | Brier | CM (TN/FP/FN/TP) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ])
        for mname, m in suite["holdout_80_20"].items():
            cm_str = f"{m['tn']}/{m['fp']}/{m['fn']}/{m['tp']}"
            lines.append(
                f"| `{mname}` | {m['train_size']}/{m['test_size']} | {m['accuracy']:.4f} | "
                f"{m['balanced_accuracy']:.4f} | {m['precision']:.4f} | {m['recall']:.4f} | "
                f"{m['f1']:.4f} | {_fmt_opt(m['roc_auc'])} | {_fmt_opt(m['pr_auc'])} | "
                f"{m['brier_score']:.4f} | {cm_str} |"
            )

        if suite.get("lr_oof_subgroups"):
            lines.extend([
                "",
                "### LogisticRegression OOF Subgroup Breakdown",
                "",
                "| Subgroup | N (ENRICH/SKIP) | Acc | BalAcc | Prec | Rec | F1 | ROC-AUC | Brier |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ])
            for sg_name, sg in suite["lr_oof_subgroups"].items():
                lines.append(
                    f"| `{sg_name}` | {sg['n_samples']} ({sg['n_enrich']}/{sg['n_skip']}) | "
                    f"{sg['accuracy']:.4f} | {sg['balanced_accuracy']:.4f} | {sg['precision']:.4f} | "
                    f"{sg['recall']:.4f} | {sg['f1']:.4f} | {_fmt_opt(sg['roc_auc'])} | {sg['brier_score']:.4f} |"
                )
        lines.append("")

    ins = report.get("frozen_production_joblib_insample_reference")
    if ins and ins.get("available"):
        lines.extend([
            "## Frozen Production Artifact In-Sample Reference (NOT Generalization)",
            "",
            f"> {ins['warning']}",
            "",
            f"- **In-Sample N=30:** Acc `{ins['accuracy']:.4f}`, BalAcc `{ins['balanced_accuracy']:.4f}`, "
            f"Prec `{ins['precision']:.4f}`, Rec `{ins['recall']:.4f}`, F1 `{ins['f1']:.4f}`, "
            f"ROC-AUC `{_fmt_opt(ins['roc_auc'])}`, Brier `{ins['brier_score']:.4f}`, "
            f"CM `TN={ins['tn']}, FP={ins['fp']}, FN={ins['fn']}, TP={ins['tp']}`.",
            "",
        ])

    return "\n".join(lines)


def export_csv_rows(report: Dict[str, Any], csv_path: Path) -> None:
    rows: List[Dict[str, Any]] = []
    for suite_key in ("primary_suite", "historical_pilot_30_reference"):
        suite = report.get(suite_key)
        if not suite:
            continue
        for eval_type in ("cv_5fold_oof", "holdout_80_20"):
            for mname, m in suite[eval_type].items():
                rows.append({
                    "suite": suite["suite_name"],
                    "evaluation": eval_type,
                    "model": mname,
                    "n_samples": m["n_samples"],
                    "n_enrich": m["n_enrich"],
                    "n_skip": m["n_skip"],
                    "accuracy": m["accuracy"],
                    "balanced_accuracy": m["balanced_accuracy"],
                    "precision": m["precision"],
                    "recall": m["recall"],
                    "f1": m["f1"],
                    "roc_auc": m["roc_auc"],
                    "pr_auc": m["pr_auc"],
                    "brier_score": m["brier_score"],
                    "tn": m["tn"],
                    "fp": m["fp"],
                    "fn": m["fn"],
                    "tp": m["tp"],
                })
    pd.DataFrame(rows).to_csv(csv_path, index=False)


def main() -> int:
    _configure_console_utf8()
    parser = argparse.ArgumentParser(
        description="Isolated VKOS training, 5-fold Stratified CV, holdout & baseline evaluation runner."
    )
    parser.add_argument("--reference-root", type=Path, default=None, help="Read-only Visual2Script root override.")
    parser.add_argument("--manifest", type=Path, default=None, help="Override path to master_manifest.json.")
    parser.add_argument("--v2-labels", type=Path, default=DEFAULT_V2_LABELS_PATH, help="Path to new human JSONL labels.")
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR, help="Isolated output directory.")
    parser.add_argument("--pilot-only", action="store_true", help="Run baseline audit strictly on existing N=30 pilot (+ clean N=25 DEV subset).")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42).")
    args = parser.parse_args()

    ref_root = args.reference_root if args.reference_root is not None else settings.paths.reference_root
    manifest_path = args.manifest or (
        settings.paths.master_manifest_path if args.reference_root is None else (ref_root / "data" / "splits" / "master_manifest.json")
    )
    prod_model_path = PROJECT_ROOT / "data" / "models" / "vkos_baseline_pipeline.joblib"
    prod_sha_before = _sha256_file(prod_model_path) if prod_model_path.exists() else "MISSING"

    sealed_test_ids, manifest_split_map = load_manifest_splits(manifest_path)
    df_pilot_30 = load_pilot_dataset(ref_root, manifest_split_map)

    # Clean DEV-only pilot subset (strictly excludes the 5 historical pre-seal TEST IDs)
    df_pilot_dev_25 = df_pilot_30[~df_pilot_30["sample_id"].isin(sealed_test_ids)].reset_index(drop=True)
    assert len(set(df_pilot_dev_25["sample_id"]) & sealed_test_ids) == 0, "Clean DEV pilot leaked sealed TEST!"

    v2_stats = {"total_rows": 0, "binary_kept": 0, "ambiguous_skipped": 0, "invalid_skipped": 0}
    if args.pilot_only:
        mode = "pilot_only_audit"
        active_df = df_pilot_dev_25.copy()
        primary_suite = evaluate_suite(
            df=active_df,
            suite_name="Clean_DEV_Pilot_TEST_Excluded",
            seed=args.seed,
        )
        historical_suite = evaluate_suite(
            df=df_pilot_30,
            suite_name="Historical_Step13C_Pilot_N30_Reproduction",
            seed=args.seed,
        )
    else:
        mode = "merged_dev_human_labels"
        df_v2, v2_stats = load_v2_human_labels(args.v2_labels, sealed_test_ids, manifest_split_map)
        if df_v2.empty:
            print(
                f"[INFO] No binary human labels found at {args.v2_labels}; "
                "evaluating clean DEV-only pilot (N=25) with 0 sealed TEST overlap."
            )
            active_df = df_pilot_dev_25.copy()
        else:
            overlap_pilot = set(df_v2["sample_id"]) & set(df_pilot_dev_25["sample_id"])
            assert len(overlap_pilot) == 0, f"Duplicate sample_ids between pilot and v2 labels: {overlap_pilot}"
            active_df = pd.concat([df_pilot_dev_25, df_v2], ignore_index=True)

        assert active_df["sample_id"].nunique() == len(active_df), "Duplicate sample_ids in merged cohort!"
        assert len(set(active_df["sample_id"]) & sealed_test_ids) == 0, (
            "FATAL: Merged training cohort overlaps sealed TEST split!"
        )
        primary_suite = evaluate_suite(
            df=active_df,
            suite_name="Clean_DEV_Combined_Cohort",
            seed=args.seed,
        )
        historical_suite = None

    # Fit isolated candidate LogisticRegression pipeline strictly on clean DEV active_df (0 sealed TEST!)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    candidate_model_path = args.results_dir / "candidate_vkos_pipeline.joblib"
    assert candidate_model_path.resolve() != prod_model_path.resolve(), (
        "FATAL SAFETY GUARD: Candidate model path must NEVER match production joblib path!"
    )

    best_model_name = max(
        ("LogisticRegression", "RandomForest", "HistGradientBoosting"),
        key=lambda m: (
            primary_suite["cv_5fold_oof"][m]["roc_auc"] or -1.0,
            primary_suite["cv_5fold_oof"][m]["f1"],
        ),
    )
    candidate_pipe = clone(build_model_registry(seed=args.seed)[best_model_name])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        candidate_pipe.fit(active_df[CORE_13_FEATURES], active_df["binary_target"].astype(int))
    joblib.dump(candidate_pipe, candidate_model_path)

    insample_ref = evaluate_frozen_production_joblib_insample(df_pilot_30, prod_model_path)

    # Verify production artifact checksum remained 100% unchanged
    prod_sha_after = _sha256_file(prod_model_path) if prod_model_path.exists() else "MISSING"
    assert prod_sha_before == prod_sha_after, "Production vkos_baseline_pipeline.joblib checksum changed!"

    report: Dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "seed": args.seed,
        "sealed_test_manifest_count": len(sealed_test_ids),
        "active_cohort_sealed_test_overlap": int(len(set(active_df["sample_id"]) & sealed_test_ids)),
        "historical_pilot_n30_test_overlap": int(len(set(df_pilot_30["sample_id"]) & sealed_test_ids)),
        "v2_label_store_stats": v2_stats,
        "selected_candidate_model_family": best_model_name,
        "candidate_model_path": str(candidate_model_path),
        "production_model_path": str(prod_model_path),
        "production_model_sha256": prod_sha_after,
        "primary_suite": primary_suite,
        "historical_pilot_30_reference": historical_suite,
        "frozen_production_joblib_insample_reference": insample_ref,
    }

    json_out = args.results_dir / "vkos_eval_metrics.json"
    csv_out = args.results_dir / "vkos_eval_metrics.csv"
    md_out = args.results_dir / "vkos_eval_summary.md"

    json_out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    export_csv_rows(report, csv_out)
    md_text = render_markdown_summary(report)
    md_out.write_text(md_text, encoding="utf-8")

    print(md_text)
    print(f"\n[SAVED] JSON     -> {json_out}")
    print(f"[SAVED] CSV      -> {csv_out}")
    print(f"[SAVED] Markdown -> {md_out}")
    print(f"[SAVED] Joblib   -> {candidate_model_path} ({best_model_name}; production model untouched)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
