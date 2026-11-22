# Scriptify — Authoritative Engineering & Research Rules

## 1. Frozen Architecture Rules (NO Unnecessary Restructures)
- **Do NOT alter the 13-stage architecture** unless a verified bug strictly requires a surgical fix.
- **Source Reference:** `D:\My Drive\Visual2Script` is strictly READ-ONLY. Never modify files there. Reference shared weights (`groundingdino_swint_ogc.pth`, `models/qwen_cache`, `vkos_baseline_pipeline.joblib`, `master_manifest.json`) via `scriptify/core/config.py`.
- **Preserve Qwen2.5-VL-3B-Instruct (`EXECUTION_MODE=auto|qwen|fallback`):**
  - Keep `Qwen/Qwen2.5-VL-3B-Instruct` as the canonical VLM in `scriptify/generation/engine.py` (matching faculty-approved architecture).
  - Enforce sequential VRAM cleanup (`gc.collect()` + `torch.cuda.empty_cache()` after perception) before loading Qwen.
  - Support 4-bit quantization on 12 GB local GPUs and `float16` on Modal T4 (16 GB Linux) GPUs, always retaining automatic `try/except` fallback to `scriptify/generation/fallback.py` with honest provenance logging.
- **Compute & Deployment Split (Supersedes Kaggle-only rules in older `docs/`):**
  - `LocalGPUBackend` / `LocalCPUBackend`: Local development and testing via `start_server.bat` (`.\.venv\Scripts\python.exe`).
  - **Modal (`modal_deploy.py`, NVIDIA T4 16 GB serverless + persistent `modal.Volume`)**: Target online GPU deployment for 24/7 public web access (0% local PC load). Do NOT use Kaggle for web hosting.
- **Scientific Invariants (`docs/scriptify_extend.md`):**
  - Preserve the exact 13 canonical CORE VKOS features and `UNCALIBRATED_PILOT_ESTIMATE` status.
  - Never equate the 30-record pilot with the 10,000-sample manifest; keep `TEST = 1,500` sealed.
  - `UNKNOWN` ≠ guessed identity; `SKIP` ≠ no script; single bounding box = max 1 entity.
  - Never require filename matching (`download.webp`) to corroborate a visual detection.

## 2. Engineering Discipline
- **Think Before Coding:** Inspect actual disk files before editing; state assumptions clearly.
- **Simplicity First:** No speculative abstractions or unrequested refactors.
- **Surgical Changes:** Touch only files required for the active task; never modify LOCKED files in `docs/HANDOFF.md`.
- **Goal-Driven Verification:** Every edit must pass `.\.venv\Scripts\python.exe -m pytest tests/unit/ tests/negative/ -v`.

## 3. Write-Ahead Handoff Protocol (Quota-Cutoff Protection)
- **Before writing any code**, write the full step-by-step plan and LOCKED files list into `docs/HANDOFF.md`.
- **After every single completed step**, immediately update `docs/HANDOFF.md` (`[x]`, files changed, test status, exact next step) so another model/account can resume mid-refactor with zero context loss.

@[Current Handoff State](docs/HANDOFF.md)
