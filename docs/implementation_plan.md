# Scriptify: System Architecture & Phased Implementation Plan
**Document Version:** 1.0  
**Date:** October 4, 2026  
**Role:** Principal Software Architect, Principal AI/ML Engineer, and Technical Lead  
**Source Reference Implementation:** `D:\My Drive\Visual2Script` (Read-Only)  
**Target Independent Project:** `D:\My Drive\Scriptify` (New Independent Build)  

---

## 1. Executive Summary & Problem Formulation

### 1.1 Purpose
**Scriptify** is a production-quality multimodal creator-assistance system that transforms raw image or video inputs into grounded, factual, and compelling documentary narration scripts.

Unlike generic captioning models or unconstrained VLM chatbots that hallucinate entity names and facts, Scriptify preserves the core academic research contribution of **Visual2Script**:
1. **Perception**: Grounding DINO detection, ByteTrack video tracking, and EasyOCR scene text extraction.
2. **Evidence Fusion**: Rigorous geometric and spatial association of textual and visual evidence.
3. **Open-World Candidate Generation**: Multimodal proposal of candidate real-world identities or generic categories.
4. **Knowledge Retrieval & Resolution**: Deterministic Wikidata API integration with transparent lexical, taxonomic, and OCR scoring.
5. **Visual Verification**: OpenCLIP ViT-B/32 dual-crop compatibility checking (object + expanded scene context).
6. **Selective Knowledge Enrichment**: The **Visual Knowledge Opportunity Score (VKOS)** decision gate:
   - **`ENRICH`**: Verified real-world entity where external encyclopedic facts materially enhance narration.
   - **`SKIP`**: Entity is generic or external facts add zero utility; script narration continues using grounded visual context only.
   - **`UNKNOWN`**: Visual verification failed or identity is unverified; script generation continues with generic visual descriptions, strictly withholding unverified names.
7. **Production Web Application**: A responsive, creator-facing web interface backed by an asynchronous job execution engine using Kaggle as the primary GPU execution backend. The user's local GPU is not required and must not be used for normal Scriptify inference. Local CPU execution may be used only for lightweight non-GPU operations where practical.

---

## 2. Target Architecture


of that architecture section.

Then paste **exactly this**:

```mermaid
flowchart TD

    subgraph UI["User-Facing Web Application (FastAPI + Modern Web UI)"]
        Upload["Media Ingestion (Drag & Drop Image/Video)"]
        JobStatus["Real-Time Job Stepper & Logs"]
        ResultsView["Multi-Tab Interactive Results View"]
        Visualizer["Visual Evidence & Track Trajectory Canvas"]
        VKOSCard["VKOS Tripartite Decision Card (ENRICH / SKIP / UNKNOWN)"]
        ScriptEditor["Grounded Narration Script Editor & Copy Tool"]
        ProvenanceDrawer["Verifiable Provenance Trace & Metrics Drawer"]
    end

    subgraph Backend["Scriptify Backend Architecture"]
        API["FastAPI REST & WebSocket Endpoints"]
        JobManager["Asynchronous Job & Task Orchestrator"]
        Config["Centralized Dynamic Configuration (settings.py)"]

        subgraph ExecutionBackend["Execution Backend"]
            KaggleBackend["KaggleBackend - Primary GPU Execution"]
        end
    end

    subgraph Pipeline["Multimodal AI Pipeline (13 Canonical Stages)"]
        S1["1. Ingestion & Preprocessing (OpenCV, PIL)"]
        S2["2. Visual Detection (Grounding DINO Swin-T)"]
        S3["3. Video Tracking (ByteTrack Multi-Object)"]
        S4["4. OCR Extraction (EasyOCR)"]
        S5["5. Spatial Evidence Fusion (fuse.py)"]
        S6["6. Entity Candidate Generation (Qwen2.5-VL / Grounded Fallback)"]
        S7["7. Knowledge Retrieval (Wikidata API + Disk Cache)"]
        S8["8. Entity Resolution & Ranking (5-Factor Weighted Scorer)"]
        S9["9. Visual Verification (OpenCLIP ViT-B/32 Dual-Crop)"]
        S10["10. VKOS Feature Extractor (13 Core Features)"]
        S11["11. VKOS Decision Gate (Trained Logistic Regression Pilot)"]
        S12["12. Selective Knowledge Enrichment"]
        S13["13. Grounded Script Engine (Qwen2.5-VL / Deterministic Fallback)"]
    end

    Upload --> API
    API --> JobManager
    JobManager --> KaggleBackend
    KaggleBackend --> Pipeline

    Pipeline --> JobStatus
    Pipeline --> ResultsView

    ResultsView --> Visualizer
    ResultsView --> VKOSCard
    ResultsView --> ScriptEditor
    ResultsView --> ProvenanceDrawer

    Config --> API
    Config --> JobManager
    Config --> KaggleBackend

---

## 3. Functionality Mapping: Visual2Script to Scriptify

| Component | Visual2Script Reference State | Target in Scriptify | Strategy |
| :--- | :--- | :--- | :--- |
| **Ingestion** | `app/pipeline/ingestion.py` | `scriptify/pipeline/ingestion.py` | Port with memory-efficient video stream handling |
| **Detection** | `app/pipeline/detection.py` | `scriptify/pipeline/detection.py` | Port; wrap model loading with device manager |
| **Tracking** | `app/pipeline/tracking.py` | `scriptify/pipeline/tracking.py` | Port; preserve ByteTrack trajectory aggregation |
| **OCR** | `app/pipeline/ocr.py` | `scriptify/pipeline/ocr.py` | Port; preserve EasyOCR confidence thresholding |
| **Evidence Fusion** | `src/evidence_fusion/fuse.py` | `scriptify/pipeline/fusion.py` | Refactor into clean pipeline adapter matching schemas |
| **Candidate Gen** | `app/pipeline/candidate_generation.py` | `scriptify/pipeline/candidate_generation.py`| Preserve Qwen2.5-VL + grounded fallback dual mode |
| **Wikidata Client** | `src/knowledge_retrieval/wikidata_api.py`| `scriptify/knowledge/wikidata_client.py` | Port; preserve disk caching and retry logic |
| **Entity Resolver** | `src/knowledge_retrieval/entity_resolver.py`| `scriptify/knowledge/entity_resolver.py`| Port; preserve exact 5-way scoring weights |
| **Visual Verifier** | `app/pipeline/visual_verification.py` | `scriptify/pipeline/visual_verifier.py` | Port; preserve dual-crop 0.7/0.3 fusion & thresholds |
| **VKOS Extractor** | `src/vkos/feature_extractor.py` | `scriptify/vkos/extractor.py` | Port; preserve 13 CORE feature definitions |
| **VKOS Gate** | `app/pipeline/vkos_gate.py` | `scriptify/vkos/gate.py` | Port; load `vkos_baseline_pipeline.joblib` |
| **Script Engine** | `app/generation/script_engine.py` | `scriptify/generation/engine.py` | Port; preserve documentary prompt & fact citations |
| **Script Fallback** | `app/generation/fallback.py` | `scriptify/generation/fallback.py` | Port; preserve rule-based property-aware realization |
| **Data Contracts** | `app/models/schemas.py` | `scriptify/models/schemas.py` | Port & extend with job status and API schemas |
| **CLI Tool** | `app/visual2script_cli.py` | `scriptify/cli.py` | Rewrite as modern `scriptify` CLI |
| **Web Server** | **NONE** (Only CLI existed) | `scriptify/server/` | **NEW**: FastAPI backend + WebSocket job status |
| **Web UI** | **NONE** (Only data annotation UI) | `scriptify/web/` | **NEW**: Modern, responsive creator application |
| **Execution Provider**| Ad-hoc local vs. Kaggle scripts | `scriptify/execution/` | **NEW**: `ExecutionBackend` abstraction |

---

## 4. Models, Checkpoints & Storage Strategy

### 4.1 Zero-Duplication Policy
Model weights required for GPU inference must be staged or made available to the Kaggle execution environment; Scriptify must not require those GPU models to be loaded into the user's local GPU.
To preserve disk space and avoid redundant downloads, Scriptify will reference existing model weights from `D:\My Drive\Visual2Script` via configurable paths:

```python
# Default paths in scriptify/core/config.py
DEFAULT_REFERENCE_DIR = Path("D:/My Drive/Visual2Script")
GROUNDING_DINO_WEIGHTS = DEFAULT_REFERENCE_DIR / "GroundingDINO/weights/groundingdino_swint_ogc.pth"
QWEN_CACHE_DIR = DEFAULT_REFERENCE_DIR / "models/qwen_cache"
VKOS_MODEL_PATH = DEFAULT_REFERENCE_DIR / "data/processed/vkos/training_pilot/step13c/vkos_baseline_pipeline.joblib"
DATA_SPLITS_PATH = DEFAULT_REFERENCE_DIR / "data/splits/master_manifest.json"
```

### 4.2 Verified Model Inventory
1. **Grounding DINO Swin-T**:
   - Checkpoint: `groundingdino_swint_ogc.pth` (693,997,677 bytes).
   - Compatibility: Uses `apply_bert_compat()` to shim modern HuggingFace BertModel implementations.
   - VRAM requirement: ~1.5 GB on CUDA.
2. **Qwen2.5-VL-3B-Instruct**:
   - Location: HuggingFace local snapshot in `models/qwen_cache/`.
   - VRAM requirement: ~6.5 GB in bfloat16.
   - Host constraint handling: Catches Windows error 1455 (insufficient commit charge) and smoothly routes to deterministic grounded fallback.
3. **OpenCLIP ViT-B/32 (`laion2b_s34b_b79k`)**:
   - Location: HuggingFace/open_clip standard cache.
   - VRAM requirement: ~1.2 GB.
4. **VKOS Classifier (`vkos_baseline_pipeline.joblib`)**:
   - Location: `step13c/vkos_baseline_pipeline.joblib` (5,754 bytes).
   - Implementation: Scikit-learn Pipeline with median imputation, missingness indicators, and balanced Logistic Regression.

---

## 5. Execution Backend Architecture

Scriptify separates web/job orchestration from remote AI execution.

### 5.1 KaggleBackend — Primary AI Execution Backend

- Kaggle is the primary GPU execution environment for Scriptify.
- GPU-dependent inference must execute on Kaggle rather than the user's RTX 3060.
- Supports image, video, heavy inference, and batch workloads.
- Uses the validated Kaggle workflow from Visual2Script as the starting reference.
- Authenticates using KAGGLE_API_TOKEN.
- Credentials must never be hard-coded, logged, or committed.
- Packages the required job/input artifacts.
- Submits the workload to Kaggle.
- Monitors asynchronous execution.
- Retrieves output artifacts.
- Validates returned artifacts against Scriptify schemas.
- Records execution metadata and provenance.
- Handles quota exhaustion, unavailable accelerator, timeout,
  submission failure, and artifact retrieval failure explicitly.

### 5.2 Local Runtime

The local machine runs the Scriptify web/API/orchestration layer.

It must NOT automatically use the user's local GPU for AI inference.

CPU execution may be used only for lightweight operations that do not
require GPU acceleration.

If Kaggle GPU execution is unavailable, Scriptify must report an explicit
execution-unavailable/error state rather than silently switching to the
local GPU.
---

## 6. Web Application Design

Scriptify will deliver a real, creator-facing web interface built with **FastAPI** and modern vanilla JavaScript + Tailwind CSS (bundled locally with zero external CDN dependency).

### Key Views & Capabilities
1. **Interactive Media Upload**:
   - Accepts images (`.jpg`, `.png`, `.webp`) and videos (`.mp4`, `.mov`, `.avi`).
   - Drag-and-drop with real-time video thumbnail preview and format validation.
2. **Live Pipeline Stepper**:
   - Visual progress bar updating across the 13 canonical stages via Server-Sent Events (SSE) or WebSockets.
   - Transparent log console showing actual model inference timings.
3. **Multimodal Evidence Canvas**:
   - Overlay showing Grounding DINO detection bounding boxes with confidence and prominence tags.
   - Interactive timeline scrubber for video showing ByteTrack trajectories across frames.
   - OCR bounding boxes displaying legible text markings.
4. **Knowledge & Entity Resolution Panel**:
   - Proposed candidate identities vs. generic visual categories.
   - Wikidata match card showing QID, description, aliases, and 5-factor resolution score breakdown.
   - OpenCLIP visual verification badge with similarity scores.
5. **VKOS Decision Card**:
   - Prominent tripartite badge: **`ENRICH`** (Emerald), **`SKIP`** (Amber), **`UNKNOWN`** (Slate).
   - Clear justification: explains why enrichment was approved, skipped, or identity was withheld.
   - Uncalibrated pilot score gauge with decision threshold indicator.
6. **Script Presentation & Editor**:
   - Polished documentary narration script formatted in paragraphs.
   - Interactive fact chips: clicking an encyclopedic claim highlights the corresponding Wikidata source in the evidence panel.
   - Style selector: Documentary Narration, Educational Explainer, Social Media Short.
   - One-click copy, download as Markdown, and JSON export.
7. **Verifiable Provenance Drawer**:
   - Full JSON audit record: exact model weights used, execution backend, timestamp, missingness flags, and latency breakdown.

---

## 7. Verification Plan & Mandatory Acceptance Gates

LOCAL GPU NON-REQUIREMENT

The user's local NVIDIA GPU is not a required runtime dependency for
Scriptify.

GPU-dependent AI inference must execute through KaggleBackend.

Scriptify must never silently fall back to the user's local GPU.
### Acceptance Gates (Gates 1–14)
- [x] **GATE 1 — Reference Audit**: `reference_functionality_audit.md` completed with code-level inspection.
- [x] **GATE 2 — Functional Parity**: Complete functionality mapped from Visual2Script.
- [ ] **GATE 3 — Dependencies**: Clean installation and import validation in `Scriptify` environment.
- [ ] **GATE 4 — Remote Model Environment**:

Verify that the required GPU-dependent models and artifacts can be made
available and loaded successfully inside the Kaggle execution environment:

- Grounding DINO Swin-T
- OpenCLIP ViT-B/32
- Qwen2.5-VL-3B-Instruct
- VKOS baseline joblib

Verify dependency compatibility, model loading, CUDA availability, and
inference readiness inside the Kaggle runtime.

The user's local GPU is not required for this gate.
- [ ] **GATE 5 — Image Pipeline**: Real test image passes through full pipeline to generated script.
- [ ] **GATE 6 — Video Pipeline**: Real test video passes through full pipeline to generated script with tracking.
- [ ] **GATE 7 — Knowledge Pipeline**: Candidate proposal -> Wikidata retrieval -> 5-way scoring -> OpenCLIP verification operates correctly.
- [ ] **GATE 8 — VKOS Gating**: `ENRICH`, `SKIP`, and `UNKNOWN` outcomes execute according to verified logic.
- [ ] **GATE 9 — Grounding**: No hallucinated identities; generic objects stay generic; unknown entities withhold identity.
- [ ] **GATE 10 — Primary Kaggle GPU Execution**:

Verify that a real Scriptify image job and a real Scriptify video job can:

1. submit to Kaggle,
2. execute using the configured Kaggle GPU,
3. retrieve the PipelineResult,
4. validate the returned schema,
5. preserve provenance,
6. display the result in the web application.

Also verify:
- KAGGLE_API_TOKEN authentication works;
- credentials are never exposed;
- Kaggle failure is reported explicitly;
- Scriptify does not silently use the user's local GPU.
- [ ] **GATE 11 — Web Application**: Real web interface boots, receives uploads, shows progress, and displays real results.
- [ ] **GATE 12 — Test Suite**: Comprehensive pytest suite (unit, integration, negative/abstention, E2E) passes.
- [ ] **GATE 13 — Reproducibility**: Setup guides, `README.md`, and `.env.example` allow clean recreation.
- [ ] **GATE 14 — Final Audit**: Honest comparison between Visual2Script verified functionality and Scriptify delivery.

---

## 8. Phased Implementation Roadmap

```
PHASE 1: Reference Forensic Audit (COMPLETED)
PHASE 2: Architecture & Phased Implementation Plan (COMPLETED)
─────────────────── [USER APPROVAL GATE] ───────────────────
PHASE 3: Project Structure & Environment Setup in D:\My Drive\Scriptify
PHASE 4: Core Data Contracts & Configuration Management
PHASE 5: Perception & Fusion Pipeline (Ingestion, Detection, Tracking, OCR, Fusion)
PHASE 6: Knowledge & Verification Layer (Wikidata, Entity Resolver, OpenCLIP)
PHASE 7: VKOS Decision Gate & Supervised Classifier Integration
PHASE 8: Grounded Script Engine & Deterministic Fallback
PHASE 9: Pipeline Orchestrator & CLI Tool
PHASE 10: Kaggle Execution Backend
  - Kaggle API authentication
  - Job packaging
  - Remote GPU submission
  - Status monitoring
  - Artifact retrieval
  - Result validation
  - Failure/quota handling
  - Provenance
PHASE 11: Production Web Application (FastAPI Backend + Modern Frontend)
PHASE 12: Comprehensive Automated Test Suite (Unit, Integration, Negative, E2E)
PHASE 13: End-to-End Image & Video System Validation
PHASE 14: Documentation, Reproducibility Package & Final Implementation Report
```

---

## User Review Required

> [!IMPORTANT]
> **Zero Destructive Modifications**: `D:\My Drive\Visual2Script` has been audited in read-only mode and remains completely unaltered.
>
> **Independent Target Directory**: `D:\My Drive\Scriptify` will be established as an independent project with its own clean Git repository, tests, documentation, and web app.
>
> **Model & Data Reuse**: Heavy binary assets (`groundingdino_swint_ogc.pth`, `qwen_cache/`, `master_manifest.json`) will be referenced from Visual2Script via centralized configuration to avoid duplicating dozens of gigabytes across your drive.
>
> **Mandatory Stop**: As instructed in Section 31 of the charter, execution will stop after presenting this plan. Implementation of Phases 3–14 will begin only upon your explicit approval.
