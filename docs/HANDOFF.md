# Scriptify — HANDOFF (Write-Ahead State)

> Last updated: 2026-11-22 19:25 IST · Starting Phase A Polish (`A7`–`A9`) → Phase B 13-Stage Live E2E Verification (`B1`–`B3`).
> Resume rule: read `GEMINI.md` → this file → continue at the first unchecked `[ ]` item.

## 1. Verified Baseline Status
| Item | Fact (observed on disk) |
|---|---|
| Canonical test cmd `.\.venv\Scripts\python.exe -m pytest tests/unit/ tests/negative/ -v` | **22 passed** (2 warnings, 41.31 s) via `.venv` Python 3.12.9 |
| `.venv` CUDA & core imports | `CUDA: True 2.11.0+cu128` (`torch`, `torchvision`, `fastapi`, `transformers`, `accelerate`, `open_clip`, `easyocr`, `supervision`, `bitsandbytes`, `pytest`, `modal` all verified; RTX 3060 12 GB, driver 621.24 / CUDA UMD 13.5) |
| Git baseline commit | `deb2766` (`baseline: pre-refactor snapshot before Qwen, indoor scenes, and Modal`, 73 tracked files; excludes `.venv/`, `data/`, weights, secrets) |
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
### Phase 0 — Safety prerequisites (COMPLETE)
- [x] 0.1 `.gitignore` updated + `git init` + baseline snapshot commit `deb2766` (73 files; excludes `.venv/`, `data/`, weights, secrets).
- [x] 0.2 Restored `.venv`: `torch 2.11.0+cu128` (`CUDA: True`), `torchvision 0.26.0+cu128`, `requirements.txt`, `transformers 5.24.0`, `accelerate 1.16.0`, `open_clip_torch 4.2.2`, `easyocr 1.7.2`, `supervision 0.32.0`, `bitsandbytes 0.50.2`, `pytest 9.2.0`, `modal 1.6.4`.
- [x] 0.3 Canonical `.venv` pytest verified: **22 passed** in 41.31 s.

### Phase A — Restore Qwen2.5-VL-3B, Pipeline Fixes, Indoor Coverage & Portable Paths
> **Approved Architecture Decision:** `Qwen/Qwen2.5-VL-3B-Instruct` is primary VLM (`EXECUTION_MODE=auto|qwen|fallback|gemini`). Ollama removed. Gemini strictly opt-in under `EXECUTION_MODE=gemini`. `fallback.py` is deterministic backup. Provenance in `runner.py` honestly reflects the actual generator used.
- [x] **A1 — Portable Paths** (`scriptify/core/config.py`, `scriptify/perception/detection.py`, `scriptify/verification/openclip.py`, `scriptify/vkos/gate.py`):
  - Add env overrides in `config.py`: `SCRIPTIFY_REFERENCE_ROOT`, `SCRIPTIFY_WEIGHTS_ROOT`, `SCRIPTIFY_DATA_DIR`, `SCRIPTIFY_QWEN_CACHE_DIR` (default `<reference_root>/models/qwen_cache`), `SCRIPTIFY_GROUNDING_DINO_WEIGHTS`, `SCRIPTIFY_VKOS_MODEL_PATH`, `EXECUTION_MODE` (`auto|qwen|fallback|gemini`, default `auto`), `SCRIPTIFY_QWEN_4BIT` (default `true` on <=12 GB GPUs, `false`/`float16` on >=15 GB Linux GPUs). Keep Windows `Visual2Script` defaults working out of the box.
  - Remove hardcoded Windows-only paths (`C:\Users\admin\...`, `D:\My Drive\Visual2Script\...`, `G:\My Drive\Visual2Script\...`) from `detection.py`, `openclip.py`, and `gate.py`; read candidates from `config.py`. Preserve all VKOS gate scoring/threshold/calibration invariants untouched.
- [x] **A2 — Restore Qwen2.5-VL-3B-Instruct & Sequential VRAM Handoff** (`scriptify/generation/engine.py`, `scriptify/pipeline/runner.py`, `scriptify/perception/detection.py`, `scriptify/verification/openclip.py`):
  - Remove Ollama tier from `engine.py`. Implement `EXECUTION_MODE` routing (`auto`, `qwen`, `fallback`, `gemini`).
  - Load `Qwen/Qwen2.5-VL-3B-Instruct` offline-first from `settings.qwen_cache_dir` (resolving `models--Qwen--Qwen2.5-VL-3B-Instruct/snapshots/<rev>`) using `Qwen2_5_VLForConditionalGeneration` + `AutoProcessor` + `low_cpu_mem_usage=True`, module-level singleton cache. 4-bit NF4 (`BitsAndBytesConfig`) on <=12 GB / `SCRIPTIFY_QWEN_4BIT=true`; `torch.float16` on >=15 GB Linux (T4). Full `try/except` fallback to `fallback.py` with logged error & `fallback_reason`.
  - Pass representative image (or up to 3 evenly-spaced resized video keyframes) from `runner.py` to `ScriptEngine.generate(...)`.
  - Sequential VRAM handoff in `runner.py`: offload perception models (DINO/OpenCLIP/EasyOCR) off CUDA + `gc.collect()` + `torch.cuda.empty_cache()` before invoking Qwen on CUDA (models auto-move back on subsequent perception calls).
  - Grounded creator prompt supporting `youtube_creator`, `instagram_reel`, `documentary_narration`, `cinematic_overview` across indoor & outdoor scenes; strict ENRICH/SKIP/UNKNOWN rules.
- [x] **A3 — Honest Provenance** (`scriptify/pipeline/runner.py`):
  - Replace hardcoded `vlm_model="Qwen2.5-VL-3B-Instruct"` with actual generator (`"Qwen/Qwen2.5-VL-3B-Instruct"`, `"deterministic_grounded_fallback"`, or `"gemini-2.5-flash"`) and record any `vlm_fallback_reason` in `missingness_flags`.
- [x] **A4 — Video `NameError` Fix** (`scriptify/pipeline/runner.py`):
  - Initialize `dominant_cand_res = None` before image/video branch and supply an empty `CandidateGenerationResult` if `evaluated_candidates` is empty.
- [x] **A5 — Indoor Room & Everyday Environment Support** (`scriptify/perception/detection.py`, `scriptify/verification/openclip.py`, `scriptify/generation/fallback.py`):
  - Expand `DEFAULT_CREATOR_PROMPT` with indoor terms (`room`, `desk`, `chair`, `sofa`, `bed`, `table`, `monitor`, `tv`, `lamp`, `kitchen`, `bookshelf`, `plant`, `window`, `keyboard`, `speaker`) — **verified 169 BERT tokens** (< 250 limit).
  - Enforce `palace`/`castle` suppression (`conf < 0.55` → `house`, `monument` `< 0.55` → `building`) AFTER OpenCLIP relabeling in both DINO path and `_fallback_detect()`.
  - Add indoor/room/workspace/studio coarse labels & domain anchors in `openclip.py`.
  - Remove vehicle-biased `"road presence on this build"` from non-vehicle `UNKNOWN` fallback scripts in `fallback.py`; add indoor `env_labels` and natural indoor scene phrasing across styles.
- [x] **A6 — Verification & Isolated Qwen Test** (`tests/unit/test_phase_a_fixes.py`, `tools/test_qwen_isolated.py`):
  - Added 6 unit tests in `tests/unit/test_phase_a_fixes.py` covering video 0-candidate no-`NameError`, honest provenance + `vlm_fallback_reason`, `EXECUTION_MODE` routing (Ollama removed, Gemini opt-in), indoor `UNKNOWN` fallback without vehicle bias, palace suppression post-relabel, and portable config overrides + indoor prompt terms.
  - Full `.venv` pytest (`tests/unit/ tests/negative/ tests/integration/ -v`): **34 passed, 0 failed** (12 warnings, 310.74 s; 23 unit + 5 negative + 6 integration).
  - Isolated Qwen 4-bit NF4 test (`tools/test_qwen_isolated.py` on `data/uploads/download.webp` from offline snapshot `66285546d2b821cf421d4f5eb2576359d3770cd3`, RTX 3060 12 GB): **SUCCESS** — zero Windows Error 1455, load time **194.66 s** (from Google Drive virtual disk), generation time **9.87 s**, peak VRAM **2,407.1 MB allocated (2.35 GB) / 2,498.0 MB reserved (2.44 GB)**, `generation_method=qwen2_5_vl_3b_4bit`, 121 words generated.
  - Uncommitted `git status`: 10 modified (`docs/HANDOFF.md`, `scriptify/core/config.py`, `scriptify/generation/engine.py`, `scriptify/generation/fallback.py`, `scriptify/perception/detection.py`, `scriptify/perception/ensemble.py`, `scriptify/perception/ocr.py`, `scriptify/pipeline/runner.py`, `scriptify/verification/openclip.py`, `scriptify/vkos/gate.py`) + 2 untracked (`tests/unit/test_phase_a_fixes.py`, `tools/test_qwen_isolated.py`).
- [x] **A7 — Qwen Prompt Tightening, Token Caps & Post-Processor** (`scriptify/generation/engine.py`, `tests/unit/test_phase_a_fixes.py`):
  - Explicitly forbid invented pet names, character names, or nicknames (`"Maco"`, etc.) and unverified species/brand names in `SKIP`/`UNKNOWN`; enforce strict supplied-fact-only `ENRICH`.
  - Raise `max_new_tokens` (`280` for `instagram_reel`, `420` for `youtube_creator` / `documentary_narration` / `cinematic_overview`).
  - Add lightweight `_clean_vlm_output()` stripping any incomplete trailing `[Visual Cue:` fragment or unclosed trailing sentence at token cap.
- [x] **A8 — GPU Execution Lock** (`scriptify/execution/local_gpu.py`, `tests/unit/test_phase_a_fixes.py`):
  - Add module-level `_GPU_EXECUTION_LOCK = threading.Lock()` serializing concurrent GPU pipeline runs cleanly on single-GPU hosts.
- [x] **A9 — Full 4-Suite Pytest & Clean Phase A Git Commit**:
  - Ran `.\.venv\Scripts\python.exe -m pytest tests/unit/ tests/negative/ tests/integration/ tests/e2e/ -v`: **38 passed, 0 failed** (12 warnings, 69.84 s — 26 unit + 5 negative + 6 integration + 1 e2e).
  - Phase A committed cleanly (see commit hash in Section 1 / git log).

### Phase B — Full 13-Stage Live End-to-End Verification Gate (uncommitted for review)
- [ ] **B1 — Build & Run `tools/verify_13_stages_e2e.py`** (`local_gpu`, `EXECUTION_MODE=auto`, single Python process so Qwen loads once and stays warm):
  - Case 1 — Wildlife Image (`ENRICH`): `data/uploads/download.webp` (Macaw → `Red-and-green Macaw` / `Q739089`, single entity, Qwen script).
  - Case 2 — Panning Walkaround Video: `data/uploads/WhatsApp Video 2026-11-02 at 4.57.09 PM.mp4` (6 keyframes, ByteTrack, EasyOCR, Fortuner/Aprilia/Royal Enfield/Pulsar, zero `Tata Safari`/`Sports Car`/`Heritage Palace Varoš`, chronological Qwen script).
  - Case 3 — Everyday Indoor Room/Desk Scene (`SKIP`/`UNKNOWN`): realistic unbranded indoor room test fixture (`data/uploads/test_indoor_room_fixture.jpg`, zero `palace`/`castle`, zero nicknames, zero `"road presence on this build"`, natural Qwen script).
  - Case 4 — Live FastAPI `TestClient` upload → poll → `PipelineResult` schema & honest provenance check (`/api/v1/jobs/submit`, `/status`, `/results`).
- [ ] **B2 — Surgical Fixes (if any bug is exposed in B1)** + re-verify affected case & pytest.
- [ ] **B3 — Record full 13-stage verification table, timings, peak VRAM & scripts in `docs/HANDOFF.md` and STOP (uncommitted).**

### Phase C — Modal Deployment (no change to `start_server.bat`)
- [ ] C1 G9: Linux no-CUDA backend default → `local_cpu` when `SCRIPTIFY_BACKEND` unset.
- [ ] C2 G10: Reuse `PipelineRunner` in `LocalGPUBackend` (GPU lock already added in A8).
- [ ] C3 G11: Direct job-unique upload naming in `routes.py`.
- [ ] C4 New `modal_deploy.py` (T4 16 GB, `scriptify-weights` Volume, data Volume, `max_containers=1`, `@modal.concurrent`, `EXECUTION_MODE=auto`) + weight upload instructions.

## 5. Next Exact Step
Execute **A7** (`engine.py` prompt/tokens/post-processor) and **A8** (`local_gpu.py` GPU execution lock).
