# Scriptify — Exact StarUML Drawing Blueprint (Phase R1)

> **Source Verification:** Every actor, class, attribute, method signature, enum, route, stage name, and file path below was verified directly against the frozen `scriptify/` codebase (commit `15a8606` ML lock + `edbb191` web/UI lock). Do NOT invent extra methods or synthetic attributes when drawing in StarUML.

---

## General StarUML Export & Styling Settings

- **Palette:** Clean monochrome / academic navy (`#1F3A5F`), slate border (`#475569`), dark ink (`#0F172A`), white box fill (`#FFFFFF`).
- **Diagram Export:** File → Export Diagram As → PNG (`300 DPI` or `Zoom 2x`, white background, no transparent canvas) into `docs/report/assets/diagrams/` using the exact filename listed under each figure.
- **Show / Hide Options in StarUML:** Enable **Show Operation Signature**, **Show Type**, and **Show Visibility** (`+` public, `-` private) on Class Diagrams so attributes and return types remain legible after shrinking onto A4 portrait/landscape pages.

---

## Fig 6.2 — Fine-Tuned Use Case Diagram

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_2_use_case.png`
- **System Boundary (`UMLSubject`):** `Scriptify Multimodal Creator-Assistance System`

### Actors (Outside Boundary)
| Actor | Placement | Role in System |
|---|---|---|
| **Content Creator** | Left (primary actor) | Uploads image/video (`≤ 100 MB`), picks narration style & execution backend, reads/copies/downloads generated scripts |
| **Research Evaluator** | Left (primary actor) | Inspects 13-stage execution telemetry (`02 PIPELINE`), predicted boxes & entities (`03 PREDICTIONS`), and VKOS/provenance audit (`04 VKOS & AUDIT`) via UI or API |
| **Wikidata Knowledge Service** | Right (secondary actor) | External HTTP API (`https://www.wikidata.org/w/api.php`) providing candidate search and QID entity claims/sitelinks |
| **Local Model & Cache Store** | Right (secondary actor) | Offline-first weights & manifests (`vkos_baseline_pipeline.joblib`, `groundingdino_swint_ogc.pth`, OpenCLIP `ViT-B-32`, `C:\scriptify_cache\qwen_cache`) |

### Use Cases (Ovals Inside System Boundary)
| ID | Use Case Label | Codebase Backing |
|---|---|---|
| `UC-01` | **Upload Media & Submit Job** | `POST /api/v1/jobs/submit` (`scriptify/api/routes.py`) |
| `UC-02` | **Validate Upload & Enforce Limits** | `validate_upload_extension`, `validate_magic_bytes`, streaming `≤ 100 MB`, `rate_limiter.check`, queue cap `≤ 5` (`scriptify/api/security.py`) |
| `UC-03` | **Authenticate Access Token** | `verify_access_token()` via `X-Access-Token` (`scriptify/api/security.py`) |
| `UC-04` | **Select Narration Style & Backend** | `youtube_creator`, `instagram_reel`, `documentary_narration`, `cinematic_overview`; `local_gpu`, `local_cpu`, `kaggle` |
| `UC-05` | **Execute 13-Stage Pipeline** | `JobManager.create_job()` → `PipelineRunner.run()` |
| `UC-06` | **Track Multi-Object Motion (Video)** | `VideoTracker.track()` & `sample_panning_keyframes()` (`scriptify/perception/tracking.py`, `ingestion.py`) |
| `UC-07` | **Evaluate VKOS Tripartite Gate** | `VKOSFeatureExtractor.extract()` + `VKOSGate.decide()` (`ENRICH` / `SKIP` / `UNKNOWN`) |
| `UC-08` | **Enrich Entity from Wikidata** | `WikidataClient.get_entity_details(qid)` + `extract_enrichment_facts()` |
| `UC-09` | **Generate Grounded Script (Qwen / Fallback)** | `ScriptEngine.generate()` (`Qwen/Qwen2.5-VL-3B-Instruct` 4-bit NF4 or `GroundedScriptFallback`) |
| `UC-10` | **Monitor Live 13-Stage Telemetry** | `GET /api/v1/jobs/{job_id}/status` & `02 PIPELINE` view |
| `UC-11` | **View, Copy & Export Script** | `01 STUDIO` (`Formatted` / `Raw`, `Copy Script`, `Download .txt`) |
| `UC-12` | **Audit Boxes, VKOS Features & Provenance** | `GET /api/v1/jobs/{job_id}/results`, `03 PREDICTIONS`, `04 VKOS & AUDIT` |
| `UC-13` | **Check System & Backend Health** | `GET /api/v1/health` (`LocalGPUBackend.validate_availability()`) |

### Connectors (`Association`, `<<include>>`, `<<extend>>`)
1. **Associations (Solid lines, no arrowheads unless directed):**
   - `Content Creator` — `UC-01`, `UC-04`, `UC-10`, `UC-11`, `UC-13`
   - `Research Evaluator` — `UC-10`, `UC-12`, `UC-13`
   - `UC-08` — `Wikidata Knowledge Service` (plus entity search from `UC-05`)
   - `UC-05` — `Local Model & Cache Store` (weights for DINO, OpenCLIP, VKOS `.joblib`, Qwen cache)
2. **`<<include>>` (Dashed arrow from base use case TO included use case):**
   - `UC-01` `..> <<include>> ..>` `UC-02`
   - `UC-01` `..> <<include>> ..>` `UC-05`
   - `UC-05` `..> <<include>> ..>` `UC-07`
   - `UC-05` `..> <<include>> ..>` `UC-09`
3. **`<<extend>>` (Dashed arrow from extension use case TO base use case, with Condition note):**
   - `UC-03` `..> <<extend>> ..>` `UC-01` (`Condition: [SCRIPTIFY_ACCESS_TOKEN is set]`)
   - `UC-03` `..> <<extend>> ..>` `UC-12` (`Condition: [SCRIPTIFY_ACCESS_TOKEN is set]`)
   - `UC-06` `..> <<extend>> ..>` `UC-05` (`Condition: [modality == Modality.VIDEO]`)
   - `UC-08` `..> <<extend>> ..>` `UC-07` (`Condition: [VKOSDecision.decision == ENRICH]`)

---

## Fig 6.3 — Class Diagram (9 Core Verified Classes)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_3_class_diagram.png`
- Include a compact **DTO / Schema Note** in one corner citing Pydantic models (`JobStatusResponse`, `VKOSFeatures`, `VKOSDecision`, `EnrichmentResult`, `GeneratedScript`, `ProvenanceRecord`, `PipelineResult` in `scriptify/models/schemas.py`) so every method parameter/return type resolves cleanly.

### Classes, Attributes & Methods (Copy-Paste Into StarUML)

#### 1. `JobManager` (`scriptify/jobs/manager.py`)
- **Attributes:**
  - `+ jobs_dir: Path`
  - `+ uploads_dir: Path`
  - `- _lock: threading.Lock`
  - `- _jobs: Dict[str, JobStatusResponse]`
  - `- _job_backends: Dict[str, str]`
  - `- _persisted_on_boot_ids: Set[str]`
  - `+ kaggle_backend: KaggleBackend`
  - `+ local_cpu_backend: LocalCPUBackend`
  - `+ local_gpu_backend: LocalGPUBackend`
  - `+ backend: ExecutionBackend`
- **Operations:**
  - `+ __init__(backend: Optional[ExecutionBackend] = None)`
  - `+ create_job(media_path: Path, options: Optional[Dict[str, Any]] = None): JobStatusResponse`
  - `+ get_status(job_id: str): Optional[JobStatusResponse]`
  - `+ get_result(job_id: str): Optional[PipelineResult]`
  - `+ count_active_jobs(): int`
  - `+ list_jobs(): List[JobStatusResponse]`
  - `- _resolve_backend(backend_choice: Optional[str]): Tuple[str, ExecutionBackend]`
  - `- _save_job_record(status: JobStatusResponse): None`

#### 2. `ExecutionBackend` `<<abstract>>` (`scriptify/execution/base.py`)
- **Operations (all italic / abstract):**
  - `+ validate_availability(): Tuple[bool, str]`
  - `+ submit_job(job_id: str, media_path: Path, options: Optional[Dict[str, Any]] = None): str`
  - `+ check_status(job_id: str): JobStatusResponse`
  - `+ get_result(job_id: str): Optional[PipelineResult]`
  - `+ cancel_job(job_id: str): bool`

#### 3. `LocalGPUBackend` (`scriptify/execution/local_gpu.py`)
- **Attributes:**
  - `+ jobs_state: Dict[str, JobStatusResponse]`
  - `+ results_dir: Path`
  - `- _lock: threading.Lock`
  - `+ _GPU_EXECUTION_LOCK: threading.Lock` *(module-level lock serializing CUDA jobs)*
- **Operations:**
  - `+ __init__()`
  - `+ validate_availability(): Tuple[bool, str]`
  - `+ submit_job(job_id: str, media_path: Path, options: Optional[Dict[str, Any]] = None): str`
  - `+ check_status(job_id: str): JobStatusResponse`
  - `+ get_result(job_id: str): Optional[PipelineResult]`
  - `+ cancel_job(job_id: str): bool`
  - `- _safe_result_file(job_id: str): Optional[Path]`
  - `- _run_gpu_pipeline(job_id: str, media_path: Path, options: Dict[str, Any]): None`

#### 4. `PipelineRunner` (`scriptify/pipeline/runner.py`)
- **Attributes:**
  - `+ force_cpu: bool`
  - `+ detector: EnsembleGrounder`
  - `+ tracker: VideoTracker`
  - `+ ocr: OCRExtractor`
  - `+ candidate_gen: CandidateGenerator`
  - `+ wiki_client: WikidataClient`
  - `+ resolver: EntityResolver`
  - `+ verifier: OpenCLIPVerifier`
  - `+ vkos_extractor: VKOSFeatureExtractor`
  - `+ vkos_gate: VKOSGate`
  - `+ script_engine: ScriptEngine`
- **Operations:**
  - `+ __init__(force_cpu: Optional[bool] = None)`
  - `+ run(media_path: Path, sample_id: str, options: Optional[Dict[str, Any]] = None, progress_callback: Optional[Callable[[str, int], None]] = None): PipelineResult`
  - `- _release_perception_vram(): None`

#### 5. `EnsembleGrounder` (`scriptify/perception/ensemble.py`)
- **Attributes:**
  - `+ force_cpu: bool`
  - `+ dino_detector: ObjectDetector`
  - `+ vlm_grounder: VLMGrounder`
- **Operations:**
  - `+ __init__(force_cpu: bool = False)`
  - `+ detect(image: Image, text_prompt: Optional[str] = None, extra_terms: Optional[List[str]] = None, box_threshold: float = 0.25, text_threshold: float = 0.2): List[Detection]`
  - `+ release_vram(): None`

#### 6. `WikidataClient` (`scriptify/retrieval/wikidata.py`)
- **Attributes:**
  - `+ cache_dir: Path`
  - `+ timeout: float`
  - `+ max_retries: int`
- **Operations:**
  - `+ __init__(cache_dir: Optional[Path] = None, timeout: float = 8.0, max_retries: int = 2)`
  - `+ search_entities(query: str, limit: int = 5, language: str = "en"): Tuple[List[KnowledgeCandidate], Optional[str]]`
  - `+ get_entity_details(qid: str): Tuple[Optional[Dict[str, Any]], Optional[str]]`
  - `- _init_curated_cache(): None`
  - `- _get_curated_candidates(query: str): List[KnowledgeCandidate]`

#### 7. `OpenCLIPVerifier` (`scriptify/verification/openclip.py`)
- **Attributes:**
  - `+ force_cpu: bool`
  - `- _model: Any`
  - `- _preprocess: Any`
  - `- _tokenizer: Any`
  - `- _initialized: bool`
- **Operations:**
  - `+ __init__(force_cpu: bool = False)`
  - `+ verify(image: Image, box: Optional[BoundingBox], candidate: KnowledgeCandidate): VisualVerification`
  - `+ classify_coarse_label(image: Image, box: Optional[BoundingBox] = None): Tuple[str, float]`
  - `+ propose_visual_hypotheses(image: Image, box: Optional[BoundingBox] = None, category: str = "", top_k: int = 5): List[Tuple[str, float]]`
  - `+ release_vram(): None`
  - `- _load(): bool`

#### 8. `VKOSGate` (`scriptify/vkos/gate.py`)
- **Attributes:**
  - `+ threshold: float`
  - `- _model: Any`
  - `- _model_path: Optional[Path]`
- **Operations:**
  - `+ __init__(model_path: Optional[Path] = None, threshold: float = 0.50)`
  - `+ decide(features: VKOSFeatures, candidate_gen: Optional[CandidateGenerationResult] = None, entity_res: Optional[EntityResolution] = None, visual_verif: Optional[VisualVerification] = None): VKOSDecision`
  - `- _load_model(): None`
  - `- _compute_probability(features: VKOSFeatures): Tuple[float, str]`

#### 9. `ScriptEngine` (`scriptify/generation/engine.py`)
- **Attributes:**
  - `+ force_cpu: bool`
  - `- _fallback: GroundedScriptFallback`
- **Operations:**
  - `+ __init__(force_cpu: bool = False)`
  - `+ generate(sample_id: str, modality: Modality, vkos_decision: VKOSDecision, objects: List[Detection], tracks: List[Track], ocr_texts: List[str], enrichment: Optional[EnrichmentResult] = None, style: str = "documentary_narration", force_fallback: bool = False, representative_image: Optional[Image] = None, images: Optional[List[Image]] = None): GeneratedScript`
  - `+ build_prompt(modality: Modality, vkos_decision: VKOSDecision, objects: List[Detection], ocr_texts: List[str], enrichment: Optional[EnrichmentResult] = None, style: str = "documentary_narration"): str`
  - `- _load_qwen_model(): Tuple[Any, Any, bool, str]`
  - `- _generate_qwen(prompt: str, images: List[Image], sample_id: str, style: str, vkos_decision: VKOSDecision, enrichment: Optional[EnrichmentResult], execution_mode: str): Optional[GeneratedScript]`
  - `- _run_fallback(...): GeneratedScript`

### Class Relationships Table
| Source | Arrow Type | Target | Multiplicity & Label |
|---|---|---|---|
| `LocalGPUBackend` | Generalization (hollow triangle `--|>`) | `ExecutionBackend` | Implements abstract contract *(same pattern for `LocalCPUBackend`, `KaggleBackend`)* |
| `JobManager` | Aggregation (`o--` / directed association) | `ExecutionBackend` | `1` → `1` (`backend`) |
| `LocalGPUBackend` | Dependency (`..>`) | `PipelineRunner` | Instantiates per job under `_GPU_EXECUTION_LOCK` |
| `PipelineRunner` | Composition (`*-->`) | `EnsembleGrounder` | `1` → `1` (`detector`) |
| `PipelineRunner` | Composition (`*-->`) | `WikidataClient` | `1` → `1` (`wiki_client`) |
| `PipelineRunner` | Composition (`*-->`) | `OpenCLIPVerifier` | `1` → `1` (`verifier`) |
| `PipelineRunner` | Composition (`*-->`) | `VKOSGate` | `1` → `1` (`vkos_gate`) |
| `PipelineRunner` | Composition (`*-->`) | `ScriptEngine` | `1` → `1` (`script_engine`) |

---

## Fig 6.4 — Sequence Diagram (End-to-End Job Execution)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_4_sequence.png`

### Lifelines (Left to Right)
1. `User` *(Actor)*
2. `WebUI (app.js)`
3. `FastAPI Router (routes.py)`
4. `JobManager`
5. `LocalGPUBackend / PipelineRunner`
6. `VKOSGate`
7. `WikidataClient`
8. `ScriptEngine (engine.py)`

### Ordered Message Sequence
1. `User` → `WebUI`: Select file (`≤ 100 MB`), style & backend; click **Generate Script**
2. `WebUI` → `FastAPI Router`: `POST /api/v1/jobs/submit` (multipart FormData + optional `X-Access-Token`)
3. `FastAPI Router` → `FastAPI Router` *(self)*: Validate token (`401`), rate limit `5/min` (`429`), queue cap `< 5` (`503`), `JobSubmitOptions` (`422`), extension & magic bytes (`415`), streaming `≤ 100 MB` (`413`)
4. `FastAPI Router` → `JobManager`: `create_job(stored_target, options)`
5. `JobManager` → `JobManager` *(self)*: Mint `job_id`, copy media to `data/uploads/`, save `data/jobs/{job_id}.json` (`SUBMITTED`)
6. `JobManager` → `LocalGPUBackend`: `submit_job(job_id, target_media, options)` *(spawns daemon worker thread)*
7. `FastAPI Router` → `WebUI`: `HTTP 202 Accepted` (`JobStatusResponse`)
8. **Combined Fragment `loop` `[while status in {SUBMITTED, RUNNING}]`:**
   - `WebUI` → `FastAPI Router`: `GET /api/v1/jobs/{job_id}/status` *(per `setInterval` poll)*
   - `FastAPI Router` → `JobManager`: `get_status(job_id)` → `LocalGPUBackend.check_status(job_id)`
   - `FastAPI Router` → `WebUI`: `JobStatusResponse` (`stage`, `progress_pct`) → `updatePipelineLiveStages()`
9. *(Async worker inside `LocalGPUBackend` acquires `_GPU_EXECUTION_LOCK` and invokes `PipelineRunner.run()`)*:
   - `PipelineRunner` → `PipelineRunner` *(self)*: Stage `01–06` Perception (`EnsembleGrounder.detect()`, optional `VideoTracker.track()`, `OCRExtractor.extract_text()`, `PerceptualFusionAdapter`, `CandidateGenerator`)
   - `PipelineRunner` → `WikidataClient`: `search_entities(query, limit=5)` *(Stage `07`)*
   - `WikidataClient` → `PipelineRunner`: `KnowledgeCandidate[]`
   - `PipelineRunner` → `PipelineRunner` *(self)*: Stage `08–10` `EntityResolver.resolve()`, `OpenCLIPVerifier.verify()`, `VKOSFeatureExtractor.extract()` (`13 CORE` features)
   - `PipelineRunner` → `VKOSGate`: `decide(features, candidate_gen, entity_res, visual_verif)` *(Stage `11`)*
   - `VKOSGate` → `PipelineRunner`: `VKOSDecision` (`ENRICH | SKIP | UNKNOWN`, `model_calibration_status = "UNCALIBRATED_PILOT_ESTIMATE"`)
10. **Combined Fragment `alt` *(Conditional Knowledge Enrichment, Stage `12`)*:**
    - **`[VKOSDecision.decision == ENRICH and selected_candidate != None]`:**
      - `PipelineRunner` → `WikidataClient`: `get_entity_details(selected_candidate.qid)`
      - `WikidataClient` → `PipelineRunner`: Entity claims & sitelinks → `extract_enrichment_facts()` → `EnrichmentResult`
    - **`else [VKOSDecision.decision in {SKIP, UNKNOWN}]`:**
      - `PipelineRunner` → `PipelineRunner` *(self)*: Suppress detail lookup (`enrichment = None`; observational narration only)
11. **Combined Fragment `alt` *(Script Generation Backend, Stage `13`)*:**
    - **`[local_gpu & execution_mode in {auto, qwen} & not force_fallback]`:**
      - `PipelineRunner` → `PipelineRunner` *(self)*: `_release_perception_vram()` *(DINO / OpenCLIP / EasyOCR off CUDA → `gc.collect()` + `torch.cuda.empty_cache()`)*
      - `PipelineRunner` → `ScriptEngine`: `generate(sample_id, modality, vkos_decision, objects, tracks, ocr_texts, enrichment, style, images)`
      - `ScriptEngine` → `ScriptEngine` *(self)*: `_load_qwen_model()` (`Qwen2.5-VL-3B-Instruct`, 4-bit NF4 / float16) → `_generate_qwen()` *(if exception → `_run_fallback()` with `fallback_reason`)*
      - `ScriptEngine` → `PipelineRunner`: `GeneratedScript` (`generation_method = qwen2_5_vl_3b_4bit`)
    - **`else [local_cpu or force_fallback or mode == fallback]`:**
      - `PipelineRunner` → `ScriptEngine`: `generate(..., force_fallback=True)`
      - `ScriptEngine` → `ScriptEngine` *(self)*: `_run_fallback()` → `GroundedScriptFallback.generate()`
      - `ScriptEngine` → `PipelineRunner`: `GeneratedScript` (`generation_method = deterministic_grounded_fallback`)
12. `LocalGPUBackend` → `LocalGPUBackend` *(self)*: Assemble `ProvenanceRecord` & `PipelineResult`; write `data/results/{job_id}_result.json`; set `COMPLETED` (`100%`)
13. `WebUI` → `FastAPI Router`: `GET /api/v1/jobs/{job_id}/results`
14. `FastAPI Router` → `WebUI`: `PipelineResult` JSON → UI renders `01 STUDIO`, `03 PREDICTIONS`, and `04 VKOS & AUDIT` for `User`

---

## Fig 6.5 — Activity Diagram (Start-to-End 13-Stage Control Flow)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_5_activity.png`

### Recommended Vertical Flow & Decision Nodes
1. **Initial Node** (`●`): User uploads file + selects style/backend in `01 STUDIO` → `POST /api/v1/jobs/submit`.
2. **Action:** Execute `Security & Input Guards` (`verify_access_token`, `SlidingWindowRateLimiter`, `count_active_jobs() < 5`, `JobSubmitOptions`, extension + `validate_magic_bytes()`, streaming size `≤ 100 MB`).
3. **Decision Diamond 1 (`[Upload & Auth Valid?]`):**
   - `[No]` → Return HTTP `401 / 413 / 415 / 422 / 429 / 503` error notice → **Activity Final** (`◉`).
   - `[Yes]` → **Action:** `JobManager.create_job()` stores CSPRNG media under `data/uploads/`, writes `data/jobs/{job_id}.json`, dispatches worker thread, returns `HTTP 202`.
4. **Action:** Worker acquires `_GPU_EXECUTION_LOCK` (on `local_gpu`) and invokes `PipelineRunner.run()`.
5. **Decision Diamond 2 (`[Modality == VIDEO?]`):**
   - `[VIDEO]` → **Action:** `VideoTracker.track()` (ByteTrack + 7-cond alignment) → `sample_panning_keyframes()` (6 ratios `[0.05..0.92]`) + `pick_best_keyframe()` → loop per keyframe: `EnsembleGrounder.detect()`, `OCRExtractor.extract_text()` + `is_watermark_or_url()`, `CandidateGenerator.generate_all_candidates()`.
   - `[IMAGE]` → **Action:** Open RGB image → `EnsembleGrounder.detect()` → `OCRExtractor.extract_text()` + `is_watermark_or_url()` → `PerceptualFusionAdapter.fuse_ocr_with_detections()` → `CandidateGenerator`.
6. *(Merge node)* → **Action Loop (Stages `07–11` over candidate queries):**
   - `WikidataClient.search_entities(query, limit=5)`
   - `EntityResolver.resolve()` (`RESOLVED ≥ 0.40`, `margin ≥ 0.05`)
   - `OpenCLIPVerifier.verify()` (`ViT-B-32` dual crop)
   - `VKOSFeatureExtractor.extract()` (`13 CORE` features + `missingness_reasons`)
   - `VKOSGate.decide()` (`vkos_baseline_pipeline.joblib`, `τ = 0.50`) + zero-shot corroboration guard (`runner.py`)
7. **Action:** Rank evaluated candidates (`rank_sort_key`).
8. **Decision Diamond 3 (`[VKOSDecision == ENRICH?]`):**
   - `[Yes: ENRICH]` → **Action:** `WikidataClient.get_entity_details(qid)` + `extract_enrichment_facts()` + single-box & brand-family dedup (chronological sort for video) → build `EnrichmentResult`.
   - `[No: SKIP or UNKNOWN]` → **Action:** Bypass detail lookup (`enrichment = None`; enforce strict non-hallucination prompt).
9. *(Merge node)* → **Decision Diamond 4 (`[GPU Qwen Path Active?]`):**
   - `[Yes: local_gpu & mode in {auto, qwen} & not force_fallback]` → **Action:** `_release_perception_vram()` (`gc.collect()` + `torch.cuda.empty_cache()`) → `ScriptEngine._load_qwen_model()` & `_generate_qwen()` (`4-bit NF4 / float16`).
     - **Decision Diamond 4a (`[Qwen Succeeded?]`):** `[Yes]` → `GeneratedScript (qwen2_5_vl_3b_4bit)`; `[No / Exception]` → log `fallback_reason` → route to `GroundedScriptFallback.generate()`.
   - `[No: local_cpu / force_fallback / mode == fallback]` → **Action:** `GroundedScriptFallback.generate()` → `GeneratedScript (deterministic_grounded_fallback)`.
10. *(Merge node)* → **Action:** Assemble `ProvenanceRecord` & `PipelineResult`; write `data/results/{job_id}_result.json`; update `JobStatusResponse` to `COMPLETED` (`100%`).
11. **Action:** WebUI polls `/status`, fetches `/results`, displays Script, Bounding Boxes, 13 VKOS Features & Provenance → **Activity Final** (`◉`).
