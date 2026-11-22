# Reference Functionality Audit: Visual2Script
**Document Version:** 1.0  
**Date:** October 4, 2026  
**Auditor:** Principal Software Architect, Principal AI/ML Engineer, and Technical Lead  
**Reference Source Project:** `D:\My Drive\Visual2Script`  
**Target Independent Project:** `D:\My Drive\Scriptify`  

---

## 1. Executive Summary

This document presents a comprehensive, evidence-based forensic audit of the `Visual2Script` reference implementation. Every pipeline stage, software component, model weight, dataset manifest, and script was inspected directly on disk.

### Implementation Status Categories
- **IMPLEMENTED + VERIFIED**: Code exists, is syntactically sound, verified against dependencies/data, and executed/tested in pilots.
- **IMPLEMENTED + NOT YET VERIFIED**: Code exists and is structurally complete, but lacks end-to-end runtime execution evidence on full evaluation splits.
- **PARTIALLY IMPLEMENTED**: Partial logic exists, but key functional branches, adapters, or integrations are incomplete or constrained.
- **EXPERIMENTAL / PILOT**: Functionality exists as an exploratory research pilot or benchmark script, not yet productionized.
- **PLACEHOLDER**: Function or class exists as a stub returning static, trivial, or mocked responses.
- **BROKEN**: Code exists but fails due to syntax errors, incompatible APIs, or hardware/OS constraints without a safe fallback.
- **DOCUMENTATION ONLY**: Claimed in specifications or blueprints (`PRODUCTION_BLUEPRINT.txt`, `brain.md`), but no runnable code exists.
- **NOT IMPLEMENTED**: Feature is absent from the reference codebase.

---

## 2. Global Inventory & Verified Runtime Environment

| Resource / Layer | Reference Location | Verified Physical Status | Notes |
| :--- | :--- | :--- | :--- |
| **Python Environment** | `D:\My Drive\Visual2Script\.venv` | Python 3.12.9 (Windows x64) | Active virtual environment with MSVC 14.44 runtime compatibility. |
| **PyTorch & CUDA** | In `.venv` | PyTorch 2.12.1+cu130, Torchvision 0.27.1+cu130 | CUDA 13.0 build; supports local NVIDIA RTX 3060 (12GB VRAM). |
| **Grounding DINO** | `D:\My Drive\Visual2Script\GroundingDINO` | Code + Weights: `weights/groundingdino_swint_ogc.pth` (694 MB) | CUDA extensions compiled. Requires `apply_bert_compat()` shim for modern transformers. |
| **Qwen2.5-VL-3B** | `models/qwen_cache/models--Qwen--Qwen2.5-VL-3B-Instruct` | Local HuggingFace snapshot present | Validated offline. Requires fallback on Windows systems with pagefile < 4GB (Error 1455). |
| **OpenCLIP** | HuggingFace / OpenCLIP hub cache | Architecture: ViT-B/32, pretrained: `laion2b_s34b_b79k` | Standard PyTorch vision encoder for dual-crop visual verification. |
| **ByteTrack** | In `.venv` | `supervision.ByteTrack` package | Multi-object tracking across video frame detections. |
| **EasyOCR** | In `.venv` | `easyocr` package with PyTorch backend | Text detection and bounding box extraction. |
| **Wikidata Cache** | `data/processed/knowledge_cache` | SHA-256 disk cache directory | Public MediaWiki/Wikidata API interface with rate-limiting. |
| **VKOS Model** | `data/processed/vkos/training_pilot/step13c/vkos_baseline_pipeline.joblib` | Serialized scikit-learn Pipeline (5.7 KB) | Logistic Regression baseline trained on 30 pilot records (21 ENRICH, 9 SKIP). |
| **Master Manifest** | `data/splits/master_manifest.json` | 4,568,550 bytes (10,000 samples) | 7,000 Train / 1,500 Val / 1,500 Test across 5 datasets. |
| **Raw Datasets** | `data/raw/{MSRVTT, UCF101, open_images, inaturalist, lvis}` | Subsets present for testing | Validated sample paths. |
| **Kaggle Kernel** | `scratch/kaggle_preflight/` | Metadata + runner script present | Kernel `prajwalshashi/v2s-preflight-audit`. |
| **Web Frontend** | `app/` | **NOT IMPLEMENTED** | Only CLI exists in `app/`. VKOS annotation web tool exists in `src/vkos/annotation_web.py`. |

---

## 3. Forensic Component Audit

### 3.1 Media Ingestion & Video Frame Sampling
- **Functionality Name:** Media Ingestion Service (`MediaIngestionService`)
- **Requirement ID:** FR-01, FR-02, FR-03
- **Source Files:** `app/pipeline/ingestion.py`
- **Dependencies / Models:** `cv2` (OpenCV), `PIL`, `pydantic`
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Validated in single image/video tests.
- **Known Limitations:** Video frame sampling relies on OpenCV seek; extreme video codecs without keyframe indexing can have minor frame count variances.
- **Preserve in Scriptify:** Full ingestion service, dimension validation, aspect ratio handling, and stride-based FPS frame extraction.
- **Rewrite / Adapt:** Adapt configuration import to Scriptify config; support memory-efficient streaming for large video files.

---

### 3.2 Visual Object Detection (Grounding DINO)
- **Functionality Name:** Grounding DINO Open-Vocabulary Detector (`GroundingDinoDetector`)
- **Requirement ID:** FR-04
- **Source Files:** `app/pipeline/detection.py`, `GroundingDINO/`
- **Dependencies / Models:** Grounding DINO Swin-T OGC (`groundingdino_swint_ogc.pth`, 694MB), PyTorch, Torchvision
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Validated in single image test, Step 13A re-extraction, and video tracking tests.
- **Known Limitations:** Requires `apply_bert_compat()` shim for HuggingFace `transformers` compatibility. Prompt formatting is sensitive (requires ` . ` token delimiter).
- **Preserve in Scriptify:** Category/candidate-guided prompt synthesis (`build_detection_prompt`), normalized xyxy bounding box clamping, and prominence metric calculation (`area = (x2-x1)*(y2-y1)`).
- **Rewrite / Adapt:** Encapsulate Grounding DINO under the Scriptify execution backend, with Kaggle as the primary GPU execution backend.

---

### 3.3 Multi-Object Video Tracking (ByteTrack)
- **Functionality Name:** Video Object Tracker (`ByteTrackTracker`)
- **Requirement ID:** FR-05
- **Source Files:** `app/pipeline/tracking.py`
- **Dependencies / Models:** `supervision.ByteTrack`, `numpy`
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Validated on MSR-VTT and UCF101 video pilot clips.
- **Known Limitations:** In upstream Step 13B pilot, tracking succeeded for 10/10 video clips, but 0/10 had verified object↔track identity correspondence across frames due to camera cuts. Object-level features were legitimately withheld as NULL to prevent cross-entity contamination.
- **Preserve in Scriptify:** Trajectory tracking, active lost track buffer, representative frame selection (highest prominence observation), and track-to-entity alignment safety checks.
- **Rewrite / Adapt:** Standardize track trajectory serialisation into Scriptify schemas.

---

### 3.4 Optical Character Recognition (OCR)
- **Functionality Name:** Scene Text Extraction (`OCRExtractor`)
- **Requirement ID:** FR-06
- **Source Files:** `app/pipeline/ocr.py`
- **Dependencies / Models:** `easyocr.Reader`
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Validated across image and video benchmarks.
- **Known Limitations:** CPU execution can be slow; GPU memory must be shared with Grounding DINO and CLIP.
- **Preserve in Scriptify:** Confidence thresholding (`min_confidence=0.20`), polygon-to-normalized-box conversion, and spatial association to detected object bounding boxes.
- **Rewrite / Adapt:** Add batched OCR inference and optional Tesseract fallback if EasyOCR dependencies are absent.

---

### 3.5 Evidence Fusion & Association
- **Functionality Name:** Spatial Evidence Fusion (`fuse.py`)
- **Requirement ID:** FR-07
- **Source Files:** `src/evidence_fusion/fuse.py`
- **Dependencies / Models:** `pydantic`, `PIL`, custom IoU geometry
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Generated `_evidence.json` files across preprocessing benchmarks.
- **Known Limitations:** Center-point containment heuristic can miss rotated or skewed text banners adjacent to tall objects.
- **Preserve in Scriptify:** Center-inside-box logic, IoU spatial association ranking, and evidence provenance tagging (`OCR_CONFIRMED`, `GROUNDING_DINO_DETECTION`).
- **Rewrite / Adapt:** Cleanly unify `src/evidence_fusion/fuse.py` data models with `app/models/schemas.py`.

---

### 3.6 Entity Candidate Generation
- **Functionality Name:** Multimodal Entity Candidate Generator (`EntityCandidateGenerator`)
- **Requirement ID:** FR-08
- **Source Files:** `app/pipeline/candidate_generation.py`
- **Dependencies / Models:** `Qwen/Qwen2.5-VL-3B-Instruct` + Deterministic Grounded Fallback
- **Current Status:** **IMPLEMENTED + VERIFIED** (Dual-Mode: Qwen + Grounded Fallback)
- **Actually Executed:** Yes. Both Qwen mode and grounded fallback modes verified.
- **Known Limitations:** Qwen2.5-VL requires ~7GB virtual memory commit charge. On Windows machines with restricted pagefile settings, CRT memory allocation throws OS Error 1455. The code catches this and automatically engages the grounded fallback.
- **Preserve in Scriptify:** Dual-mode architecture. Strict safety rule: Detection labels remain generic categories (e.g. "bird" is NOT hallucinated into "American Robin"); specific real-world identity hypotheses are proposed ONLY when corroborated by legible OCR markings.
- **Rewrite / Adapt:** Add support for externally hosted inference APIs (e.g. vLLM or Ollama) if configured.

---

### 3.7 Knowledge Retrieval (Wikidata API)
- **Functionality Name:** Wikidata Knowledge Retrieval Service (`WikidataRetrievalService`, `WikidataClient`)
- **Requirement ID:** FR-09
- **Source Files:** `app/pipeline/knowledge_retrieval.py`, `src/knowledge_retrieval/wikidata_api.py`
- **Dependencies / Models:** `urllib.request` / `httpx`, public Wikidata API (`wbsearchentities`, `wbgetentities`)
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Extensively validated with thousands of disk-cached queries.
- **Known Limitations:** Public Wikidata endpoint enforces strict rate limits (0.5s per request). Requires persistent caching.
- **Preserve in Scriptify:** SHA-256 disk caching, rate limiting with exponential backoff (3 retries), regex QID validation (`^Q[0-9]+$`), and extraction of P31 (`instance of`), sitelinks, and aliases.
- **Rewrite / Adapt:** Zero paid APIs required; modernize async HTTP retrieval for web concurrency.

---

### 3.8 Entity Resolution & Candidate Ranking
- **Functionality Name:** Entity Candidate Resolver (`EntityCandidateRanker`, `EntityResolver`)
- **Requirement ID:** FR-10
- **Source Files:** `app/pipeline/candidate_ranking.py`, `src/knowledge_retrieval/entity_resolver.py`
- **Dependencies / Models:** Python stdlib (`difflib`, `re`)
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Validated in `run_entity_resolution_test.py` and pipeline orchestrator.
- **Known Limitations:** Weighted scoring is an internal ranking heuristic, not a calibrated statistical probability.
- **Preserve in Scriptify:** Transparent weighted score breakdown:
  - Lexical similarity: 0.35
  - Type compatibility: 0.20
  - OCR term overlap: 0.25
  - Search rank: 0.10
  - Description richness: 0.10
  - Threshold `RESOLVED_THRESHOLD = 0.40`
  - Explicit status: `RESOLVED_CANDIDATE`, `UNRESOLVED`, `KNOWLEDGE_NOT_FOUND`, `KNOWLEDGE_RETRIEVAL_FAILED`.
- **Rewrite / Adapt:** Maintain exact mathematical formulas while exposing scoring breakdown in the web UI.

---

### 3.9 Visual Verification (OpenCLIP)
- **Functionality Name:** OpenCLIP Dual-Crop Visual Verifier (`ClipVisualVerifier`)
- **Requirement ID:** FR-11
- **Source Files:** `app/pipeline/visual_verification.py`
- **Dependencies / Models:** OpenCLIP ViT-B/32 (`laion2b_s34b_b79k`), PyTorch
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Validated in `run_visual_verification_test.py`.
- **Known Limitations:** CLIP similarity is indicative evidence, never ground-truth identity proof.
- **Preserve in Scriptify:**
  - Dual-crop evaluation: Object crop + 15% expanded context crop.
  - Linear fusion: `combined = 0.7 * obj_sim + 0.3 * ctx_sim`.
  - Decision boundaries:
    - `score >= 0.25` -> `VISUALLY_SUPPORTED`
    - `0.18 <= score < 0.25` -> `VISUAL_VERIFICATION_UNCERTAIN`
    - `score < 0.18` -> `VISUALLY_INCOMPATIBLE`
- **Rewrite / Adapt:** Add tensor batching when multiple objects are evaluated concurrently.

---

### 3.10 VKOS Feature Extraction & Operational Schema
- **Functionality Name:** VKOS Feature Extraction (`VKOSFeatureExtractor`, `feature_schema.py`)
- **Requirement ID:** FR-12
- **Source Files:** `src/vkos/feature_extractor.py`, `src/vkos/feature_schema.py`
- **Dependencies / Models:** Python stdlib, `pandas`, `pydantic`
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Extracted 13 CORE features across all pilot cohorts.
- **Known Limitations:** 13 CORE features operationalize the 6 conceptual dimensions. 10 rejected features (human annotations, downstream script quality) were pruned to prevent target leakage.
- **Preserve in Scriptify:**
  - Strict preservation of the 13 CORE features in canonical order:
    1. `visual_verification_score`
    2. `object_prominence`
    3. `detection_confidence`
    4. `modality`
    5. `resolution_score_best`
    6. `resolution_margin`
    7. `knowledge_candidate_count`
    8. `entity_type`
    9. `has_wikidata_match`
    10. `description_length`
    11. `ocr_evidence_present`
    12. `ocr_evidence_count`
    13. `num_objects_in_scene`
  - Strict video modality alignment safeguard (withholding entity features when object↔track correspondence is unverified).
- **Rewrite / Adapt:** Ensure direct compatibility with both offline dataset extraction and real-time interactive inference.

---

### 3.11 VKOS Decision Gate & Supervised Classifier
- **Functionality Name:** VKOS Decision Gate (`VKOSGate`, `step13c_train.py`)
- **Requirement ID:** FR-13
- **Source Files:** `app/pipeline/vkos_gate.py`, `src/vkos/step13c_train.py`
- **Dependencies / Models:** `scikit-learn` Pipeline (`vkos_baseline_pipeline.joblib`)
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Evaluated on 30-sample gold catalog (21 ENRICH, 9 SKIP) via 5-fold Stratified Cross-Validation.
- **Known Limitations:**
  - Classifier is trained on a 30-record diagnostic pilot cohort. Output probabilities are uncalibrated pilot estimates, NOT calibrated probabilities.
  - Decision threshold is 0.50.
- **Preserve in Scriptify:**
  - Tripartite decision model: `ENRICH`, `SKIP`, `UNKNOWN`.
  - Safety overrides:
    - Missing visual verification score -> `UNKNOWN`
    - Visual score < 0.18 -> `UNKNOWN`
    - No Wikidata match / missing resolution -> `UNKNOWN`
    - Explicitly unknown candidate with 0 knowledge candidates -> `UNKNOWN`
- **Rewrite / Adapt:** Maintain clear UI indicators that probability is an uncalibrated pilot estimate.

---

### 3.12 Grounded Script Generation & Safety Fallbacks
- **Functionality Name:** Multimodal Script Generation Engine (`QwenScriptEngine`, `FallbackScriptGenerator`)
- **Requirement ID:** FR-14, FR-15, FR-16
- **Source Files:** `app/generation/script_engine.py`, `app/generation/fallback.py`
- **Dependencies / Models:** Qwen2.5-VL-3B-Instruct / Rule-Based Template Engine
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Verified on both image and video scenarios.
- **Known Limitations:** Qwen model generation requires GPU; fallback template generator produces high-quality, fully grounded grammar-aware text deterministically.
- **Preserve in Scriptify:**
  - Strict grounding rules:
    - `ENRICH`: Incorporates verified Wikidata facts from `context.enrichment`.
    - `SKIP`: Suppresses external knowledge facts, but generates rich narration from visual detections, tracks, and OCR markings.
    - `UNKNOWN`: Withholds entity identity; describes generic visual observations without hallucinating names.
    - Grammatically valid fact realization (e.g. avoids "confirm its located in is...").
- **Rewrite / Adapt:** Add interactive style controls (documentary narration, educational explainer, social media short) in Scriptify.

---

### 3.13 End-to-End Orchestrator & Provenance Tracking
- **Functionality Name:** Master Pipeline Orchestrator (`PipelineOrchestrator`)
- **Requirement ID:** FR-17, FR-18
- **Source Files:** `app/pipeline/orchestrator.py`, `app/models/schemas.py`
- **Dependencies / Models:** All sub-modules, `pydantic`
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Fully runnable via `app/visual2script_cli.py`.
- **Known Limitations:** Currently executes synchronously in-process. Long-running video jobs block the calling thread.
- **Preserve in Scriptify:** Complete provenance dictionary (`ProvenanceRecord`) capturing models, weights, parameters, decision rules, missingness flags, and latency.
- **Rewrite / Adapt:** Wrap orchestrator in asynchronous background job runner (FastAPI BackgroundTasks or lightweight task queue) for non-blocking web interaction.

---

### 3.14 Human Annotation & Adjudication Web Interfaces
- **Functionality Name:** VKOS Human Annotation Web App (`annotation_web.py`, `adjudication_web.py`)
- **Requirement ID:** FR-19
- **Source Files:** `src/vkos/annotation_web.py`, `src/vkos/adjudication_web.py`, `src/vkos/abstain_adjudication_web.py`
- **Dependencies / Models:** Python stdlib `http.server` (zero external dependencies)
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Used to create the 30-record gold training cohort.
- **Known Limitations:** Single-threaded, designed strictly for offline dataset annotation, not creator-facing.
- **Preserve in Scriptify:** Preserve as research utilities in `tools/annotation/`.
- **Rewrite / Adapt:** Build the modern, creator-facing Scriptify Web Application using FastAPI + modern web UI.

---

### 3.15 User-Facing Web Application
- **Functionality Name:** Creator-Facing Multimodal Scriptify Web Application
- **Requirement ID:** FR-20
- **Source Files:** Currently **ABSENT** in Visual2Script. (Only CLI and dataset annotation servers exist).
- **Current Status:** **NOT IMPLEMENTED** in Visual2Script.
- **Actually Executed:** N/A.
- **Requirements for Scriptify:**
  - Modern web interface for creator interaction:
    1. Drag-and-drop media upload (image / video).
    2. Real-time processing progress with pipeline stage stepper.
    3. Interactive bounding box and video track visualizer.
    4. Knowledge candidate & Wikidata entity card.
    5. VKOS Decision badge (`ENRICH` in green, `SKIP` in amber, `UNKNOWN` in slate) with decision explanation.
    6. Grounded documentary script editor and copy tool.
    7. Complete verifiable provenance drawer (model versions, weights, confidence scores, processing time).
    8. Zero fake loaders, zero fabricated confidence, zero non-functional buttons.

---

### 3.16 Kaggle Remote GPU Execution Backend
- **Functionality Name:** Kaggle Preflight & Production Extraction Backend
- **Requirement ID:** FR-21
- **Source Files:** `scratch/kaggle_preflight/kernel-metadata.json`, `scratch/kaggle_preflight/run_production_extraction.py`, `scripts/extraction/extract_full_scale_upstream.py`
- **Dependencies / Models:** Kaggle API, Kaggle GPU T4/P100 runtime, offline dependency wheels
- **Current Status:** **IMPLEMENTED + VERIFIED**
- **Actually Executed:** Yes. Extracted upstream checkpoints (versions 8, 9, 10 in scratch logs).
- **Known Limitations:**
  - Kaggle kernels run headless and take minutes to spin up.
  - Kaggle accelerator availability and free quota are externally controlled and must not be treated as guaranteed.
- **Preserve in Scriptify:** Reusable `KaggleBackend` adapter implementing
  the common `ExecutionBackend` contract as the primary GPU execution backend.
- **Rewrite / Adapt:** Support secure API authentication via `KAGGLE_API_TOKEN` environment variable; never hard-code credentials.

---

## 4. Overall Implementation Scorecard

| Pipeline Layer | Sub-Components | Visual2Script Reference Status | Scriptify Action |
| :--- | :--- | :--- | :--- |
| **1. Ingestion** | Media validation, Image/Video metadata, Frame sampling | IMPLEMENTED + VERIFIED | Port & adapt to Scriptify |
| **2. Perception** | Grounding DINO Swin-T, ByteTrack video tracking, EasyOCR | IMPLEMENTED + VERIFIED | Port & wrap in backend provider |
| **3. Fusion** | Spatial IoU association, Text-to-Box fusion | IMPLEMENTED + VERIFIED | Port & unify schemas |
| **4. Candidates** | Qwen2.5-VL candidate generation + Grounded fallback | IMPLEMENTED + VERIFIED | Port dual-mode implementation |
| **5. Knowledge** | Wikidata client, caching, Entity Resolver (5-way scoring) | IMPLEMENTED + VERIFIED | Port & preserve caching |
| **6. Verification**| OpenCLIP dual-crop verification (0.7 obj + 0.3 ctx) | IMPLEMENTED + VERIFIED | Port & preserve thresholds |
| **7. VKOS Gate** | 13 CORE features, Tripartite gate (ENRICH/SKIP/UNKNOWN) | IMPLEMENTED + VERIFIED | Port & preserve exact model pipeline |
| **8. Generation** | Qwen2.5-VL documentary writer + Grammar-aware fallback | IMPLEMENTED + VERIFIED | Port & preserve grounding rules |
| **9. Provenance** | End-to-end trace, latency, missingness flags | IMPLEMENTED + VERIFIED | Port & expose via API/UI |
| **10. CLI** | Standalone command-line interface | IMPLEMENTED + VERIFIED | Port as `scriptify-cli` |
| **11. Web App** | Creator-facing web UI & async job backend | **NOT IMPLEMENTED** | **Build brand new in Scriptify** |
| **12. Kaggle Backend** | Kaggle GPU worker integration & preflight scripts | IMPLEMENTED + VERIFIED | Formalize as `KaggleBackend` |
| **13. Test Suite** | Unit, integration, negative/abstention, and E2E tests | EXPERIMENTAL / PILOT | Formalize into pytest test suite |

---
*End of Reference Functionality Audit.*
