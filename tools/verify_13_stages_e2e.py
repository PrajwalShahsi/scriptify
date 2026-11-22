"""
Phase B: Full 13-Stage Live End-to-End Verification Gate for Scriptify.

Runs REAL PipelineRunner (local_gpu, EXECUTION_MODE=auto) in a SINGLE Python process
so Qwen2.5-VL-3B-Instruct loads ONCE and stays warm for subsequent cases, printing a
full 13-stage trace, cold-load vs. warm-reuse timing, peak VRAM, and generated scripts across:
  1. Case 1 — Wildlife Image (ENRICH): data/uploads/download.webp (Macaw)
  2. Case 2 — Panning Walkaround Video (6 keyframes + ByteTrack + EasyOCR):
              data/uploads/WhatsApp Video 2026-11-02 at 4.57.09 PM.mp4
  3. Case 3 — Everyday Indoor Room / Desk Scene (SKIP/UNKNOWN):
              data/uploads/test_indoor_room_fixture.jpg (unbranded test fixture)
  4. Case 4 — Live FastAPI TestClient upload -> poll -> results schema & honest provenance check
"""

import gc
import io
import json
import os
from pathlib import Path
import time
from typing import Any, Dict, List

os.environ["EXECUTION_MODE"] = "auto"

import torch
from fastapi.testclient import TestClient

from scriptify.api.app import app
import scriptify.api.routes as routes
from scriptify.core.config import settings
from scriptify.execution.local_gpu import LocalGPUBackend
from scriptify.generation.engine import ScriptEngine, _SHARED_QWEN_MODELS
from scriptify.jobs.manager import JobManager
from scriptify.models.schemas import JobStatusType, Modality, PipelineResult
from scriptify.pipeline.runner import PipelineRunner


# Instrument Qwen load & generate timings without modifying production behavior
_QWEN_TIMING_LOG: List[Dict[str, Any]] = []
_ORIG_LOAD_QWEN = ScriptEngine._load_qwen_model
_ORIG_GEN_QWEN = ScriptEngine._generate_qwen


def _timed_load_qwen(self):
    was_cached = len(_SHARED_QWEN_MODELS) > 0
    t0 = time.perf_counter()
    res = _ORIG_LOAD_QWEN(self)
    dt = time.perf_counter() - t0
    if _QWEN_TIMING_LOG:
        _QWEN_TIMING_LOG[-1]["qwen_load_s"] = round(dt, 3)
        _QWEN_TIMING_LOG[-1]["qwen_was_warm"] = was_cached
    return res


def _timed_gen_qwen(self, *args, **kwargs):
    entry = {"sample_id": kwargs.get("sample_id", "unknown"), "qwen_load_s": 0.0, "qwen_was_warm": len(_SHARED_QWEN_MODELS) > 0, "qwen_gen_total_s": 0.0}
    _QWEN_TIMING_LOG.append(entry)
    t0 = time.perf_counter()
    res = _ORIG_GEN_QWEN(self, *args, **kwargs)
    entry["qwen_gen_total_s"] = round(time.perf_counter() - t0, 3)
    entry["qwen_infer_only_s"] = round(max(0.0, entry["qwen_gen_total_s"] - entry["qwen_load_s"]), 3)
    return res


ScriptEngine._load_qwen_model = _timed_load_qwen
ScriptEngine._generate_qwen = _timed_gen_qwen


def print_13_stage_trace(case_name: str, result: PipelineResult, timing: Dict[str, Any], peak_alloc_mb: float, peak_res_mb: float, total_s: float) -> Dict[str, Any]:
    """Print complete 13-stage trace and return structured audit dictionary."""
    print("\n" + "=" * 96)
    print(f"CASE: {case_name}")
    print("=" * 96)

    prov = result.provenance
    vec = prov.vkos_features.to_feature_vector() if prov.vkos_features else {}
    top_res = result.ranked_entities[0] if result.ranked_entities else None
    top_ver = result.verification_results[0] if result.verification_results else None
    cand_gen = result.candidate_generation

    # Count distinct keyframes for video
    kf_prefixes = sorted({
        o.detection_id.split("_")[0]
        for o in result.objects
        if o.detection_id and o.detection_id.startswith("kf")
    })

    print(f" [Stage  1] Ingestion          : modality={result.modality.value}, media={Path(result.media_path).name}"
          + (f", keyframes_with_dets={len(kf_prefixes)} ({kf_prefixes})" if result.modality == Modality.VIDEO else ""))
    det_summary = [(o.detection_id, o.label, round(o.confidence, 3), round(o.prominence or 0.0, 3)) for o in result.objects[:12]]
    print(f" [Stage  2] Detection          : count={len(result.objects)}, top={det_summary}")
    print(f" [Stage  3] Tracking           : tracks={len(result.tracks)}"
          + (f", dominant_cls={result.tracks[0].class_name}" if result.tracks else " (N/A or unverified)"))
    print(f" [Stage  4] OCR Extraction     : tokens={len(result.ocr_texts)}, sample={result.ocr_texts[:10]}")
    print(f" [Stage  5] Evidence Fusion    : evaluated_entities={len(result.ranked_entities)}")
    cand_names = [(c.name, c.candidate_type, c.source, c.confidence) for c in (cand_gen.candidates[:5] if cand_gen else [])]
    print(f" [Stage  6] Candidate Gen      : method={cand_gen.method if cand_gen else 'none'}, specific={cand_gen.specific_identity_proposed if cand_gen else False}, top={cand_names}")
    resolved_summary = [
        (r.selected_candidate.label, r.selected_candidate.qid, round(r.resolution_score_best or 0.0, 3))
        for r in result.ranked_entities[:8] if r.selected_candidate
    ]
    print(f" [Stage  7] Wikidata Retrieval : resolved_matches={len(resolved_summary)}, top={resolved_summary}")
    print(f" [Stage  8] Entity Resolution  : status={top_res.status.value if top_res else 'N/A'}, "
          f"selected={top_res.selected_candidate.label if (top_res and top_res.selected_candidate) else 'NONE'} "
          f"({top_res.selected_candidate.qid if (top_res and top_res.selected_candidate) else '-'}), "
          f"score={top_res.resolution_score_best if top_res else None}, margin={top_res.resolution_margin if top_res else None}")
    print(f" [Stage  9] OpenCLIP Verif     : status={top_ver.status.value if top_ver else 'N/A'}, "
          f"score={top_ver.score if top_ver else None}, crop={top_ver.crop_similarity if top_ver else None}, ctx={top_ver.context_similarity if top_ver else None}")
    print(f" [Stage 10] VKOS 13 Features   : feature_count={len(vec)}, values={vec}")
    dec = result.vkos_decision
    print(f" [Stage 11] VKOS Gate          : decision={dec.decision.value}, prob={dec.enrich_probability}, "
          f"thresh={dec.threshold_used}, cal={dec.model_calibration_status}, reason={dec.reason}")
    if result.enrichment:
        facts_list = [f"{f.property_label}: {f.value_label}" for f in result.enrichment.facts]
        print(f" [Stage 12] Selective Enrich   : status={result.enrichment.status}, entity={result.enrichment.entity_label} ({result.enrichment.qid}), "
              f"facts({len(facts_list)})={facts_list}")
    else:
        print(" [Stage 12] Selective Enrich   : NONE (withheld / SKIP / UNKNOWN)")
    print(f" [Stage 13] Generation + Prov  : vlm_model={prov.vlm_model}, method={prov.generation_method}, "
          f"style={result.script.script_style}, words={result.script.word_count}, "
          f"missingness={prov.missingness_flags}")
    print(f" [Metrics ] Latency & VRAM     : total={total_s:.2f}s | qwen_warm={timing.get('qwen_was_warm')} | "
          f"qwen_load={timing.get('qwen_load_s', 0.0):.2f}s | qwen_infer={timing.get('qwen_infer_only_s', 0.0):.2f}s | "
          f"peak_vram_alloc={peak_alloc_mb:.1f} MB ({peak_alloc_mb/1024:.2f} GB) | peak_vram_res={peak_res_mb:.1f} MB ({peak_res_mb/1024:.2f} GB)")
    print("-" * 96)
    print("GENERATED SCRIPT:")
    print(result.script.narration_script)
    print("-" * 96)

    return {
        "case": case_name,
        "modality": result.modality.value,
        "media": Path(result.media_path).name,
        "detections_count": len(result.objects),
        "detections_top": det_summary,
        "keyframes_with_dets": kf_prefixes,
        "tracks_count": len(result.tracks),
        "ocr_tokens": result.ocr_texts[:15],
        "resolved_entities": resolved_summary,
        "vkos_feature_count": len(vec),
        "vkos_decision": dec.decision.value,
        "vkos_prob": dec.enrich_probability,
        "vkos_calibration": dec.model_calibration_status,
        "vkos_reason": dec.reason,
        "enrichment_entity": result.enrichment.entity_label if result.enrichment else None,
        "enrichment_qid": result.enrichment.qid if result.enrichment else None,
        "enrichment_facts": [f"{f.property_label}: {f.value_label}" for f in result.enrichment.facts] if result.enrichment else [],
        "vlm_model": prov.vlm_model,
        "generation_method": prov.generation_method,
        "missingness_flags": prov.missingness_flags,
        "word_count": result.script.word_count,
        "script": result.script.narration_script,
        "total_s": round(total_s, 2),
        "qwen_was_warm": timing.get("qwen_was_warm"),
        "qwen_load_s": timing.get("qwen_load_s", 0.0),
        "qwen_infer_s": timing.get("qwen_infer_only_s", 0.0),
        "peak_vram_alloc_mb": round(peak_alloc_mb, 1),
        "peak_vram_res_mb": round(peak_res_mb, 1),
    }


def run_case(runner: PipelineRunner, case_name: str, media_path: Path, sample_id: str, style: str) -> Dict[str, Any]:
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    before_len = len(_QWEN_TIMING_LOG)
    t0 = time.perf_counter()
    res = runner.run(
        media_path=media_path,
        sample_id=sample_id,
        options={"style": style, "force_fallback": False, "backend": "local_gpu"},
    )
    total_s = time.perf_counter() - t0
    peak_alloc_mb = (torch.cuda.max_memory_allocated() / (1024 ** 2)) if torch.cuda.is_available() else 0.0
    peak_res_mb = (torch.cuda.max_memory_reserved() / (1024 ** 2)) if torch.cuda.is_available() else 0.0
    timing = _QWEN_TIMING_LOG[-1] if len(_QWEN_TIMING_LOG) > before_len else {}
    return print_13_stage_trace(case_name, res, timing, peak_alloc_mb, peak_res_mb, total_s)


def run_case_4_fastapi(indoor_path: Path) -> Dict[str, Any]:
    print("\n" + "=" * 96)
    print("CASE 4: LIVE FASTAPI UPLOAD -> POLL -> RESULTS SCHEMA & PROVENANCE CHECK (local_gpu)")
    print("=" * 96)
    orig_jm = routes.job_manager
    gpu_backend = LocalGPUBackend()
    routes.job_manager = JobManager(backend=gpu_backend)
    try:
        client = TestClient(app)
        health = client.get("/api/v1/health").json()
        print(f" [API] /api/v1/health -> {health}")

        img_bytes = indoor_path.read_bytes()
        t0 = time.perf_counter()
        sub = client.post(
            "/api/v1/jobs/submit",
            files={"file": (indoor_path.name, img_bytes, "image/jpeg")},
            data={"style": "instagram_reel", "force_fallback": "false", "backend": "local_gpu"},
        )
        assert sub.status_code == 202, f"Submit failed: {sub.status_code} {sub.text}"
        job_id = sub.json()["job_id"]
        print(f" [API] POST /api/v1/jobs/submit -> 202 job_id={job_id}")

        final_status = None
        for _ in range(240):
            st = client.get(f"/api/v1/jobs/{job_id}/status")
            assert st.status_code == 200
            st_data = st.json()
            if st_data["status"] in (JobStatusType.COMPLETED.value, JobStatusType.FAILED.value):
                final_status = st_data
                break
            time.sleep(0.5)

        elapsed = time.perf_counter() - t0
        assert final_status is not None, "FastAPI job timed out"
        assert final_status["status"] == JobStatusType.COMPLETED.value, f"Job failed: {final_status}"

        res_resp = client.get(f"/api/v1/jobs/{job_id}/results")
        assert res_resp.status_code == 200, f"Results failed: {res_resp.status_code} {res_resp.text}"
        parsed = PipelineResult(**res_resp.json())
        vec = parsed.provenance.vkos_features.to_feature_vector()
        assert len(vec) == 13
        assert parsed.vkos_decision.model_calibration_status == "UNCALIBRATED_PILOT_ESTIMATE"

        print(f" [API] Completed in {elapsed:.2f}s | status={final_status['status']} | "
              f"vlm_model={parsed.provenance.vlm_model} | method={parsed.provenance.generation_method} | "
              f"vkos={parsed.vkos_decision.decision.value} | features={len(vec)} | words={parsed.script.word_count}")
        print("-" * 96)
        print("API GENERATED SCRIPT (instagram_reel):")
        print(parsed.script.narration_script)
        print("-" * 96)

        return {
            "case": "Case 4 - FastAPI E2E",
            "job_id": job_id,
            "status": final_status["status"],
            "elapsed_s": round(elapsed, 2),
            "vkos_decision": parsed.vkos_decision.decision.value,
            "vkos_feature_count": len(vec),
            "vlm_model": parsed.provenance.vlm_model,
            "generation_method": parsed.provenance.generation_method,
            "word_count": parsed.script.word_count,
            "script": parsed.script.narration_script,
        }
    finally:
        routes.job_manager = orig_jm


def main() -> int:
    print("=" * 96)
    print("SCRIPTIFY PHASE B — FULL 13-STAGE LIVE END-TO-END VERIFICATION")
    print("=" * 96)
    print(f"CUDA available : {torch.cuda.is_available()} | Device: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'}")
    print(f"EXECUTION_MODE : {settings.execution_mode} | QWEN_4BIT: {settings.qwen_4bit}")
    print(f"Qwen snapshot  : {settings.paths.resolve_qwen_snapshot_path()}")

    uploads = settings.upload_dir
    macaw_path = uploads / "download.webp"
    panning_path = uploads / "WhatsApp Video 2026-11-02 at 4.57.09 PM.mp4"
    indoor_path = uploads / "test_indoor_room_fixture.jpg"

    for p in (macaw_path, panning_path, indoor_path):
        assert p.exists(), f"Missing required test media: {p}"

    runner = PipelineRunner(force_cpu=False)

    report = {
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "execution_mode": settings.execution_mode,
        "qwen_4bit": settings.qwen_4bit,
        "cases": [],
    }

    report["cases"].append(run_case(runner, "Case 1 - Wildlife Image (Macaw ENRICH)", macaw_path, "phase_b_case1_macaw", "youtube_creator"))
    report["cases"].append(run_case(runner, "Case 2 - Panning Walkaround Video", panning_path, "phase_b_case2_panning", "youtube_creator"))
    report["cases"].append(run_case(runner, "Case 3 - Everyday Indoor Room/Desk (Test Fixture)", indoor_path, "phase_b_case3_indoor", "youtube_creator"))
    report["cases"].append(run_case_4_fastapi(indoor_path))

    out_file = settings.results_dir / "phase_b_13_stage_verification.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved full JSON trace to: {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
