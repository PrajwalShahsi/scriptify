"""
Phase D1 — Interactive Human-in-the-Loop VKOS Labeling CLI (Isolated under experiments/).

Strict Scientific & Safety Guardrails:
  1. Read-only access to D:/My Drive/Visual2Script (never writes there).
  2. Zero modifications to production scriptify/ or live model weights.
  3. Programmatic sealed-TEST protection: loads all 1,500 split == "TEST" sample_ids
     from master_manifest.json and hard-asserts 0 overlap with the candidate pool
     and 0 overlap with every saved label record.
  4. Excludes all 30 historical Step 13C pilot IDs and all previously labeled IDs
     in experiments/data/vkos_human_labels_v2.jsonl (resumable across sessions).
  5. Zero synthetic/heuristic/LLM auto-labeling: human input only.
  6. Incremental auto-save + fsync after every single label.

Usage:
  # Verify leakage guards & inspect deterministic stratified DEV pool (non-interactive):
  .\\.venv\\Scripts\\python.exe experiments/label_vkos_cli.py --dry-run --target-count 170

  # Start / resume interactive human labeling session:
  .\\.venv\\Scripts\\python.exe experiments/label_vkos_cli.py --target-count 170
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import random
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd

# Ensure project root is importable without modifying scriptify/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scriptify.core.config import settings

# Exact 13 canonical CORE VKOS features (frozen schema)
CORE_13_FEATURES: Tuple[str, ...] = (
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
)

VALID_HUMAN_LABELS = {
    "e": ("ENRICH", 1),
    "s": ("SKIP", 0),
    "u": ("AMBIGUOUS_SKIP_REVIEW", None),
}

DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "experiments" / "data" / "vkos_human_labels_v2.jsonl"


def _configure_console_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


def _load_json_bom_safe(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _clean_json_val(val: Any) -> Any:
    """Convert pandas/numpy NaN/scalar types to clean JSON-serializable Python values."""
    if val is None:
        return None
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    try:
        if pd.isna(val):
            return None
    except Exception:
        pass
    if hasattr(val, "item"):
        try:
            return val.item()
        except Exception:
            pass
    return val


def resolve_default_paths(ref_root: Optional[Path] = None) -> Dict[str, Path]:
    root = ref_root if ref_root is not None else settings.paths.reference_root
    return {
        "reference_root": root,
        "master_manifest": settings.paths.master_manifest_path if ref_root is None else (root / "data" / "splits" / "master_manifest.json"),
        "dev_features_csv": root / "migration" / "kaggle_recovery" / "version_354919890_checkpoint_5254" / "full_scale_core_features.csv",
        "pilot_records_json": root / "data" / "processed" / "vkos" / "training_pilot" / "vkos_pilot_training_records.json",
        "checkpoint_dir": root / "migration" / "kaggle_recovery" / "version_354919890_checkpoint_5254",
        "full_scale_upstream_dir": root / "data" / "processed" / "vkos" / "full_scale_upstream",
    }


def load_manifest_index(manifest_path: Path) -> Tuple[Set[str], Dict[str, Dict[str, Any]], Dict[str, int]]:
    """
    Load master_manifest.json strictly for split governance & non-TEST metadata.
    Never retains file paths or content details for sealed TEST records.
    """
    if not manifest_path.exists():
        raise FileNotFoundError(f"Canonical master_manifest.json not found: {manifest_path}")
    raw = _load_json_bom_safe(manifest_path)
    records = raw.get("records") if isinstance(raw, dict) else raw
    if not isinstance(records, list) or not records:
        raise ValueError(f"Unexpected master_manifest.json schema at {manifest_path}")

    sealed_test_ids: Set[str] = set()
    dev_meta: Dict[str, Dict[str, Any]] = {}
    split_counts: Counter = Counter()

    for rec in records:
        sid = str(rec.get("sample_id") or rec.get("id"))
        split = str(rec.get("split", "")).upper()
        split_counts[split] += 1
        if split == "TEST":
            sealed_test_ids.add(sid)
        else:
            dev_meta[sid] = {
                "split": split,
                "dataset": str(rec.get("dataset", "")),
                "modality": str(rec.get("modality", "")).lower(),
                "filename": str(rec.get("filename", "")),
            }

    assert len(sealed_test_ids) == 1500, (
        f"Expected exactly 1,500 sealed TEST IDs in master_manifest.json, found {len(sealed_test_ids)}"
    )
    return sealed_test_ids, dev_meta, dict(split_counts)


def load_pilot_ids(pilot_json_path: Path) -> Set[str]:
    """Load existing N=30 historical pilot sample_ids to exclude from new labeling."""
    if not pilot_json_path.exists():
        raise FileNotFoundError(f"Pilot records JSON not found: {pilot_json_path}")
    raw = _load_json_bom_safe(pilot_json_path)
    records = raw.get("records") if isinstance(raw, dict) else raw
    pilot_ids = {str(r["sample_id"]) for r in records}
    assert len(pilot_ids) == 30, f"Expected 30 historical pilot IDs, found {len(pilot_ids)}"
    return pilot_ids


def load_existing_v2_labels(output_path: Path, sealed_test_ids: Set[str]) -> Dict[str, Dict[str, Any]]:
    """Load already-saved human labels from JSONL and assert zero sealed TEST overlap."""
    labeled: Dict[str, Dict[str, Any]] = {}
    if not output_path.exists():
        return labeled
    for line_num, raw_line in enumerate(output_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        rec = json.loads(line)
        sid = str(rec["sample_id"])
        assert sid not in sealed_test_ids, (
            f"SEALED TEST LEAKAGE DETECTED in {output_path} line {line_num}: {sid}"
        )
        labeled[sid] = rec
    return labeled


def _assign_stratum(row: pd.Series) -> str:
    """Assign deterministic stratification bucket balancing modality, dataset, OCR, resolution, VV, description, and entity_type."""
    mod = "video" if int(row["modality"]) == 1 else "image"
    ds = str(row.get("dataset", "UNKNOWN"))
    if mod == "video":
        return f"video|{ds}"

    ocr_val = _clean_json_val(row.get("ocr_evidence_present"))
    ocr_bin = "ocr_1" if ocr_val is not None and float(ocr_val) >= 1.0 else "ocr_0"

    has_match = _clean_json_val(row.get("has_wikidata_match"))
    res_score = _clean_json_val(row.get("resolution_score_best"))
    vv_score = _clean_json_val(row.get("visual_verification_score"))
    desc_len = _clean_json_val(row.get("description_length"))
    ent_type = str(_clean_json_val(row.get("entity_type")) or "none")

    if has_match is None or float(has_match) == 0.0 or res_score is None or float(res_score) < 0.50:
        res_bin = "res_low_or_nomatch"
    elif float(res_score) > 0.65:
        res_bin = "res_high"
    else:
        res_bin = "res_mid"

    if vv_score is None:
        vv_bin = "vv_null"
    elif float(vv_score) >= 0.25:
        vv_bin = "vv_high"
    elif float(vv_score) >= 0.18:
        vv_bin = "vv_mid"
    else:
        vv_bin = "vv_low"

    desc_bin = "desc_short" if (desc_len is None or float(desc_len) <= 25.0) else "desc_rich"
    return f"image|{ds}|{ocr_bin}|{res_bin}|{vv_bin}|{desc_bin}|{ent_type}"


def build_stratified_dev_pool(
    df_dev: pd.DataFrame,
    sealed_test_ids: Set[str],
    pilot_ids: Set[str],
    already_labeled_ids: Set[str],
    target_count: int = 170,
    video_target: int = 25,
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Build a deterministic, balanced, stratified DEV labeling pool.
    Hard-asserts zero overlap with sealed TEST IDs and zero overlap with pilot IDs.
    """
    required_cols = {"sample_id", "status", *CORE_13_FEATURES}
    missing_cols = required_cols - set(df_dev.columns)
    if missing_cols:
        raise ValueError(f"DEV features CSV missing required columns: {sorted(missing_cols)}")

    # Strict anti-leakage assertion on raw DEV CSV
    all_csv_ids = set(df_dev["sample_id"].astype(str))
    raw_test_overlap = all_csv_ids & sealed_test_ids
    assert len(raw_test_overlap) == 0, (
        f"FATAL: DEV features CSV overlaps sealed TEST split ({len(raw_test_overlap)} IDs)!"
    )

    # Filter to SUCCESS records only, excluding pilot IDs & already-labeled IDs
    eligible = df_dev[df_dev["status"].astype(str).str.upper() == "SUCCESS"].copy()
    eligible["sample_id"] = eligible["sample_id"].astype(str)
    eligible = eligible[~eligible["sample_id"].isin(sealed_test_ids)]
    eligible = eligible[~eligible["sample_id"].isin(pilot_ids)]
    eligible = eligible[~eligible["sample_id"].isin(already_labeled_ids)]
    eligible = eligible.drop_duplicates(subset=["sample_id"]).reset_index(drop=True)

    # Compute deterministic strata
    eligible["_stratum"] = eligible.apply(_assign_stratum, axis=1)

    rng = random.Random(seed)
    img_df = eligible[eligible["modality"] == 0].copy()
    vid_df = eligible[eligible["modality"] == 1].copy()

    n_video_goal = min(max(0, video_target), len(vid_df), target_count)
    n_image_goal = min(max(0, target_count - n_video_goal), len(img_df))

    def _round_robin_sample(sub_df: pd.DataFrame, goal: int) -> List[str]:
        if goal <= 0 or sub_df.empty:
            return []
        buckets: Dict[str, List[str]] = defaultdict(list)
        for sid, strat in zip(sub_df["sample_id"].tolist(), sub_df["_stratum"].tolist()):
            buckets[strat].append(sid)
        for strat in sorted(buckets.keys()):
            rng.shuffle(buckets[strat])
        # Balance dataset representation cleanly across top-level buckets
        strata_keys = sorted(buckets.keys())
        selected: List[str] = []
        while len(selected) < goal:
            progressed = False
            for strat in strata_keys:
                if buckets[strat]:
                    selected.append(buckets[strat].pop())
                    progressed = True
                    if len(selected) >= goal:
                        break
            if not progressed:
                break
        return selected

    # For images, allocate equal base quotas per image dataset (Open Images, LVIS, iNaturalist)
    # before round-robin drawing across OCR / resolution / VV / description / entity_type strata.
    selected_img_ids: List[str] = []
    if n_image_goal > 0 and not img_df.empty:
        img_datasets = sorted(img_df["dataset"].astype(str).unique().tolist())
        base_quota = n_image_goal // len(img_datasets)
        remainder = n_image_goal % len(img_datasets)
        for idx, ds in enumerate(img_datasets):
            ds_goal = base_quota + (1 if idx < remainder else 0)
            ds_sub = img_df[img_df["dataset"].astype(str) == ds]
            selected_img_ids.extend(_round_robin_sample(ds_sub, ds_goal))
        # Top up if any dataset was smaller than quota
        if len(selected_img_ids) < n_image_goal:
            remaining_img = img_df[~img_df["sample_id"].isin(set(selected_img_ids))]
            selected_img_ids.extend(_round_robin_sample(remaining_img, n_image_goal - len(selected_img_ids)))

    selected_vid_ids = _round_robin_sample(vid_df, n_video_goal)

    # Interleave image & video deterministically so every session sees mixed modalities & datasets
    selected_ids = selected_img_ids + selected_vid_ids
    rng.shuffle(selected_ids)

    selected_set = set(selected_ids)
    # Programmatic final leakage & dedup assertions
    assert len(selected_set) == len(selected_ids), "Duplicate sample_ids detected in stratified pool!"
    assert len(selected_set & sealed_test_ids) == 0, "FATAL: Stratified pool overlaps sealed TEST split!"
    assert len(selected_set & pilot_ids) == 0, "FATAL: Stratified pool overlaps historical pilot IDs!"
    assert len(selected_set & already_labeled_ids) == 0, "FATAL: Stratified pool overlaps already-labeled IDs!"

    order_map = {sid: idx for idx, sid in enumerate(selected_ids)}
    pool_df = eligible[eligible["sample_id"].isin(selected_set)].copy()
    pool_df["_order"] = pool_df["sample_id"].map(order_map)
    pool_df = pool_df.sort_values("_order").drop(columns=["_order"]).reset_index(drop=True)

    # Pool summary diagnostics
    summary = {
        "raw_dev_rows": int(len(df_dev)),
        "eligible_dev_rows": int(len(eligible)),
        "excluded_pilot_count": int(len(all_csv_ids & pilot_ids)),
        "excluded_already_labeled_count": int(len(already_labeled_ids)),
        "sealed_test_overlap": 0,
        "pilot_overlap": 0,
        "pool_size": int(len(pool_df)),
        "modality_counts": {
            "image": int((pool_df["modality"] == 0).sum()),
            "video": int((pool_df["modality"] == 1).sum()),
        },
        "split_counts": pool_df["split"].astype(str).str.upper().value_counts().to_dict(),
        "dataset_counts": pool_df["dataset"].astype(str).value_counts().to_dict(),
        "ocr_present_in_eligible": int((eligible["ocr_evidence_present"] == 1.0).sum()),
        "ocr_present_in_pool": int((pool_df["ocr_evidence_present"] == 1.0).sum()),
        "entity_types_in_pool": pool_df["entity_type"].fillna("NULL").astype(str).value_counts().to_dict(),
        "unique_strata_covered": int(pool_df["_stratum"].nunique()),
        "vv_band_counts": {
            "vv_high (>=0.25)": int((pool_df["visual_verification_score"] >= 0.25).sum()),
            "vv_mid (0.18-0.25)": int(((pool_df["visual_verification_score"] >= 0.18) & (pool_df["visual_verification_score"] < 0.25)).sum()),
            "vv_low (<0.18)": int((pool_df["visual_verification_score"] < 0.18).sum()),
            "vv_null": int(pool_df["visual_verification_score"].isna().sum()),
        },
        "res_band_counts": {
            "res_high (>0.65)": int((pool_df["resolution_score_best"] > 0.65).sum()),
            "res_mid (0.50-0.65)": int(((pool_df["resolution_score_best"] >= 0.50) & (pool_df["resolution_score_best"] <= 0.65)).sum()),
            "res_low (<0.50)": int((pool_df["resolution_score_best"] < 0.50).sum()),
            "res_null": int(pool_df["resolution_score_best"].isna().sum()),
        },
    }
    return pool_df, summary


class CompanionMetadataReader:
    """Read-only lookup of per-sample evidence, Wikidata candidates, visual verification, and track alignment."""

    def __init__(self, checkpoint_dir: Path, upstream_dir: Path):
        self.checkpoint_dir = checkpoint_dir
        self.upstream_dir = upstream_dir
        self._video_align: Dict[str, Dict[str, Any]] = {}
        align_csv = checkpoint_dir / "object_track_alignment.csv"
        if align_csv.exists():
            try:
                adf = pd.read_csv(align_csv)
                for _, r in adf.iterrows():
                    self._video_align[str(r["sample_id"])] = {
                        "detected_category": _clean_json_val(r.get("detected_category")),
                        "candidate_entities": _clean_json_val(r.get("candidate_entities")),
                        "mapping_status": _clean_json_val(r.get("mapping_status")),
                        "verification_reason": _clean_json_val(r.get("verification_reason")),
                    }
            except Exception:
                pass

    def _find_json(self, subdir: str, filename: str) -> Optional[Path]:
        for base in (self.checkpoint_dir, self.upstream_dir):
            p = base / subdir / filename
            if p.exists():
                return p
        return None

    def get_sample_context(self, sample_id: str) -> Dict[str, Any]:
        ctx: Dict[str, Any] = {
            "detected_labels": [],
            "ocr_texts": [],
            "resolution_status": None,
            "top_candidates": [],
            "visual_verification_top": None,
            "video_alignment": self._video_align.get(sample_id),
        }

        ev_path = self._find_json("evidence_fusion", f"{sample_id}_evidence.json")
        if ev_path is not None:
            try:
                ev = _load_json_bom_safe(ev_path)
                objs = ev.get("objects") or []
                for obj in objs[:5]:
                    lbl = obj.get("label") or obj.get("phrase") or "object"
                    conf = obj.get("detection_confidence")
                    ctx["detected_labels"].append(
                        f"{lbl} ({conf:.2f})" if isinstance(conf, (int, float)) else str(lbl)
                    )
                    for t in (obj.get("associated_text") or []):
                        txt = t.get("text") if isinstance(t, dict) else str(t)
                        if txt:
                            ctx["ocr_texts"].append(txt)
                for t in (ev.get("unassociated_text") or []):
                    txt = t.get("text") if isinstance(t, dict) else str(t)
                    if txt:
                        ctx["ocr_texts"].append(txt)
            except Exception:
                pass

        er_path = self._find_json("entity_resolution", f"{sample_id}_entity_resolution.json")
        if er_path is not None:
            try:
                er = _load_json_bom_safe(er_path)
                kr = er.get("knowledge_resolution") or {}
                ctx["resolution_status"] = kr.get("status")
                cands = kr.get("candidate_entities") or []
                for c in cands[:3]:
                    if isinstance(c, dict):
                        ctx["top_candidates"].append({
                            "qid": c.get("wikidata_id") or c.get("qid"),
                            "label": c.get("label"),
                            "description": c.get("description"),
                            "source_candidate": c.get("source_candidate"),
                            "resolution_score": c.get("resolution_score"),
                        })
            except Exception:
                pass

        vv_path = self._find_json("visual_verification", f"{sample_id}_visual_verification.json")
        if vv_path is not None:
            try:
                vv = _load_json_bom_safe(vv_path)
                cands = vv.get("candidates") or []
                if cands and isinstance(cands[0], dict):
                    c0 = cands[0]
                    ctx["visual_verification_top"] = {
                        "qid": c0.get("wikidata_id"),
                        "label": c0.get("label"),
                        "combined_sim": c0.get("combined_visual_similarity"),
                        "status": c0.get("visual_verification_status"),
                    }
            except Exception:
                pass

        return ctx


def _fmt_num(val: Any, digits: int = 4) -> str:
    clean = _clean_json_val(val)
    if clean is None:
        return "NULL"
    if isinstance(clean, float):
        return f"{clean:.{digits}f}"
    return str(clean)


def format_record_card(
    idx: int,
    total: int,
    row: pd.Series,
    manifest_info: Dict[str, Any],
    ctx: Dict[str, Any],
) -> str:
    sid = str(row["sample_id"])
    mod = "VIDEO" if int(row["modality"]) == 1 else "IMAGE"
    split = str(row.get("split", manifest_info.get("split", ""))).upper()
    ds = str(row.get("dataset", manifest_info.get("dataset", "")))
    fname = manifest_info.get("filename", "")

    lines = [
        "=" * 84,
        f"[{idx}/{total}]  SAMPLE: {sid}  |  {mod}  |  {ds}  |  SPLIT: {split} (DEV)",
    ]
    if fname:
        lines.append(f"  Source file : {fname}")
    if ctx["detected_labels"]:
        lines.append(f"  Detected    : {', '.join(ctx['detected_labels'])}")
    if ctx["ocr_texts"]:
        lines.append(f"  OCR text    : {', '.join(ctx['ocr_texts'][:5])}")
    else:
        lines.append("  OCR text    : (none)")

    if mod == "VIDEO" and ctx.get("video_alignment"):
        va = ctx["video_alignment"]
        lines.append(
            f"  Video Track : status={va.get('mapping_status')} | category={va.get('detected_category')} | cands={va.get('candidate_entities')}"
        )

    lines.append(f"  Resolution  : status={ctx.get('resolution_status') or 'N/A'}")
    if ctx["top_candidates"]:
        for rank, c in enumerate(ctx["top_candidates"], start=1):
            lines.append(
                f"    #{rank} [{c.get('qid')}] {c.get('label')} "
                f"(res={_fmt_num(c.get('resolution_score'), 3)}, src='{c.get('source_candidate')}')"
            )
            lines.append(f"        desc: {c.get('description') or '(empty)'}")
    else:
        lines.append("    (no Wikidata candidates retrieved)")

    if ctx.get("visual_verification_top"):
        vt = ctx["visual_verification_top"]
        lines.append(
            f"  Top OpenCLIP: [{vt.get('qid')}] {vt.get('label')} | sim={_fmt_num(vt.get('combined_sim'), 4)} ({vt.get('status')})"
        )

    lines.append("-" * 84)
    lines.append("  13 CORE VKOS SIGNALS:")
    lines.append(
        f"    visual_verification_score={_fmt_num(row['visual_verification_score'])} | "
        f"object_prominence={_fmt_num(row['object_prominence'])} | "
        f"detection_confidence={_fmt_num(row['detection_confidence'])}"
    )
    lines.append(
        f"    resolution_score_best={_fmt_num(row['resolution_score_best'])} | "
        f"resolution_margin={_fmt_num(row['resolution_margin'])} | "
        f"knowledge_candidate_count={_fmt_num(row['knowledge_candidate_count'], 0)}"
    )
    lines.append(
        f"    has_wikidata_match={_fmt_num(row['has_wikidata_match'], 0)} | "
        f"description_length={_fmt_num(row['description_length'], 0)} | "
        f"entity_type={_fmt_num(row['entity_type'])}"
    )
    lines.append(
        f"    ocr_evidence_present={_fmt_num(row['ocr_evidence_present'], 0)} | "
        f"ocr_evidence_count={_fmt_num(row['ocr_evidence_count'], 0)} | "
        f"num_objects_in_scene={_fmt_num(row['num_objects_in_scene'], 0)} | "
        f"modality={int(row['modality'])}"
    )
    lines.append("-" * 84)
    return "\n".join(lines)


def _read_single_key(prompt: str) -> str:
    """Read single keystroke on Windows interactive console, falling back to input() cleanly."""
    if sys.stdin.isatty():
        try:
            import msvcrt  # Windows standard library
            print(prompt, end="", flush=True)
            while True:
                ch = msvcrt.getwch()
                if ch in ("\x03", "\x1a"):  # Ctrl+C / Ctrl+Z
                    print()
                    return "q"
                key = ch.strip().lower()
                if key in ("e", "s", "u", "q"):
                    print(key)
                    return key
        except Exception:
            pass
    while True:
        raw = input(prompt).strip().lower()
        if raw in ("e", "s", "u", "q"):
            return raw
        print("  Invalid key. Press: [e]=ENRICH, [s]=SKIP, [u]=AMBIGUOUS/SKIP_REVIEW, [q]=save & quit")


def validate_and_build_label_record(
    row: pd.Series,
    human_label: str,
    binary_target: Optional[int],
    annotator: str,
    rationale: str,
    ctx: Dict[str, Any],
    sealed_test_ids: Set[str],
    pilot_ids: Set[str],
) -> Dict[str, Any]:
    """Validate schema & anti-leakage invariants before persisting a human label."""
    sid = str(row["sample_id"])
    assert sid not in sealed_test_ids, f"FATAL: Attempted to label sealed TEST sample {sid}"
    assert sid not in pilot_ids, f"FATAL: Attempted to re-label historical pilot sample {sid}"
    assert human_label in ("ENRICH", "SKIP", "AMBIGUOUS_SKIP_REVIEW"), f"Invalid label: {human_label}"
    assert (
        (human_label == "ENRICH" and binary_target == 1)
        or (human_label == "SKIP" and binary_target == 0)
        or (human_label == "AMBIGUOUS_SKIP_REVIEW" and binary_target is None)
    ), "Label / binary_target mismatch"

    core_features = {col: _clean_json_val(row[col]) for col in CORE_13_FEATURES}
    assert set(core_features.keys()) == set(CORE_13_FEATURES), "CORE feature schema mismatch"

    top_cand = ctx["top_candidates"][0] if ctx.get("top_candidates") else {}
    return {
        "schema_version": "2.0",
        "sample_id": sid,
        "split": str(row["split"]).upper(),
        "dataset": str(row["dataset"]),
        "modality_raw": "video" if int(row["modality"]) == 1 else "image",
        "human_label": human_label,
        "binary_target": binary_target,
        "label_source": "human_cli_v2",
        "annotator": annotator,
        "rationale": rationale,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_qid": top_cand.get("qid"),
        "candidate_label": top_cand.get("label"),
        "candidate_description": top_cand.get("description"),
        "core_features": core_features,
    }


def append_label_jsonl(output_path: Path, record: Dict[str, Any]) -> None:
    """Append a single validated human label record immediately with flush + fsync."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with output_path.open("a", encoding="utf-8") as f:
        f.write(line)
        f.flush()
        os.fsync(f.fileno())


def main() -> int:
    _configure_console_utf8()
    parser = argparse.ArgumentParser(
        description="Interactive human-in-the-loop VKOS labeling CLI for DEV extracted records."
    )
    parser.add_argument("--reference-root", type=Path, default=None, help="Read-only Visual2Script root override.")
    parser.add_argument("--dev-csv", type=Path, default=None, help="Override path to DEV full_scale_core_features.csv.")
    parser.add_argument("--manifest", type=Path, default=None, help="Override path to master_manifest.json.")
    parser.add_argument("--pilot-json", type=Path, default=None, help="Override path to vkos_pilot_training_records.json.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Append-only JSONL label store.")
    parser.add_argument("--target-count", type=int, default=170, help="Target stratified DEV pool size (default: 170).")
    parser.add_argument("--video-count", type=int, default=25, help="Target DEV video count in pool (default: 25).")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic sampling seed (default: 42).")
    parser.add_argument("--annotator", type=str, default="human_primary", help="Annotator identifier stored with labels.")
    parser.add_argument("--ask-rationale", action="store_true", help="Prompt for optional short rationale after each keystroke.")
    parser.add_argument("--dry-run", action="store_true", help="Verify anti-leakage guards & print stratified pool summary without labeling.")
    args = parser.parse_args()

    defaults = resolve_default_paths(args.reference_root)
    manifest_path = args.manifest or defaults["master_manifest"]
    dev_csv_path = args.dev_csv or defaults["dev_features_csv"]
    pilot_json_path = args.pilot_json or defaults["pilot_records_json"]

    sealed_test_ids, dev_manifest_meta, manifest_splits = load_manifest_index(manifest_path)
    pilot_ids = load_pilot_ids(pilot_json_path)
    existing_labels = load_existing_v2_labels(args.output, sealed_test_ids)

    if not dev_csv_path.exists():
        raise FileNotFoundError(f"DEV features CSV not found: {dev_csv_path}")
    df_dev = pd.read_csv(dev_csv_path)

    pool_df, summary = build_stratified_dev_pool(
        df_dev=df_dev,
        sealed_test_ids=sealed_test_ids,
        pilot_ids=pilot_ids,
        already_labeled_ids=set(existing_labels.keys()),
        target_count=args.target_count,
        video_target=args.video_count,
        seed=args.seed,
    )

    reader = CompanionMetadataReader(
        checkpoint_dir=defaults["checkpoint_dir"],
        upstream_dir=defaults["full_scale_upstream_dir"],
    )

    print("=" * 84)
    print("SCRIPTIFY PHASE D1 — STRATIFIED DEV HUMAN LABELING CLI")
    print("=" * 84)
    print(f"Manifest splits      : {manifest_splits} (SEALED TEST = {len(sealed_test_ids)} PROTECTED)")
    print(f"DEV feature CSV      : {dev_csv_path} ({summary['raw_dev_rows']} rows)")
    print(f"Excluded pilot IDs   : {summary['excluded_pilot_count']} (out of 30 historical pilot IDs)")
    print(f"Already labeled (v2) : {summary['excluded_already_labeled_count']} -> {args.output}")
    print(f"Sealed TEST overlap  : {summary['sealed_test_overlap']}  [ASSERTED == 0]")
    print(f"Pilot ID overlap     : {summary['pilot_overlap']}  [ASSERTED == 0]")
    print(f"Stratified pool size : {summary['pool_size']} across {summary['unique_strata_covered']} unique strata")
    print(f"  Modality breakdown : {summary['modality_counts']}")
    print(f"  Split breakdown    : {summary['split_counts']}")
    print(f"  Dataset breakdown  : {summary['dataset_counts']}")
    print(f"  Visual verif bands : {summary['vv_band_counts']}")
    print(f"  Resolution bands   : {summary['res_band_counts']}")
    print(f"  OCR present count  : {summary['ocr_present_in_pool']} / {summary['pool_size']} (eligible DEV OCR-present: {summary['ocr_present_in_eligible']})")
    print(f"  Entity types       : {summary['entity_types_in_pool']}")
    print("=" * 84)

    if args.dry_run:
        print("\n[DRY-RUN PREVIEW — FIRST 3 STRATIFIED DEV SAMPLES (ZERO SEALED TEST)]")
        for idx in range(min(3, len(pool_df))):
            row = pool_df.iloc[idx]
            sid = str(row["sample_id"])
            assert sid not in sealed_test_ids
            ctx = reader.get_sample_context(sid)
            print(format_record_card(idx + 1, len(pool_df), row, dev_manifest_meta.get(sid, {}), ctx))
        print("\n[DRY-RUN PASS] Anti-leakage assertions passed (sealed_test_overlap == 0). No files written.")
        return 0

    if pool_df.empty:
        print("No remaining unlabeled DEV samples in the requested pool.")
        return 0

    print("\nANNOTATION QUESTION (Step 12A Canonical):")
    print("  Based ONLY on the available visual, textual, candidate-identity, and retrieved-knowledge")
    print("  evidence, would reliable external knowledge materially add useful factual/contextual")
    print("  information to the creator-facing script?")
    print("CONTROLS: [e] = ENRICH | [s] = SKIP | [u] = AMBIGUOUS/SKIP_REVIEW | [q] = Save & Quit\n")

    session_counts: Counter = Counter()
    for idx, (_, row) in enumerate(pool_df.iterrows(), start=1):
        sid = str(row["sample_id"])
        ctx = reader.get_sample_context(sid)
        print(format_record_card(idx, len(pool_df), row, dev_manifest_meta.get(sid, {}), ctx))
        key = _read_single_key("Label [e=ENRICH / s=SKIP / u=AMBIGUOUS / q=QUIT]: ")
        if key == "q":
            print(f"\nSaved & exiting cleanly. Session labels recorded: {dict(session_counts)}")
            break

        human_label, binary_target = VALID_HUMAN_LABELS[key]
        rationale = ""
        if args.ask_rationale:
            rationale = input("Optional short rationale (Enter to skip): ").strip()

        record = validate_and_build_label_record(
            row=row,
            human_label=human_label,
            binary_target=binary_target,
            annotator=args.annotator,
            rationale=rationale,
            ctx=ctx,
            sealed_test_ids=sealed_test_ids,
            pilot_ids=pilot_ids,
        )
        append_label_jsonl(args.output, record)
        session_counts[human_label] += 1
        total_saved = len(existing_labels) + sum(session_counts.values())
        print(f"  -> Saved {sid} as {human_label} (total v2 saved: {total_saved})\n")

    print(f"Session summary: {dict(session_counts)} | Store: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
