"""Chapters 4 and 5 content modules for Scriptify Capstone Phase-1 Report."""

CHAPTER_4 = {
    "title": "CHAPTER 4: SOFTWARE REQUIREMENTS SPECIFICATION (SRS)",
    "blocks": [
        ("h1", "4.1 System Users and Operational Roles"),
        (
            "p",
            "Per PESU OOSE design principles, Scriptify serves two human actors and one external service: the Content "
            "Creator uploads images or videos, selects a narration style (YouTube Creator, Instagram Reel, "
            "Documentary Narration, or Cinematic Overview), tracks 13-stage execution, and exports scripts; the "
            "Research Evaluator inspects detections, OpenCLIP scores, the 13 CORE VKOS features, and raw provenance "
            "JSON, and annotates DEV specimens in the local Visual Labeling Studio; and the Wikidata Knowledge "
            "Service supplies candidate search and QID-verified claims over cached HTTPS."
        ),
        ("h1", "4.2 Functional Requirements"),
        (
            "p",
            "Functional requirements define the observable behaviors that the software must deliver across media "
            "ingestion, multimodal perception, selective knowledge gating, script generation, and auditability. "
            "Table 4.1 enumerates the twelve ranked functional requirements (FR-01 through FR-12) implemented and "
            "verified in Scriptify Phase-1."
        ),
        (
            "table",
            "Table 4.1: Ranked Functional Requirements Specification (FR-01 to FR-12)",
            ["ID", "Priority", "Requirement Title", "Detailed Functional Specification"],
            [
                ["FR-01", "Critical", "Multi-Modal Media Upload", "Accept allowlisted images (.jpg, .jpeg, .png, .webp) and videos (.mp4, .mov, .avi, .mkv, .webm) up to 100 MB with streaming size and magic-byte validation."],
                ["FR-02", "Critical", "Asynchronous Job Dispatch", "Assign a 96-bit CSPRNG job identifier (job-<24hex>), persist initial job state, and execute pipeline inference asynchronously via ExecutionBackend."],
                ["FR-03", "Critical", "Open-Vocabulary Detection", "Detect foreground objects across outdoor and indoor environments via Grounding DINO Swin-T with pre-NMS low-confidence venue suppression."],
                ["FR-04", "High", "Video Tracking & Sampling", "Extract up to six chronological keyframes for panning videos and perform ByteTrack multi-object association where applicable."],
                ["FR-05", "High", "Scene OCR & Filtering", "Extract visible scene text via EasyOCR while filtering social-media watermarks and URLs via is_watermark_or_url()."],
                ["FR-06", "Critical", "Candidate Resolution", "Generate entity candidates purely from visual and OCR cues (zero filename shortcuts), query Wikidata, and rank candidates via 5-component resolution scoring."],
                ["FR-07", "Critical", "Dual-Crop Visual Verification", "Compute OpenCLIP ViT-B/32 cosine similarity on tight object and 15%-expanded context crops (0.7 obj + 0.3 ctx) to assign support status."],
                ["FR-08", "Critical", "13-Feature VKOS Gating", "Extract the 13 canonical CORE VKOS features and produce a tripartite decision (ENRICH, SKIP, UNKNOWN) using threshold τ = 0.50 and incompatibility guard S_{vis} < 0.18."],
                ["FR-09", "Critical", "Selective Claim Retrieval", "Invoke Wikidata get_entity_details() exclusively when decision == ENRICH; strictly withhold external claims on SKIP and UNKNOWN."],
                ["FR-10", "Critical", "Grounded Script Synthesis", "Generate style-aligned scripts via 4-bit NF4 Qwen2.5-VL-3B-Instruct with CJK logit masking and automatic deterministic fallback (GroundedScriptFallback)."],
                ["FR-11", "High", "Interactive Evaluator UI", "Expose four views (01 STUDIO, 02 PIPELINE, 03 PREDICTIONS, 04 VKOS & AUDIT) with live telemetry, canvas wireframes, copy/download controls, and mobile responsiveness."],
                ["FR-12", "Medium", "Isolated Labeling Studio", "Provide a loopback-only (127.0.0.1:8001) split-screen DEV labeling UI with atomic Undo and programmatic zero-overlap enforcement against the 1,500 sealed TEST IDs."],
            ],
            [0.52, 0.65, 1.38, 3.45],
        ),
        ("h1", "4.3 Non-Functional Requirements (FURPS Framework)"),
        (
            "p",
            "Following PES University OOSE FURPS taxonomy, Scriptify enforces five measurable quality attributes: "
            "Functionality guarantees honest ProvenanceRecord logging (including vlm_fallback_reason inside "
            "missingness_flags), strict ^Q\\d+$ external link validation with rel=\"noopener noreferrer\", and zero "
            "innerHTML XSS sinks. Usability delivers a zero-CDN Kiln Shelf interface across desktop (1440x900 px) "
            "and mobile (390x844 px, scrollWidth <= innerWidth) viewports with instant URL.createObjectURL previews, "
            "Copy Script, and Download .txt actions."
        ),
        (
            "p",
            "Reliability serializes concurrent single-GPU runs through _GPU_EXECUTION_LOCK, degrades Wikidata "
            "outages safely to UNKNOWN, and falls back seamlessly to GroundedScriptFallback on VLM exceptions. "
            "Performance bounds peak RTX 3060 allocated VRAM to 3,670.3 MB (3.58 GB) and reserved VRAM to 3,748.0 MB "
            "(3.66 GB) via sequential VRAM handoff and local SSD Qwen caching (C:\\scriptify_cache\\qwen_cache, "
            "7.01 GB), delivering warm image runs in ~70–80 s while cutting Wikidata detail calls by 66.7%. "
            "Supportability centralizes all paths and execution modes in scriptify/core/config.py via environment "
            "overrides supporting Windows RTX workstations and Linux GPU containers."
        ),
        ("h1", "4.4 Security and Privacy Requirements"),
        (
            "p",
            "Public exposure via Cloudflare Quick Tunnels (start_public.bat) enforces defense-in-depth: CSPRNG upload "
            "filenames ignoring user input; allowlisted extensions plus magic-byte validation rejecting HTML, SVG, "
            "XML, PDF, ZIP, ELF, and PE executables (HTTP 415); streaming 100 MB caps (HTTP 413); strict job_id regex "
            "(^job-[0-9a-f]{12,32}$) and .resolve().is_relative_to() path containment; per-IP sliding-window rate "
            "limits (5/min submit -> HTTP 429; 60/min poll; loopback-only CF-Connecting-IP); bounded queue capacity "
            "(SCRIPTIFY_MAX_QUEUED_JOBS=5 -> HTTP 503); explicit non-wildcard CORS (allow_credentials=False); CSP, "
            "X-Frame-Options: DENY, and nosniff headers; optional constant-time X-Access-Token authentication "
            "(hmac.compare_digest); and SCRIPTIFY_PUBLIC_MODE disabling /docs, /redoc, /openapi.json, and /media/*."
        ),
        ("h1", "4.5 Hardware and Software Requirements"),
        (
            "p",
            "Table 4.2 documents the verified local workstation hardware and exact pinned software stack observed "
            "in the canonical .venv runtime environment."
        ),
        (
            "table",
            "Table 4.2: Hardware, Runtime, and Software Stack Specification",
            ["Category", "Component", "Verified Specification / Pinned Version"],
            [
                ["Hardware (GPU)", "Local Compute Accelerator", "NVIDIA GeForce RTX 3060 (12.0 GB VRAM, CUDA 12.8 runtime)"],
                ["Hardware (Storage)", "Local Model SSD Cache", "C:\\scriptify_cache\\qwen_cache (24 files, 7.01 GB / 7,522,024,452 B)"],
                ["Operating System", "Development & Live Host", "Microsoft Windows 11 (x64), PowerShell, Local Loopback / Cloudflare Tunnel"],
                ["Core Runtime", "Python & Deep Learning", "Python 3.12.9, PyTorch 2.11.0+cu128, TorchVision 0.26.0+cu128"],
                ["VLM & Quantization", "Transformers & NF4", "transformers 5.24.0, accelerate 1.16.0, bitsandbytes 0.50.2 (Qwen2.5-VL-3B-Instruct)"],
                ["Perception & OCR", "Vision & Tracking Stack", "Grounding DINO Swin-T OGC, open_clip_torch 4.2.2 (ViT-B/32), easyocr 1.7.2, supervision 0.32.0"],
                ["ML & Classical Gate", "VKOS Pipeline Runtime", "scikit-learn 1.9.1, scipy 1.17.1, pandas 3.0.6, joblib 1.6.0"],
                ["Web & API Stack", "Service & Presentation", "FastAPI 0.165.0, Starlette 1.10.0, Uvicorn 0.54.0, Pydantic 2.14.4, Jinja2 3.1.6, Pillow 13.0.0"],
                ["Testing & Audit", "QA & Security Tools", "pytest 9.2.0 (52 automated tests), pip-audit (0 web-runtime CVEs)"],
            ],
            [1.25, 1.55, 3.20],
        ),
        ("h1", "4.6 Design and Scientific Constraints"),
        (
            "p",
            "Five strict constraints govern Phase-1: (1) all frozen modules under scriptify/ remain locked to preserve "
            "experimental comparability; (2) D:\\My Drive\\Visual2Script is strictly read-only; (3) the 1,500-sample "
            "TEST split in master_manifest.json stays permanently sealed via zero-overlap assertions; (4) frozen "
            "data/models/vkos_baseline_pipeline.joblib keeps UNCALIBRATED_PILOT_ESTIMATE provenance while Phase D2 "
            "candidates stay isolated in experiments/results/; and (5) filename-based entity shortcuts are forbidden."
        ),
    ],
}

CHAPTER_5 = {
    "title": "CHAPTER 5: SYSTEM ARCHITECTURE AND HIGH-LEVEL DESIGN",
    "blocks": [
        ("h1", "5.1 Architectural Style and Canonical Four-Layer Decomposition"),
        (
            "p",
            "Scriptify combines Layered Architecture, Client-Server separation, and an internal Pipe-and-Filter "
            "multimodal workflow across four canonical layers—Presentation Layer, Service Layer, Business Layer, and "
            "Data Layer—decoupling browser UI and web security from GPU inference and storage while allowing "
            "interchangeable ExecutionBackend workers (LocalGPUBackend, LocalCPUBackend, or cloud GPU containers)."
        ),
        (
            "figure",
            "diagrams/fig_5_1_architecture.png",
            "Figure 5.1: Scriptify Canonical Four-Layer System Architecture",
            5.35,
            3.00,
        ),
        ("h1", "5.2 System Context and External Entity Data Flows"),
        (
            "p",
            "Figure 5.2 models the Level-0 Context Data Flow Diagram (0.0 Scriptify System) bounded by Content "
            "Creator, Research Evaluator, Wikidata Knowledge Service, and Local Model & Job Store. Creators submit "
            "media and narration styles to receive grounded scripts; Evaluators audit detections, VKOS decisions, "
            "and provenance; Wikidata returns candidates and verified claims; and Local Model & Job Store supplies "
            "checkpoints while persisting job and result JSON records."
        ),
        (
            "figure",
            "diagrams/fig_5_2_context_block.png",
            "Figure 5.2: Level-0 Context Data Flow Diagram (0.0 Scriptify System)",
            5.25,
            2.15,
        ),
        ("h1", "5.3 Layer-by-Layer Responsibilities and Interface Contracts"),
        (
            "p",
            "Presentation Layer (scriptify/web/): Jinja2 HTML, stoneware-cobalt CSS, and zero-innerHTML vanilla JS "
            "deliver 01 STUDIO, 02 PIPELINE, 03 PREDICTIONS, and 04 VKOS & AUDIT with 1,500 ms status polling. "
            "Service Layer (scriptify/api/, jobs/): FastAPI exposes REST endpoints, enforces CORS, CSP, rate limits, "
            "magic-byte validation, JobSubmitOptions, and optional token auth, and dispatches jobs via JobManager "
            "(HTTP 202). Business Layer (scriptify/pipeline/ through scriptify/generation/): PipelineRunner executes all 13 stages "
            "behind ExecutionBackend across perception, resolution/verification, VKOS gating, and script generation. "
            "Data Layer (data/, C:\\scriptify_cache\\qwen_cache, Wikidata): Persists job/result JSON, isolates "
            "CSPRNG uploads, serves Grounding DINO, frozen VKOS, and 7.01 GB SSD Qwen weights, and caches Wikidata."
        ),
        ("h1", "5.4 Sequential VRAM Handoff and GPU Concurrency Engineering"),
        (
            "p",
            "Co-loading Grounding DINO, OpenCLIP, EasyOCR, and Qwen2.5-VL-3B-Instruct simultaneously on a 12 GB RTX "
            "3060 risks OOM and WinError 1455. Scriptify serializes runs via _GPU_EXECUTION_LOCK and executes "
            "two-phase VRAM handoff: after Stages 1–9, release_vram() offloads perception tensors to CPU followed by "
            "gc.collect() and torch.cuda.empty_cache(), before loading 4-bit NF4 Qwen2.5-VL [7] from local SSD as a "
            "cached singleton (~0.004 s warm reuse), holding peak VRAM across 90 live ablation runs to 3,670.3 MB "
            "(3.58 GB) allocated and 3,748.0 MB (3.66 GB) reserved with zero fallbacks."
        ),
    ],
}
