"""
Phase D1-UI — Isolated Local Visual Labeling Web App (experiments/label_vkos_ui.py).

Self-contained FastAPI + vanilla HTML/CSS/JS split-screen interface for human
annotation of the 170 stratified DEV VKOS samples.

Strict Scientific & Safety Guardrails:
  1. ZERO modifications to production scriptify/, tests/, or data/models/.
  2. ZERO extra pip packages (uses only fastapi, uvicorn, pandas, and stdlib in .venv).
  3. Read-only access to D:/My Drive/Visual2Script.
  4. Programmatic sealed-TEST protection: reuses the exact 170-sample DEV pool
     builder from experiments/label_vkos_cli.py and asserts sealed_TEST_overlap == 0.
  5. Safe media serving: serves files ONLY for sample_ids in the verified 170 DEV pool
     after asserting resolved_path.is_relative_to(reference_root).
  6. Binds strictly to 127.0.0.1:8001 (never 0.0.0.0).
  7. Clean DOM construction: zero innerHTML for dynamic sample data.

Usage:
  # Run non-interactive verification & media availability self-check:
  .\\.venv\\Scripts\\python.exe experiments\\label_vkos_ui.py --self-check

  # Launch local visual labeling UI at http://127.0.0.1:8001 :
  .\\.venv\\Scripts\\python.exe experiments\\label_vkos_ui.py
"""

from __future__ import annotations

import argparse
from collections import Counter
import io
import json
import mimetypes
import os
from pathlib import Path
import sys
import threading
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
import pandas as pd
from pydantic import BaseModel, Field

# Ensure project root is importable without modifying scriptify/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments.label_vkos_cli import (
    CORE_13_FEATURES,
    DEFAULT_OUTPUT_PATH,
    VALID_HUMAN_LABELS,
    CompanionMetadataReader,
    _clean_json_val,
    _configure_console_utf8,
    _load_json_bom_safe,
    append_label_jsonl,
    build_stratified_dev_pool,
    load_existing_v2_labels,
    load_manifest_index,
    load_pilot_ids,
    resolve_default_paths,
    validate_and_build_label_record,
)

MEDIA_MIME_MAP: Dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".avi": "video/x-msvideo",
    ".mkv": "video/x-matroska",
}


class LabelSubmitPayload(BaseModel):
    sample_id: str = Field(..., min_length=1, max_length=64)
    key: str = Field(..., pattern=r"^[esuESU]$")
    rationale: str = Field(default="", max_length=500)
    annotator: str = Field(default="human_primary", max_length=64)


class VKOSLabelingState:
    """
    Holds the canonical 170-sample stratified DEV pool in memory and synchronizes
    incrementally with experiments/data/vkos_human_labels_v2.jsonl.
    """

    def __init__(
        self,
        reference_root: Optional[Path] = None,
        output_path: Path = DEFAULT_OUTPUT_PATH,
        target_count: int = 170,
        video_count: int = 25,
        seed: int = 42,
    ):
        self._lock = threading.Lock()
        self.defaults = resolve_default_paths(reference_root)
        self.reference_root: Path = self.defaults["reference_root"].resolve()
        self.manifest_path: Path = self.defaults["master_manifest"]
        self.dev_csv_path: Path = self.defaults["dev_features_csv"]
        self.pilot_json_path: Path = self.defaults["pilot_records_json"]
        self.output_path: Path = output_path
        self.target_count = target_count
        self.video_count = video_count
        self.seed = seed

        # 1. Load manifest split index & pilot IDs
        self.sealed_test_ids, self.dev_manifest_meta, self.manifest_splits = load_manifest_index(
            self.manifest_path
        )
        self.pilot_ids = load_pilot_ids(self.pilot_json_path)

        # 2. Build fixed canonical 170-sample DEV pool (already_labeled_ids=set() keeps order 1..170 stable)
        if not self.dev_csv_path.exists():
            raise FileNotFoundError(f"DEV features CSV not found: {self.dev_csv_path}")
        df_dev = pd.read_csv(self.dev_csv_path)
        self.pool_df, self.pool_summary = build_stratified_dev_pool(
            df_dev=df_dev,
            sealed_test_ids=self.sealed_test_ids,
            pilot_ids=self.pilot_ids,
            already_labeled_ids=set(),
            target_count=self.target_count,
            video_target=self.video_count,
            seed=self.seed,
        )

        self.pool_ids_ordered: List[str] = [str(s) for s in self.pool_df["sample_id"].tolist()]
        self.pool_id_set: Set[str] = set(self.pool_ids_ordered)
        self.pool_rows_by_id: Dict[str, pd.Series] = {
            str(row["sample_id"]): row for _, row in self.pool_df.iterrows()
        }

        # Strict programmatic anti-leakage assertions
        assert len(self.pool_id_set & self.sealed_test_ids) == 0, (
            "FATAL: 170-sample DEV pool overlaps sealed TEST split!"
        )
        assert len(self.pool_id_set & self.pilot_ids) == 0, (
            "FATAL: 170-sample DEV pool overlaps historical N=30 pilot IDs!"
        )
        assert len(self.pool_ids_ordered) == self.target_count, (
            f"Expected {self.target_count} pool samples, got {len(self.pool_ids_ordered)}"
        )

        # 3. Map verified pool sample_ids to local read-only media paths under reference_root
        self.pool_media_map: Dict[str, Optional[Path]] = {}
        self.pool_source_rel_map: Dict[str, str] = {}
        self._index_pool_media_paths()

        # 4. Companion evidence/resolution/OpenCLIP reader
        self.reader = CompanionMetadataReader(
            checkpoint_dir=self.defaults["checkpoint_dir"],
            upstream_dir=self.defaults["full_scale_upstream_dir"],
        )

    def _index_pool_media_paths(self) -> None:
        """
        Index local media paths exclusively for the 170 verified DEV pool IDs.
        Enforces resolved_path.is_relative_to(reference_root).
        """
        raw = _load_json_bom_safe(self.manifest_path)
        records = raw.get("records") if isinstance(raw, dict) else raw
        for rec in records:
            sid = str(rec.get("sample_id") or rec.get("id"))
            if sid not in self.pool_id_set:
                continue
            assert str(rec.get("split", "")).upper() != "TEST", f"Sealed TEST record in pool: {sid}"
            rel_source = str(rec.get("source_path") or "").strip()
            self.pool_source_rel_map[sid] = rel_source
            resolved_media: Optional[Path] = None
            if rel_source:
                candidate = (self.reference_root / rel_source).resolve()
                if candidate.is_relative_to(self.reference_root) and candidate.exists() and candidate.is_file():
                    resolved_media = candidate
            self.pool_media_map[sid] = resolved_media

    def get_media_availability_report(self) -> Dict[str, Any]:
        """Compute exact local on-disk media availability across the 170 DEV pool."""
        found_total = 0
        missing_total = 0
        by_modality = {"image": {"found": 0, "missing": 0}, "video": {"found": 0, "missing": 0}}
        by_dataset: Dict[str, Dict[str, int]] = {}
        first_available_sid: Optional[str] = None

        for sid in self.pool_ids_ordered:
            row = self.pool_rows_by_id[sid]
            mod = "video" if int(row["modality"]) == 1 else "image"
            ds = str(row["dataset"])
            if ds not in by_dataset:
                by_dataset[ds] = {"found": 0, "missing": 0, "total": 0}
            by_dataset[ds]["total"] += 1

            p = self.pool_media_map.get(sid)
            if p is not None and p.exists():
                found_total += 1
                by_modality[mod]["found"] += 1
                by_dataset[ds]["found"] += 1
                if first_available_sid is None:
                    first_available_sid = sid
            else:
                missing_total += 1
                by_modality[mod]["missing"] += 1
                by_dataset[ds]["missing"] += 1

        return {
            "pool_size": len(self.pool_ids_ordered),
            "sealed_test_overlap": int(len(self.pool_id_set & self.sealed_test_ids)),
            "pilot_overlap": int(len(self.pool_id_set & self.pilot_ids)),
            "found_on_disk": found_total,
            "missing_on_disk": missing_total,
            "by_modality": by_modality,
            "by_dataset": by_dataset,
            "first_available_sample_id": first_available_sid,
        }

    def _read_ordered_v2_records(self) -> List[Dict[str, Any]]:
        """Read all saved records in order from vkos_human_labels_v2.jsonl with anti-leakage check."""
        if not self.output_path.exists():
            return []
        records: List[Dict[str, Any]] = []
        for line_no, raw_line in enumerate(self.output_path.read_text(encoding="utf-8").splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            rec = json.loads(line)
            sid = str(rec["sample_id"])
            assert sid not in self.sealed_test_ids, (
                f"SEALED TEST LEAKAGE DETECTED in {self.output_path} line {line_no}: {sid}"
            )
            records.append(rec)
        return records

    def get_next_payload(self) -> Dict[str, Any]:
        """Return live progress counters and the next unlabeled sample in the 170-sample DEV pool."""
        with self._lock:
            saved_records = self._read_ordered_v2_records()
            labeled_by_id = {str(r["sample_id"]): r for r in saved_records}

            pool_labeled_count = 0
            class_counts: Counter = Counter()
            for r in saved_records:
                lbl = str(r.get("human_label", "UNKNOWN"))
                class_counts[lbl] += 1
                if str(r.get("sample_id")) in self.pool_id_set:
                    pool_labeled_count += 1

            next_sid: Optional[str] = None
            next_pool_index: Optional[int] = None
            for idx, sid in enumerate(self.pool_ids_ordered, start=1):
                if sid not in labeled_by_id:
                    next_sid = sid
                    next_pool_index = idx
                    break

            last_saved = saved_records[-1] if saved_records else None
            progress = {
                "pool_total": len(self.pool_ids_ordered),
                "pool_labeled": pool_labeled_count,
                "pool_remaining": len(self.pool_ids_ordered) - pool_labeled_count,
                "total_v2_records": len(saved_records),
                "enrich_count": int(class_counts.get("ENRICH", 0)),
                "skip_count": int(class_counts.get("SKIP", 0)),
                "ambiguous_count": int(class_counts.get("AMBIGUOUS_SKIP_REVIEW", 0)),
                "can_undo": len(saved_records) > 0,
                "last_labeled_sample_id": last_saved.get("sample_id") if last_saved else None,
                "last_labeled_decision": last_saved.get("human_label") if last_saved else None,
            }

            if next_sid is None:
                return {
                    "completed": True,
                    "progress": progress,
                    "sample": None,
                }

            row = self.pool_rows_by_id[next_sid]
            manifest_info = self.dev_manifest_meta.get(next_sid, {})
            ctx = self.reader.get_sample_context(next_sid)
            media_path = self.pool_media_map.get(next_sid)
            media_present = bool(media_path is not None and media_path.exists())
            media_ext = media_path.suffix.lower() if (media_path is not None) else ""
            mod_str = "video" if int(row["modality"]) == 1 else "image"

            core_features = {col: _clean_json_val(row[col]) for col in CORE_13_FEATURES}

            return {
                "completed": False,
                "progress": progress,
                "sample": {
                    "pool_index": next_pool_index,
                    "pool_total": len(self.pool_ids_ordered),
                    "sample_id": next_sid,
                    "split": str(row.get("split", manifest_info.get("split", ""))).upper(),
                    "dataset": str(row.get("dataset", manifest_info.get("dataset", ""))),
                    "modality": mod_str,
                    "filename": manifest_info.get("filename", ""),
                    "source_rel_path": self.pool_source_rel_map.get(next_sid, ""),
                    "media_available": media_present,
                    "media_ext": media_ext,
                    "media_url": f"/api/media/{next_sid}" if media_present else None,
                    "video_keyframes_url": (
                        f"/api/video_keyframes/{next_sid}" if (media_present and mod_str == "video") else None
                    ),
                    "context": ctx,
                    "core_features": core_features,
                },
            }

    def submit_label(self, payload: LabelSubmitPayload) -> Dict[str, Any]:
        """Validate and append a human label for a verified 170-pool DEV sample."""
        sid = payload.sample_id.strip()
        if sid in self.sealed_test_ids:
            raise HTTPException(status_code=403, detail="Forbidden: sealed TEST sample.")
        if sid not in self.pool_id_set:
            raise HTTPException(status_code=404, detail=f"Sample '{sid}' is not in the 170 DEV pool.")

        key = payload.key.strip().lower()
        if key not in VALID_HUMAN_LABELS:
            raise HTTPException(status_code=400, detail="Invalid label key; expected 'e', 's', or 'u'.")

        with self._lock:
            existing = load_existing_v2_labels(self.output_path, self.sealed_test_ids)
            if sid in existing:
                raise HTTPException(
                    status_code=409,
                    detail=f"Sample '{sid}' is already labeled ({existing[sid].get('human_label')}). Use Undo first if revising.",
                )

            human_label, binary_target = VALID_HUMAN_LABELS[key]
            row = self.pool_rows_by_id[sid]
            ctx = self.reader.get_sample_context(sid)
            record = validate_and_build_label_record(
                row=row,
                human_label=human_label,
                binary_target=binary_target,
                annotator=payload.annotator.strip() or "human_primary",
                rationale=payload.rationale.strip(),
                ctx=ctx,
                sealed_test_ids=self.sealed_test_ids,
                pilot_ids=self.pilot_ids,
            )
            append_label_jsonl(self.output_path, record)

        return self.get_next_payload()

    def undo_last_label(self) -> Dict[str, Any]:
        """Atomically remove the most recent label entry from vkos_human_labels_v2.jsonl."""
        with self._lock:
            records = self._read_ordered_v2_records()
            if not records:
                raise HTTPException(status_code=400, detail="No saved labels to undo.")
            removed = records.pop()

            self.output_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.output_path.with_suffix(".jsonl.tmp")
            with tmp_path.open("w", encoding="utf-8") as f:
                for rec in records:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.output_path)

        next_state = self.get_next_payload()
        next_state["undone_sample_id"] = removed.get("sample_id")
        next_state["undone_label"] = removed.get("human_label")
        return next_state

    def resolve_safe_media_path(self, sample_id: str) -> Path:
        """
        Resolve local media file strictly for sample_ids in the verified 170 DEV pool.
        Rejects any unknown or sealed TEST ID with 404 and enforces reference_root containment.
        """
        sid = sample_id.strip()
        if sid in self.sealed_test_ids or sid not in self.pool_id_set:
            raise HTTPException(status_code=404, detail="Sample ID not found in verified 170 DEV pool.")
        media_path = self.pool_media_map.get(sid)
        if media_path is None or not media_path.exists() or not media_path.is_file():
            raise HTTPException(status_code=404, detail="Raw media file not present locally on disk.")
        resolved = media_path.resolve()
        if not resolved.is_relative_to(self.reference_root):
            raise HTTPException(status_code=403, detail="Media path outside reference root is forbidden.")
        return resolved


# ============================================================================
# Self-Contained Split-Screen HTML/CSS/JS Application (Zero innerHTML)
# ============================================================================

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Scriptify Phase D1 — VKOS Visual Labeling Studio (170 DEV Pool)</title>
  <style>
    :root {
      --bg: #EFEBE2;
      --panel: #F6F3EC;
      --shelf: #E6E1D5;
      --border: #D4CEC0;
      --ink: #1E222B;
      --muted: #555863;
      --subtle: #767570;
      --cobalt: #14348F;
      --enrich-bg: #166534;
      --enrich-hover: #14532D;
      --skip-bg: #B45309;
      --skip-hover: #92400E;
      --ambig-bg: #4B5563;
      --ambig-hover: #374151;
      --danger: #991B1B;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: var(--bg);
      color: var(--ink);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
    }
    /* Top Header & Progress Bar */
    .topbar {
      background: var(--panel);
      border-bottom: 1px solid var(--border);
      padding: 10px 18px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      position: sticky;
      top: 0;
      z-index: 20;
    }
    .brand-group {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .brand-title {
      font-weight: 700;
      font-size: 15px;
      color: var(--cobalt);
      letter-spacing: 0.02em;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      padding: 3px 9px;
      border-radius: 2px;
      font-size: 12px;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-weight: 600;
      background: var(--shelf);
      border: 1px solid var(--border);
      color: var(--ink);
    }
    .pill-cobalt {
      background: var(--cobalt);
      color: #FFFFFF;
      border-color: var(--cobalt);
    }
    .progress-cluster {
      display: flex;
      align-items: center;
      gap: 14px;
      flex-wrap: wrap;
    }
    .progress-track {
      width: 180px;
      height: 8px;
      background: var(--shelf);
      border: 1px solid var(--border);
      border-radius: 2px;
      overflow: hidden;
    }
    .progress-fill {
      height: 100%;
      background: var(--cobalt);
      width: 0%;
      transition: width 0.2s ease;
    }
    .stat-enrich { color: var(--enrich-bg); font-weight: 700; }
    .stat-skip { color: var(--skip-bg); font-weight: 700; }
    .stat-ambig { color: var(--ambig-bg); font-weight: 700; }

    /* Split-Screen Workspace */
    .workspace {
      display: grid;
      grid-template-columns: 1.15fr 1fr;
      gap: 16px;
      padding: 16px 18px;
      flex: 1;
      max-width: 1680px;
      width: 100%;
      margin: 0 auto;
    }
    @media (max-width: 1024px) {
      .workspace { grid-template-columns: 1fr; }
    }
    .pane {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 2px;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }
    .pane-header {
      background: var(--shelf);
      border-bottom: 1px solid var(--border);
      padding: 9px 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
    }
    .media-stage {
      flex: 1;
      min-height: 430px;
      max-height: 68vh;
      background: #181A20;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      position: relative;
      overflow: auto;
      padding: 12px;
    }
    .media-img {
      max-width: 100%;
      max-height: 64vh;
      object-fit: contain;
      cursor: zoom-in;
      border-radius: 2px;
      transition: transform 0.15s ease;
    }
    .media-img.zoomed {
      max-width: none;
      max-height: none;
      width: 165%;
      cursor: zoom-out;
    }
    .media-video {
      max-width: 100%;
      max-height: 62vh;
      border-radius: 2px;
      background: #000;
    }
    .media-placeholder {
      background: #23262F;
      border: 1px dashed #6B7280;
      color: #E5E7EB;
      padding: 24px 20px;
      border-radius: 2px;
      text-align: center;
      max-width: 460px;
      font-size: 13px;
      line-height: 1.5;
    }
    .question-box {
      padding: 12px 14px;
      border-top: 1px solid var(--border);
      background: var(--panel);
      font-size: 13px;
      line-height: 1.45;
    }
    .question-label {
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--cobalt);
      margin-bottom: 4px;
    }
    .file-caption {
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-size: 11px;
      color: var(--subtle);
      margin-top: 6px;
      word-break: break-all;
    }

    /* Right Pane Evidence Cards & Controls */
    .right-scroll {
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      overflow-y: auto;
      max-height: 83vh;
    }
    .section-card {
      background: #FAF8F3;
      border: 1px solid var(--border);
      border-radius: 2px;
      padding: 11px 13px;
    }
    .section-title {
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
      margin-bottom: 8px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .kv-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      font-size: 13px;
      margin-bottom: 5px;
    }
    .cand-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .cand-item {
      background: var(--panel);
      border: 1px solid var(--border);
      border-left: 3px solid var(--cobalt);
      padding: 8px 10px;
      border-radius: 2px;
    }
    .cand-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-size: 13px;
      font-weight: 600;
      margin-bottom: 3px;
    }
    .qid-link {
      color: var(--cobalt);
      text-decoration: underline;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-weight: 700;
    }
    .cand-desc {
      font-size: 12px;
      color: var(--muted);
      line-height: 1.35;
    }
    .features-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 6px;
    }
    @media (max-width: 640px) {
      .features-grid { grid-template-columns: repeat(2, 1fr); }
    }
    .feat-cell {
      background: var(--panel);
      border: 1px solid var(--border);
      padding: 5px 7px;
      border-radius: 2px;
    }
    .feat-name {
      font-size: 10px;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      color: var(--subtle);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .feat-val {
      font-size: 12px;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-weight: 700;
      color: var(--ink);
      margin-top: 2px;
    }
    .feat-val.is-null {
      color: #9CA3AF;
      font-weight: 500;
    }

    /* Controls & Action Buttons */
    .note-input {
      width: 100%;
      padding: 8px 10px;
      font-size: 13px;
      border: 1px solid var(--border);
      border-radius: 2px;
      background: #FFFFFF;
      color: var(--ink);
    }
    .note-input:focus {
      outline: 2px solid var(--cobalt);
    }
    .action-bar {
      display: grid;
      grid-template-columns: 1fr 1fr 1fr auto;
      gap: 8px;
      align-items: stretch;
    }
    .btn {
      border: none;
      border-radius: 2px;
      padding: 12px 10px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 3px;
      color: #FFFFFF;
      transition: opacity 0.12s ease, transform 0.05s ease;
    }
    .btn:active { transform: translateY(1px); }
    .btn:disabled { opacity: 0.45; cursor: not-allowed; }
    .btn-enrich { background: var(--enrich-bg); }
    .btn-enrich:hover:not(:disabled) { background: var(--enrich-hover); }
    .btn-skip { background: var(--skip-bg); }
    .btn-skip:hover:not(:disabled) { background: var(--skip-hover); }
    .btn-ambig { background: var(--ambig-bg); }
    .btn-ambig:hover:not(:disabled) { background: var(--ambig-hover); }
    .btn-undo {
      background: var(--shelf);
      color: var(--ink);
      border: 1px solid var(--border);
      padding: 12px 14px;
    }
    .btn-undo:hover:not(:disabled) { background: #DAD3C3; }
    .btn-sub {
      font-size: 10px;
      font-weight: 500;
      opacity: 0.9;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    }
    .status-toast {
      font-size: 12px;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      color: var(--cobalt);
      min-height: 18px;
    }
    .status-toast.error { color: var(--danger); }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand-group">
      <span class="brand-title">SCRIPTIFY · VKOS DEV LABELER</span>
      <span id="sampleIdPill" class="pill pill-cobalt">Loading...</span>
      <span id="modalityPill" class="pill">--</span>
      <span id="datasetPill" class="pill">--</span>
      <span id="splitPill" class="pill">--</span>
    </div>
    <div class="progress-cluster">
      <span id="progressText" class="pill">Labeled 0 / 170</span>
      <div class="progress-track">
        <div id="progressFill" class="progress-fill"></div>
      </div>
      <span class="pill">ENRICH: <span id="enrichCount" class="stat-enrich">0</span></span>
      <span class="pill">SKIP: <span id="skipCount" class="stat-skip">0</span></span>
      <span class="pill">AMBIG: <span id="ambigCount" class="stat-ambig">0</span></span>
    </div>
  </header>

  <main class="workspace">
    <!-- Left Pane: Visual Media Viewer -->
    <section class="pane">
      <div class="pane-header">
        <span>Visual Evidence Specimen (Click Image to Zoom)</span>
        <span id="poolIndexLabel">#-- / 170</span>
      </div>
      <div id="mediaStage" class="media-stage"></div>
      <div class="question-box">
        <div class="question-label">Canonical Step 12A Annotation Question</div>
        <div>
          Based <strong>only</strong> on the available visual, textual, candidate-identity, and retrieved-knowledge
          evidence, would reliable external knowledge materially add useful factual/contextual information to the
          creator-facing script?
        </div>
        <div id="fileCaption" class="file-caption"></div>
      </div>
    </section>

    <!-- Right Pane: Evidence Cards & Single-Key Controls -->
    <section class="pane">
      <div class="pane-header">
        <span>Upstream Detections, Wikidata &amp; 13 CORE VKOS Signals</span>
        <span>Hotkeys: [E] [S] [U] [Z]</span>
      </div>
      <div class="right-scroll">
        <!-- Action Bar pinned at top of right pane for instant reach -->
        <div class="section-card">
          <div class="action-bar">
            <button id="btnEnrich" type="button" class="btn btn-enrich">
              <span>[E] ENRICH</span>
              <span class="btn-sub">Target = 1</span>
            </button>
            <button id="btnSkip" type="button" class="btn btn-skip">
              <span>[S] SKIP</span>
              <span class="btn-sub">Target = 0</span>
            </button>
            <button id="btnAmbig" type="button" class="btn btn-ambig">
              <span>[U] AMBIGUOUS</span>
              <span class="btn-sub">Skip Review</span>
            </button>
            <button id="btnUndo" type="button" class="btn btn-undo" disabled>
              <span>[Z] Undo Last</span>
              <span id="undoSub" class="btn-sub">--</span>
            </button>
          </div>
          <div style="margin-top: 8px; display: flex; gap: 8px; align-items: center;">
            <input
              id="noteInput"
              type="text"
              class="note-input"
              placeholder="Optional short rationale (click here to type; press Esc to return to hotkeys)..."
              maxlength="500"
            />
          </div>
          <div id="statusToast" class="status-toast" style="margin-top: 6px;"></div>
        </div>

        <!-- Detected Objects, OCR & Video Track Alignment -->
        <div class="section-card">
          <div class="section-title">
            <span>1. Perceptual Evidence (Grounding DINO / EasyOCR / ByteTrack)</span>
          </div>
          <div id="perceptionBox"></div>
        </div>

        <!-- Top Wikidata Candidates -->
        <div class="section-card">
          <div class="section-title">
            <span>2. Top Wikidata Candidates (Entity Resolution)</span>
            <span id="resolutionStatusBadge" class="pill">--</span>
          </div>
          <div id="candidatesBox" class="cand-list"></div>
        </div>

        <!-- OpenCLIP Visual Verification -->
        <div class="section-card">
          <div class="section-title">
            <span>3. OpenCLIP Dual-Crop Visual Verification</span>
          </div>
          <div id="openclipBox"></div>
        </div>

        <!-- 13 CORE VKOS Features Grid -->
        <div class="section-card">
          <div class="section-title">
            <span>4. 13 Canonical CORE VKOS Features</span>
          </div>
          <div id="featuresGrid" class="features-grid"></div>
        </div>
      </div>
    </section>
  </main>

  <script>
    (function () {
      "use strict";

      let currentSample = null;
      let isBusy = false;

      const elSampleId = document.getElementById("sampleIdPill");
      const elModality = document.getElementById("modalityPill");
      const elDataset = document.getElementById("datasetPill");
      const elSplit = document.getElementById("splitPill");
      const elProgressText = document.getElementById("progressText");
      const elProgressFill = document.getElementById("progressFill");
      const elEnrichCount = document.getElementById("enrichCount");
      const elSkipCount = document.getElementById("skipCount");
      const elAmbigCount = document.getElementById("ambigCount");
      const elPoolIndex = document.getElementById("poolIndexLabel");
      const elMediaStage = document.getElementById("mediaStage");
      const elFileCaption = document.getElementById("fileCaption");
      const elPerceptionBox = document.getElementById("perceptionBox");
      const elResolutionStatus = document.getElementById("resolutionStatusBadge");
      const elCandidatesBox = document.getElementById("candidatesBox");
      const elOpenclipBox = document.getElementById("openclipBox");
      const elFeaturesGrid = document.getElementById("featuresGrid");
      const elNoteInput = document.getElementById("noteInput");
      const elStatusToast = document.getElementById("statusToast");
      const btnEnrich = document.getElementById("btnEnrich");
      const btnSkip = document.getElementById("btnSkip");
      const btnAmbig = document.getElementById("btnAmbig");
      const btnUndo = document.getElementById("btnUndo");
      const elUndoSub = document.getElementById("undoSub");

      function makeEl(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
      }

      function fmtNum(val, digits) {
        if (val === null || val === undefined) return "NULL";
        if (typeof val === "number") {
          return Number.isInteger(val) && digits === 0 ? String(val) : val.toFixed(digits);
        }
        return String(val);
      }

      function setToast(msg, isError) {
        elStatusToast.textContent = msg || "";
        elStatusToast.className = isError ? "status-toast error" : "status-toast";
      }

      function setControlsDisabled(disabled, canUndo) {
        btnEnrich.disabled = disabled || !currentSample;
        btnSkip.disabled = disabled || !currentSample;
        btnAmbig.disabled = disabled || !currentSample;
        btnUndo.disabled = disabled || !canUndo;
      }

      function renderProgress(prog) {
        const pct = prog.pool_total > 0 ? Math.min(100, (prog.pool_labeled / prog.pool_total) * 100) : 0;
        elProgressText.textContent = "Labeled " + prog.pool_labeled + " / " + prog.pool_total;
        elProgressFill.style.width = pct.toFixed(1) + "%";
        elEnrichCount.textContent = String(prog.enrich_count);
        elSkipCount.textContent = String(prog.skip_count);
        elAmbigCount.textContent = String(prog.ambiguous_count);
        elUndoSub.textContent = prog.last_labeled_sample_id
          ? prog.last_labeled_sample_id + " (" + prog.last_labeled_decision + ")"
          : "--";
      }

      function renderMissingMediaPlaceholder(reasonText) {
        const box = makeEl("div", "media-placeholder");
        const title = makeEl("div", "", "Raw media file not present locally on disk");
        title.style.fontWeight = "700";
        title.style.marginBottom = "6px";
        const sub = makeEl("div", "", reasonText || "All extracted perception, Wikidata, and 13 CORE VKOS features remain available on the right.");
        box.appendChild(title);
        box.appendChild(sub);
        elMediaStage.replaceChildren(box);
      }

      function renderMedia(sample) {
        elMediaStage.replaceChildren();
        if (!sample.media_available || !sample.media_url) {
          renderMissingMediaPlaceholder();
          return;
        }
        if (sample.modality === "image") {
          const img = document.createElement("img");
          img.className = "media-img";
          img.src = sample.media_url;
          img.alt = sample.sample_id;
          img.addEventListener("click", function () {
            img.classList.toggle("zoomed");
          });
          img.addEventListener("error", function () {
            renderMissingMediaPlaceholder();
          });
          elMediaStage.appendChild(img);
        } else {
          const wrapper = makeEl("div", "");
          wrapper.style.display = "flex";
          wrapper.style.flexDirection = "column";
          wrapper.style.alignItems = "center";
          wrapper.style.gap = "10px";
          wrapper.style.width = "100%";

          const video = document.createElement("video");
          video.className = "media-video";
          video.controls = true;
          video.preload = "metadata";
          video.src = sample.media_url;

          video.addEventListener("error", function () {
            if (sample.video_keyframes_url) {
              const kfNotice = makeEl(
                "div",
                "pill",
                "Browser cannot decode " + (sample.media_ext || "video") + " container directly — showing extracted 3-keyframe strip:"
              );
              const kfImg = document.createElement("img");
              kfImg.className = "media-img";
              kfImg.src = sample.video_keyframes_url;
              kfImg.alt = sample.sample_id + " keyframes";
              kfImg.addEventListener("click", function () {
                kfImg.classList.toggle("zoomed");
              });
              kfImg.addEventListener("error", function () {
                renderMissingMediaPlaceholder();
              });
              elMediaStage.replaceChildren(kfNotice, kfImg);
            } else {
              renderMissingMediaPlaceholder();
            }
          });

          wrapper.appendChild(video);
          elMediaStage.appendChild(wrapper);
        }
      }

      function renderEvidence(sample) {
        const ctx = sample.context || {};

        // 1. Perception & OCR
        const pFrag = document.createDocumentFragment();
        const detRow = makeEl("div", "kv-row");
        detRow.appendChild(makeEl("strong", "", "Detected:"));
        const detList = ctx.detected_labels && ctx.detected_labels.length > 0
          ? ctx.detected_labels.join(", ")
          : "(none)";
        detRow.appendChild(makeEl("span", "", detList));
        pFrag.appendChild(detRow);

        const ocrRow = makeEl("div", "kv-row");
        ocrRow.appendChild(makeEl("strong", "", "OCR Text:"));
        const ocrList = ctx.ocr_texts && ctx.ocr_texts.length > 0
          ? ctx.ocr_texts.slice(0, 6).join(", ")
          : "(none)";
        ocrRow.appendChild(makeEl("span", "", ocrList));
        pFrag.appendChild(ocrRow);

        if (sample.modality === "video" && ctx.video_alignment) {
          const va = ctx.video_alignment;
          const trkRow = makeEl("div", "kv-row");
          trkRow.appendChild(makeEl("strong", "", "Video Track Alignment:"));
          trkRow.appendChild(
            makeEl(
              "span",
              "",
              "status=" + (va.mapping_status || "N/A") +
              " | category=" + (va.detected_category || "N/A") +
              (va.candidate_entities ? " | cands=" + va.candidate_entities : "")
            )
          );
          pFrag.appendChild(trkRow);
        }
        elPerceptionBox.replaceChildren(pFrag);

        // 2. Top Wikidata Candidates
        elResolutionStatus.textContent = ctx.resolution_status || "N/A";
        const cFrag = document.createDocumentFragment();
        const topCands = ctx.top_candidates || [];
        if (topCands.length === 0) {
          cFrag.appendChild(makeEl("div", "cand-desc", "(No Wikidata candidates retrieved)"));
        } else {
          topCands.forEach(function (c, idx) {
            const card = makeEl("div", "cand-item");
            const head = makeEl("div", "cand-head");
            const leftSpan = makeEl("span", "");
            leftSpan.appendChild(makeEl("span", "", "#" + (idx + 1) + " "));

            const qid = String(c.qid || "");
            if (/^Q\d+$/i.test(qid)) {
              const a = document.createElement("a");
              a.className = "qid-link";
              a.href = "https://www.wikidata.org/wiki/" + qid.toUpperCase();
              a.target = "_blank";
              a.rel = "noopener noreferrer";
              a.textContent = "[" + qid.toUpperCase() + "]";
              leftSpan.appendChild(a);
            } else if (qid) {
              leftSpan.appendChild(makeEl("span", "", "[" + qid + "]"));
            }
            leftSpan.appendChild(makeEl("span", "", " " + (c.label || "(unlabeled)")));

            const rightSpan = makeEl(
              "span",
              "pill",
              "res=" + fmtNum(c.resolution_score, 3) + (c.source_candidate ? " | q='" + c.source_candidate + "'" : "")
            );
            head.appendChild(leftSpan);
            head.appendChild(rightSpan);

            const desc = makeEl("div", "cand-desc", c.description || "(empty Wikidata description)");
            card.appendChild(head);
            card.appendChild(desc);
            cFrag.appendChild(card);
          });
        }
        elCandidatesBox.replaceChildren(cFrag);

        // 3. OpenCLIP Visual Verification
        const ocFrag = document.createDocumentFragment();
        const vt = ctx.visual_verification_top;
        if (!vt) {
          ocFrag.appendChild(makeEl("div", "cand-desc", "(No OpenCLIP visual verification candidate evaluated)"));
        } else {
          const row = makeEl("div", "kv-row");
          row.appendChild(makeEl("strong", "", "[" + (vt.qid || "N/A") + "] " + (vt.label || "")));
          row.appendChild(makeEl("span", "pill", "sim=" + fmtNum(vt.combined_sim, 4)));
          row.appendChild(makeEl("span", "pill", vt.status || "N/A"));
          ocFrag.appendChild(row);
        }
        elOpenclipBox.replaceChildren(ocFrag);

        // 4. 13 CORE Features Grid
        const fFrag = document.createDocumentFragment();
        const feats = sample.core_features || {};
        const intCols = new Set([
          "modality", "knowledge_candidate_count", "has_wikidata_match",
          "description_length", "ocr_evidence_present", "ocr_evidence_count", "num_objects_in_scene"
        ]);
        Object.keys(feats).forEach(function (k) {
          const cell = makeEl("div", "feat-cell");
          cell.appendChild(makeEl("div", "feat-name", k));
          const rawVal = feats[k];
          const isNull = rawVal === null || rawVal === undefined;
          const formatted = isNull
            ? "NULL"
            : (typeof rawVal === "number" ? fmtNum(rawVal, intCols.has(k) ? 0 : 4) : String(rawVal));
          const valNode = makeEl("div", isNull ? "feat-val is-null" : "feat-val", formatted);
          cell.appendChild(valNode);
          fFrag.appendChild(cell);
        });
        elFeaturesGrid.replaceChildren(fFrag);
      }

      function renderPayload(data) {
        renderProgress(data.progress);
        if (data.completed || !data.sample) {
          currentSample = null;
          elSampleId.textContent = "ALL 170 COMPLETED";
          elModality.textContent = "DONE";
          elDataset.textContent = "DONE";
          elSplit.textContent = "DEV";
          elPoolIndex.textContent = "170 / 170";
          elFileCaption.textContent = "";
          const doneBox = makeEl(
            "div",
            "media-placeholder",
            "All 170 stratified DEV samples have been labeled and saved to experiments/data/vkos_human_labels_v2.jsonl."
          );
          elMediaStage.replaceChildren(doneBox);
          setControlsDisabled(true, data.progress.can_undo);
          return;
        }

        currentSample = data.sample;
        elSampleId.textContent = currentSample.sample_id;
        elModality.textContent = currentSample.modality.toUpperCase();
        elDataset.textContent = currentSample.dataset;
        elSplit.textContent = "SPLIT: " + currentSample.split + " (DEV)";
        elPoolIndex.textContent = "#" + currentSample.pool_index + " / " + currentSample.pool_total;
        elFileCaption.textContent = currentSample.source_rel_path
          ? "Source: " + currentSample.source_rel_path
          : "";

        renderMedia(currentSample);
        renderEvidence(currentSample);
        elNoteInput.value = "";
        setControlsDisabled(false, data.progress.can_undo);
      }

      async function fetchNext() {
        isBusy = true;
        setControlsDisabled(true, false);
        try {
          const resp = await fetch("/api/next");
          if (!resp.ok) throw new Error("HTTP " + resp.status);
          const data = await resp.json();
          renderPayload(data);
          setToast("Ready.", false);
        } catch (err) {
          setToast("Failed loading sample: " + err.message, true);
        } finally {
          isBusy = false;
        }
      }

      async function submitDecision(key) {
        if (isBusy || !currentSample) return;
        isBusy = true;
        const sid = currentSample.sample_id;
        const note = elNoteInput.value.trim();
        setControlsDisabled(true, false);
        try {
          const resp = await fetch("/api/label", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              sample_id: sid,
              key: key,
              rationale: note
            })
          });
          const data = await resp.json();
          if (!resp.ok) {
            throw new Error(data.detail || ("HTTP " + resp.status));
          }
          renderPayload(data);
          setToast("Saved " + sid + " -> " + key.toUpperCase(), false);
        } catch (err) {
          setToast("Save error: " + err.message, true);
          setControlsDisabled(false, true);
        } finally {
          isBusy = false;
        }
      }

      async function undoLast() {
        if (isBusy) return;
        isBusy = true;
        setControlsDisabled(true, false);
        try {
          const resp = await fetch("/api/undo", { method: "POST" });
          const data = await resp.json();
          if (!resp.ok) {
            throw new Error(data.detail || ("HTTP " + resp.status));
          }
          renderPayload(data);
          setToast("Undid " + (data.undone_sample_id || "") + " (" + (data.undone_label || "") + ")", false);
        } catch (err) {
          setToast("Undo error: " + err.message, true);
        } finally {
          isBusy = false;
        }
      }

      btnEnrich.addEventListener("click", function () { submitDecision("e"); });
      btnSkip.addEventListener("click", function () { submitDecision("s"); });
      btnAmbig.addEventListener("click", function () { submitDecision("u"); });
      btnUndo.addEventListener("click", function () { undoLast(); });

      elNoteInput.addEventListener("keydown", function (ev) {
        if (ev.key === "Escape") {
          elNoteInput.blur();
        }
      });

      window.addEventListener("keydown", function (ev) {
        if (ev.ctrlKey || ev.altKey || ev.metaKey) return;
        const activeTag = document.activeElement ? document.activeElement.tagName.toLowerCase() : "";
        if (activeTag === "input" || activeTag === "textarea" || activeTag === "select") {
          return;
        }
        const k = ev.key.toLowerCase();
        if (k === "e" || k === "s" || k === "u") {
          ev.preventDefault();
          submitDecision(k);
        } else if (k === "z") {
          ev.preventDefault();
          undoLast();
        }
      });

      fetchNext();
    })();
  </script>
</body>
</html>
"""


def create_labeling_app(state: Optional[VKOSLabelingState] = None) -> FastAPI:
    """Create the isolated local FastAPI labeling application."""
    app_state = state if state is not None else VKOSLabelingState()
    app = FastAPI(
        title="Scriptify Phase D1 — Isolated Local VKOS Visual Labeler",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
    )
    app.state.vkos = app_state

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        return HTMLResponse(content=INDEX_HTML, status_code=200)

    @app.get("/api/next", response_class=JSONResponse)
    def api_next() -> JSONResponse:
        return JSONResponse(content=app.state.vkos.get_next_payload())

    @app.post("/api/label", response_class=JSONResponse)
    def api_label(payload: LabelSubmitPayload) -> JSONResponse:
        return JSONResponse(content=app.state.vkos.submit_label(payload))

    @app.post("/api/undo", response_class=JSONResponse)
    def api_undo() -> JSONResponse:
        return JSONResponse(content=app.state.vkos.undo_last_label())

    @app.get("/api/media/{sample_id}")
    def api_media(sample_id: str) -> FileResponse:
        resolved_path = app.state.vkos.resolve_safe_media_path(sample_id)
        ext = resolved_path.suffix.lower()
        media_type = MEDIA_MIME_MAP.get(ext) or mimetypes.guess_type(str(resolved_path))[0] or "application/octet-stream"
        return FileResponse(path=resolved_path, media_type=media_type, filename=resolved_path.name)

    @app.get("/api/video_keyframes/{sample_id}")
    def api_video_keyframes(sample_id: str) -> Response:
        """
        Fallback keyframe contact-strip renderer for legacy video containers (e.g. .avi)
        that HTML5 <video> cannot decode natively in Chrome/Edge.
        """
        resolved_path = app.state.vkos.resolve_safe_media_path(sample_id)
        try:
            import cv2
            from PIL import Image

            cap = cv2.VideoCapture(str(resolved_path))
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            pil_frames: List[Image.Image] = []
            for ratio in (0.15, 0.50, 0.85):
                fidx = min(max(0, int(total * ratio)), max(0, total - 1))
                cap.set(cv2.CAP_PROP_POS_FRAMES, fidx)
                ok, bgr = cap.read()
                if ok and bgr is not None:
                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    pil_frames.append(Image.fromarray(rgb))
            cap.release()
            if not pil_frames:
                raise ValueError("No readable video frames")

            w, h = pil_frames[0].size
            strip = Image.new("RGB", (w * len(pil_frames), h))
            for idx, im in enumerate(pil_frames):
                strip.paste(im.resize((w, h)), (idx * w, 0))
            buf = io.BytesIO()
            strip.save(buf, format="JPEG", quality=85)
            return Response(content=buf.getvalue(), media_type="image/jpeg")
        except Exception as exc:
            raise HTTPException(status_code=404, detail=f"Video keyframe preview unavailable: {exc}")

    return app


def run_self_check(state: VKOSLabelingState) -> int:
    """
    Non-interactive verification gate:
      1. sealed_TEST_overlap == 0 and pilot_overlap == 0
      2. Pool size == 170
      3. Honest local media availability count by modality & dataset
      4. FastAPI TestClient 200 on /, /api/next, /api/media/{first_available_sample_id}
         and 404 on fake or sealed TEST sample_ids.
    """
    from fastapi.testclient import TestClient

    avail = state.get_media_availability_report()
    assert avail["sealed_test_overlap"] == 0, f"Sealed TEST overlap != 0: {avail['sealed_test_overlap']}"
    assert avail["pilot_overlap"] == 0, f"Pilot overlap != 0: {avail['pilot_overlap']}"
    assert avail["pool_size"] == 170, f"Expected pool_size == 170, got {avail['pool_size']}"
    assert "innerHTML" not in INDEX_HTML, "Security violation: innerHTML found in INDEX_HTML"

    app = create_labeling_app(state)
    client = TestClient(app)

    r_root = client.get("/")
    assert r_root.status_code == 200, f"GET / failed: {r_root.status_code}"

    r_next = client.get("/api/next")
    assert r_next.status_code == 200, f"GET /api/next failed: {r_next.status_code}"
    next_json = r_next.json()
    assert next_json["progress"]["pool_total"] == 170

    first_sid = avail["first_available_sample_id"]
    assert first_sid is not None, "No local media files found on disk for any of the 170 pool samples!"
    r_media_ok = client.get(f"/api/media/{first_sid}")
    assert r_media_ok.status_code == 200 and len(r_media_ok.content) > 0, (
        f"GET /api/media/{first_sid} failed: {r_media_ok.status_code}"
    )

    r_media_fake = client.get("/api/media/FAKE_NONEXISTENT_SAMPLE_999")
    assert r_media_fake.status_code == 404, f"Expected 404 on fake ID, got {r_media_fake.status_code}"

    sample_sealed_id = sorted(state.sealed_test_ids)[0]
    r_media_sealed = client.get(f"/api/media/{sample_sealed_id}")
    assert r_media_sealed.status_code == 404, (
        f"Expected 404 on sealed TEST ID {sample_sealed_id}, got {r_media_sealed.status_code}"
    )

    print("=" * 80)
    print("SCRIPTIFY PHASE D1-UI — SELF-CHECK VERIFICATION REPORT")
    print("=" * 80)
    print(f"Pool size              : {avail['pool_size']}  [ASSERTED == 170]")
    print(f"Sealed TEST overlap    : {avail['sealed_test_overlap']}  [ASSERTED == 0]")
    print(f"Historical pilot ovlp  : {avail['pilot_overlap']}  [ASSERTED == 0]")
    print(f"Local media found      : {avail['found_on_disk']} / {avail['pool_size']} (missing: {avail['missing_on_disk']})")
    print(f"  By modality          : {avail['by_modality']}")
    print("  By dataset           :")
    for ds, counts in sorted(avail["by_dataset"].items()):
        print(f"    - {ds:14s}: {counts['found']} / {counts['total']} found on disk (missing: {counts['missing']})")
    print(f"TestClient GET /       : {r_root.status_code} OK (zero innerHTML verified)")
    print(f"TestClient GET /api/next: {r_next.status_code} OK (next sample: {next_json['sample']['sample_id'] if next_json.get('sample') else 'DONE'})")
    print(f"TestClient GET /api/media/{first_sid}: {r_media_ok.status_code} OK ({len(r_media_ok.content):,} bytes)")
    print(f"TestClient GET /api/media/FAKE_ID   : {r_media_fake.status_code} (rejected as expected)")
    print(f"TestClient GET /api/media/{sample_sealed_id} (SEALED TEST): {r_media_sealed.status_code} (rejected as expected)")
    print("=" * 80)
    print("[SELF-CHECK PASS] Ready to launch at http://127.0.0.1:8001")
    return 0


def main() -> int:
    _configure_console_utf8()
    parser = argparse.ArgumentParser(
        description="Isolated local FastAPI visual labeling UI for the 170 stratified DEV VKOS samples."
    )
    parser.add_argument("--reference-root", type=Path, default=None, help="Read-only Visual2Script root override.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="JSONL label store path.")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Local loopback host (strictly 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8001, help="Local port (default: 8001).")
    parser.add_argument("--self-check", action="store_true", help="Run non-interactive verification & exit.")
    args = parser.parse_args()

    if args.host not in ("127.0.0.1", "localhost"):
        raise ValueError(f"Security rule violation: label_vkos_ui.py must bind to 127.0.0.1, not '{args.host}'.")

    state = VKOSLabelingState(
        reference_root=args.reference_root,
        output_path=args.output,
    )

    if args.self_check:
        return run_self_check(state)

    import uvicorn

    app = create_labeling_app(state)
    print("=" * 80)
    print(f"Launching Scriptify Phase D1 Visual Labeling UI -> http://{args.host}:{args.port}")
    print(f"Saving labels incrementally to -> {args.output}")
    print("=" * 80)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
