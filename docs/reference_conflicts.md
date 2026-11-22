# Reference Conflicts & Architectural Resolutions
**Document Version:** 1.0  
**Date:** October 4, 2026  
**Auditor:** Principal Software Architect, Principal AI/ML Engineer, and Technical Lead  
**Reference Source Project:** `D:\My Drive\Visual2Script`  
**Target Independent Project:** `D:\My Drive\Scriptify`  

---

## 1. Overview

In forensic inspection of `Visual2Script`, several contradictions were identified between design blueprints (`PRODUCTION_BLUEPRINT.txt`), continuity notes (`brain.md`), raw source code (`src/` and `app/`), pilot experimental scripts, and actual training logs.

In accordance with Section 3 of the architectural charter:
> *"If documentation, code, experiments, notebooks, or requirements contradict each other, do NOT silently choose one. Create `docs/reference_conflicts.md`... Do not silently remove functionality because it is difficult. Do not silently add functionality merely because it sounds useful."*

This document records each identified contradiction, cites the conflicting evidence, provides the technically and scientifically justified interpretation, and records the binding decision for `Scriptify`.

---

## 2. Identified Conflicts & Binding Decisions

### Conflict 1: Dataset Scale Claims vs. Human Annotation Scale
- **Description:** Documentation in `PRODUCTION_BLUEPRINT.txt` and `brain.md` frequently mentions a "10,000-sample master manifest" alongside "supervised VKOS training". An uncritical reader might infer that VKOS was trained on thousands of samples.
- **Affected Functionality:** VKOS Model Training & Evaluation Claims (`src/vkos/step13c_train.py`, `src/vkos/train_vkos_pilot.py`).
- **Evidence:**
  - `data/splits/master_manifest.json` contains exactly 10,000 records partitioned into 7,000 Train / 1,500 Val / 1,500 Test across five datasets.
  - However, `src/vkos/step13c_train.py` (lines 7–16) explicitly proves that human gold annotation was completed on a **30-record pilot cohort** (21 ENRICH, 9 SKIP; 20 image, 10 video).
  - Lines 10–13 of `step13c_train.py` state: *"SCIENTIFIC STATUS: TRAINING-METHODOLOGY VALIDATION ONLY. The 30-record labeled set is too small and structurally confounded to support claims of final model performance or generalization."*
- **Technically Justified Interpretation:** The 10,000-sample manifest represents the *master benchmark extraction population*, whereas the current supervised VKOS model is a *methodology validation pilot* trained on 30 gold-adjudicated records.
- **Final Decision for Scriptify:**
  - Scriptify will strictly distinguish between the **10,000-sample benchmark corpus** and the **30-sample gold training cohort**.
  - Scriptify will never claim that the VKOS model has been trained or evaluated on 10,000 samples.
  - The trained `vkos_baseline_pipeline.joblib` will be utilized as the baseline decision gate, clearly labeled as an exploratory pilot model.

---

### Conflict 2: Calibrated Probabilities vs. Uncalibrated Pilot Sigmoids
- **Description:** Some earlier design notes in `feature_schema.py` describe VKOS output as "calibrated P(ENRICH | features)". However, `app/models/schemas.py` and `src/vkos/step13c_train.py` caution against claiming calibration.
- **Affected Functionality:** VKOS Decision Schema & Web UI Presentation (`VKOSDecision.enrich_probability`).
- **Evidence:**
  - In `app/models/schemas.py`, line 367 states: *"This is an uncalibrated pilot probability and must not be described as a calibrated probability."*
  - Line 380 states: `model_calibration_status: str = "UNCALIBRATED_PILOT_ESTIMATE"`.
  - With N=30 samples, fitting Platt scaling or isotonic regression on cross-validation folds is statistically unreliable.
- **Technically Justified Interpretation:** Logistic regression sigmoid outputs provide rank-informative scores, but cannot be scientifically defended as calibrated posterior probabilities on a sample size of N=30.
- **Final Decision for Scriptify:**
  - In Scriptify, the score will be labeled `enrich_probability` or `vkos_score`, with explicit status `UNCALIBRATED_PILOT_ESTIMATE`.
  - The UI will present the score as a decision score with a 0.50 threshold, without falsely claiming statistical calibration.

---

### Conflict 3: Video Object Tracking vs. Video Track-to-Entity Alignment
- **Description:** Early design specifications suggested that ByteTrack tracking features (track duration, persistence, prominence) would directly feed entity resolution and VKOS features for video.
- **Affected Functionality:** Video Feature Extraction (`src/vkos/feature_extractor.py`, `src/vkos/step13c_train.py`, `src/vkos/video_tracking_reextract.py`).
- **Evidence:**
  - In `src/vkos/step13c_train.py` (lines 27–31): *"Video Modality Alignment Safeguard: Tracking succeeded for 10/10 video records, but 0/10 have verified object<->track correspondence. Therefore all 11 entity-specific visual, semantic, knowledge, and OCR features are legitimately NULL to prevent cross-entity contamination. Only scene-level context features (modality, num_objects_in_scene) remain available."*
  - `src/vkos/feature_extractor.py` enforces a strict 7-condition verification check before binding object-level crops to track IDs.
- **Technically Justified Interpretation:** Multi-object tracking successfully extracts motion trajectories across frames, but linking a specific detected entity crop to a long track without keyframe re-identification introduces severe risk of feature contamination across shot boundaries.
- **Final Decision for Scriptify:**
  - Preserve the 7-condition alignment verification safeguard.
  - Video tracks will provide scene-level motion and persistence evidence to the script generator.
  - Entity-specific crops for visual verification will be extracted from verified representative keyframes, and missing entity features will remain explicitly NULL/withheld rather than filled with speculative cross-entity data.

---

### Conflict 4: Web Application Scope in Reference vs. Reality
- **Description:** `PRODUCTION_BLUEPRINT.txt` and project requirements describe an end-to-end "web application", leading one to expect a full React or FastAPI application in `app/`.
- **Affected Functionality:** Web Application Layer (`app/`).
- **Evidence:**
  - Inspection of `D:\My Drive\Visual2Script\app\` reveals:
    - `app/pipeline/` (ingestion, detection, tracking, ocr, candidate_generation, ranking, retrieval, visual_verification, vkos_gate, orchestrator)
    - `app/generation/` (script_engine, fallback)
    - `app/models/` (schemas)
    - `app/core/` (config, logging, compat)
    - `app/visual2script_cli.py` (CLI interface)
    - **Zero web frontend files** (no HTML, CSS, React, Vue, FastAPI, or Flask routes exist in `app/`).
  - In `src/vkos/`, there are Python `http.server` scripts (`annotation_web.py`, `adjudication_web.py`), but these are internal data collection tools, not user-facing script generation apps.
- **Technically Justified Interpretation:** Visual2Script completed the core algorithmic pipeline and CLI orchestrator, but the creator-facing web application was never implemented.
- **Final Decision for Scriptify:**
  - Scriptify must implement the complete, production-grade Web Application.
  - We will build a clean, responsive FastAPI backend serving a modern UI with real-time job execution, interactive bounding boxes/track overlays, VKOS gating cards, and script generation output.
  - We will NOT create a decorative mockup; it will execute the real pipeline.

---

### Conflict 5: Dual-Mode Candidate Generation (Qwen2.5-VL vs. Grounded Fallback)
- **Description:** Requirements state that Qwen2.5-VL-3B-Instruct is the candidate generator and script writer. However, on Windows development environments with default pagefile settings, attempting to load Qwen can fail with OS Error 1455 (insufficient paging file commit charge).
- **Affected Functionality:** Candidate Generation & Script Engine (`app/pipeline/candidate_generation.py`, `app/generation/script_engine.py`).
- **Evidence:**
  - `app/pipeline/candidate_generation.py` lines 10–20 and `app/generation/script_engine.py` lines 95–104 explicitly implement dual-mode operation:
    - Mode A: Attempts Qwen2.5-VL using local snapshot in `models/qwen_cache`.
    - Mode B: Deterministic grounded perceptual fallback that inspects detection labels, OCR evidence, and scene context without hallucination.
- **Technically Justified Interpretation:** Hardware and OS memory limits must not crash the application. Having a verified, rule-based fallback that preserves research invariants (generic categories stay generic; specific identities require OCR; UNKNOWN is supported) ensures robust operation across environments.
- **Final Decision for Scriptify:**
  - Preserve the validated dual-mode architecture.
  - Provide a configuration toggle (`EXECUTION_MODE=auto|qwen|fallback`).
  - If GPU/commit memory is available, use Qwen2.5-VL; if constrained or offline, seamlessly engage the deterministic fallback while logging the exact provenance method.

---

### Conflict 6: Local GPU vs. Kaggle Execution Backend
- **Description:** Visual2Script contains both local execution scripts (`run_single_image_test.py`, `app/visual2script_cli.py`) and Kaggle batch extraction scripts (`scratch/kaggle_preflight/run_production_extraction.py`). It was unclear whether the application is meant to run locally or remotely on Kaggle.
- **Affected Functionality:** Backend Architecture & Execution Provider (`ExecutionBackend`).
- **Evidence:**
  - Local GPU execution works for single image/video inference using RTX 3060.
  - Full-scale dataset extraction (10,000 samples) exceeds local workstation throughput and was executed via Kaggle GPU kernels (`prajwalshashi/v2s-preflight-audit`).
  - User prompt Sections 13–14 mandate: *"Kaggle must be treated as an execution backend/worker, NOT as the foundation of Scriptify's architecture... Design an execution abstraction such as: ExecutionBackend (LocalGPUBackend, KaggleBackend)."*
- **Technically Justified Interpretation:**
  Visual2Script demonstrated both local GPU inference and Kaggle batch
  execution. These are reference capabilities and must not be conflated
  with the Scriptify deployment requirement.

  For Scriptify, Kaggle is the primary GPU execution backend. The user's
  local GPU is not a required runtime dependency and must not be used for
  normal AI inference.

- **Final Decision for Scriptify:**
  - Implement a clean `ExecutionBackend` abstraction.
  - `KaggleBackend`: Primary GPU execution through the Kaggle API.
  - The local runtime handles web/API/job orchestration and lightweight CPU
    operations only.
  - If Kaggle is unavailable, report an explicit execution-unavailable
    state rather than silently switching to the user's local GPU.



---

### Conflict 7: Planning Instructions Terminal Action
- **Description:** User prompt Section 27 states: *"After creating the plan and audit, CONTINUE AUTOMATICALLY with the full implementation. Do NOT stop after generating implementation_plan.md. Do NOT wait for me to manually approve every phase."* However, Section 31 states: *"Begin with the forensic audit. Create implementation_plan.md and docs/reference_functionality_audit.md. After completing the audit and planning phase: STOP. Do NOT start implementation yet. Wait for my explicit approval before building Scriptify."* Furthermore, `/plan` slash command instructions mandate: *"create a detailed implementation plan artifact, and get user approval on the plan before making any code changes... Only after the user explicitly approves the plan should you proceed to execution."*
- **Affected Functionality:** Workflow & Planning Lifecycle.
- **Evidence:** Section 31 is the concluding instruction ("CRITICAL ENGINEERING PRINCIPLE") and explicitly overrides Section 27 with: *"After completing the audit and planning phase: STOP. Do NOT start implementation yet. Wait for my explicit approval before building Scriptify."*
- **Technically Justified Interpretation:** The user demands complete, exhaustive preparation and planning upfront, followed by a mandatory stop for human sign-off before modifying or creating project files in `D:\My Drive\Scriptify`.
- **Final Decision for Scriptify:**
  - Produce the complete forensic audit, conflict resolutions, and detailed implementation plan artifacts.
  - Complete the turn and **STOP**. Wait for explicit user approval before initializing `D:\My Drive\Scriptify` and beginning Phase 1-14 implementation.

---
*End of Reference Conflicts & Architectural Resolutions.*
