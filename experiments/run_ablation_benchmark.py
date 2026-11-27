"""
Phase D3 — Isolated Live End-to-End Ablation Benchmark Harness (experiments/).

Compares three selective-enrichment gate policies on identical frozen perception,
entity resolution, visual verification, and VLM generation components:
  - Arm A (always_enrich):        Enrich whenever any Wikidata candidate exists.
  - Arm B (confidence_threshold): Enrich iff has_wikidata_match == 1,
                                  resolution_score_best >= 0.50, and
                                  visual_verification_score >= 0.25.
  - Arm C (scriptify_vkos_gate):  Production frozen Scriptify VKOS tripartite gate.

Strict Scientific & Safety Guardrails:
  1. Imports frozen scriptify/ modules strictly in READ-ONLY mode (zero code edits).
  2. Programmatically checks sample_ids against master_manifest.json sealed TEST (1,500)
     whenever a manifest or matching sample_id is supplied (hard-asserts 0 overlap).
  3. Exports all outputs exclusively under experiments/results/ (gitignored).
  4. Produces a randomized blind human-review CSV for unbiased unsupported-claim auditing.

Usage:
  # 2-sample live GPU smoke check (1 image + 1 video):
  .\\.venv\\Scripts\\python.exe experiments/run_ablation_benchmark.py --manifest experiments/data/ablation_dev30_manifest.json --max-samples 2

  # Full 30-sample live RTX 3060 ablation benchmark:
  .\\.venv\\Scripts\\python.exe experiments/run_ablation_benchmark.py --manifest experiments/data/ablation_dev30_manifest.json --max-samples 30 --style youtube_creator
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import gc
import json
import math
import os
from pathlib import Path
import random
import statistics
import sys
import time
import traceback
from typing import Any, Dict, List, Optional, Set, Tuple

from PIL import Image

# Ensure project root is importable without modifying scriptify/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scriptify.core.config import settings
from scriptify.models.schemas import (
    EnrichmentResult,
    EntityResolution,
    Modality,
    PipelineResult,
    VKOSDecision,
    VKOSDecisionType,
)
from scriptify.pipeline.runner import PipelineRunner, extract_enrichment_facts

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
SUPPORTED_EXTS = IMAGE_EXTS | VIDEO_EXTS
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"


def _configure_console_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


def load_sealed_test_ids(manifest_path: Optional[Path]) -> Set[str]:
    """Load all 1,500 sealed TEST sample_ids from master_manifest.json if available."""
    path = manifest_path or settings.paths.master_manifest_path
    if not path.exists():
        return set()
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    records = raw.get("records") if isinstance(raw, dict) else raw
    sealed = {
        str(r.get("sample_id") or r.get("id"))
        for r in records
        if str(r.get("split", "")).upper() == "TEST"
    }
    return sealed


def _resolve_manifest_media_path(raw_path: str, manifest_file: Path, ref_root: Path) -> Optional[Path]:
    """Resolve media path cleanly against absolute path, reference_root (Visual2Script), manifest dir, or project root."""
    p = Path(str(raw_path))
    if p.is_absolute():
        return p if p.exists() and p.is_file() else None
    for base in (ref_root, manifest_file.parent, PROJECT_ROOT):
        candidate = (base / p).resolve()
        if candidate.exists() and candidate.is_file():
            return candidate
    return None


def discover_media_items(
    media_dir: Optional[Path],
    manifest_file: Optional[Path],
    max_samples: int,
    sealed_test_ids: Set[str],
    seed: int = 42,
    reference_root: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """
    Collect mixed image/video items from --media-dir or --manifest.
    Hard-asserts ZERO overlap with sealed TEST split IDs.
    """
    ref_root = (reference_root or settings.paths.reference_root).resolve()
    items: List[Dict[str, Any]] = []

    if manifest_file is not None:
        if not manifest_file.exists():
            raise FileNotFoundError(f"Ablation manifest not found: {manifest_file}")
        if manifest_file.suffix.lower() == ".json":
            raw = json.loads(manifest_file.read_text(encoding="utf-8-sig"))
            rows = raw.get("records") if isinstance(raw, dict) else raw
        elif manifest_file.suffix.lower() == ".csv":
            with manifest_file.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
        else:
            raise ValueError(f"Unsupported manifest extension: {manifest_file.suffix}")

        for idx, r in enumerate(rows):
            split_val = str(r.get("split", "")).upper()
            sid = str(r.get("sample_id") or r.get("id") or f"ablation_{idx:03d}")
            assert split_val != "TEST" and sid not in sealed_test_ids, (
                f"SEALED TEST VIOLATION: manifest contains sealed TEST sample '{sid}'!"
            )
            raw_path = r.get("media_path") or r.get("path") or r.get("source_path")
            if not raw_path:
                continue
            resolved = _resolve_manifest_media_path(str(raw_path), manifest_file, ref_root)
            if resolved is not None and resolved.suffix.lower() in SUPPORTED_EXTS:
                mod = Modality.VIDEO if resolved.suffix.lower() in VIDEO_EXTS else Modality.IMAGE
                btarget = r.get("binary_target")
                if btarget is not None and str(btarget) != "":
                    btarget = int(btarget)
                else:
                    h_lbl = str(r.get("human_label", "")).upper()
                    btarget = 1 if h_lbl == "ENRICH" else (0 if h_lbl == "SKIP" else None)
                items.append({
                    "sample_id": sid,
                    "media_path": resolved,
                    "modality": mod,
                    "dataset": str(r.get("dataset", "custom_manifest")),
                    "split": split_val or "DEV",
                    "human_label": str(r.get("human_label", "")).upper() or None,
                    "binary_target": btarget,
                })
    elif media_dir is not None:
        if not media_dir.exists():
            raise FileNotFoundError(f"Media directory not found: {media_dir}")
        for p in sorted(media_dir.iterdir()):
            if not p.is_file() or p.suffix.lower() not in SUPPORTED_EXTS:
                continue
            # Exclude internal job copies if pointing at data/uploads
            if p.name.startswith("job-") or p.name.startswith("upload_"):
                continue
            sid = p.stem
            assert sid not in sealed_test_ids, f"SEALED TEST VIOLATION: media file matches sealed TEST ID '{sid}'!"
            mod = Modality.VIDEO if p.suffix.lower() in VIDEO_EXTS else Modality.IMAGE
            items.append({
                "sample_id": sid,
                "media_path": p.resolve(),
                "modality": mod,
                "dataset": media_dir.name,
                "split": "CUSTOM",
                "human_label": None,
                "binary_target": None,
            })
    else:
        raise ValueError("Must specify either --media-dir or --manifest.")

    # Preserve curated manifest order when all items fit within max_samples;
    # otherwise draw a deterministic balanced image/video subset of size max_samples.
    if manifest_file is not None and len(items) <= max_samples:
        selected = list(items)
    else:
        rng = random.Random(seed)
        imgs = [x for x in items if x["modality"] == Modality.IMAGE]
        vids = [x for x in items if x["modality"] == Modality.VIDEO]
        if manifest_file is None:
            rng.shuffle(imgs)
            rng.shuffle(vids)

        selected = []
        if imgs and vids and len(items) > max_samples:
            half = max_samples // 2
            selected.extend(imgs[:half])
            selected.extend(vids[: max_samples - len(selected)])
            leftover = imgs[half:] + vids[max_samples - half :]
            if len(selected) < max_samples:
                selected.extend(leftover[: max_samples - len(selected)])
        else:
            combined = imgs + vids
            selected = combined[:max_samples]

    assert all(x["sample_id"] not in sealed_test_ids for x in selected), "Sealed TEST leak in ablation selection!"
    return selected


def _extract_vlm_frames(media_path: Path, modality: Modality) -> Tuple[Optional[Image.Image], List[Image.Image]]:
    """Extract representative RGB image / up to 3 evenly spaced keyframes for fair arm generation."""
    if modality == Modality.IMAGE:
        try:
            with Image.open(media_path) as im:
                rgb = im.convert("RGB")
            return rgb, [rgb]
        except Exception:
            return None, []

    frames: List[Image.Image] = []
    try:
        import cv2
        cap = cv2.VideoCapture(str(media_path))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        indices = sorted({int(total * r) for r in (0.15, 0.50, 0.85)})
        for fidx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, min(fidx, max(0, total - 1)))
            ok, bgr = cap.read()
            if ok and bgr is not None:
                frames.append(Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))
        cap.release()
    except Exception:
        pass
    rep = frames[len(frames) // 2] if frames else None
    return rep, frames[:3]


def _get_cuda_peak_mb() -> Tuple[Optional[float], Optional[float]]:
    try:
        import torch
        if torch.cuda.is_available():
            alloc = torch.cuda.max_memory_allocated() / (1024 ** 2)
            res = torch.cuda.max_memory_reserved() / (1024 ** 2)
            return round(alloc, 2), round(res, 2)
    except Exception:
        pass
    return None, None


def _reset_cuda_peak() -> None:
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
    except Exception:
        pass


def _cleanup_cuda_cache() -> None:
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def _percentile(values: List[float], p: float) -> float:
    """Compute linear-interpolated percentile p in [0, 100]."""
    if not values:
        return 0.0
    xs = sorted(values)
    if len(xs) == 1:
        return float(xs[0])
    k = (len(xs) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(xs[int(k)])
    return float(xs[f] + (xs[c] - xs[f]) * (k - f))


def _build_enrichment_from_resolution(
    runner: PipelineRunner,
    resolution: Optional[EntityResolution],
    allow_unselected_top1: bool = False,
) -> Tuple[Optional[EnrichmentResult], int]:
    """Fetch Wikidata entity details for an arm decision and return (enrichment, detail_calls_count)."""
    if resolution is None:
        return None, 0
    cand = resolution.selected_candidate
    if cand is None and allow_unselected_top1 and resolution.candidates:
        cand = resolution.candidates[0]
    if cand is None:
        return None, 0

    details, _ = runner.wiki_client.get_entity_details(cand.qid)
    facts = extract_enrichment_facts(details or {}, cand.label) if details else []
    enrichment = EnrichmentResult(
        status="ENRICHED",
        qid=cand.qid,
        entity_label=cand.label,
        summary=cand.description or "",
        facts=facts,
    )
    return enrichment, 1


def _evaluate_arm_always_enrich(
    runner: PipelineRunner,
    prod_result: PipelineResult,
    rep_image: Optional[Image.Image],
    vlm_images: List[Image.Image],
    style: str,
    force_fallback: bool,
) -> Dict[str, Any]:
    """Arm A: Enrich whenever ANY Wikidata candidate was retrieved."""
    t0 = time.perf_counter()
    primary_res = prod_result.ranked_entities[0] if prod_result.ranked_entities else None
    has_any_cand = bool(
        primary_res and (primary_res.selected_candidate is not None or len(primary_res.candidates) > 0)
    )

    if has_any_cand:
        decision = VKOSDecision(
            decision=VKOSDecisionType.ENRICH,
            enrich_probability=1.0,
            threshold_used=0.0,
            model_name="ablation_always_enrich",
            model_calibration_status="RULE_BASELINE_UNSELECTIVE",
            reason="Arm A (Always Enrich): unconditionally enriches top retrieved Wikidata candidate.",
        )
        enrichment, detail_calls = _build_enrichment_from_resolution(
            runner, primary_res, allow_unselected_top1=True
        )
    else:
        decision = VKOSDecision(
            decision=VKOSDecisionType.UNKNOWN,
            enrich_probability=0.0,
            threshold_used=0.0,
            model_name="ablation_always_enrich",
            model_calibration_status="RULE_BASELINE_UNSELECTIVE",
            reason="No Wikidata candidate retrieved for enrichment.",
        )
        enrichment, detail_calls = None, 0

    script = runner.script_engine.generate(
        sample_id=prod_result.sample_id,
        modality=prod_result.modality,
        vkos_decision=decision,
        objects=prod_result.objects,
        tracks=prod_result.tracks,
        ocr_texts=prod_result.ocr_texts,
        enrichment=enrichment,
        style=style,
        force_fallback=force_fallback,
        representative_image=rep_image,
        images=vlm_images,
    )
    arm_overhead_sec = round(time.perf_counter() - t0, 3)
    return {
        "decision": decision.decision.value,
        "enriched_qid": enrichment.qid if enrichment else None,
        "enriched_entity": enrichment.entity_label if enrichment else None,
        "facts_count": len(enrichment.facts) if enrichment else 0,
        "wikidata_detail_calls": detail_calls,
        "arm_gate_and_gen_seconds": arm_overhead_sec,
        "word_count": script.word_count,
        "generation_method": script.generation_method,
        "fallback_used": not script.generation_method.startswith("qwen2_5_vl"),
        "error": None,
        "script_text": script.narration_script,
    }


def _evaluate_arm_confidence_threshold(
    runner: PipelineRunner,
    prod_result: PipelineResult,
    rep_image: Optional[Image.Image],
    vlm_images: List[Image.Image],
    style: str,
    force_fallback: bool,
    res_thresh: float = 0.50,
    vv_thresh: float = 0.25,
) -> Dict[str, Any]:
    """Arm B: Fixed heuristic confidence threshold (has_match & res >= 0.50 & vv >= 0.25)."""
    t0 = time.perf_counter()
    feats = prod_result.provenance.vkos_features
    primary_res = prod_result.ranked_entities[0] if prod_result.ranked_entities else None

    has_match = bool(feats and feats.has_wikidata_match == 1)
    res_score = float(feats.resolution_score_best or 0.0) if feats else 0.0
    vv_score = float(feats.visual_verification_score or 0.0) if feats else 0.0

    if not has_match:
        decision = VKOSDecision(
            decision=VKOSDecisionType.UNKNOWN,
            enrich_probability=0.0,
            threshold_used=res_thresh,
            model_name="ablation_confidence_threshold",
            model_calibration_status="HEURISTIC_THRESHOLD_BASELINE",
            reason="Arm B: no Wikidata match above resolver threshold.",
        )
        enrichment, detail_calls = None, 0
    elif res_score >= res_thresh and vv_score >= vv_thresh:
        decision = VKOSDecision(
            decision=VKOSDecisionType.ENRICH,
            enrich_probability=round(
                min(1.0, 0.5 * res_score + 0.5 * min(1.0, vv_score / max(vv_thresh, 1e-6))), 4
            ),
            threshold_used=res_thresh,
            model_name="ablation_confidence_threshold",
            model_calibration_status="HEURISTIC_THRESHOLD_BASELINE",
            reason=f"Arm B: res={res_score:.3f} >= {res_thresh} and vv={vv_score:.3f} >= {vv_thresh}.",
        )
        enrichment, detail_calls = _build_enrichment_from_resolution(
            runner, primary_res, allow_unselected_top1=False
        )
    else:
        decision = VKOSDecision(
            decision=VKOSDecisionType.SKIP,
            enrich_probability=round(min(0.49, 0.5 * res_score), 4),
            threshold_used=res_thresh,
            model_name="ablation_confidence_threshold",
            model_calibration_status="HEURISTIC_THRESHOLD_BASELINE",
            reason=f"Arm B: below fixed threshold (res={res_score:.3f}, vv={vv_score:.3f}).",
        )
        enrichment, detail_calls = None, 0

    script = runner.script_engine.generate(
        sample_id=prod_result.sample_id,
        modality=prod_result.modality,
        vkos_decision=decision,
        objects=prod_result.objects,
        tracks=prod_result.tracks,
        ocr_texts=prod_result.ocr_texts,
        enrichment=enrichment,
        style=style,
        force_fallback=force_fallback,
        representative_image=rep_image,
        images=vlm_images,
    )
    arm_overhead_sec = round(time.perf_counter() - t0, 3)
    return {
        "decision": decision.decision.value,
        "enriched_qid": enrichment.qid if enrichment else None,
        "enriched_entity": enrichment.entity_label if enrichment else None,
        "facts_count": len(enrichment.facts) if enrichment else 0,
        "wikidata_detail_calls": detail_calls,
        "arm_gate_and_gen_seconds": arm_overhead_sec,
        "word_count": script.word_count,
        "generation_method": script.generation_method,
        "fallback_used": not script.generation_method.startswith("qwen2_5_vl"),
        "error": None,
        "script_text": script.narration_script,
    }


def aggregate_ablation_metrics(sample_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute per-arm aggregate telemetry (Wikidata calls, abstention, human agreement, latency p95, VRAM, fallbacks)."""
    arms = ("always_enrich", "confidence_threshold", "scriptify_vkos_gate")
    n = len(sample_records)
    summary: Dict[str, Any] = {"total_samples": n, "arms": {}}

    total_calls_always = sum(r["arms"]["always_enrich"]["wikidata_detail_calls"] for r in sample_records)
    total_search_calls = sum(int(r.get("shared_wikidata_search_calls", 0)) for r in sample_records)
    summary["shared_wikidata_search_calls"] = total_search_calls

    for arm in arms:
        decisions = Counter(r["arms"][arm]["decision"] for r in sample_records)
        n_enrich = decisions.get("ENRICH", 0)
        n_skip = decisions.get("SKIP", 0)
        n_unknown = decisions.get("UNKNOWN", 0)
        abstention_rate = round((n_skip + n_unknown) / n, 4) if n else 0.0

        detail_calls = sum(r["arms"][arm]["wikidata_detail_calls"] for r in sample_records)
        calls_saved = max(0, total_calls_always - detail_calls)
        calls_saved_pct = round((calls_saved / total_calls_always) * 100.0, 2) if total_calls_always > 0 else 0.0

        latencies = [float(r["arms"][arm]["e2e_latency_seconds"]) for r in sample_records]
        word_counts = [int(r["arms"][arm]["word_count"]) for r in sample_records]
        vrams_alloc = [r["peak_vram_allocated_mb"] for r in sample_records if r.get("peak_vram_allocated_mb") is not None]
        vrams_res = [r["peak_vram_reserved_mb"] for r in sample_records if r.get("peak_vram_reserved_mb") is not None]

        fallback_count = sum(1 for r in sample_records if r["arms"][arm].get("fallback_used"))
        error_count = sum(1 for r in sample_records if r["arms"][arm].get("error"))
        qwen_count = sum(
            1 for r in sample_records if str(r["arms"][arm].get("generation_method", "")).startswith("qwen2_5_vl")
        )

        # Agreement vs. human ground truth (when binary_target present in manifest)
        labeled_recs = [r for r in sample_records if r.get("binary_target") in (0, 1)]
        human_metrics: Dict[str, Any] = {"labeled_n": len(labeled_recs)}
        if labeled_recs:
            tp = fp = tn = fn = 0
            for r in labeled_recs:
                y_true = int(r["binary_target"])
                y_pred = 1 if r["arms"][arm]["decision"] == "ENRICH" else 0
                if y_true == 1 and y_pred == 1:
                    tp += 1
                elif y_true == 0 and y_pred == 1:
                    fp += 1
                elif y_true == 0 and y_pred == 0:
                    tn += 1
                else:
                    fn += 1
            agree = tp + tn
            rec_pos = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            spec_neg = tn / (tn + fp) if (tn + fp) > 0 else 0.0
            human_metrics.update({
                "agreement_count": agree,
                "agreement_pct": round((agree / len(labeled_recs)) * 100.0, 2),
                "enrich_recall": round(rec_pos, 4),
                "skip_specificity": round(spec_neg, 4),
                "balanced_accuracy": round(0.5 * (rec_pos + spec_neg), 4),
                "tn": tn,
                "fp": fp,
                "fn": fn,
                "tp": tp,
            })

        max_alloc_mb = round(max(vrams_alloc), 2) if vrams_alloc else None
        max_res_mb = round(max(vrams_res), 2) if vrams_res else None

        summary["arms"][arm] = {
            "enrich_count": n_enrich,
            "skip_count": n_skip,
            "unknown_count": n_unknown,
            "abstention_count": n_skip + n_unknown,
            "abstention_rate": abstention_rate,
            "wikidata_detail_calls": detail_calls,
            "wikidata_calls_saved_vs_always_enrich": calls_saved,
            "wikidata_calls_saved_pct": calls_saved_pct,
            "human_ground_truth": human_metrics,
            "latency_mean_s": round(statistics.mean(latencies), 3) if latencies else 0.0,
            "latency_median_s": round(statistics.median(latencies), 3) if latencies else 0.0,
            "latency_p95_s": round(_percentile(latencies, 95.0), 3) if latencies else 0.0,
            "word_count_mean": round(statistics.mean(word_counts), 1) if word_counts else 0.0,
            "peak_vram_allocated_mb_max": max_alloc_mb,
            "peak_vram_allocated_gb_max": round(max_alloc_mb / 1024.0, 3) if max_alloc_mb is not None else None,
            "peak_vram_reserved_mb_max": max_res_mb,
            "peak_vram_reserved_gb_max": round(max_res_mb / 1024.0, 3) if max_res_mb is not None else None,
            "qwen_vlm_count": qwen_count,
            "fallback_count": fallback_count,
            "error_count": error_count,
        }

    return summary


def render_ablation_markdown(payload: Dict[str, Any]) -> str:
    agg = payload["aggregate"]
    lines = [
        "# Scriptify Phase D3 — Live End-to-End Ablation Benchmark Summary",
        "",
        f"- **Generated (UTC):** `{payload['generated_at_utc']}`",
        f"- **Hardware:** `{payload.get('gpu_name', 'CPU')}` (`cuda={payload.get('cuda_available', False)}`)",
        f"- **Samples Evaluated:** `{agg['total_samples']}` (`modality={payload['modality_counts']}`, `class={payload.get('human_class_counts', {})}`, `datasets={payload.get('dataset_counts', {})}`)",
        f"- **Style:** `{payload['style']}` · **Execution Mode:** `{payload['execution_mode']}` · **Force CPU:** `{payload['force_cpu']}`",
        f"- **Sealed TEST Overlap:** `{payload['sealed_test_overlap']}` (`0` enforced)",
        f"- **Shared Upstream Wikidata Search Calls:** `{agg.get('shared_wikidata_search_calls', 0)}`",
        "",
        "## Arm Comparison Table",
        "",
        "| Arm | ENRICH | SKIP | UNKNOWN (Abstain) | Wikidata Detail Calls | Calls Saved vs Always | Human Agreement (TN/FP/FN/TP) | Latency Mean / Med / P95 (s) | Mean Words | Peak VRAM Alloc / Res (MB / GB) | Fallbacks / Errors |",
        "|---|---:|---:|---:|---:|---:|---|---:|---:|---|---:|",
    ]
    for arm_key, label in (
        ("always_enrich", "Arm A: Always Enrich"),
        ("confidence_threshold", "Arm B: Fixed Confidence Threshold"),
        ("scriptify_vkos_gate", "Arm C: Scriptify VKOS Gate"),
    ):
        a = agg["arms"][arm_key]
        hm = a.get("human_ground_truth", {})
        if hm.get("labeled_n", 0) > 0:
            human_str = (
                f"{hm['agreement_count']}/{hm['labeled_n']} ({hm['agreement_pct']:.1f}%, "
                f"BalAcc {hm['balanced_accuracy']:.3f}; {hm['tn']}/{hm['fp']}/{hm['fn']}/{hm['tp']})"
            )
        else:
            human_str = "N/A"
        if a["peak_vram_allocated_mb_max"] is not None:
            vram_str = (
                f"{a['peak_vram_allocated_mb_max']:.1f} MB ({a['peak_vram_allocated_gb_max']:.2f} GB) / "
                f"{a['peak_vram_reserved_mb_max']:.1f} MB ({a['peak_vram_reserved_gb_max']:.2f} GB)"
            )
        else:
            vram_str = "CPU"
        lines.append(
            f"| **{label}** | {a['enrich_count']} | {a['skip_count']} | "
            f"{a['unknown_count']} ({a['abstention_rate']:.1%}) | "
            f"{a['wikidata_detail_calls']} | "
            f"{a['wikidata_calls_saved_vs_always_enrich']} ({a['wikidata_calls_saved_pct']:.1f}%) | "
            f"{human_str} | "
            f"{a['latency_mean_s']:.2f} / {a['latency_median_s']:.2f} / {a['latency_p95_s']:.2f} | "
            f"{a['word_count_mean']:.1f} | {vram_str} | "
            f"{a['fallback_count']} / {a['error_count']} |"
        )
    lines.extend([
        "",
        "## Blind Human Review Sheet",
        "",
        f"- Randomized blind CSV exported to `{payload['blind_review_csv']}` (`{agg['total_samples'] * 3}` rows; decode key in `{payload['blind_review_key']}`).",
        "- Reviewers inspect `script_text` against the source media and record `unsupported_claims_count`, `hallucinated_entity_flag`, `factual_utility_1_to_5`, and `creator_quality_1_to_5` without seeing which arm produced the script.",
        "",
    ])
    return "\n".join(lines)


def export_blind_review_artifacts(
    sample_records: List[Dict[str, Any]],
    csv_path: Path,
    key_path: Path,
    seed: int = 42,
) -> int:
    """Export blind randomized CSV + separate arm-decoding key for human unsupported-claim audits."""
    rng = random.Random(seed)
    arms = ["always_enrich", "confidence_threshold", "scriptify_vkos_gate"]
    blind_rows: List[Dict[str, Any]] = []
    decode_key: List[Dict[str, Any]] = []

    for rec in sample_records:
        shuffled = list(arms)
        rng.shuffle(shuffled)
        for slot_idx, true_arm in enumerate(shuffled, start=1):
            blind_id = f"Arm_{slot_idx}"
            arm_data = rec["arms"][true_arm]
            blind_rows.append({
                "sample_id": rec["sample_id"],
                "modality": rec["modality"],
                "media_file": Path(rec["media_path"]).name,
                "blind_arm": blind_id,
                "word_count": arm_data["word_count"],
                "script_text": arm_data["script_text"],
                "unsupported_claims_count": "",
                "hallucinated_entity_flag": "",
                "factual_utility_1_to_5": "",
                "creator_quality_1_to_5": "",
                "reviewer_notes": "",
            })
            decode_key.append({
                "sample_id": rec["sample_id"],
                "blind_arm": blind_id,
                "true_arm": true_arm,
                "human_label": rec.get("human_label"),
                "decision": arm_data["decision"],
                "enriched_entity": arm_data["enriched_entity"],
                "enriched_qid": arm_data["enriched_qid"],
            })

    fieldnames = [
        "sample_id",
        "modality",
        "media_file",
        "blind_arm",
        "word_count",
        "script_text",
        "unsupported_claims_count",
        "hallucinated_entity_flag",
        "factual_utility_1_to_5",
        "creator_quality_1_to_5",
        "reviewer_notes",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(blind_rows)

    key_path.write_text(json.dumps(decode_key, indent=2), encoding="utf-8")
    return len(blind_rows)


def main() -> int:
    _configure_console_utf8()
    parser = argparse.ArgumentParser(
        description="Isolated live 3-arm ablation benchmark (Always Enrich vs Threshold vs Scriptify VKOS)."
    )
    parser.add_argument("--media-dir", type=Path, default=None, help="Directory of mixed real images/videos.")
    parser.add_argument("--manifest", type=Path, default=None, help="JSON/CSV manifest with sample_id & media_path/source_path.")
    parser.add_argument("--master-manifest", type=Path, default=None, help="Override master_manifest.json for sealed TEST check.")
    parser.add_argument("--reference-root", type=Path, default=None, help="Override read-only Visual2Script reference root.")
    parser.add_argument("--max-samples", type=int, default=50, help="Maximum media items to evaluate (default: 50).")
    parser.add_argument("--style", type=str, default="youtube_creator", help="Narration style (default: youtube_creator).")
    parser.add_argument("--res-thresh", type=float, default=0.50, help="Arm B resolution threshold (default: 0.50).")
    parser.add_argument("--vv-thresh", type=float, default=0.25, help="Arm B visual verification threshold (default: 0.25).")
    parser.add_argument("--execution-mode", type=str, default=None, help="Override EXECUTION_MODE (auto|qwen|fallback).")
    parser.add_argument("--force-cpu", action="store_true", help="Force CPU execution.")
    parser.add_argument("--force-fallback", action="store_true", help="Use deterministic grounded fallback generator.")
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR, help="Isolated results directory.")
    parser.add_argument("--prefix", type=str, default="ablation", help="Output filename prefix (default: ablation).")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic sampling & blind shuffle seed.")
    parser.add_argument("--resume", action="store_true", help="Resume from existing checkpoint JSON in --results-dir.")
    parser.add_argument("--dry-run", action="store_true", help="Validate media discovery & sealed TEST guard without running inference.")
    args = parser.parse_args()

    if args.execution_mode:
        os.environ["EXECUTION_MODE"] = args.execution_mode

    sealed_test_ids = load_sealed_test_ids(args.master_manifest)
    items = discover_media_items(
        media_dir=args.media_dir,
        manifest_file=args.manifest,
        max_samples=args.max_samples,
        sealed_test_ids=sealed_test_ids,
        seed=args.seed,
        reference_root=args.reference_root,
    )

    mod_counts = Counter(x["modality"].value for x in items)
    ds_counts = Counter(x["dataset"] for x in items)
    cls_counts = Counter(x["human_label"] for x in items if x.get("human_label"))
    print(
        f"[Ablation] Discovered {len(items)} media items: modality={dict(mod_counts)} | "
        f"class={dict(cls_counts)} | datasets={dict(ds_counts)} | sealed_TEST_overlap=0"
    )
    if args.dry_run:
        for idx, it in enumerate(items[:10], start=1):
            print(f"  {idx:02d}. [{it['modality'].value}] {it['sample_id']} ({it.get('human_label')}) -> {it['media_path']}")
        print("[DRY-RUN PASS] Frozen scriptify imports & sealed TEST checks passed. No inference executed.")
        return 0

    if not items:
        raise SystemExit("No supported media files found to benchmark.")

    cuda_avail = False
    gpu_name = "CPU"
    try:
        import torch
        cuda_avail = bool(torch.cuda.is_available() and not args.force_cpu)
        if cuda_avail:
            gpu_name = torch.cuda.get_device_name(0)
    except Exception:
        pass

    runner = PipelineRunner(force_cpu=args.force_cpu)

    # Fail-fast preflight check when expecting full real GPU execution (prevents silent DLL/fallback degradation)
    strict_real_gpu = (
        not args.force_cpu
        and not args.force_fallback
        and settings.execution_mode.lower() != "fallback"
    )
    if strict_real_gpu:
        if not cuda_avail:
            raise RuntimeError("[PREFLIGHT ABORT] CUDA GPU unavailable for live RTX benchmark.")
        try:
            import joblib as _pf_joblib
            import pandas as _pf_pd
            import scipy as _pf_scipy
            import scipy.special._ellip_harm_2 as _pf_ellip  # noqa: F401
            import sklearn as _pf_sklearn
            import transformers as _pf_transformers
        except Exception as exc:
            raise RuntimeError(f"[PREFLIGHT ABORT] Core ML/DLL import failed: {exc}") from exc
        if getattr(runner.vkos_gate, "_model", None) is None:
            raise RuntimeError(
                "[PREFLIGHT ABORT] Production VKOS joblib model failed to load (would degrade to empirical gate)."
            )
        dino_det = getattr(runner.detector, "dino_detector", runner.detector)
        dino_model = dino_det._load_model()
        if dino_model is None:
            raise RuntimeError(
                "[PREFLIGHT ABORT] Grounding DINO failed to load (would degrade to lightweight fallback detector)."
            )
        print(
            f"[Preflight OK] GPU={gpu_name} | pandas={_pf_pd.__version__} | scipy={_pf_scipy.__version__} | "
            f"sklearn={_pf_sklearn.__version__} | joblib={_pf_joblib.__version__} | "
            f"transformers={_pf_transformers.__version__} | VKOS={type(runner.vkos_gate._model).__name__} | "
            f"GroundingDINO=loaded",
            flush=True,
        )

    # Non-invasive runtime instrumentation on runner instance (ZERO edits to scriptify/)
    orig_get_details = runner.wiki_client.get_entity_details
    orig_search_entities = runner.wiki_client.search_entities
    orig_script_generate = runner.script_engine.generate
    call_counters = {"detail": 0, "search": 0, "last_gen_sec": 0.0}

    def _counted_get_details(qid: str):
        call_counters["detail"] += 1
        return orig_get_details(qid)

    def _counted_search_entities(*a, **kw):
        call_counters["search"] += 1
        return orig_search_entities(*a, **kw)

    def _timed_script_generate(*a, **kw):
        t_g = time.perf_counter()
        res = orig_script_generate(*a, **kw)
        call_counters["last_gen_sec"] = round(time.perf_counter() - t_g, 3)
        return res

    runner.wiki_client.get_entity_details = _counted_get_details  # type: ignore[method-assign]
    runner.wiki_client.search_entities = _counted_search_entities  # type: ignore[method-assign]
    runner.script_engine.generate = _timed_script_generate  # type: ignore[method-assign]

    args.results_dir.mkdir(parents=True, exist_ok=True)
    metrics_json = args.results_dir / f"{args.prefix}_metrics.json"
    summary_md = args.results_dir / f"{args.prefix}_summary.md"
    blind_csv = args.results_dir / f"{args.prefix}_blind_review.csv"
    blind_key = args.results_dir / f"{args.prefix}_blind_key.json"

    sample_records: List[Dict[str, Any]] = []
    completed_ids: Set[str] = set()
    prior_wall_seconds = 0.0
    if args.resume and metrics_json.exists():
        prev = json.loads(metrics_json.read_text(encoding="utf-8"))
        prev_samples = prev.get("samples") or []
        valid_item_ids = {x["sample_id"] for x in items}
        for sr in prev_samples:
            sr_sid = str(sr.get("sample_id"))
            assert sr_sid not in sealed_test_ids, f"SEALED TEST VIOLATION in checkpoint: {sr_sid}"
            if sr_sid in valid_item_ids and sr_sid not in completed_ids:
                sample_records.append(sr)
                completed_ids.add(sr_sid)
        prior_wall_seconds = float(prev.get("total_wall_seconds") or 0.0)
        print(
            f"[Ablation] Resuming from checkpoint: {len(sample_records)} / {len(items)} samples already completed "
            f"(prior_wall={prior_wall_seconds:.1f}s).",
            flush=True,
        )

    bench_t0 = time.perf_counter()

    for idx, it in enumerate(items, start=1):
        sid = it["sample_id"]
        if sid in completed_ids:
            print(f"[{idx}/{len(items)}] Skipping already-checkpointed sample {sid}.", flush=True)
            continue
        mpath: Path = it["media_path"]
        modality: Modality = it["modality"]
        print(
            f"\n[{idx}/{len(items)}] Running frozen 13-stage pipeline + 3-arm ablation on "
            f"{sid} ({modality.value}, {it['dataset']}, GT={it.get('human_label')}) -> {mpath.name}",
            flush=True,
        )

        _reset_cuda_peak()
        call_counters["detail"] = 0
        call_counters["search"] = 0
        call_counters["last_gen_sec"] = 0.0
        t_prod_start = time.perf_counter()
        prod_result = runner.run(
            media_path=mpath,
            sample_id=sid,
            options={"style": args.style, "force_fallback": args.force_fallback},
        )
        prod_latency = round(time.perf_counter() - t_prod_start, 3)
        prod_detail_calls = call_counters["detail"]
        shared_search_calls = call_counters["search"]
        c_gen_sec = call_counters["last_gen_sec"]
        shared_upstream_sec = max(0.0, round(prod_latency - c_gen_sec, 3))

        rep_img, vlm_imgs = _extract_vlm_frames(mpath, modality)
        arm_a = _evaluate_arm_always_enrich(
            runner, prod_result, rep_img, vlm_imgs, args.style, args.force_fallback
        )
        arm_b = _evaluate_arm_confidence_threshold(
            runner, prod_result, rep_img, vlm_imgs, args.style, args.force_fallback,
            res_thresh=args.res_thresh, vv_thresh=args.vv_thresh,
        )
        peak_alloc_mb, peak_res_mb = _get_cuda_peak_mb()

        arm_c_data = {
            "decision": prod_result.vkos_decision.decision.value,
            "enriched_qid": prod_result.enrichment.qid if prod_result.enrichment else None,
            "enriched_entity": prod_result.enrichment.entity_label if prod_result.enrichment else None,
            "facts_count": len(prod_result.enrichment.facts) if prod_result.enrichment else 0,
            "wikidata_detail_calls": prod_detail_calls,
            "arm_gate_and_gen_seconds": c_gen_sec,
            "e2e_latency_seconds": prod_latency,
            "word_count": prod_result.script.word_count,
            "generation_method": prod_result.script.generation_method,
            "fallback_used": not prod_result.script.generation_method.startswith("qwen2_5_vl"),
            "error": None,
            "script_text": prod_result.script.narration_script,
        }
        arm_a["e2e_latency_seconds"] = round(shared_upstream_sec + arm_a["arm_gate_and_gen_seconds"], 3)
        arm_b["e2e_latency_seconds"] = round(shared_upstream_sec + arm_b["arm_gate_and_gen_seconds"], 3)

        # Per-sample fail-fast guard: abort BEFORE appending/saving if any arm unexpectedly fell back
        if strict_real_gpu:
            for arm_name, arm_payload in (
                ("always_enrich", arm_a),
                ("confidence_threshold", arm_b),
                ("scriptify_vkos_gate", arm_c_data),
            ):
                if (
                    arm_payload.get("fallback_used")
                    or arm_payload.get("error")
                    or not str(arm_payload.get("generation_method", "")).startswith("qwen2_5_vl")
                ):
                    flags = getattr(prod_result.provenance, "missingness_flags", [])
                    raise RuntimeError(
                        f"[FAIL-FAST ABORT] Sample {sid} arm '{arm_name}' unexpectedly degraded: "
                        f"method={arm_payload.get('generation_method')}, fallback={arm_payload.get('fallback_used')}, "
                        f"error={arm_payload.get('error')}, flags={flags}. Checkpoint left untouched."
                    )
            if prod_result.vkos_decision.model_name == "empirical_feature_combination":
                raise RuntimeError(
                    f"[FAIL-FAST ABORT] Sample {sid} VKOS gate degraded to empirical_feature_combination. "
                    f"Checkpoint left untouched."
                )

        sample_records.append({
            "sample_id": sid,
            "modality": modality.value,
            "media_path": str(mpath),
            "dataset": it["dataset"],
            "split": it.get("split"),
            "human_label": it.get("human_label"),
            "binary_target": it.get("binary_target"),
            "shared_upstream_seconds": shared_upstream_sec,
            "shared_wikidata_search_calls": shared_search_calls,
            "peak_vram_allocated_mb": peak_alloc_mb,
            "peak_vram_reserved_mb": peak_res_mb,
            "vkos_features": (
                prod_result.provenance.vkos_features.to_feature_vector()
                if prod_result.provenance.vkos_features
                else {}
            ),
            "arms": {
                "always_enrich": arm_a,
                "confidence_threshold": arm_b,
                "scriptify_vkos_gate": arm_c_data,
            },
        })

        _cleanup_cuda_cache()

        print(
            f"  Decisions (GT={it.get('human_label')}): "
            f"A={arm_a['decision']} (calls={arm_a['wikidata_detail_calls']}, {arm_a['e2e_latency_seconds']}s), "
            f"B={arm_b['decision']} (calls={arm_b['wikidata_detail_calls']}, {arm_b['e2e_latency_seconds']}s), "
            f"C={arm_c_data['decision']} (calls={arm_c_data['wikidata_detail_calls']}, {arm_c_data['e2e_latency_seconds']}s) | "
            f"peak_vram={peak_alloc_mb}/{peak_res_mb} MB | method={arm_c_data['generation_method']}",
            flush=True,
        )

        # Incremental checkpoint flush after every completed sample
        partial_payload = {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "status": "IN_PROGRESS" if idx < len(items) else "COMPLETE",
            "gpu_name": gpu_name,
            "cuda_available": cuda_avail,
            "style": args.style,
            "execution_mode": settings.execution_mode,
            "force_cpu": args.force_cpu,
            "force_fallback": args.force_fallback,
            "sealed_test_overlap": 0,
            "modality_counts": dict(mod_counts),
            "dataset_counts": dict(ds_counts),
            "human_class_counts": dict(cls_counts),
            "total_wall_seconds": round(prior_wall_seconds + (time.perf_counter() - bench_t0), 2),
            "blind_review_csv": str(blind_csv),
            "blind_review_key": str(blind_key),
            "aggregate": aggregate_ablation_metrics(sample_records),
            "samples": sample_records,
        }
        metrics_json.write_text(json.dumps(partial_payload, indent=2), encoding="utf-8")

    blind_row_count = export_blind_review_artifacts(sample_records, blind_csv, blind_key, seed=args.seed)
    final_payload = json.loads(metrics_json.read_text(encoding="utf-8"))
    final_payload["status"] = "COMPLETE"
    final_payload["blind_review_row_count"] = blind_row_count
    metrics_json.write_text(json.dumps(final_payload, indent=2), encoding="utf-8")

    md_text = render_ablation_markdown(final_payload)
    summary_md.write_text(md_text, encoding="utf-8")

    print("\n" + md_text)
    print(f"[SAVED] Metrics JSON  -> {metrics_json}")
    print(f"[SAVED] Summary MD    -> {summary_md}")
    print(f"[SAVED] Blind Review  -> {blind_csv} ({blind_row_count} rows)")
    print(f"[SAVED] Blind Key     -> {blind_key}")
    print(f"[DONE] Total elapsed  -> {final_payload['total_wall_seconds']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
