# Scriptify — HANDOFF (Write-Ahead State)

> Last updated: 2026-11-28 00:36 IST · **Phase D3 COMPLETE (Uncommitted, Awaiting User Review)** — Live 30-sample balanced RTX 3060 3-arm ablation benchmark completed (`30/30` samples, `90/90` live `qwen2_5_vl_3b_4bit` generations, `0` fallbacks, `0` errors, `0` sealed `TEST` overlap); production app `scriptify/**` and `data/models/vkos_baseline_pipeline.joblib` 100% LOCKED, `D:\My Drive\Visual2Script` strictly READ-ONLY.
> Resume rule: read `GEMINI.md` → this file → continue at the first unchecked `[ ]` item.

## 1. Verified Baseline Status
| Item | Fact (observed on disk) |
|---|---|
| Full 4-suite pytest (`unit` + `negative` + `integration` + `e2e`) | **52 passed, 0 failed** (29 warnings, 139.55 s; real Grounding DINO active + 10 security hardening tests) via `.venv` Python 3.12.9 |
| `.venv` CUDA & core imports | `CUDA: True 2.11.0+cu128` (`torch`, `torchvision`, `fastapi`, `transformers 5.24.0`, `accelerate`, `open_clip`, `easyocr`, `supervision`, `bitsandbytes 0.50.2`, `addict`, `yapf`, `pycocotools`, `pytest`, `modal`, `pip-audit`; RTX 3060 12 GB) |
| Local SSD Qwen Cache | `C:\scriptify_cache\qwen_cache` (24 files, `7,522,024,452` B / `7.01 GB`, 100% match with read-only `Visual2Script`), configured in `.env` (`SCRIPTIFY_QWEN_CACHE_DIR`) |
| Git commits | `deb2766` (baseline) → `b324037` (Phase A, 38/38) → `15a8606` (Phase B, 41/41) → `fe2bada` (Phase C, 42/42) → `7580264` (Phase C-SEC, 52/52) → **Phase C-UI** (`52/52 passed`, see `git log -n 1`) |
| Stage 1 file move | `PERCEPTION_AND_ENTITY_RESOLUTION_DIAGNOSTIC_AUDIT.md` → `docs/archive/` (58,281 B) |

## 2. LOCKED Modules / Invariants (do not modify without a verified bug)
- **Frozen Pipeline Rule (Commit `15a8606` LOCKED):** All perception, tracking, OCR, OpenCLIP, Wikidata, VKOS, and Qwen generation logic (`scriptify/perception/**`, `scriptify/tracking/**`, `scriptify/candidates/**`, `scriptify/knowledge/**`, `scriptify/verification/**`, `scriptify/vkos/**`, `scriptify/generation/**`, `scriptify/pipeline/**`) is LOCKED.
- `D:\My Drive\Visual2Script\**` — READ-ONLY reference.
- `start_server.bat` — keep intact for local-only use.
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
  - Committed cleanly at **`b324037`** (`13 files changed, 1575 insertions(+), 220 deletions(-)`).

### Phase B — Full 13-Stage Live End-to-End Verification Gate (COMPLETE)
- [x] **B1 — Built & Ran `tools/verify_13_stages_e2e.py`** (`local_gpu`, `EXECUTION_MODE=auto`, single process; JSON trace saved to `data/results/phase_b_13_stage_verification.json`).
- [x] **B2 — Surgical Fixes Exposed by Live B1 Runs & Re-Verified (`39 passed, 0 failed`):**
  1. Installed missing Grounding DINO deps (`addict 2.4.0`, `yapf 0.43.0`, `pycocotools 2.0.11`) into `.venv` + added `transformers 5.24.0` runtime shims (`BertModel.get_extended_attention_mask`, `invert_attention_mask`, `BertEmbeddings.forward` `past_key_values_length`→`cache_length`, `BertEncoder.forward` `past_key_values`→`cache`) in `scriptify/perception/detection.py` (read-only `Visual2Script` untouched). Real Grounding DINO now loads & runs on CUDA.
  2. Fixed `"dio"` substring collision inside `"studio"` (which falsely classified indoor `"studio"` as Honda Dio `Motor Scooter` / `ENRICH`): added indoor terms + `mountain bike`/`road bike`/`commuter bike` to `GENERIC_BASELINE_NAMES` in `generator.py` & `ensemble.py`, and switched short brand/vehicle checks to `\b...\b` word boundaries in `generator.py` and `runner.py`.
  3. Fixed `_clean_vlm_output()` regex in `engine.py` to strip unclosed `[` ONLY on the final line (`[ \t]*\[[^\]\n]*$`), preventing mid-script bracket typos from truncating the script, and added English-only guidance.
  4. Filtered whole-frame low-confidence background venue overlays (`area > 0.70`, `conf < 0.55`, incl. `kitchen`/`church`) **pre-NMS** in `detection.py` so whole-frame `kitchen` never suppresses foreground `person` (Hulk) or vehicles during Class-Agnostic NMS.
  5. Changed `"Vespa"` → `"Vespa scooter"` in `openclip.py` so Wikidata resolves `Piaggio Vespa` (1946) instead of `Vespa` wasp/hornet genus.
- [x] **B3 — Final 13-Stage Live Verification Summary (RTX 3060 12 GB, `EXECUTION_MODE=auto`, 4-bit NF4):**

| Case | Modality / Media | Stage 2 Detections | Stage 8/12 Enriched Entity | Stage 10/11 VKOS (13 feats) | Stage 13 VLM + Words | Qwen Load → Infer (Warm?) | Peak VRAM (Alloc / Res) |
|---|---|---|---|---|---|---|---|
| **Case 1** Wildlife (`ENRICH`) | Image `download.webp` | 1 (`bird` 0.414, prom 0.62) | `Red-and-green Macaw` (`Q739089`, 3 facts, single entity) | `ENRICH` (`0.9308`, uncalibrated) | `Qwen/Qwen2.5-VL-3B-Instruct` (`4bit`), 141w | **43.05 s** cold → `10.01 s` | `2.42 / 2.47 GB` |
| **Case 2** Panning Video | Video `WhatsApp Video...mp4` (6/6 KFs) | 29 (`suv`, `motorcycle`, `sportbike`, `scooter`, `bike`) | `Toyota Fortuner` (`Q1424419`) + `Aprilia RS 457`, `Pulsar 200NS`, `Vespa` (1946); 0 `Tata Safari`/`Sports Car`/`Palace` | `ENRICH` (`0.9295`, `KEYFRAME_ANCHORED_OBSERVATION`) | `Qwen/Qwen2.5-VL-3B-Instruct` (`4bit`), 305w | **0.004 s** warm → `20.67 s` | `3.30 / 3.38 GB` |
| **Case 3** Indoor Desk (Fixture, post B4–B6) | Image `test_indoor_room_fixture.jpg` | 6 (`desk`, `chair`, `window`, `bookshelf`, `tv`, `signage`; 0 `mosque`/`kitchen`/`palace`/`castle`) | `None` (unverified brands withheld) | `UNKNOWN` (`0.0`, uncalibrated) | `Qwen/Qwen2.5-VL-3B-Instruct` (`4bit`), 264w (0 CJK) | Cold (`25,857` CJK tokens masked) | `2.39 / 2.47 GB` |
| **Case 4** FastAPI `TestClient` | HTTP `submit`→`status`→`results` (`job-91aaa5385630`) | Indoor fixture (`local_gpu`) | `None` (withheld) | `UNKNOWN`, valid `PipelineResult` (13 feats) | `Qwen/Qwen2.5-VL-3B-Instruct` (`4bit`), 170w (`instagram_reel`) | Warm (`25.94 s` total HTTP) | Shared process |

- [x] **B4 — Guarantee 100% English Output (`scriptify/generation/engine.py`, `tests/unit/test_phase_a_fixes.py`):** Added `collect_non_latin_token_ids()` + `_BlockNonLatinLogitsProcessor` cached once at model load time (scans 151,665 byte-BPE tokens via `batch_decode`, masking **25,857** CJK/fullwidth tokens in `\u3000-\u303f`, `\u4e00-\u9fff`, `\uff00-\uffef` to `-inf` during `model.generate(...)`) + unit test `test_block_non_latin_logits_processor_masks_cjk_only`.
- [x] **B5 — Clean Up Pre-NMS Venue Filter (`scriptify/perception/detection.py`):** Added `"mosque"`, `"temple"`, `"church"` to `pre_nms_venue_labels` (and `venue_labels`) for `area > 0.70`, `conf < 0.55`; verified live pre-NMS drop of whole-frame `kitchen` (`area=0.986, conf=0.453`) and `mosque` (`area=0.986, conf=0.296`).
- [x] **B6 — Remove Hardcoded Filename Shortcuts (`scriptify/candidates/generator.py`, `tests/unit/test_phase_a_fixes.py`):** Removed legacy `media_metadata_grounding` filename substring rules (`spider-man`, `hulk`, `ferrari`, `ronaldo`, `macaw`); entity discovery relies 100% on real visual + OCR evidence + unit test `test_candidate_generator_has_no_filename_shortcuts`.
- [x] **B7 — Re-Verified & Committed Phase B:**
  - All 4 pytest suites (`unit` + `negative` + `integration` + `e2e`): **41 passed, 0 failed** (23 warnings, 79.25 s).
  - Live Case 3 indoor GPU verification (`local_gpu`, `EXECUTION_MODE=auto`): 6 clean detections (0 `mosque`/`temple`/`church`/`palace`/`castle`/`kitchen`), `UNKNOWN` (`0.0`, 13 VKOS features), `enrichment=None`, `Qwen/Qwen2.5-VL-3B-Instruct` (`qwen2_5_vl_3b_4bit`), 264 words, **0 CJK/fullwidth chars**, `2.39 / 2.47 GB` peak VRAM.
  - Committed cleanly (`phase-b: real Grounding DINO CUDA shim, 13-stage E2E verified, CJK logit guard, clean visual discovery`).

### Phase C — Local SSD Qwen Cache, Cloudflare 100 MB Upload Guard & 1-Click `start_public.bat` (COMPLETE)
- [x] **C1 — Inspect Actual Files (`start_server.bat`, `scriptify/core/config.py`, `scriptify/api/routes.py`, `.gitignore`):**
  - `start_server.bat` launches `".\.venv\Scripts\python.exe" -m uvicorn scriptify.api.app:app --host 127.0.0.1 --port 8000 --reload`.
  - `scriptify/core/config.py` reads `os.getenv(...)` directly without loading `.env`, and defines `resolve_qwen_snapshot_path()` on `PathsSettings` (`settings.paths`) but not as a convenience method on `Settings`.
  - `scriptify/api/routes.py` exposes `GET /api/v1/health` (L33) and `POST /api/v1/jobs/submit` (L51) with raw `shutil.copyfileobj` and no file size limit.
  - `.gitignore` already ignores `.env` and `.env.*` (L4-5).
- [x] **C2 — Auto-Load `.env` in `config.py` & Optional Local SSD Copy of `qwen_cache` (`C:\scriptify_cache\qwen_cache`):**
  - Wired `.env` loading (`_load_project_dotenv()`, `override=False`) at module load in `scriptify/core/config.py` + added `Settings.resolve_qwen_snapshot_path()` convenience delegator.
  - Verified `C:\` had **24.08 GB free** (`>= 15 GB`). Read-only copied `D:\My Drive\Visual2Script\models\qwen_cache` → `C:\scriptify_cache\qwen_cache` (**24 files, 7,522,024,452 bytes / 7.01 GB**, 100% file count & byte match).
  - Wrote `SCRIPTIFY_QWEN_CACHE_DIR=C:\scriptify_cache\qwen_cache` to `D:\My Drive\Scriptify\.env` (gitignored) and verified `settings.paths.qwen_cache_dir` + `settings.resolve_qwen_snapshot_path()` resolve `C:\scriptify_cache\qwen_cache\models--Qwen--Qwen2.5-VL-3B-Instruct\snapshots\66285546d2b821cf421d4f5eb2576359d3770cd3`.
- [x] **C3 — Add Public 100 MB Upload Size Guard (`scriptify/api/routes.py`, `tests/integration/test_api_endpoints.py`):**
  - Added streaming size check in `POST /api/v1/jobs/submit` (`MAX_UPLOAD_MB = 100`, configurable via `SCRIPTIFY_MAX_UPLOAD_MB`) rejecting uploads `> 100 MB` with HTTP `413` and clear JSON error detail (streaming via temporary `.part` file, unlinking on rejection, and staging collision-prone filenames safely so existing fixtures in `data/uploads/` are never overwritten).
  - Added integration test `test_oversized_upload_rejected_with_413` in `tests/integration/test_api_endpoints.py`.
- [x] **C4 — Create 1-Click `start_public.bat` (Root of `D:\My Drive\Scriptify`):**
  - Kept `start_server.bat` untouched.
  - Created `start_public.bat`: auto-locates `cloudflared.exe` (`PATH`, `C:\Program Files (x86)\cloudflared\cloudflared.exe`, `C:\Program Files\cloudflared\cloudflared.exe`, WinGet links) with install hint if missing; launches Scriptify FastAPI server (`.\.venv\Scripts\python.exe -m uvicorn scriptify.api.app:app --host 127.0.0.1 --port 8000`) in titled window `Scriptify Server`; polls `http://127.0.0.1:8000/api/v1/health` until HTTP 200; starts `cloudflared tunnel --url http://127.0.0.1:8000` in foreground.
- [x] **C5 — Full 4-Suite Pytest Verification, Handoff Update & Git Commit:**
  - Ran `.\.venv\Scripts\python.exe -m pytest tests/unit/ tests/negative/ tests/integration/ tests/e2e/ -v`: **42 passed, 0 failed** (30 warnings, 97.44 s).
  - Verified `git status` excludes `.env`, `C:\scriptify_cache`, `.venv`, `data/`, and weights, and committed (`phase-c: add 100MB upload guard, local SSD cache support, and 1-click Cloudflare start_public.bat`).

### Phase C-SEC — Security Audit & Web-Layer Hardening (COMPLETE)
- [x] **C-SEC.1 — Read-Only Security Audit (`docs/SECURITY_AUDIT.md`):**
  - Full tracked files (77) + `git log -p --all` secret scan: **0 leaked secrets**; `.env` and `data/` confirmed gitignored & untracked.
  - Full route, auth, input surface, path-traversal, CORS, CSP/header, and `innerHTML` XSS audit documented as `SEC-01`–`SEC-08` in `docs/SECURITY_AUDIT.md`.
  - `pip-audit` in `.venv`: **0 CVEs** in all web-facing runtime packages (`fastapi 0.165.0`, `starlette 1.10.0`, `uvicorn 0.54.0`, `python-multipart 0.0.34`, `pillow 13.0.0`, `jinja2 3.1.6`); only build tools (`pip 24.3.1`, `setuptools 78.1.0`) flagged (not exposed at HTTP runtime; ML/CUDA packages frozen).
- [x] **C-SEC.2 — Strict Upload, Magic-Byte & Path-Traversal Defense (`scriptify/api/security.py`, `scriptify/api/routes.py`, `scriptify/jobs/manager.py`, `scriptify/execution/local_gpu.py`, `scriptify/execution/local_cpu.py`):**
  - Save uploads under server-generated CSPRNG UUID filename (`upload_<24hex><ext>`) + allowlisted extension (`.jpg`, `.jpeg`, `.png`, `.webp`, `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`), ignoring user-supplied filenames.
  - Validate real file magic bytes (reject HTML/SVG/scripts/executables/mismatched types with HTTP `415`).
  - Preserve streaming `SCRIPTIFY_MAX_UPLOAD_MB` (default `100` MB → HTTP `413`).
  - Validate `job_id` with strict regex + `.resolve().is_relative_to(...)` on all job/result/media path lookups; block `../` traversal (`400`/`404`).
- [x] **C-SEC.3 — Rate Limiting & GPU Queue Cap (`scriptify/api/security.py`, `scriptify/api/routes.py`, `scriptify/jobs/manager.py`):**
  - Thread-safe per-IP sliding-window rate limiter (`CF-Connecting-IP` honored ONLY when direct peer is loopback `127.0.0.1` / `::1`) capping `/api/v1/jobs/submit` (`5/min` → HTTP `429` + `Retry-After`) and status/results polling (`60/min`), with `reset_rate_limiter()` test hook.
  - Enforce max active/queued job cap (`SCRIPTIFY_MAX_QUEUED_JOBS`, default `5` → HTTP `503`), excluding stale pre-boot disk records and refreshing active jobs.
- [x] **C-SEC.4 — XSS Elimination & Strict Input Schema Validation (`scriptify/web/static/js/app.js`, `scriptify/web/templates/index.html`, `scriptify/web/static/css/style.css`, `scriptify/api/security.py`, `scriptify/api/routes.py`):**
  - Eliminated ALL `innerHTML` sinks in `app.js` using safe DOM nodes (`document.createElement` + `textContent` + `.replaceChildren()`), strict `^Q\d+$` QID link validation, and `rel="noopener noreferrer"`.
  - Strictly validate `style`, `backend`, `max_objects` via `JobSubmitOptions` (`extra="forbid"`, Literal allowlists, `1 <= max_objects <= 20`).
- [x] **C-SEC.5 — Optional Access Token Gate, Route Cleanup, CORS, Security Headers & Public Mode (`scriptify/api/app.py`, `scriptify/api/routes.py`, `scriptify/core/config.py`, `start_public.bat`):**
  - Removed public `GET /api/v1/jobs` job listing; hardened `/media/{filename:path}` (disabled in public mode); upgraded `job_id` entropy to `secrets.token_hex(12)` (96-bit).
  - Optional `SCRIPTIFY_ACCESS_TOKEN` (`hmac.compare_digest` on `X-Access-Token` header → HTTP `401`, conditional UI input `#accessTokenInput` only when set).
  - Explicit `SCRIPTIFY_ALLOWED_ORIGINS` CORS (`allow_credentials=False`, never wildcard + credentials).
  - Security headers middleware (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, UI-compatible `Content-Security-Policy`).
  - `SCRIPTIFY_PUBLIC_MODE` (`false` locally, `true` in `start_public.bat`): disables `/docs`, `/redoc`, `/openapi.json`, enforces `debug=False`, and returns generic `{"detail": "Internal server error"}` on unhandled 500s (logging traceback server-side).
- [x] **C-SEC.6 — Web Dependency Patching:** `pip-audit` reported **0 CVEs** in all web-facing runtime packages (`fastapi`, `starlette`, `uvicorn`, `python-multipart`, `pillow`, `jinja2`); zero packages upgraded (ML/CUDA frozen).
- [x] **C-SEC.7 — Automated Security Tests & Full 4-Suite Verification (`tests/integration/test_security_hardening.py`):**
  - Added 10 security integration tests in `tests/integration/test_security_hardening.py` (all 10 passed).
  - Ran full 4-suite `pytest` (`tests/unit/ tests/negative/ tests/integration/ tests/e2e/ -v`): **52 passed, 0 failed** (29 warnings, 160.67 s).
  - Updated `docs/HANDOFF.md` & `docs/SECURITY_AUDIT.md` and committed cleanly (`phase-c-sec: web-layer security hardening, XSS/upload/path-traversal defense, rate limiting, and audit report`).

### Phase C-UI — "Kiln Shelf" 4-Page Minimal Evaluator UI (`scriptify/web/` ONLY — COMPLETE)
- **Strict Scope Lock:** Modified ONLY `scriptify/web/templates/index.html` (with `?v=kiln1` cache-busting on static CSS/JS links), `scriptify/web/static/css/style.css`, `scriptify/web/static/js/app.js`, and `docs/HANDOFF.md`. Zero Python/backend/ML edits.
- [x] **C-UI.1 — Design System & Layout (`scriptify/web/static/css/style.css`):**
  - Bright tactile "Kiln Shelf" stoneware rag-paper palette (`#EFEBE2` canvas with CSS SVG grain, `#F6F3EC` panels, `#E6E1D5` recessed shelf bands, `#14348F` solid ceramic cobalt ink/accents, `#1E222B`/`#555863`/`#767570` body inks, `1px solid #D4CEC0`, `2px` architectural corners, semantic VKOS stamps ONLY, zero gradients/neon/external CDNs).
  - Persistent `224px` left Studio Rail on desktop, compact top bar on mobile; responsive 4-page single-page views.
- [x] **C-UI.2 — 4-Page Evaluator Markup (`scriptify/web/templates/index.html`):**
  - Inline SVG cursive solid-cobalt **Scriptify** wordmark (no tagline/marketing subtitle).
  - 4 views: `01 STUDIO`, `02 PIPELINE`, `03 PREDICTIONS`, `04 VKOS & AUDIT`.
  - Preserved `vkosCard`, conditional `#accessTokenInput` (`{% if access_token_required %}`), canonical style values (`youtube_creator`, `instagram_reel`, `documentary_narration`, `cinematic_overview`), zero inline event handlers, zero inline `<style>`/`<script>`/`style=` attributes.
- [x] **C-UI.3 — XSS-Safe Interactive Controller (`scriptify/web/static/js/app.js`):**
  - Zero `innerHTML`/`outerHTML`/`document.write(`; strict `document.createElement` + `textContent` + `.replaceChildren()`, `/^Q\d+$/i` QID validation, `rel="noopener noreferrer"`; passed `node --check`.
  - Full client-side `URL.createObjectURL` image/video preview (verified independent of `/media/` in `SCRIPTIFY_PUBLIC_MODE=true`), beat-formatted script sheet + `Copy Script` + `Download .txt` + `Formatted / Raw` toggle, live 13-stage progress telemetry cards with vertical tick-mark gauges, `Key Subjects` / `All Boxes` / `Clean View` cobalt wireframe canvas + video keyframe specimen strip + "Hide UNKNOWN background boxes" filter, VKOS `0.00`–`1.00` ruler with `0.50` marker + 13 CORE features matrix + dot-matrix signal map + provenance & collapsible raw JSON with `Copy JSON`.
- [x] **C-UI.4 — Verification & Clean Commit:**
  - Confirmed `git diff --name-only` touches ONLY `scriptify/web/` (`style.css`, `app.js`, `index.html`) and `docs/HANDOFF.md`.
  - Verified zero `innerHTML`, zero inline scripts/handlers/external URLs, CSP-compliant response headers in `SCRIPTIFY_PUBLIC_MODE=true`, full 4-suite `pytest` (**52 passed, 0 failed**, 139.55 s), and committed cleanly (`phase-c-ui: Kiln Shelf 4-page evaluator UI with CSP/XSS compliance`).

### Phase D-0 — Isolated Research Audit & `experiments/` Evaluation Scaffold (COMPLETE)
- **Strict Lock & Scientific Integrity Rules (ZERO VIOLATIONS):**
  - **Production App 100% LOCKED:** Do NOT modify ANY file inside `scriptify/**`, `tests/**`, `start_server.bat`, `start_public.bat`, or `data/models/vkos_baseline_pipeline.joblib`.
  - **Read-Only Archive:** Do NOT modify, move, or delete anything inside `D:\My Drive\Visual2Script\**`.
  - **Sealed `TEST` Split (`1,500` records):** NEVER inspect, sample, train on, or leak sealed `TEST` records; enforce programmatic ID-overlap assertions against `master_manifest.json` in every script.
  - **No Fake/Synthetic Labels & No Paper Writing:** Real human-in-the-loop labels only; factual Markdown audit only.
- [x] **D0.1 — Read-Only Research Data & Artifact Audit (`docs/PHASE_D_AUDIT.md`):**
  - Audited `master_manifest.json` (`10,000` total; `7,000 TRAIN`, `1,500 VALIDATION`, `1,500` sealed `TEST`; UTF-8 BOM), `checkpoint_5254/full_scale_core_features.csv` (`5,254` rows: `4,887` images + `367` videos; `5,253 SUCCESS`, `1 FAILED`; `4,392 TRAIN` + `862 VAL`; `0` sealed `TEST` overlap), `N = 30` human pilot (`21 ENRICH`, `9 SKIP`; `19 TRAIN / 6 VAL / 5 TEST` provenance flagged), and `vkos_baseline_pipeline.joblib` (`5,754 B`, identical SHA-256 `7424eaf2...`, 13 CORE features, `UNCALIBRATED_PILOT_ESTIMATE`).
  - Documented exact factual inventory and numbered `D1`/`D2`/`D3` execution sequence in `docs/PHASE_D_AUDIT.md` (zero paper prose).
- [x] **D0.2 — `.gitignore` Update:** Added `experiments/results/` to `.gitignore`.
- [x] **D0.3 — Build `experiments/label_vkos_cli.py`:** Built interactive human labeling CLI with BOM-safe manifest loading, programmatic `sealed_test_overlap == 0` and `pilot_overlap == 0` assertions, deterministic stratified DEV sampler across modality/dataset/OCR/resolution/visual-verification/description/entity-type, companion `evidence_fusion` + `entity_resolution` + `visual_verification` + `object_track_alignment` read-only display, single-key Windows input (`e`/`s`/`u`/`q`), incremental fsynced JSONL save (`experiments/data/vkos_human_labels_v2.jsonl`), and `--dry-run` mode.
- [x] **D0.4 — Build `experiments/train_eval_vkos.py`:** Built isolated training & evaluation runner (`--pilot-only` + merged mode), programmatic anti-leakage checks (`0` sealed `TEST` overlap on clean DEV cohort, exact 13 CORE feature audit, zero duplicate IDs, production joblib SHA-256 unchanged assertion), in-fold scikit-learn `Pipeline` preprocessing, 5-fold Stratified CV + 80/20 held-out test split across `LogisticRegression`, `RandomForest`, `HistGradientBoosting`, `RuleBaseline_AlwaysEnrich`, and `RuleBaseline_ConfidenceThreshold`, exporting JSON/CSV/Markdown + candidate joblib strictly to `experiments/results/`.
- [x] **D0.5 — Build `experiments/run_ablation_benchmark.py`:** Built read-only live 3-arm ablation harness importing frozen `scriptify` modules (zero edits to `scriptify/`), enforcing sealed `TEST` split ID checks (`0` overlap), comparing Arm A (`always_enrich`), Arm B (`confidence_threshold`), and Arm C (`scriptify_vkos_gate`), logging Wikidata calls saved, abstention rate, latency, peak CUDA VRAM, and exporting JSON/Markdown + blind randomized human-review CSV + decode key strictly to `experiments/results/`.
- [x] **D0.6 — Verification Gate (STOPPED BEFORE COMMITTING):**
  - Ran `experiments/train_eval_vkos.py --pilot-only`: reproduced Step 13C `N = 30` `LogisticRegression` 5-fold CV (`Acc=0.4667, BalAcc=0.4286, F1=0.5789, ROC-AUC=0.5503, Brier=0.2693, CM 3/6/10/11`, 30/30 exact class match) + clean DEV-only `N = 25` (`0` sealed `TEST` overlap: LR `Acc=0.5200, BalAcc=0.4048, F1=0.6667, ROC-AUC=0.4246, Brier=0.2779`; HistGB `ROC-AUC=0.5833, Brier=0.2382`), appended results to `docs/PHASE_D_AUDIT.md`, and confirmed production `data/models/vkos_baseline_pipeline.joblib` SHA-256 unchanged.
  - Ran `experiments/label_vkos_cli.py --dry-run`: verified `170` stratified DEV records across `30` strata (`145` images, `25` videos; `0` sealed `TEST` overlap; `0` pilot ID overlap).
  - Ran `experiments/run_ablation_benchmark.py --media-dir data/uploads --max-samples 5 --dry-run`: verified read-only frozen imports & `0` sealed `TEST` overlap.
  - Verified `git status --short -uall`: ONLY `.gitignore`, `docs/HANDOFF.md`, `docs/PHASE_D_AUDIT.md`, `experiments/label_vkos_cli.py`, `experiments/train_eval_vkos.py`, `experiments/run_ablation_benchmark.py` (`experiments/results/` cleanly gitignored; **ZERO** touches in `scriptify/`, `tests/`, `start_server.bat`, `start_public.bat`, or `D:\My Drive\Visual2Script`).
  - Full 4-suite `pytest` (`unit` + `negative` + `integration` + `e2e`): **52 passed, 0 failed** (29 warnings, 132.15 s).

### Phase D1-UI, Phase D1 & Phase D2 — Visual Labeling UI, `170` DEV Labels & `N = 195` Evaluation (COMPLETE & LOCKED)
- **Strict Safety & Isolation Rules (Verified Zero Violations):**
  - **ZERO Production Changes:** `scriptify/**`, `tests/**`, `start_server.bat`, `start_public.bat`, `.env`, and `data/models/vkos_baseline_pipeline.joblib` (SHA-256 `7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226`) remain 100% untouched.
  - **Read-Only `Visual2Script`:** Never written or modified.
  - **Sealed `TEST` Split (`1,500` records):** `0` overlap verified programmatically across all `170` new human labels and all `N = 195` merged DEV records.
  - **Raw Results Gitignored:** `experiments/results/` remains gitignored (`candidate_vkos_pipeline.joblib` strictly isolated); `experiments/data/vkos_human_labels_v2.jsonl` is tracked in Git.
- [x] **D1-UI — Build & Verify `experiments/label_vkos_ui.py`:**
  - Verified all `170 / 170` stratified DEV samples on disk (`48` iNaturalist, `49` LVIS, `48` Open Images, `24` MSR-VTT, `1` UCF101), local-only `127.0.0.1:8001` FastAPI + vanilla JS split-screen UI (zero `innerHTML`, atomic Undo, pool-restricted media serving, `--self-check` passed).
- [x] **D1 — Human Annotation Complete (`experiments/data/vkos_human_labels_v2.jsonl`):**
  - Verified **`170` unique valid JSONL records** (`147 ENRICH`, `23 SKIP`, `0` ambiguous; `145` images + `25` videos; `49` LVIS, `48` Open Images, `48` iNaturalist, `24` MSR-VTT, `1` UCF101; **`0 / 1,500` sealed `TEST` overlap**).
- [x] **D2 — Verified `N = 195` Clean DEV Evaluation (`docs/PHASE_D_AUDIT.md` §4):**
  - Merged `25` clean DEV pilot + `170` new DEV human labels (`165 ENRICH` / `30 SKIP`, `161 TRAIN` / `34 VALIDATION`, `162` images / `33` videos, `0` sealed `TEST` overlap).
  - 5-fold Stratified CV: `LogisticRegression` & `RandomForest` tied top (`Acc 0.8872`, `BalAcc 0.8515`, `Prec 0.9613`, `Rec 0.9030`, `F1 0.9313 ± 0.016`, `ROC-AUC 0.8480 / 0.8395`, `Brier 0.1117 / 0.1045`, `CM 24/6/16/149`), `HistGradientBoosting` (`ROC-AUC 0.8587`, `PR-AUC 0.9651`, `Brier 0.1046`), outperforming `RuleBaseline_AlwaysEnrich` (`BalAcc 0.5000`, `ROC-AUC 0.5000`) and `RuleBaseline_ConfidenceThreshold` (`BalAcc 0.6515`, `F1 0.5351`).
  - 80/20 Held-Out (`156/39`): `LogisticRegression` & `RandomForest` (`Acc 0.8718`, `BalAcc 0.8561`, `F1 0.9206`, `ROC-AUC 0.8460 / 0.8207`), `HistGradientBoosting` (`ROC-AUC 0.8813`, `PR-AUC 0.9696`, `Brier 0.1009`).
  - Subgroups (`LogisticRegression` OOF): `image_only` (`N=162`, `Acc 0.9506`, `BalAcc 0.7207`, `F1 0.9739`, `TN=5/11 SKIP`), `video_only` (`N=33`, conservative `SKIP` abstention `TN=19, FP=0, ROC-AUC=0.7350` under withheld Step 13B features).
  - Probabilities remain uncalibrated (`RAW_UNSPECIFIED_POSTHOC_CALIBRATION_REQUIRED`); `candidate_vkos_pipeline.joblib` stays strictly isolated inside `experiments/results/`.
### Phase D3 — Live 30-Sample Balanced RTX 3060 Ablation Benchmark (COMPLETE — UNCOMMITTED)
- **Strict Locks (ZERO EXCEPTIONS):**
  - **Production App 100% LOCKED:** Do NOT modify ANY file inside `scriptify/**`, `tests/**`, `start_server.bat`, `start_public.bat`, `.env`, `data/models/**`, or `D:\My Drive\Visual2Script\**`.
  - **Zero Sealed `TEST` Leakage:** Assert `0` overlap with the `1,500` sealed `TEST` IDs in `master_manifest.json`.
  - **Real RTX 3060 Execution Only:** No fake/simulated runs; raw dumps/blind CSV/decode key strictly under gitignored `experiments/results/`.
  - **NO Paper Prose:** Factual audit tables and hardware telemetry only.
- [x] **D3.1 — GPU Check, Balanced 30-Sample Clean DEV Manifest & Minimal Harness Enhancements:**
  - Verified RTX 3060 (`CUDA: True`), stopped competing `uvicorn` server (`PID 32220`/`33516`), freeing VRAM to `10,337 MiB / 12,288 MiB` available.
  - Built deterministic `experiments/data/ablation_dev30_manifest.json` (`seed=42`, `15 ENRICH` + `15 SKIP`; `20` images / `10` videos; `25 TRAIN / 5 VAL`; `9` LVIS, `7` Open Images, `4` iNaturalist, `8` MSR-VTT, `2` UCF101; `0` sealed `TEST` overlap; `30/30` files verified read-only on disk).
  - Updated `experiments/run_ablation_benchmark.py` (isolated; zero touches to `scriptify/`) with `Visual2Script` relative-path resolution, human ground-truth agreement metrics, `p95` latency, peak VRAM MB/GB, fallback/error counters, exact Stage 13 timing wrapper, per-sample CUDA cache cleanup, incremental JSON checkpointing, and fail-fast GPU preflight + per-sample fallback abort guards.
- [x] **D3.2 — 2-Sample Live GPU Smoke Check (`1` image + `1` video):**
  - Passed cleanly on RTX 3060 (`smoke2_*` in `experiments/results/`): `LVIS_000877` (`GT=SKIP`: A=`ENRICH`, B=`ENRICH`, C=`SKIP`, `2.39 GB` alloc) + `UCF_000259` (`GT=ENRICH`: A=`ENRICH`, B=`SKIP`, C=`UNKNOWN` suppressing uncorroborated zero-shot celebrity guesses, `3.00 GB` alloc / `3.09 GB` res, `63.6 s` warm E2E); `0` errors, `0` fallbacks, `100%` `qwen2_5_vl_3b_4bit`.
- [x] **D3.3 — Repair Local SSD `scipy==1.17.1` / `scikit-learn==1.9.1` & Complete Full 30-Sample Live RTX 3060 3-Arm Ablation Run:**
  - Installed ONLY exact pinned `scipy==1.17.1` & `scikit-learn==1.9.1` (`--no-deps --no-cache-dir`) to `C:\scriptify_cache\scipy_sklearn_local` + wired pure-ASCII `.pth` file (`.venv\Lib\site-packages\_local_scipy_sklearn_fix.pth`) without modifying `torch`, `numpy`, `transformers`, or any other package.
  - Verified `pandas 3.0.6`, `scipy 1.17.1`, `sklearn 1.9.1`, `joblib 1.6.0`, `torch 2.11.0+cu128` (`CUDA: True`), and `vkos_baseline_pipeline.joblib` loaded cleanly with SHA-256 `7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226`.
  - Stripped ONLY the 11 fallback-tainted rows (`20–30`) from `experiments/results/ablation_metrics.json`, preserved pristine GPU samples `1–19`, and cleanly resumed samples `20–30` on RTX 3060: **30/30 complete (`5,236.48 s` total wall)**, **`0` fallbacks / `0` errors** (`90/90` `qwen2_5_vl_3b_4bit`), peak VRAM **`3,670.3 MB` (`3.58 GB`) alloc / `3,748.0 MB` (`3.66 GB`) res**, **`66.7%` Wikidata detail calls saved** (`10` vs `30`), **`93.3%` SKIP specificity (`TN=14, FP=1`)** vs `Arm A (TN=0, FP=15)` and `Arm B (TN=11, FP=4)`, blind review CSV exported (`90` rows).
- [x] **D3.4 — Archive Verified Results & Verify Isolation (STOPPED BEFORE COMMITTING):**
  - Appended Section 5 (`Phase D3 Verified Live RTX 3060 Ablation Results`) to `docs/PHASE_D_AUDIT.md`.
  - Final verification gate (joblib SHA-256, `git status`, `git diff`, 52-test `pytest`) executed; awaiting user approval before committing.

## 5. Next Exact Step
Await user review of Phase D3 verified `N = 30` RTX 3060 ablation results before committing isolated Phase D3 files (`docs/HANDOFF.md`, `docs/PHASE_D_AUDIT.md`, `experiments/run_ablation_benchmark.py`, `experiments/data/ablation_dev30_manifest.json`).
