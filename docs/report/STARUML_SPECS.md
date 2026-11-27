# Scriptify — PESU OOSE StarUML Blueprint (Phase R1.5)

> **Source & Notation Alignment:** Follows PES University OOSE (`UQ25CA654A`) UML rules (`docs/report/PESU_OOSE_DIAGRAM_RUBRIC.md`). Every class, attribute, method signature, enum, route, and role below is verified directly against the frozen `scriptify/` codebase. Do NOT place `Fig X.X — ...` caption text inside exported StarUML PNGs (add centered captions below images in Word).

---

## Global StarUML Canvas & Export Settings

- **Color Palette:** White fills (`#FFFFFF`), navy headers (`#1F3A5F`), slate borders (`#475569`), dark ink (`#0F172A`).
- **Typography:** Minimum `11–12pt` readable labels so diagrams remain sharp when scaled to `6.25"` Word width.
- **Export Path:** `File → Export Diagram As → PNG` (`Zoom 200%` / white background) into `docs/report/assets/diagrams/` using the exact target filename below each figure.

---

## Fig 6.2 — Use Case Diagram

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_2_use_case.png`
- **System Boundary (`UMLSubject`):** `Scriptify`

### Actors (Exactly 3 Stick-Figure Actors Outside Boundary)
| Actor | Side | Role |
|---|---|---|
| `Content Creator` | Left | Submits media, selects narration style & execution backend, monitors progress, and retrieves scripts |
| `Research Evaluator` | Left | Audits predictions, bounding boxes, 13 VKOS features, and provenance records |
| `Wikidata Knowledge Service` | Right | External HTTP knowledge base returning entity candidates and verified factual claims |

### Logical Use Cases (10 Total Inside System Boundary)
| ID | Use Case Oval Label | Relationship / Role |
|---|---|---|
| `UC-1` | **Upload Media** | Base upload use case (associated with `Content Creator`) |
| `UC-1a` | **Upload Image** | Specialization of `Upload Media` (`.jpg`, `.png`, `.webp`) |
| `UC-1b` | **Upload Video** | Specialization of `Upload Media` (`.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`) |
| `UC-2` | **Validate Media & Enforce Limits** | Extension/magic-byte check, `≤ 100 MB` size guard, per-IP rate limit, queue cap (`≤ 5`) |
| `UC-3` | **Authenticate Access Token** | Optional `X-Access-Token` verification when `SCRIPTIFY_ACCESS_TOKEN` is configured |
| `UC-4` | **Select Style & Execution Backend** | Selects style (`youtube_creator`, `instagram_reel`, `documentary_narration`, `cinematic_overview`) & backend |
| `UC-5` | **Execute 13-Stage Pipeline** | Core multimodal perception, resolution, VKOS gating, and provenance pipeline |
| `UC-6` | **Evaluate VKOS Tripartite Gate** | Computes 13 CORE features and classifies `ENRICH`, `SKIP`, or `UNKNOWN` |
| `UC-7` | **Enrich Entity via Wikidata** | Fetches verified QID entity details & claims; links to `Wikidata Knowledge Service` |
| `UC-8` | **Generate & Audit Grounded Script** | Produces Qwen2.5-VL / fallback script, exposes telemetry, bounding boxes & provenance (`Content Creator` + `Research Evaluator`) |

### StarUML Connectors (Strict UML Arrow Directions)
1. **Associations (Solid line):**
   - `Content Creator` — `UC-1` (`Upload Media`), `UC-4` (`Select Style & Execution Backend`), `UC-8` (`Generate & Audit Grounded Script`)
   - `Research Evaluator` — `UC-8` (`Generate & Audit Grounded Script`)
   - `UC-7` (`Enrich Entity via Wikidata`) — `Wikidata Knowledge Service` *(also `UC-5` searches `Wikidata Knowledge Service`)*
2. **Generalization (Solid line + hollow triangle pointing FROM child TO parent):**
   - `UC-1a` (`Upload Image`) `--|>` `UC-1` (`Upload Media`)
   - `UC-1b` (`Upload Video`) `--|>` `UC-1` (`Upload Media`)
3. **`<<include>>` (Dashed arrow pointing FROM base TO included):**
   - `UC-1` (`Upload Media`) `..> <<include>> ..>` `UC-2` (`Validate Media & Enforce Limits`)
   - `UC-1` (`Upload Media`) `..> <<include>> ..>` `UC-5` (`Execute 13-Stage Pipeline`)
   - `UC-5` (`Execute 13-Stage Pipeline`) `..> <<include>> ..>` `UC-6` (`Evaluate VKOS Tripartite Gate`)
   - `UC-5` (`Execute 13-Stage Pipeline`) `..> <<include>> ..>` `UC-8` (`Generate & Audit Grounded Script`)
4. **`<<extend>>` (Dashed arrow pointing FROM extension TO base, with Condition note):**
   - `UC-3` (`Authenticate Access Token`) `..> <<extend>> ..>` `UC-1` (`Upload Media`) — `[SCRIPTIFY_ACCESS_TOKEN configured]`
   - `UC-7` (`Enrich Entity via Wikidata`) `..> <<extend>> ..>` `UC-6` (`Evaluate VKOS Tripartite Gate`) — `[decision == ENRICH]`

---

## Fig 6.3 — Class Diagram (9 Real `scriptify/` Classes)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_3_class_diagram.png`
- **OOSE Formatting Rules in StarUML:**
  - Enable **Show Stereotype**, **Show Visibility** (`+` / `-` / `#`), **Show Type**, and **Show Operation Signature**.
  - **3 Compartments per class:** **Bold Centered Capitalized** class name (with OOSE stereotype above), **3–6 key attributes** (`name: Type`), and **3–5 core operations** (omit private internal helpers).
  - Add **explicit multiplicities at BOTH ends** of every association, aggregation, composition, and dependency.

### Verified Classes by OOSE Role

#### 1. `<<boundary>> WikidataClient` (`scriptify/retrieval/wikidata.py`)
- **Attributes:**
  - `+ cache_dir: Path`
  - `+ timeout: float`
  - `+ max_retries: int`
- **Operations:**
  - `+ WikidataClient(cache_dir: Optional[Path], timeout: float, max_retries: int)`
  - `+ search_entities(query: str, limit: int, language: str): Tuple[List[KnowledgeCandidate], Optional[str]]`
  - `+ get_entity_details(qid: str): Tuple[Optional[Dict[str, Any]], Optional[str]]`

#### 2. `<<control>> JobManager` (`scriptify/jobs/manager.py`)
- **Attributes:**
  - `+ jobs_dir: Path`
  - `+ uploads_dir: Path`
  - `+ backend: ExecutionBackend`
  - `- _jobs: Dict[str, JobStatusResponse]`
  - `- _lock: threading.Lock`
- **Operations:**
  - `+ JobManager(backend: Optional[ExecutionBackend])`
  - `+ create_job(media_path: Path, options: Optional[Dict[str, Any]]): JobStatusResponse`
  - `+ get_status(job_id: str): Optional[JobStatusResponse]`
  - `+ get_result(job_id: str): Optional[PipelineResult]`
  - `+ count_active_jobs(): int`

#### 3. `<<control>> <<abstract>> ExecutionBackend` (`scriptify/execution/base.py`)
- **Attributes:** *(Abstract interface in `base.py`; no stored instance attributes — leave middle compartment minimal/empty)*
- **Operations (italic / abstract):**
  - `+ validate_availability(): Tuple[bool, str]`
  - `+ submit_job(job_id: str, media_path: Path, options: Optional[Dict[str, Any]]): str`
  - `+ check_status(job_id: str): JobStatusResponse`
  - `+ get_result(job_id: str): Optional[PipelineResult]`
  - `+ cancel_job(job_id: str): bool`

#### 4. `<<control>> LocalGPUBackend` (`scriptify/execution/local_gpu.py`)
- **Attributes:**
  - `+ jobs_state: Dict[str, JobStatusResponse]`
  - `+ results_dir: Path`
  - `- _lock: threading.Lock`
- **Operations:**
  - `+ LocalGPUBackend()`
  - `+ validate_availability(): Tuple[bool, str]`
  - `+ submit_job(job_id: str, media_path: Path, options: Optional[Dict[str, Any]]): str`
  - `+ check_status(job_id: str): JobStatusResponse`
  - `+ get_result(job_id: str): Optional[PipelineResult]`

#### 5. `<<control>> PipelineRunner` (`scriptify/pipeline/runner.py`)
- **Attributes:**
  - `+ force_cpu: bool`
  - `+ detector: EnsembleGrounder`
  - `+ wiki_client: WikidataClient`
  - `+ verifier: OpenCLIPVerifier`
  - `+ vkos_gate: VKOSGate`
  - `+ script_engine: ScriptEngine`
- **Operations:**
  - `+ PipelineRunner(force_cpu: Optional[bool])`
  - `+ run(media_path: Path, sample_id: str, options: Optional[Dict[str, Any]], progress_callback: Optional[Callable]): PipelineResult`

#### 6. `<<control>> EnsembleGrounder` (`scriptify/perception/ensemble.py`)
- **Attributes:**
  - `+ force_cpu: bool`
  - `+ dino_detector: ObjectDetector`
  - `+ vlm_grounder: VLMGrounder`
- **Operations:**
  - `+ EnsembleGrounder(force_cpu: bool)`
  - `+ detect(image: Image, text_prompt: Optional[str], extra_terms: Optional[List[str]], box_threshold: float, text_threshold: float): List[Detection]`
  - `+ release_vram(): None`

#### 7. `<<control>> OpenCLIPVerifier` (`scriptify/verification/openclip.py`)
- **Attributes:**
  - `+ force_cpu: bool`
  - `- _model: Any`
  - `- _preprocess: Any`
  - `- _initialized: bool`
- **Operations:**
  - `+ OpenCLIPVerifier(force_cpu: bool)`
  - `+ verify(image: Image, box: Optional[BoundingBox], candidate: KnowledgeCandidate): VisualVerification`
  - `+ classify_coarse_label(image: Image, box: Optional[BoundingBox]): Tuple[str, float]`
  - `+ propose_visual_hypotheses(image: Image, box: Optional[BoundingBox], category: str, top_k: int): List[Tuple[str, float]]`
  - `+ release_vram(): None`

#### 8. `<<control>> VKOSGate` (`scriptify/vkos/gate.py`)
- **Attributes:**
  - `+ threshold: float`
  - `- _model: Any`
  - `- _model_path: Optional[Path]`
- **Operations:**
  - `+ VKOSGate(model_path: Optional[Path], threshold: float)`
  - `+ decide(features: VKOSFeatures, candidate_gen: Optional[CandidateGenerationResult], entity_res: Optional[EntityResolution], visual_verif: Optional[VisualVerification]): VKOSDecision`

#### 9. `<<control>> ScriptEngine` (`scriptify/generation/engine.py`)
- **Attributes:**
  - `+ force_cpu: bool`
  - `- _fallback: GroundedScriptFallback`
- **Operations:**
  - `+ ScriptEngine(force_cpu: bool)`
  - `+ generate(sample_id: str, modality: Modality, vkos_decision: VKOSDecision, objects: List[Detection], tracks: List[Track], ocr_texts: List[str], enrichment: Optional[EnrichmentResult], style: str, force_fallback: bool, images: Optional[List[Image]]): GeneratedScript`
  - `+ build_prompt(modality: Modality, vkos_decision: VKOSDecision, objects: List[Detection], ocr_texts: List[str], enrichment: Optional[EnrichmentResult], style: str): str`

*(DTO / Entity Contract Box — compact separate box or note in corner: `<<entity>> PipelineResult` containing `+ sample_id: str`, `+ modality: Modality`, `+ script: GeneratedScript`, `+ vkos_decision: VKOSDecision`, `+ enrichment: Optional[EnrichmentResult]`, `+ provenance: ProvenanceRecord`.)*

### Exact Relationships & Both-End Multiplicities
| Source (`End 1`) | UML Relationship | Target (`End 2`) | Role / Note |
|---|---|---|---|
| `LocalGPUBackend` | Generalization (`--\|>`) | `ExecutionBackend` | Realizes abstract execution backend *(similarly `LocalCPUBackend`, `KaggleBackend`)* |
| `JobManager` (`1`) | Aggregation (`o-->`) | `ExecutionBackend` (`1`) | `+ backend` delegates execution |
| `LocalGPUBackend` (`1`) | Dependency (`..>`) | `PipelineRunner` (`0..*`) | Instantiates per queued GPU job |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `EnsembleGrounder` (`1`) | `+ detector` |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `WikidataClient` (`1`) | `+ wiki_client` |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `OpenCLIPVerifier` (`1`) | `+ verifier` |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `VKOSGate` (`1`) | `+ vkos_gate` |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `ScriptEngine` (`1`) | `+ script_engine` |
| `PipelineRunner` (`1`) | Dependency (`..>`) | `PipelineResult` (`1`) | `<<creates>>` output result DTO |

---

## Fig 6.4 — Sequence Diagram (6–7 Lifelines, Logical Calls Only)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_4_sequence.png`
- **OOSE Rules:** Underlined **`obj:Class`** lifeline headers, thin vertical **passive activation bars**, zero UI click clutter, `[guard]` conditions in square brackets, `* [iteration]` prefix for loops, `<<create>>` for `JobRecord`, dashed return arrows **only** when a returned object feeds downstream calls.

### Lifelines (7 Total, Left to Right)
1. `:Content Creator` *(Actor)*
2. `router:FastAPIRouter`
3. `jm:JobManager`
4. `runner:PipelineRunner`
5. `wiki:WikidataClient`
6. `gate:VKOSGate`
7. `gen:ScriptEngine`

### Ordered Logical Message Calls (14 Messages)
1. `:Content Creator` → `router:FastAPIRouter`: `submit_job(file, style, backend, force_fallback)`
2. **Combined Fragment `alt` *(Upload & Security Validation)*:**
   - **`[invalid token / rate limit / > 100 MB / bad magic bytes]`:**
     - `router:FastAPIRouter` `-->>` `:Content Creator`: `HTTP Error (401 / 413 / 415 / 422 / 429 / 503)`
   - **`[else: valid request]`:**
     - `router:FastAPIRouter` → `jm:JobManager`: `create_job(media_path, options)`
     - `jm:JobManager` → `jm:JobManager` *(or `<<create>> job:JobRecord`)*: `<<create>> JobRecord(SUBMITTED)` & dispatch worker
     - `router:FastAPIRouter` `-->>` `:Content Creator`: `202 Accepted (JobStatusResponse)`
     - `jm:JobManager` → `runner:PipelineRunner`: `run(media_path, sample_id, options, progress_callback)` *(under `_GPU_EXECUTION_LOCK` on CUDA)*
3. `runner:PipelineRunner` → `runner:PipelineRunner` *(self)*: Stages `01–06` Perception (`detect()`, `[VIDEO]` `track()`, `extract_text()`, `generate_all_candidates()`)
4. **Combined Fragment `loop` `* [for query in candidateQueries]`:**
   - `runner:PipelineRunner` → `wiki:WikidataClient`: `search_entities(query, limit=5)`
   - `wiki:WikidataClient` `-->>` `runner:PipelineRunner`: `KnowledgeCandidate[]`
5. `runner:PipelineRunner` → `runner:PipelineRunner` *(self)*: Stages `08–10` `resolve()`, `verify()` (OpenCLIP `ViT-B-32`), `extract()` (`13 CORE` `VKOSFeatures`)
6. `runner:PipelineRunner` → `gate:VKOSGate`: `decide(features, candidate_gen, entity_res, visual_verif)`
7. `gate:VKOSGate` `-->>` `runner:PipelineRunner`: `vkosDecision: VKOSDecision` (`ENRICH | SKIP | UNKNOWN`)
8. **Combined Fragment `alt` *(Conditional Knowledge Enrichment)*:**
   - **`[vkosDecision.decision == ENRICH and selected_candidate != None]`:**
     - `runner:PipelineRunner` → `wiki:WikidataClient`: `get_entity_details(selected_candidate.qid)`
     - `wiki:WikidataClient` `-->>` `runner:PipelineRunner`: `entityDetails` → `EnrichmentResult`
   - **`[else: SKIP or UNKNOWN]`:**
     - `runner:PipelineRunner` → `runner:PipelineRunner` *(self)*: Bypass external lookup (`enrichment = None`)
9. **Combined Fragment `alt` *(Script Generation Backend)*:**
   - **`[local_gpu & mode in {auto, qwen} & !force_fallback]`:**
     - `runner:PipelineRunner` → `runner:PipelineRunner` *(self)*: Release perception CUDA VRAM & empty cache
     - `runner:PipelineRunner` → `gen:ScriptEngine`: `generate(modality, vkos_decision, enrichment, style, images)` *(4-bit Qwen2.5-VL-3B)*
   - **`[else: force_fallback or local_cpu or Qwen error]`:**
     - `runner:PipelineRunner` → `gen:ScriptEngine`: `generate(..., force_fallback=True)` *(GroundedScriptFallback)*
10. `gen:ScriptEngine` `-->>` `runner:PipelineRunner`: `script: GeneratedScript`
11. `runner:PipelineRunner` `-->>` `jm:JobManager`: `result: PipelineResult (COMPLETED, 100%)`
12. `:Content Creator` → `router:FastAPIRouter`: `get_job_results(job_id)` *(after status poll `== COMPLETED`)*
13. `router:FastAPIRouter` `-->>` `:Content Creator`: `PipelineResult (script, vkos_decision, provenance)`

---

## Fig 6.5 — Swimlane Activity Diagram (4 Vertical Swimlanes)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_5_activity.png`
- **OOSE Rules:** Vertical swimlanes, rounded/elongated-oval activities, solid initial node (`●`), bull's-eye final node (`◉`), heavy horizontal fork/join synchronization bars for concurrent perception cues, and mutually exclusive `[guard]` / `[else]` diamond exits.

### 4 Vertical Swimlane Partitions (Left to Right)
1. **Lane 1:** `Content Creator`
2. **Lane 2:** `API & Security Gateway`
3. **Lane 3:** `13-Stage Pipeline Engine`
4. **Lane 4:** `Wikidata Service`

### Control Flow Sequence (13 Grouped Activities)
1. *(Lane 1)* **Initial Node (`●`)** → **Action 1:** `Submit Media, Narration Style & Backend`
2. *(Lane 2)* → **Action 2:** `Validate Token, Rate Limit, Magic Bytes & Size (≤ 100 MB)`
3. *(Lane 2)* → **Decision Diamond 1:** `[Valid Request?]`
   - `[invalid]` → **Action 3:** `Return HTTP Error (401/413/415/422/429/503)` → **Final Node (`◉`)**
   - `[else: valid]` → **Action 4:** `Create JobRecord, Stage CSPRNG Media & Queue Worker` *(also notifies client `202 Accepted`)*
4. *(Lane 3)* → **Action 5:** `Prepare Media & Keyframes` *(RGB load `[IMAGE]`, or ByteTrack + 6-ratio panning keyframes `[VIDEO]`)*
5. *(Lane 3)* → **Fork Synchronization Bar (`▬▬▬`)** *(parallel perceptual cues)*:
   - Branch A — **Action 6a:** `Detect Objects (Grounding DINO + SemanticFusion)` *(with tracking alignment if video)*
   - Branch B — **Action 6b:** `Extract Scene OCR & Filter Watermarks (EasyOCR)`
   → **Join Synchronization Bar (`▬▬▬`)** → **Action 7:** `Fuse Perceptual Evidence & Propose Entity Candidates`
6. *(Lane 3 → Lane 4 → Lane 3)* → **Action 8:** `Query Wikidata Candidates & Compute OpenCLIP Resolution Scores` *(Lane 4 returns `KnowledgeCandidate[]`)*
7. *(Lane 3)* → **Action 9:** `Extract 13 CORE VKOS Features & Evaluate Tripartite Gate`
8. *(Lane 3)* → **Decision Diamond 2:** `[vkosDecision == ENRICH?]`
   - `[vkosDecision == ENRICH]` → *(Lane 4)* **Action 10a:** `Fetch Entity Claims & Build Grounded Facts (Wikidata QID)`
   - `[else: SKIP / UNKNOWN]` → *(Lane 3)* **Action 10b:** `Withhold External Enrichment (Observational Grounding Only)`
9. *(Merge → Lane 3)* → **Decision Diamond 3:** `[GPU Qwen Mode Active?]`
   - `[local_gpu & auto/qwen & !force_fallback]` → **Action 11a:** `Release Perception VRAM & Generate Script via Qwen2.5-VL-3B` *(note: automatic fallback branch on exception)*
   - `[else: fallback / force_cpu]` → **Action 11b:** `Generate Script via GroundedScriptFallback`
10. *(Merge → Lane 3)* → **Action 12:** `Assemble ProvenanceRecord & Persist PipelineResult JSON`
11. *(Lane 2 → Lane 1)* → **Action 13:** `Deliver Script, Bounding Boxes, VKOS Audit & Telemetry` → **Final Node (`◉`)**
