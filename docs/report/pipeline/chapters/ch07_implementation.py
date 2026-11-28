"""Chapter 7: Implementation and Security Hardening for Scriptify Capstone Phase-1 Report."""

CHAPTER_7 = {
    "title": "CHAPTER 7: IMPLEMENTATION AND SECURITY HARDENING",
    "blocks": [
        ("h1", "7.1 Layer-Wise Implementation Details"),
        (
            "p",
            "Scriptify is implemented in Python 3.12.9 and vanilla ES6 JavaScript, adhering strictly to the four "
            "canonical architectural layers introduced in Chapter 5. Within the Presentation Layer "
            "(scriptify/web/templates/index.html, style.css, and app.js), the 'Kiln Shelf' minimal evaluator studio "
            "uses a zero-CDN stoneware-paper (#EFEBE2 / #F6F3EC) and solid ceramic cobalt (#14348F) design system "
            "organized into four single-page views: 01 STUDIO, 02 PIPELINE, 03 PREDICTIONS, and 04 VKOS & AUDIT. "
            "Client-side media previews render instantaneously via URL.createObjectURL so the UI operates seamlessly "
            "even when /media/* routes are disabled under SCRIPTIFY_PUBLIC_MODE=true."
        ),
        (
            "p",
            "Within the Service Layer (scriptify/api/app.py, routes.py, security.py, and scriptify/jobs/manager.py), "
            "FastAPI 0.165.0 serves the REST API and Jinja2 template, applying SecurityHeadersMiddleware, explicit CORS "
            "configuration, streaming 100 MB upload guarding via temporary .part staging files, CSPRNG upload naming "
            "(upload_<24hex><ext>), and asynchronous execution dispatch via JobManager. Within the Business Layer, "
            "scriptify/perception/detection.py integrates real Grounding DINO Swin-T OGC with runtime compatibility "
            "shims for transformers 5.24.0 (BertModel attention mask helpers and BertEmbeddings/BertEncoder cache "
            "arguments), expanded indoor/everyday vocabulary verified at 169 BERT tokens (< 250 limit), and pre-NMS "
            "filtering of whole-frame low-confidence venue overlays (area > 0.70, conf < 0.55 for kitchen, church, "
            "mosque, temple, palace, castle). Entity discovery inside scriptify/candidates/generator.py relies purely "
            "on visual and OCR cues with word-boundary regex guards preventing substring collisions (such as 'dio' "
            "inside 'studio') and zero hardcoded filename shortcuts."
        ),
        (
            "p",
            "In Stage 13 (scriptify/generation/engine.py), ScriptEngine loads Qwen/Qwen2.5-VL-3B-Instruct [6] "
            "offline-first from the local SSD mirror at C:\\scriptify_cache\\qwen_cache (7.01 GB, 24 files) using "
            "bitsandbytes 0.50.2 4-bit NF4 quantization [7] on the 12 GB RTX 3060. At singleton model load time, "
            "collect_non_latin_token_ids() scans all 151,665 byte-BPE vocabulary entries via batch_decode and caches "
            "_BlockNonLatinLogitsProcessor to mask 25,857 CJK and fullwidth token IDs (U+3000–U+303F, U+4E00–U+9FFF, "
            "U+FF00–U+FFEF) to −∞ (-inf), guaranteeing clean English creator output. Post-generation, _clean_vlm_output() "
            "strips any incomplete trailing [Visual Cue: fragment at token cap without truncating mid-script text."
        ),
        ("h1", "7.2 Canonical 13 CORE VKOS Feature Specification"),
        (
            "p",
            "Stage 10 (scriptify/vkos/extractor.py) transforms upstream multimodal perception, entity resolution, and "
            "visual verification outputs into the immutable 13-feature VKOSFeatures contract defined in "
            "scriptify/models/schemas.py. Table 7.1 details each feature, its approved conceptual dimension, data "
            "type, missingness semantics (including Step 13B unverified video alignment withholding), and gating role."
        ),
        (
            "table",
            "Table 7.1: Canonical 13 CORE VKOS Features Mapped Across Six Approved Dimensions",
            ["#", "CORE Feature Key", "Dimension", "Type", "Operational Role & Missingness Semantics"],
            [
                ["1", "mono{detection_confidence}", "Dim 1: Detection & Prominence", "float?", "Grounding DINO top-subject confidence [0, 1]; NULL on unverified video alignment."],
                ["2", "mono{object_prominence}", "Dim 1: Detection & Prominence", "float?", "Normalized bounding-box area fraction [0, 1] gauging foreground focus."],
                ["3", "mono{modality}", "Dim 1: Detection & Prominence", "binary", "Complete scene-level indicator (0 = image, 1 = video); never NULL."],
                ["4", "mono{resolution_score_best}", "Dim 2: Entity Resolution", "float?", "Top candidate composite score R(c_{1}) from Equation (6.2) in [0, 1]."],
                ["5", "mono{entity_type}", "Dim 2: Entity Resolution", "cat?", "Semantic category tag (e.g., species_or_animal, vehicle, generic_category, none)."],
                ["6", "mono{resolution_margin}", "Dim 3: Ambiguity & Breadth", "float?", "Top-2 disambiguation gap ΔR = R(c_{1}) − R(c_{2}); NULL if < 2 hits."],
                ["7", "mono{knowledge_candidate_count}", "Dim 3: Ambiguity & Breadth", "int", "Total Wikidata search candidates returned for the dominant query."],
                ["8", "mono{has_wikidata_match}", "Dim 4: Knowledge Availability", "binary", "1 if a Wikidata QID candidate was resolved/matched, else 0."],
                ["9", "mono{description_length}", "Dim 4: Knowledge Availability", "int", "Character length of selected Wikidata candidate description (informativeness proxy)."],
                ["10", "mono{num_objects_in_scene}", "Dim 5: Rarity & Context", "int", "Total post-NMS objects/tracks detected in scene; complete scene-level feature."],
                ["11", "mono{ocr_evidence_present}", "Dim 5: Rarity & Context", "binary", "1 if filtered non-watermark EasyOCR text tokens exist, else 0."],
                ["12", "mono{ocr_evidence_count}", "Dim 5: Rarity & Context", "int", "Count of filtered OCR tokens corroborating the scene."],
                ["13", "mono{visual_verification_score}", "Dim 6: Visual Uniqueness", "float?", "OpenCLIP ViT-B/32 dual-crop similarity S_{vis} (Eq. 6.1); < 0.18 forces SKIP."],
            ],
            [0.28, 1.88, 1.24, 0.44, 2.16],
        ),
        ("h1", "7.3 Web-Layer Security Hardening and Dependency Audit"),
        (
            "p",
            "Before exposing Scriptify over public Cloudflare Quick Tunnels via start_public.bat, a full web-layer "
            "security audit (docs/SECURITY_AUDIT.md) scanned all 77 tracked repository files and full git commit "
            "history (confirming zero leaked API keys or private keys; .env and data/ strictly gitignored) and "
            "identified eight vulnerabilities (SEC-01 through SEC-08). All eight findings were remediated strictly "
            "within the web/service boundary without modifying any locked ML pipeline module, as summarized in "
            "Table 7.2."
        ),
        (
            "table",
            "Table 7.2: Production Web-Layer Security Hardening Matrix (SEC-01 to SEC-08)",
            ["ID", "Severity", "Vulnerability Identified", "Verified Hardening Control Implemented"],
            [
                ["SEC-01", "Critical", "Wildcard CORS allow_origins=['*'] paired with allow_credentials=True.", "Replaced with explicit SCRIPTIFY_ALLOWED_ORIGINS allowlist and allow_credentials=False."],
                ["SEC-02", "High", "Four innerHTML sinks in app.js interpolating untrusted OCR/Wikidata strings.", "Eliminated all innerHTML/outerHTML/document.write; strict DOM nodes + ^Q\\d+$ QID validation + rel=noopener noreferrer."],
                ["SEC-03", "High", "Upload handler trusted user filename without extension or magic-byte checks.", "CSPRNG upload_<24hex><ext>, allowlisted extensions, magic-byte inspection (HTTP 415), streaming 100 MB guard (HTTP 413)."],
                ["SEC-04", "High", "Unvalidated job_id and filename parameters creating ../ path-traversal risks.", "Strict validate_job_id() regex, safe_resolve_under() (.resolve().is_relative_to), and 96-bit CSPRNG job IDs."],
                ["SEC-05", "High", "Unauthenticated global GET /api/v1/jobs listing and open GET /media/* access.", "Removed public /api/v1/jobs (HTTP 404); hardened /media/* and disabled it when SCRIPTIFY_PUBLIC_MODE=true."],
                ["SEC-06", "High", "No per-IP rate limiting or active GPU job queue cap.", "Thread-safe sliding-window limiter (5/min submit -> 429 + Retry-After; 60/min poll; loopback-only CF-Connecting-IP) + queue cap 5 (503)."],
                ["SEC-07", "Medium", "Missing CSP/security headers, public Swagger docs, and verbose 500 traces.", "SecurityHeadersMiddleware (CSP, DENY, nosniff, Referrer-Policy, Permissions-Policy); SCRIPTIFY_PUBLIC_MODE hides /docs & sanitizes 500s."],
                ["SEC-08", "Medium", "Unvalidated form parameters and missing optional access-token gate.", "Pydantic JobSubmitOptions (extra='forbid', Literal enums, 1<=max_objects<=20 -> 422) + optional hmac.compare_digest X-Access-Token (401)."],
            ],
            [0.55, 0.62, 2.08, 2.75],
        ),
        (
            "p",
            "A read-only pip-audit scan of the canonical .venv confirmed zero known CVEs across all web-facing "
            "runtime dependencies: fastapi 0.165.0, starlette 1.10.0, uvicorn 0.54.0, python-multipart 0.0.34, "
            "pillow 13.0.0, jinja2 3.1.6, markupsafe 3.0.3, pydantic 2.14.4, h11 0.16.0, httpx 0.28.1, urllib3 2.8.0, "
            "and requests 2.34.2. Only non-runtime packaging tools (pip 24.3.1 and setuptools 78.1.0, never invoked "
            "by FastAPI) carried packaging advisories, so zero ML/CUDA packages were perturbed."
        ),
        ("h1", "7.4 Live End-to-End Application and Labeling Studio Walkthrough"),
        (
            "p",
            "To demonstrate authentic production behavior without mocked responses or fallback shortcuts, Figures 7.1 "
            "through 7.5 capture a single live NVIDIA GeForce RTX 3060 execution (job-f46d05f0c698a5) on verified "
            "benchmark specimen LVIS_001578 (000000086357.jpg, depicting a Peregrine Falcon soaring across clouds "
            "above treetops) using YouTube Creator style in auto CUDA mode. Figure 7.1 shows the 01 STUDIO desktop "
            "workspace in READY state (ENGINE: LOCAL RTX) with the specimen thumbnail loaded and YouTube Creator "
            "selected prior to clicking GENERATE SCRIPT."
        ),
        (
            "figure",
            "screenshots/ss_01_studio_desktop.png",
            "Figure 7.1: Desktop Studio Workspace Ready State with Verified Specimen LVIS_001578",
            5.10,
            2.65,
        ),
        (
            "p",
            "After 77.05 s, Figure 7.2 confirms 100% progress across all 13 stages in 02 PIPELINE: 2 boxes, 18 "
            "Wikidata hits, 3 OpenCLIP checks (max 0.27), 13/13 CORE features, ENRICH (0.94), 9 Peregrine Falcon "
            "facts, and 207 words generated by Qwen2.5-VL-3B-Instruct."
        ),
        (
            "figure",
            "screenshots/ss_02_pipeline_stages.png",
            "Figure 7.2: 13-Stage Pipeline Telemetry View After Live RTX 3060 Run (job-f46d05f0c698a5)",
            5.05,
            2.90,
        ),
        (
            "p",
            "Figure 7.3 (03 PREDICTIONS) displays the cobalt wireframe detection canvas above the Verified Knowledge "
            "Shelf showing Peregrine Falcon (ENRICH, Q30535, Falco peregrinus, Least Concern (LC)) alongside "
            "secondary verified bird candidates."
        ),
        (
            "figure",
            "screenshots/ss_03_predictions_vkos.png",
            "Figure 7.3: Predictions Canvas and Verified Knowledge Shelf for Peregrine Falcon (Q30535)",
            5.05,
            3.55,
        ),
        (
            "p",
            "Figure 7.4 (01 STUDIO) shows the Hero Script Paper Sheet (207 WORDS, ~83S, QWEN2.5-VL-3B-INSTRUCT, "
            "0 CJK chars) weaving [Hook (0-3s)], [Visual Cue: ...] beats, Falco peregrinus, and Least Concern (LC) "
            "naturally with Copy Script and Download .txt controls."
        ),
        (
            "figure",
            "screenshots/ss_04_script_output.png",
            "Figure 7.4: Knowledge-Grounded YouTube Creator Script Generated by Qwen2.5-VL-3B-Instruct",
            5.10,
            2.65,
        ),
        (
            "p",
            "Figure 7.5 confirms responsive mobile rendering at 390x844 px with a sticky top bar and verified zero "
            "horizontal overflow (scrollWidth == 390 == innerWidth)."
        ),
        (
            "figure",
            "screenshots/ss_05_mobile_ui.png",
            "Figure 7.5: Responsive Mobile Viewport (390x844 px) Demonstrating Zero Horizontal Overflow",
            1.95,
            3.65,
        ),
        (
            "p",
            "Figure 7.6 shows the isolated Phase D1 Visual Labeling Studio (127.0.0.1:8001) on DEV specimen "
            "INAT_000459 (Anthracothorax prevostii, #71 / 170, Labeled 169 / 170) with [E]/[S]/[U]/[Z] controls, "
            "Wikidata candidates, OpenCLIP verification (sim=0.2973, VISUALLY_SUPPORTED), and 13 CORE VKOS signals."
        ),
        (
            "figure",
            "screenshots/ss_06_labeling_ui.png",
            "Figure 7.6: Local Phase D1 Split-Screen Visual Labeling Studio Displaying INAT_000459",
            5.10,
            2.65,
        ),
    ],
}
