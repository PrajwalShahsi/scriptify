# Scriptify — HANDOFF (Write-Ahead State)

> Last updated: 2026-11-22 18:05 IST · Stage 1 (read-only audit) COMPLETE · **No code edited.**
> Resume rule: read `GEMINI.md` → this file → continue at the first unchecked `[ ]` item.

## 1. Verified Baseline Status
| Item | Fact (observed on disk) |
|---|---|
| Canonical test cmd `.\.venv\Scripts\python.exe -m pytest tests/unit/ tests/negative/ -v` | **CANNOT RUN** — `No module named pytest` |
| `.venv` contents (Python 3.12.9) | Only `modal 1.6.4` + its deps. **No** torch, fastapi, uvicorn, pydantic, pytest, transformers, open_clip. `torchrun.exe` remnants only. `start_server.bat` will fail. |
| Informational run (system `Python312\python.exe`, `PYTHONPATH`=root) | **22 passed** in 21.9 s (tests/unit + tests/negative). Not the canonical interpreter. |
| Git | **Not a git repository** — no commit hash, no rollback safety. |
| Stage 1 file move | `PERCEPTION_AND_ENTITY_RESOLUTION_DIAGNOSTIC_AUDIT.md` → `docs/archive/` (58,281 B) |

## 2. LOCKED Modules / Invariants (do not modify without a verified bug)
- `D:\My Drive\Visual2Script\**` — READ-ONLY reference.
- `scriptify/vkos/extractor.py`, `scriptify/vkos/gate.py` — 13 CORE VKOS features, threshold 0.50, `UNCALIBRATED_PILOT_ESTIMATE` (config.py L109-110).
- `scriptify/models/schemas.py` — VKOS/Decision schema.
- `data/models/vkos_baseline_pipeline.joblib` (5,754 B) — historical pilot artifact, never retrain/overwrite.
- `scriptify/perception/ocr.py` watermark/URL filtering (`is_watermark_or_url`, used runner L599, L639).
- Single-box / single-track dedup + brand-family dedup: `runner.py` L922-1051.
- Visual corroboration must never require filename match: `runner.py` L766-807.
- Creator styles (must all survive): `youtube_creator`, `instagram_reel`, `documentary_narration` (fallback.py L226/L325/L544; engine.py L235-239); UI also offers `cinematic_overview` (index.html L52) → currently falls through to documentary template.
- Semantics: `UNKNOWN` ≠ guessed identity (fallback.py L181-182); `SKIP` ≠ no script; 30-record pilot ≠ 10K manifest; TEST=1,500 sealed.
- `tests/**` — existing tests must keep passing; add, don't weaken.

## 3. Exact Verified Gaps (disk facts only)
**G1 — Qwen absent (contradicts GEMINI.md §1).** `generation/engine.py` (283 lines) contains no Qwen/transformers code, no `EXECUTION_MODE`, no VRAM cleanup. Tiers are Gemini REST (L82-112) → Ollama (L114-129) → fallback (L131-141). Docstring L8: "local multi-shard VLM loading is disabled". `engine.generate()` receives no image (L46-57).
**G2 — Dishonest provenance.** `runner.py` L1111 hard-codes `vlm_model="Qwen2.5-VL-3B-Instruct"` even though Qwen never runs.
**G3 — Video crash path.** `runner.py` L886/L895/L899 use `dominant_cand_res`, which is only assigned in the image branch (L643). A video with zero evaluated candidates → `NameError`.
**G4 — Indoor/everyday coverage missing.** `DEFAULT_CREATOR_PROMPT` (detection.py L22-30) has no room/furniture/appliance terms (sofa, chair, table, bed, kitchen, desk, tv, shelf, lamp, room…). OpenCLIP `coarse_targets` (openclip.py L239-260) has no indoor classes.
**G5 — Palace suppression incomplete.** detection.py L259-260 only rewrites palace/castle when conf<0.50 on the DINO path, and runs *before* the person-correction relabel (L276-286) which can emit `palace`. Fallback-detector relabel (L436-454) has no palace guard.
**G6 — Fallback text is vehicle-biased.** fallback.py L499 (youtube UNKNOWN, non-figure) says "road presence on this build" for any scene; `env_labels` (L217-220) are outdoor-only → indoor scenes get generic/wrong wording.
**G7 — Panning video: implemented, unverified.** runner.py L576-619 samples 6 keyframes (ratios L578) + chronological timeline sort (L1049-1051). `run_panning_verification.py` only prints (no saved output); no test references panning; no result file found in `data/results`/`data/jobs`.
**G8 — Paths not Linux/Volume-aware.** config.py only env override is `SCRIPTIFY_REFERENCE_ROOT` (L27-36). Hard-coded Windows paths: detection.py L69-70, L86-87, L123-124; openclip.py L73-74 (`C:\Users\admin\...`); gate.py L75-76. `qwen_cache` and `master_manifest.json` are referenced **nowhere** in code. `data_dir` fixed to `project_root/data` (L39-40).
**G9 — Backend default.** config.py L117-127: no CUDA → `"kaggle"` (wrong for Modal/CPU web containers).
**G10 — No GPU concurrency control.** Each job spawns a thread (local_gpu.py L69-74) and a new `PipelineRunner` (L140); no semaphore → concurrent jobs can OOM a 16 GB T4. Backend `jobs_state` is in-memory (L30); manager persists JSON to `data/jobs/*.json` (manager.py L81-89); results to `data/results/{job}_result.json`.
**G11 — Upload name race.** routes.py L67 writes `upload_dir/<original filename>` before job-unique copy → concurrent same-name uploads collide.
**Not gaps (already present):** Toyota Fortuner / Innova / Thar / Scorpio / Safari / Harrier, Aprilia RS 457, Royal Enfield, Bajaj Pulsar in openclip.py L389-407, L558-576; generator.py L79-85, L330-335; runner.py L238-293. Generic palace/castle filtering via `GENERIC_BASELINE_NAMES` (generator.py L41-59; the name `GENERIC_CATEGORY_NAMES` does not exist).

## 4. Ordered Surgical Execution Checklist
### Phase 0 — Safety prerequisites (need user approval)
- [ ] 0.1 `git init` + initial snapshot commit (exclude `.venv`, `data/uploads`, `data/cache`) → record hash here.
- [ ] 0.2 Restore `.venv`: `pip install -r requirements.txt` + torch (CUDA build) + transformers/accelerate/open_clip_torch/supervision/easyocr (+ bitsandbytes for 4-bit). Keep `modal`.
- [ ] 0.3 Re-run canonical pytest → record count (expect 22 passed).

### Phase A — Restore Qwen2.5-VL-3B-Instruct (engine.py, runner.py)
- [ ] A1 `engine.py`: add `EXECUTION_MODE=auto|qwen|fallback` (env). `fallback` → fallback.py only; `qwen` → Qwen, on failure fallback + logged reason; `auto` → Qwen if CUDA else fallback.
- [ ] A2 Before loading Qwen: `gc.collect(); torch.cuda.empty_cache()`. Module-level singleton cache for model/processor (load once per process).
- [ ] A3 dtype: Linux/T4 → `torch.float16`; local ≤12 GB → 4-bit (`BitsAndBytesConfig`, env `QWEN_4BIT=1`), with try/except → fallback.
- [ ] A4 Pass `representative_image` from runner to `engine.generate()` (optional kwarg, default None → text-only/fallback).
- [ ] A5 Grounded prompt: reuse `build_prompt` (L225-283) + explicit rules for indoor & outdoor scenes, never invent identity, preserve UNKNOWN/SKIP; keep all 3 style specs + `cinematic_overview`.
- [ ] A6 Decide fate of Gemini/Ollama tiers (**user decision**: keep as optional opt-in or remove).
- [ ] A7 runner.py L1111: set `vlm_model` from actual `script.generation_method` (honest provenance).
- [ ] A8 Unit tests: mode=fallback path, Qwen-load-failure → fallback with provenance (mock, no GPU).

### Phase B — Perception / script gaps
- [ ] B1 G3: define `dominant_cand_res` in video branch (runner.py ~L620).
- [ ] B2 G4: append indoor/everyday terms to `DEFAULT_CREATOR_PROMPT`; add indoor classes to `coarse_targets`.
- [ ] B3 G5: apply palace/castle guard after all relabels in DINO path and in fallback relabel loop.
- [ ] B4 G6: neutral (non-vehicle) UNKNOWN wording for non-vehicle scenes; add indoor labels to `env_labels`.
- [ ] B5 G7: unit test for multi-keyframe aggregation (mock detector) + one real run of `run_panning_verification.py` after Phase 0.

### Phase C — Linux/Modal deployment (no change to `start_server.bat`)
- [ ] C1 config.py: `SCRIPTIFY_WEIGHTS_ROOT` (e.g. `/weights`), `SCRIPTIFY_DATA_DIR`, `SCRIPTIFY_QWEN_CACHE`/`HF_HOME`; Windows defaults unchanged.
- [ ] C2 detection.py / openclip.py / gate.py: prepend weights-root candidates; keep existing Windows candidates.
- [ ] C3 G9: no-CUDA default → `local_cpu` when `SCRIPTIFY_BACKEND` unset on Linux (Windows behaviour unchanged).
- [ ] C4 G10: process-wide GPU semaphore (1 concurrent pipeline) in LocalGPUBackend; reuse a single `PipelineRunner`.
- [ ] C5 G11: write upload directly to job-unique name.
- [ ] C6 New `modal_deploy.py`: T4, `modal.Volume("scriptify-weights")` at `/weights`, data Volume for jobs/results, `max_containers=1`, `@modal.concurrent` for polling, ASGI app = `scriptify.api.app:app`, `EXECUTION_MODE=auto`.
- [ ] C7 Weight upload instructions (DINO .pth + config, CLIP safetensors, Qwen HF cache, joblib) — documented only, user runs.

## 5. Next Exact Step
Await user approval of Phase 0 (git snapshot + `.venv` restore) and decision A6. Do not edit code before approval.
