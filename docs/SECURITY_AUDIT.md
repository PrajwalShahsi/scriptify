# Scriptify — Web-Layer Security Audit & Hardening Report (Phase C-SEC)

> **Audit Date:** 2026-11-22  
> **Scope:** Web/API layer (`scriptify/api/`, `scriptify/jobs/`, `scriptify/core/config.py`, `scriptify/web/`, `start_public.bat`), repository secrets & full git history, and `.venv` dependency CVEs.  
> **Frozen ML Boundary:** Commit `15a8606` (13-stage ML/perception/tracking/OCR/OpenCLIP/Wikidata/VKOS/Qwen pipeline) and `D:\My Drive\Visual2Script` (read-only) were NOT modified.

---

## 1. Secrets & Git History Scan
Scanned all **77 tracked files** (`git ls-files`) and the **entire git commit history** (`git log -p --all`) for `AIza`, `ak-`, `as-`, `sk-`, `ghp_`, `hf_`, `GEMINI_API_KEY`, `KAGGLE_KEY` / `KAGGLE_API_TOKEN`, private keys (`BEGIN .* PRIVATE KEY`), and hardcoded passwords.

| Check | Result | Evidence |
|---|---|---|
| Leaked API keys / tokens / private keys in tracked files | **None (0 real secrets)** | Only benign doc placeholder in `docs/final_implementation_report.md:201` (`$env:KAGGLE_KEY = "your_kaggle_api_key"`) and unit-test dummy `"fake-test-key"` |
| Leaked API keys / tokens / private keys in `git log -p --all` | **None (0 real secrets)** | `AIza`: 0, `ghp_`: 0, `ak-`/`as-`/`sk-`: 0, `BEGIN PRIVATE KEY`: 0; `hf_` matches are function/var identifiers (`_find_hf_snapshot`, `hf_hub_roots`) |
| `.env` gitignored & untracked | **PASS** | `git check-ignore -v .env` → `.gitignore:4:.env`; only `.env.example` (blank values) is tracked |
| `data/` gitignored & untracked | **PASS** | `Tracked data/ files: []`; `data/uploads/`, `data/jobs/`, `data/results/`, `data/models/`, `data/cache/`, `data/kaggle_staging/` all ignored in `.gitignore:67-72` |

---

## 2. HTTP Route & Exposure Inventory (Pre-Hardening)

| Method & Path | Handler (`file:line`) | Pre-Hardening Risk | Hardening Action |
|---|---|---|---|
| `GET /` | `routes.py:210` (`index`) | Missing security headers / CSP; renders `index.html` with `app.js` containing `innerHTML` XSS sinks | Add security headers + CSP; replace `innerHTML` sinks in `app.js` with safe DOM nodes; render optional access-token input only when `SCRIPTIFY_ACCESS_TOKEN` is enabled |
| `GET /static/{path}` | `app.py:38` (`StaticFiles`) | Serves static CSS/JS only (`scriptify/web/static/`); safe mount, lacks `X-Content-Type-Options: nosniff` | Covered by global security headers middleware (`nosniff`, CSP) |
| `GET /api/v1/health` | `routes.py:50` (`health_check`) | Low risk; returns backend readiness status | Keep public for health checks (`start_public.bat`); keep rate-limited gently |
| `POST /api/v1/jobs/submit` | `routes.py:68` (`submit_job`) | **HIGH:** Trusts user filename; no extension allowlist; no magic-byte check; no enum/range validation; raw exception text leaked on 500; no per-IP rate limit; no pending-job queue cap; no optional access token gate | Server-generated CSPRNG UUID filename + allowlisted extensions; strict magic-byte validation (`400`/`415`); preserve streaming `SCRIPTIFY_MAX_UPLOAD_MB` (`413`); strict enum/range validation; per-IP rate limit (`5/min` → `429`); max queued jobs cap (`SCRIPTIFY_MAX_QUEUED_JOBS=5` → `503`); optional `SCRIPTIFY_ACCESS_TOKEN` (`401`); generic 500 error |
| `GET /api/v1/jobs/{job_id}/status` | `routes.py:161` (`get_job_status`) | **HIGH:** Unvalidated `job_id` interpolated into disk paths in backend/manager; no rate limit; no optional access token gate | Strict `job_id` regex validation + `.resolve().is_relative_to(...)` path checks; per-IP polling rate limit (`60/min`); optional `SCRIPTIFY_ACCESS_TOKEN` |
| `GET /api/v1/jobs/{job_id}/results` | `routes.py:170` (`get_job_results`) | **HIGH:** Same unvalidated `job_id` path risk + optional access token missing | Same strict `job_id` regex validation + `.resolve().is_relative_to(...)` + rate limit + optional `SCRIPTIFY_ACCESS_TOKEN` |
| `GET /api/v1/jobs` | `routes.py:190` (`list_jobs`) | **HIGH:** Unauthenticated global job listing exposes all users' `job_id`s, statuses, and results (unused by UI and tests) | Remove/disable from public unauthenticated surface (returns `404` / removed from public routes so other users' jobs are never listed) |
| `GET /media/{filename}` | `routes.py:200` (`serve_media`) | **HIGH:** Unauthenticated file read of all files in `data/uploads/` without `.resolve().is_relative_to(...)`, extension allowlist, or XSS protection (an uploaded `.html`/`.svg` would execute JS same-origin); unused by UI (`app.js` uses `URL.createObjectURL`) | Strictly reject path separators, `..`, non-allowlisted extensions (`400`); enforce `.resolve().is_relative_to(upload_dir.resolve())`; require optional `SCRIPTIFY_ACCESS_TOKEN` when configured; disabled in `SCRIPTIFY_PUBLIC_MODE=true` (`404`) |
| `GET /docs`, `/redoc`, `/openapi.json` | `app.py:22-23` | **MEDIUM:** Interactive API docs exposed publicly via Cloudflare Tunnel | Disabled automatically (`None`) when `SCRIPTIFY_PUBLIC_MODE=true` (enabled in `start_public.bat`) |

---

## 3. Detailed Security Findings & Remediation Matrix

| ID | Severity | Location | Finding | Remediation Status |
|---|---|---|---|---|
| **SEC-01** | **CRITICAL** | `scriptify/api/app.py:27-33` | Wildcard CORS `allow_origins=["*"]` combined with `allow_credentials=True` allows any origin to make credentialed cross-origin requests. | **FIXED & VERIFIED:** Replaced with explicit `SCRIPTIFY_ALLOWED_ORIGINS` (default `http://127.0.0.1:8000`, `http://localhost:8000`) and `allow_credentials=False`. |
| **SEC-02** | **HIGH** | `scriptify/web/static/js/app.js:246,267-288,312,322-332` | Four DOM `innerHTML` sinks interpolate untrusted OCR text, detection labels, Wikidata properties/QIDs, and provenance fields directly into HTML — enabling Stored/Reflected XSS. External Wikidata link lacked `rel="noopener noreferrer"` and `^Q\d+$` validation. | **FIXED & VERIFIED:** Eliminated all `innerHTML` usage in `app.js` using `document.createElement` + `textContent` + `.replaceChildren()`, validated QID against `/^Q\d+$/i`, and added `rel="noopener noreferrer"`. |
| **SEC-03** | **HIGH** | `scriptify/api/routes.py:96-145` | Upload handler trusted user-supplied `file.filename` without extension allowlisting or real magic-byte inspection. | **FIXED & VERIFIED:** Stores uploads under CSPRNG `upload_<24hex><ext>` with allowlisted extensions (`.jpg`, `.jpeg`, `.png`, `.webp`, `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`), validates real magic bytes (rejecting HTML/SVG/scripts/executables with `415`), and preserves streaming `SCRIPTIFY_MAX_UPLOAD_MB` (`413`). |
| **SEC-04** | **HIGH** | `scriptify/api/routes.py:161-207`, `scriptify/jobs/manager.py:82,139`, `scriptify/execution/local_gpu.py:85`, `scriptify/execution/local_cpu.py:77` | `job_id` and `filename` path parameters were not regex-validated or verified with `.resolve().is_relative_to(...)`, creating `../` path-traversal risks. | **FIXED & VERIFIED:** Added strict `validate_job_id()` + `safe_resolve_under()` (`.resolve().is_relative_to(...)`) across routes, `JobManager`, `LocalGPUBackend`, and `LocalCPUBackend`; upgraded `job_id` to `secrets.token_hex(12)` (96-bit CSPRNG). |
| **SEC-05** | **HIGH** | `scriptify/api/routes.py:190-193,200-207` | Public `GET /api/v1/jobs` listed all users' jobs globally; `GET /media/{filename}` exposed arbitrary files in `data/uploads/`. | **FIXED & VERIFIED:** Removed public `GET /api/v1/jobs` (`404`); hardened `GET /media/{filename:path}` with strict traversal & allowlist checks and disabled it in `SCRIPTIFY_PUBLIC_MODE=true` (`404`). |
| **SEC-06** | **HIGH** | `scriptify/api/routes.py:68-188`, `scriptify/jobs/manager.py:125` | No per-IP rate limiting and no max pending/active job queue cap. | **FIXED & VERIFIED:** Added thread-safe sliding-window per-IP rate limiter (`5/min` on `/submit` → `429` + `Retry-After`; `60/min` on status/results; `CF-Connecting-IP` honored ONLY from loopback `127.0.0.1`/`::1`) with `reset_rate_limiter()` hook, plus `SCRIPTIFY_MAX_QUEUED_JOBS` (default `5` → `503`). |
| **SEC-07** | **MEDIUM** | `scriptify/api/app.py:16-45`, `scriptify/api/routes.py:144` | Missing security headers/CSP; `/docs`, `/redoc`, `/openapi.json` exposed publicly; raw exception strings leaked in HTTP `500` responses. | **FIXED & VERIFIED:** Added `SecurityHeadersMiddleware` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, UI-compatible `Content-Security-Policy`); added `SCRIPTIFY_PUBLIC_MODE` (`true` in `start_public.bat`) disabling `/docs`/`/redoc`/`/openapi.json`, forcing `debug=False`, and returning generic `{"detail": "Internal server error"}` on unhandled 500s. |
| **SEC-08** | **MEDIUM** | `scriptify/api/routes.py:68-81` | Form fields (`style`, `backend`, `max_objects`) lacked strict allowlist/range validation; no optional access-token gate. | **FIXED & VERIFIED:** Added strict Pydantic `JobSubmitOptions` (`extra="forbid"`, Literal allowlists, `1 <= max_objects <= 20` → `422`) and optional `SCRIPTIFY_ACCESS_TOKEN` gate (`hmac.compare_digest` on `X-Access-Token` → `401`, conditional `#accessTokenInput` UI box). |

---

## 4. Dependency CVE Audit (`pip-audit` in `.venv`)
Ran `.\.venv\Scripts\python.exe -m pip_audit --format json` (read-only; zero packages upgraded):

### Web-Facing Runtime Packages — **0 CVEs Found**
| Package | Installed Version | Known CVEs | Action |
|---|---|---|---|
| `fastapi` | `0.165.0` | **0** | None needed |
| `starlette` | `1.10.0` | **0** | None needed |
| `uvicorn` | `0.54.0` | **0** | None needed |
| `python-multipart` | `0.0.34` | **0** | None needed |
| `pillow` | `13.0.0` | **0** | None needed |
| `jinja2` | `3.1.6` | **0** | None needed |
| `markupsafe` | `3.0.3` | **0** | None needed |
| `pydantic` | `2.14.4` | **0** | None needed |
| `h11` / `httpx` / `urllib3` / `requests` | `0.16.0` / `0.28.1` / `2.8.0` / `2.34.2` | **0** | None needed |

### Non-Web Build Tools Flagged (Not Exposed at HTTP Runtime)
- `pip 24.3.1`: 6 distinct advisories (`CVE-2025-8869`, `CVE-2026-1703`, `CVE-2026-3219`, `CVE-2026-6357`, `CVE-2026-8643`, `CVE-2026-13346`, fixed in `>= 26.2`; packaging CLI only, never invoked by FastAPI).
- `setuptools 78.1.0`: 3 distinct advisories (`CVE-2025-47273`, `CVE-2026-59890`, `GHSA-xmj3-9gf7-h52w`, fixed in `>= 84.1.0`; build tool only, never invoked by FastAPI).
- `torch 2.11.0+cu128` & `torchvision 0.26.0+cu128`: skipped by PyPI audit (CUDA index wheels; explicitly frozen).

**Patching Decision:** Zero web-facing packages have High/Critical CVEs; per Phase C-SEC safety boundaries, no `.venv` packages were upgraded.

---

## 5. Automated Security Verification Results
- **Dedicated Security Suite (`tests/integration/test_security_hardening.py`):** **10/10 passed** covering:
  1. Path traversal attempts (`../../.env`, URL-encoded `%2F`, backslash `%5C`, `.env`) on `/media` and `/api/v1/jobs/{id}/status|results` (`400`/`404`), plus public `GET /api/v1/jobs` blocked (`404`).
  2. Spoofed `.jpg` with `<script>alert(1)</script>`, spoofed `.png` with SVG/XML, `.html` upload, and PE executable (`MZ`) disguised as `.mp4` (`415`).
  3. Server-generated CSPRNG filename (`upload_<24hex>.jpg`) completely ignoring user-supplied `../../evil<script>.jpg`.
  4. Oversized upload (> `SCRIPTIFY_MAX_UPLOAD_MB`) rejected with HTTP `413`.
  5. Per-IP rate limit exceeded on `/api/v1/jobs/submit` → HTTP `429` with `Retry-After`, plus loopback-only `CF-Connecting-IP` trust (`127.0.0.1` honored; remote peer spoof ignored).
  6. Active queue cap (`SCRIPTIFY_MAX_QUEUED_JOBS`) → HTTP `503`; invalid `style`/`backend` enum → HTTP `422`.
  7. Security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Content-Security-Policy`) verified on `/`, `/api/v1/health`, `/static/js/app.js`; non-wildcard CORS verified.
  8. Optional `SCRIPTIFY_ACCESS_TOKEN` gate (`401` on missing/wrong header, `202` on valid token, conditional `#accessTokenInput` rendering in `index.html`).
  9. `SCRIPTIFY_PUBLIC_MODE=true` disables `/docs`, `/redoc`, `/openapi.json`, `/media/*` (`404`) and returns generic `{"detail": "Internal server error"}` with security headers and zero path/traceback leaks on unhandled `500` errors.
  10. Static assertion verifying zero `innerHTML`, `outerHTML`, or `document.write(` occurrences in `scriptify/web/static/js/app.js`.
- **Full 4-Suite Pytest (`tests/unit/ tests/negative/ tests/integration/ tests/e2e/ -v`):** **52 passed, 0 failed** (`160.67 s`, 29 warnings; zero regressions across all unit, negative, integration, and end-to-end tests).
- **Frozen ML Boundary Verified:** Zero files modified under `scriptify/perception/`, `scriptify/tracking/`, `scriptify/candidates/`, `scriptify/knowledge/`, `scriptify/verification/`, `scriptify/vkos/`, `scriptify/generation/`, `scriptify/pipeline/`, `start_server.bat`, or `D:\My Drive\Visual2Script`.
