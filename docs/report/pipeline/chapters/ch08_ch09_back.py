"""Chapters 8, 9, References, and Appendix A for Scriptify Capstone Phase-1 Report."""

CHAPTER_8 = {
    "title": "CHAPTER 8: SOFTWARE TESTING AND EXPERIMENTAL EVALUATION",
    "blocks": [
        ("h1", "8.1 PESU OOSE Software Testing Taxonomy and Suite Structure"),
        (
            "p",
            "In strict alignment with PES University OOSE testing principles, Scriptify distinguishes Verification "
            "(\"building the system right\" against architectural contracts, schema bounds, security controls, and "
            "invariants) from Validation (\"building the right system\" measured via human-labeled DEV supervision "
            "and live RTX 3060 creator script ablation). Structural White-Box Testing inspects internal code branches "
            "across VKOSGate guards, EntityResolver disambiguation penalties, CJK logit masking, and GPU lock "
            "serialization (tests/unit/ and tests/negative/), whereas Black-Box Testing evaluates observable HTTP "
            "API contracts, security boundary rejections, and end-to-end user workflows without inspecting private "
            "internals (tests/integration/ and tests/e2e/). Within this hierarchy, each high-level Test Scenario "
            "decomposes into deterministic, repeatable Test Cases with explicit inputs and verifiable assertions."
        ),
        ("h1", "8.2 Automated Test Scenarios and Test Cases (TC-01 to TC-14)"),
        (
            "p",
            "Scriptify maintains a four-suite pytest regression harness spanning 12 test modules and 52 automated "
            "test cases (unit, negative, integration, and E2E). Table 8.1 documents fourteen representative Test "
            "Cases (TC-01 through TC-14) spanning functional correctness, abstention semantics, security hardening, "
            "and full pipeline integration."
        ),
        (
            "table",
            "Table 8.1: Verification and Validation Test Cases Across Unit, Negative, Integration, and E2E Suites",
            ["ID", "Suite / Method", "Test Scenario & Input", "Expected Behavior & Assertion", "Status"],
            [
                ["TC-01", "Unit (White-Box)", "Schema bounds check on BoundingBox & VKOSFeatures.", "Validates [0,1] coords, x2>=x1, y2>=y1, and 13 CORE keys.", "PASS"],
                ["TC-02", "Unit (White-Box)", "EntityResolver media-work disambiguation on vehicle/species.", "Penalizes video game/film entries by -0.50; ranks physical entity top.", "PASS"],
                ["TC-03", "Unit (White-Box)", "VKOSGate visual incompatibility guard (S_{vis} < 0.18).", "Forces SKIP decision regardless of lexical match; logs UNCALIBRATED status.", "PASS"],
                ["TC-04", "Unit (White-Box)", "CJK non-Latin LogitsProcessor on Qwen2.5-VL vocab.", "Masks CJK/fullwidth token logits to −∞ (-inf) while leaving ASCII untouched.", "PASS"],
                ["TC-05", "Unit (White-Box)", "CandidateGenerator given filename 'ferrari_macaw.jpg' & blank visual.", "Zero filename shortcuts triggered; candidates arise solely from visual/OCR.", "PASS"],
                ["TC-06", "Unit (White-Box)", "Video pipeline with 0 evaluated candidates & indoor UNKNOWN fallback.", "Zero NameError; honest fallback provenance; zero vehicle-biased phrasing.", "PASS"],
                ["TC-07", "Negative (White-Box)", "Generic scene with no specific entity or failed Wikidata lookup.", "Routes cleanly to UNKNOWN/SKIP; still generates coherent visual script.", "PASS"],
                ["TC-08", "Negative (White-Box)", "Unavailable Kaggle backend check.", "Returns graceful EXECUTION_UNAVAILABLE status without unhandled crash.", "PASS"],
                ["TC-09", "Integration (Black-Box)", "Path traversal (../../.env, %2F, %5C) & GET /api/v1/jobs.", "Rejects traversal with HTTP 400/404; public job listing returns 404.", "PASS"],
                ["TC-10", "Integration (Black-Box)", "Spoofed .jpg (<script>), .png (<svg>), .mp4 (MZ PE), and >100 MB upload.", "Rejects spoofed payloads with HTTP 415 and oversized stream with HTTP 413.", "PASS"],
                ["TC-11", "Integration (Black-Box)", "Rapid submissions exceeding 5/min & queue exceeding 5 active jobs.", "Enforces HTTP 429 + Retry-After and HTTP 503 queue cap cleanly.", "PASS"],
                ["TC-12", "Integration (Black-Box)", "Public mode enabled & optional X-Access-Token auth.", "Hides /docs, /redoc, /media/* (404); rejects bad token (401); sanitizes 500s.", "PASS"],
                ["TC-13", "Integration (White-Box)", "Static XSS scan of scriptify/web/static/js/app.js.", "Asserts 0 innerHTML, 0 outerHTML, and 0 document.write( sinks.", "PASS"],
                ["TC-14", "E2E (Black-Box)", "Full FastAPI submit -> poll -> results workflow on real media.", "Completes all 13 stages with Grounding DINO, valid PipelineResult & script.", "PASS"],
            ],
            [0.48, 0.92, 1.85, 2.25, 0.50],
        ),
        (
            "p",
            "Executing the full four-suite pytest harness via .\\.venv\\Scripts\\python.exe -m pytest tests/unit/ "
            "tests/negative/ tests/integration/ tests/e2e/ -v with real Grounding DINO active confirms 52 passed, "
            "0 failed, and 29 third-party deprecation warnings in 95.47 s (Figure 8.1)."
        ),
        (
            "figure",
            "screenshots/ss_07_pytest_52_pass.png",
            "Figure 8.1: Automated Four-Suite Pytest Verification Log (52 Passed, 0 Failed in 95.47 s)",
            5.35,
            2.25,
        ),
        ("h1", "8.3 Phase D1 Human Annotation Cohort and Zero-Leakage Verification"),
        (
            "p",
            "To overcome the severe small-sample variance (N = 30, 6 rows per fold) and pre-seal TEST contamination "
            "(5 TEST IDs) identified in the historical pilot audit, Phase D1 conducted human-in-the-loop visual "
            "annotation across 170 stratified DEV samples via experiments/label_vkos_ui.py, appending verified "
            "records incrementally to experiments/data/vkos_human_labels_v2.jsonl (147 ENRICH, 23 SKIP, 0 ambiguous). "
            "Merging these 170 new DEV labels with the 25 clean DEV pilot records yields an N = 195 zero-leakage "
            "supervision cohort with programmatically asserted zero overlap against the 1,500 sealed TEST records "
            "(Table 8.2)."
        ),
        (
            "table",
            "Table 8.2: Phase D1 Clean DEV Human-Annotated VKOS Supervision Cohort (N = 195)",
            ["Cohort Dimension", "Category / Subset", "Count", "Share / Verification Note"],
            [
                ["Supervision Provenance", "Clean DEV Pilot + New Human DEV Labels", "25 + 170 = 195", "Excludes all 5 pre-seal pilot TEST IDs; 0 ambiguous records."],
                ["Target Class Split", "ENRICH (target = 1) / SKIP (target = 0)", "165 / 30", "84.62% ENRICH vs. 15.38% SKIP (class-weighted training applied)."],
                ["Manifest Splits", "TRAIN / VALIDATION / Sealed TEST", "161 / 34 / 0", "Programmatically verified 0 / 1,500 sealed TEST overlap."],
                ["Modality Breakdown", "Image (modality = 0) / Video (modality = 1)", "162 / 33", "Images: 151 ENRICH, 11 SKIP; Videos: 14 ENRICH, 19 SKIP."],
                ["Dataset Coverage", "LVIS / Open Images / iNaturalist / MSR-VTT / UCF101", "58 / 53 / 51 / 28 / 5", "All five master_manifest.json benchmarks represented cleanly."],
            ],
            [1.24, 1.74, 1.28, 1.74],
        ),
        ("h1", "8.4 Phase D2 Offline Stratified Cross-Validation and Held-Out Benchmark"),
        (
            "p",
            "Using strictly in-fold preprocessing inside experiments/train_eval_vkos.py (random_state = 42), three "
            "learned classifier families—LogisticRegression (class_weight='balanced'), RandomForestClassifier "
            "(n_estimators=200, class_weight='balanced'), and HistGradientBoostingClassifier—were benchmarked against "
            "two deterministic rule baselines: RuleBaseline_AlwaysEnrich and RuleBaseline_ConfidenceThreshold "
            "(has_wikidata_match == 1, resolution_score_best >= 0.50, visual_verification_score >= 0.25). Table 8.3 "
            "reports pooled Out-of-Fold (OOF) 5-fold stratified cross-validation alongside an 80/20 stratified "
            "held-out split (156 train / 39 test). All candidate outputs carry calibration status "
            "RAW_UNSPECIFIED_POSTHOC_CALIBRATION_REQUIRED, and the candidate joblib stays isolated under "
            "experiments/results/ without touching frozen data/models/vkos_baseline_pipeline.joblib."
        ),
        (
            "table",
            "Table 8.3: Phase D2 Offline Model Evaluation on Clean DEV Cohort (N = 195, 5-Fold CV & 80/20 Split)",
            ["Model / Baseline", "Split", "Acc", "BalAcc", "Prec", "Rec", "F1", "ROC-AUC", "PR-AUC", "Brier", "CM (TN/FP/FN/TP)"],
            [
                ["LogisticRegression", "5-Fold CV", "0.8872", "0.8515", "0.9613", "0.9030", "0.9313", "0.8480", "0.9390", "0.1117", "24/6/16/149"],
                ["RandomForest", "5-Fold CV", "0.8872", "0.8515", "0.9613", "0.9030", "0.9313", "0.8395", "0.9283", "0.1045", "24/6/16/149"],
                ["HistGradientBoosting", "5-Fold CV", "0.8615", "0.8091", "0.9481", "0.8848", "0.9154", "0.8587", "0.9651", "0.1046", "22/8/19/146"],
                ["Rule: AlwaysEnrich", "5-Fold CV", "0.8462", "0.5000", "0.8462", "1.0000", "0.9167", "0.5000", "0.8462", "0.1538", "0/30/0/165"],
                ["Rule: ConfThreshold", "5-Fold CV", "0.4564", "0.6515", "0.9683", "0.3697", "0.5351", "0.8566", "0.9570", "0.2482", "28/2/104/61"],
                ["LogisticRegression", "80/20 (39)", "0.8718", "0.8561", "0.9667", "0.8788", "0.9206", "0.8460", "0.9475", "0.1148", "5/1/4/29"],
                ["RandomForest", "80/20 (39)", "0.8718", "0.8561", "0.9667", "0.8788", "0.9206", "0.8207", "0.9261", "0.1022", "5/1/4/29"],
                ["HistGradientBoosting", "80/20 (39)", "0.8462", "0.8409", "0.9655", "0.8485", "0.9032", "0.8813", "0.9696", "0.1009", "5/1/5/28"],
                ["Rule: AlwaysEnrich", "80/20 (39)", "0.8462", "0.5000", "0.8462", "1.0000", "0.9167", "0.5000", "0.8462", "0.1538", "0/6/0/33"],
                ["Rule: ConfThreshold", "80/20 (39)", "0.4872", "0.6970", "1.0000", "0.3939", "0.5652", "0.8485", "0.9589", "0.2724", "6/0/20/13"],
            ],
            [1.06, 0.56, 0.43, 0.45, 0.43, 0.42, 0.43, 0.47, 0.46, 0.43, 0.86],
        ),
        (
            "p",
            "On 5-fold CV, LogisticRegression and RandomForest tie at the top with 0.8872 accuracy, 0.8515 balanced "
            "accuracy, 0.9613 precision, 0.9030 recall, and 0.9313 F1 (±0.016 SD across folds)—surpassing "
            "RuleBaseline_AlwaysEnrich by +0.3515 balanced accuracy (0.8515 vs. 0.5000) and surpassing "
            "RuleBaseline_ConfidenceThreshold by +0.2000 balanced accuracy and +0.3962 F1 (0.9313 vs. 0.5351). "
            "HistGradientBoosting achieves the strongest ranking metrics (0.8587 CV ROC-AUC, 0.9651 CV PR-AUC; "
            "0.8813 held-out ROC-AUC, 0.1009 Brier). Subgroup OOF analysis of LogisticRegression confirms strong "
            "image performance (N = 162: 0.9506 accuracy, 0.7207 balanced accuracy, 0.9739 F1, 0.0755 Brier, "
            "catching 5/11 SKIP samples) while exposing conservative video abstention (N = 33: 19/19 SKIP caught, "
            "FP = 0, ROC-AUC = 0.7350) directly caused by Step 13B entity-feature withholding when object-to-track "
            "alignment is unverified."
        ),
        ("h1", "8.5 Phase D3 Live RTX 3060 Three-Arm End-to-End Ablation Evaluation"),
        (
            "p",
            "Offline tabular accuracy alone cannot verify live multimodal utility. Phase D3 executed a fully live, "
            "balanced 30-sample clean DEV ablation (experiments/data/ablation_dev30_manifest.json: 15 ENRICH and "
            "15 SKIP; 20 images and 10 videos; 25 TRAIN and 5 VALIDATION; 9 LVIS, 7 Open Images, 4 iNaturalist, "
            "8 MSR-VTT, 2 UCF101; 0 sealed TEST overlap) on the local NVIDIA GeForce RTX 3060 (12 GB VRAM). Every "
            "sample shared one upstream Grounding DINO + OpenCLIP + EasyOCR + Wikidata search pass (253 total "
            "upstream search calls) before branching across three arms—Arm A (Always Enrich), Arm B (Fixed "
            "Confidence Threshold: res >= 0.50 and vv >= 0.25), and Arm C (Scriptify Frozen Production VKOS Gate)—"
            "totaling 90 live 4-bit Qwen2.5-VL-3B-Instruct executions in 5,236.48 s wall time with zero fallbacks "
            "and zero errors (Table 8.4)."
        ),
        (
            "table",
            "Table 8.4: Phase D3 Live RTX 3060 Three-Arm Ablation Results (N = 30 Balanced DEV Samples, 90 GPU Runs)",
            ["Ablation Arm", "ENRICH / SKIP / UNK", "Detail Calls (Saved)", "Human Agree / BalAcc (Spec.)", "CM (TN/FP/FN/TP)", "Lat Mean / Med / P95 (s)", "Words", "Peak VRAM Alloc / Res"],
            [
                ["Arm A: Always Enrich", "30 / 0 / 0", "30 (0.0%)", "50.0% / 0.500 (0.0%)", "0/15/0/15", "134.07 / 88.21 / 356.43", "202.1", "3,670.3 MB / 3,748.0 MB"],
                ["Arm B: Conf. Threshold", "11 / 19 / 0", "11 (63.3%)", "60.0% / 0.600 (73.3%)", "11/4/8/7", "118.23 / 62.73 / 347.47", "208.4", "3,670.3 MB / 3,748.0 MB"],
                ["Arm C: Scriptify VKOS Gate", "5 / 6 / 19", "10 (66.7%)", "60.0% / 0.600 (93.3%)", "14/1/11/4", "120.96 / 71.55 / 349.14", "228.3", "3,670.3 MB / 3,748.0 MB"],
            ],
            [1.03, 0.72, 0.70, 0.90, 0.65, 0.90, 0.48, 0.62],
        ),
        (
            "p",
            "Table 8.4 confirms three live outcomes: Arm C reduces Wikidata detail lookups by 66.7% (10 vs. 30; "
            "zero calls across all 25 SKIP/UNKNOWN specimens), achieves 93.3% SKIP specificity (TN = 14, FP = 1) "
            "and 80.0% ENRICH precision (4/5) while cleanly separating 19 UNKNOWN scenes, and sustains 90/90 live "
            "4-bit Qwen2.5-VL runs with zero fallbacks (20 images: 3,670.3 MB / 3.58 GB alloc, 69.60 s median Arm C "
            "latency; 10 videos: 3,109.2 MB / 3.04 GB alloc, 80.90 s median)."
        ),
        ("h1", "8.6 Critical Analysis and Scientific Limitations"),
        (
            "p",
            "Four limitations are explicitly documented: (1) frozen pilot weights yield conservative live recall "
            "(4/15 = 26.7%, FN = 11) and both pilot (UNCALIBRATED_PILOT_ESTIMATE) and Phase D2 candidate probabilities "
            "(RAW_UNSPECIFIED_POSTHOC_CALIBRATION_REQUIRED) require post-hoc calibration; (2) the N = 195 DEV cohort "
            "is imbalanced (84.62% ENRICH / 15.38% SKIP) with zero upstream image OCR variation; (3) Step 13B "
            "withholds all 11 entity-specific features on unverified video tracks, forcing conservative video "
            "abstention; and (4) the 1,500-sample TEST split remains sealed and the 90-row blind script review CSV "
            "awaits Phase-2 human grading."
        ),
    ],
}

CHAPTER_9 = {
    "title": "CHAPTER 9: CONCLUSION AND FUTURE WORK (PHASE-2 ROADMAP)",
    "blocks": [
        ("h1", "9.1 Summary of Phase-1 Achievements"),
        (
            "p",
            "Phase-1 delivered Scriptify, a canonical four-layer (Presentation, Service, Business, Data) multimodal "
            "grounding platform integrating a frozen 13-stage pipeline across Grounding DINO, ByteTrack, EasyOCR, "
            "Wikidata, OpenCLIP ViT-B/32, VKOS gating, and 4-bit NF4 Qwen2.5-VL-3B-Instruct within 3.58 GB peak "
            "allocated RTX 3060 VRAM. All Phase-1 engineering and scientific targets were verified directly on disk: "
            "remediation of SEC-01 through SEC-08 with zero web-runtime CVEs and a zero-innerHTML Kiln Shelf UI; "
            "52/52 automated tests passing in 95.47 s; zero-leakage DEV supervision expanded to N = 195 lifting "
            "5-fold CV balanced accuracy to 0.8515 (vs. 0.5000 Always-Enrich); and a live 30-sample, 3-arm RTX 3060 "
            "ablation (90 GPU runs, zero fallbacks) cutting Wikidata detail lookups by 66.7% and raising SKIP "
            "specificity to 93.3% while keeping the 1,500-sample TEST split and frozen pilot artifact untouched."
        ),
        ("h1", "9.2 Phase-2 Experimental and Engineering Roadmap"),
        (
            "p",
            "Phase-2 will execute five focused milestones on top of the frozen Phase-1 baseline: (1) complete blind "
            "human grading of all 90 randomized scripts in ablation_blind_review.csv for factual precision and "
            "unsupported claim rate prior to decoding Arm_1–Arm_3; (2) expand minority SKIP and OCR-rich DEV samples "
            "and apply out-of-fold Platt or isotonic probability calibration to improve ENRICH recall while "
            "preserving 93.3% SKIP specificity; (3) implement verified multi-frame object-to-track entity linking "
            "to close the Step 13B video feature withholding gap; (4) unseal the 1,500-sample TEST split once after "
            "freezing the calibrated Phase-2 gate for final unbiased generalization evaluation; and (5) deploy the "
            "portable Linux float16 container on Modal NVIDIA T4 (16 GB) for 24/7 serverless availability."
        ),
    ],
}

APPENDIX_A = {
    "title": "APPENDIX A: REPRODUCIBILITY, REST API CONTRACT & FROZEN ARTIFACT INVENTORY",
    "blocks": [
        ("h1", "A.1 REST API Endpoint Contract"),
        (
            "p",
            "Table A.1 documents the hardened HTTP REST endpoints exposed by the Scriptify Service Layer "
            "(scriptify/api/routes.py and app.py), including authentication, rate limits, and public-mode policies."
        ),
        (
            "table",
            "Table A.1: Scriptify Hardened REST API Endpoint Specification",
            ["Method & Route", "Auth & Rate Limit", "Request / Validation Rules", "Success & Error Responses"],
            [
                ["mono{GET /}", "Public; CSP headers", "Serves Kiln Shelf 4-view Jinja2 studio template.", "200 HTML; conditional #accessTokenInput if token enabled."],
                ["mono{GET /api/v1/health}", "Public; light limit", "Probes backend readiness (RTX 3060 / CPU).", "200 JSON (status, backend, backend_available)."],
                ["mono{POST /api/v1/jobs/submit}", "Optional X-Access-Token; 5/min/IP", "Multipart file (≤100 MB, magic-byte checked) + JobSubmitOptions.", "202 Accepted (job_id); 401 / 413 / 415 / 422 / 429 / 503."],
                ["mono{GET}\nmono{/api/v1/jobs/{job_id}/status}", "Optional X-Access-Token; 60/min/IP", "Strict regex ^job-[0-9a-f]{12,32}$ path check.", "200 JobStatusResponse (stage, progress_pct); 400 / 401 / 404."],
                ["mono{GET}\nmono{/api/v1/jobs/{job_id}/results}", "Optional X-Access-Token; 60/min/IP", "Strict job_id check; requires status == COMPLETED.", "200 PipelineResult JSON; 400 / 401 / 404."],
                ["mono{GET /media/{filename}}", "Token; disabled in Public Mode", "Allowlisted ext + .resolve().is_relative_to(upload_dir).", "200 media locally; 404 when\nmono{SCRIPTIFY_PUBLIC_MODE=true}."],
                ["mono{GET /api/v1/jobs}", "Removed", "Global listing removed in Phase C-SEC (SEC-05).", "404 Not Found unconditionally."],
            ],
            [2.18, 0.80, 1.02, 2.00],
        ),
        ("h1", "A.2 Frozen Artifacts, Cryptographic Hashes, and Reproducibility Commands"),
        (
            "p",
            "Table A.2 records exact disk paths, sizes, and SHA-256 checksums for frozen production and research "
            "artifacts verified throughout Phase-1, followed by canonical reproduction commands."
        ),
        (
            "table",
            "Table A.2: Frozen Production and Research Artifact Cryptographic Inventory",
            ["Artifact", "Canonical Path", "Size / Count", "Verified SHA-256 / Integrity Invariant"],
            [
                ["Frozen Pilot Gate", "data/models/vkos_baseline_pipeline.joblib", "5,754 B", "7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226 (LOCKED)"],
                ["Master Manifest", "Visual2Script/data/splits/master_manifest.json", "4,568,550 B (10K)", "46bc5607215803a19886d1ac846c7ec5a9f8ed9cdfaa19ef1df68d276a5a6a6a (READ-ONLY)"],
                ["DEV Checkpoint CSV", "Visual2Script/.../full_scale_core_features.csv", "462,951 B (5,254)", "8ce8311eb1fe8705b4cd1f6f3a18cd81720160a6f3c938c8ae85929763ace877 (0 TEST)"],
                ["Phase D1 Labels", "experiments/data/vkos_human_labels_v2.jsonl", "170 records", "147 ENRICH / 23 SKIP; 0 sealed TEST overlap; tracked in Git."],
                ["Ablation Manifest", "experiments/data/ablation_dev30_manifest.json", "30 balanced", "15 ENRICH / 15 SKIP; 20 img / 10 vid; 0 sealed TEST overlap."],
                ["Local SSD Qwen Cache", "C:\\scriptify_cache\\qwen_cache", "7.01 GB (24 files)", "100% byte match with read-only Visual2Script Qwen2.5-VL-3B-Instruct."],
            ],
            [1.15, 1.95, 0.90, 2.00],
        ),
        (
            "algorithm",
            "Canonical Verification and Reproduction Commands (PowerShell, Project Root)",
            [
                "# 1. Run full 4-suite automated regression harness (52 passed, 0 failed):",
                ".\\.venv\\Scripts\\python.exe -m pytest tests/unit/ tests/negative/ tests/integration/ tests/e2e/ -v",
                "",
                "# 2. Launch local development studio (http://127.0.0.1:8000) or public Cloudflare tunnel:",
                ".\\start_server.bat          # Local RTX 3060 development server",
                ".\\start_public.bat          # Hardened SCRIPTIFY_PUBLIC_MODE=true + Cloudflare Quick Tunnel",
                "",
                "# 3. Reproduce Phase D2 offline evaluation (N = 195 clean DEV, 0 sealed TEST overlap):",
                ".\\.venv\\Scripts\\python.exe experiments/train_eval_vkos.py",
                "",
                "# 4. Recompile this PESU Capstone Phase-1 Report cleanly from modular pipeline sources:",
                ".\\.venv\\Scripts\\python.exe docs/report/build_report.py"
            ],
        ),
    ],
}
