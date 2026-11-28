# Scriptify — PESU OOSE StarUML Blueprint (Phase R1.6)

> **Source & Notation Alignment:** Follows PES University OOSE (`UQ25CA654A`) executive UML rules (`docs/report/PESU_OOSE_DIAGRAM_RUBRIC.md`). Every class, attribute, method signature, and workflow is verified against the frozen `scriptify/` codebase with runtime tuning parameters, helper locks, and internal config noise omitted for architectural clarity. Do NOT place `Fig X.X — ...` titles inside exported StarUML PNGs (add centered captions below images in Word).

---

## Global StarUML Canvas & Export Settings

- **Color Palette:** White box fill (`#FFFFFF`), navy headers (`#1F3A5F`, `#FFFFFF` header text), slate borders (`#475569`), dark ink (`#0F172A`).
- **Typography:** Minimum `12pt` body labels and `13pt` bold headers so diagrams remain crisp when scaled to `6.25"` Word width.
- **Export Path:** `File → Export Diagram As → PNG` (`Zoom 200%` / white background) into `docs/report/assets/diagrams/` using the exact target filename below each figure.

---

## Fig 6.2 — Use Case Diagram

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_2_use_case.png`
- **System Boundary (`UMLSubject`):** `Scriptify`

### Actors (3 Stick-Figure Actors Outside Boundary)
| Actor | Side | Role |
|---|---|---|
| `Content Creator` | Left | Submits image or video media, selects narration style, and retrieves grounded scripts |
| `Research Evaluator` | Left | Audits bounding boxes, VKOS gating decisions, and provenance records |
| `Wikidata Knowledge Service` | Right | External HTTP knowledge base returning entity candidates and verified factual claims |

### Logical Use Cases (9 Total Inside System Boundary)
| ID | Use Case Oval Label | Relationship / Role |
|---|---|---|
| `UC-1` | **Upload Media** | Base upload use case (associated with `Content Creator`) |
| `UC-1a` | **Upload Image** | Specialization of `Upload Media` |
| `UC-1b` | **Upload Video** | Specialization of `Upload Media` |
| `UC-2` | **Validate Media Request** | Schema, content-header, and request validation |
| `UC-3` | **Authenticate Access Token** | Optional header token verification when enabled |
| `UC-4` | **Execute Multimodal Pipeline** | Core visual perception, entity resolution, and orchestration |
| `UC-5` | **Evaluate VKOS Selective Gate** | Extracts 13 CORE features and classifies `ENRICH`, `SKIP`, or `UNKNOWN` |
| `UC-6` | **Enrich Entity via Wikidata** | Fetches verified entity claims (`Wikidata Knowledge Service`) |
| `UC-7` | **Generate & Audit Script** | Produces grounded script and exposes telemetry & provenance (`Content Creator` + `Research Evaluator`) |

### StarUML Connectors (Strict UML Arrow Directions)
1. **Associations (Solid line):**
   - `Content Creator` — `UC-1` (`Upload Media`), `UC-7` (`Generate & Audit Script`)
   - `Research Evaluator` — `UC-7` (`Generate & Audit Script`)
   - `UC-6` (`Enrich Entity via Wikidata`) — `Wikidata Knowledge Service` *(plus candidate search from `UC-4`)*
2. **Generalization (Solid line + hollow triangle pointing FROM child TO parent):**
   - `UC-1a` (`Upload Image`) `--|>` `UC-1` (`Upload Media`)
   - `UC-1b` (`Upload Video`) `--|>` `UC-1` (`Upload Media`)
3. **`<<include>>` (Dashed arrow pointing FROM base TO included):**
   - `UC-1` (`Upload Media`) `..> <<include>> ..>` `UC-2` (`Validate Media Request`)
   - `UC-1` (`Upload Media`) `..> <<include>> ..>` `UC-4` (`Execute Multimodal Pipeline`)
   - `UC-4` (`Execute Multimodal Pipeline`) `..> <<include>> ..>` `UC-5` (`Evaluate VKOS Selective Gate`)
   - `UC-4` (`Execute Multimodal Pipeline`) `..> <<include>> ..>` `UC-7` (`Generate & Audit Script`)
4. **`<<extend>>` (Dashed arrow pointing FROM extension TO base, with `[condition]` note):**
   - `UC-3` (`Authenticate Access Token`) `..> <<extend>> ..>` `UC-1` (`Upload Media`) — `[Access Token Enabled]`
   - `UC-6` (`Enrich Entity via Wikidata`) `..> <<extend>> ..>` `UC-5` (`Evaluate VKOS Selective Gate`) — `[decision == ENRICH]`

---

## Fig 6.3 — Class Diagram (8 Core OOSE Classes)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_3_class_diagram.png`
- **OOSE Formatting Rules in StarUML:**
  - Enable **Show Stereotype**, **Show Visibility** (`+` / `-`), **Show Type**, and **Show Operation Signature**.
  - **3 Compartments per class:** **Bold Centered Capitalized** class name (with OOSE stereotype above), `1–4` domain attributes, and `2–4` clean operations.
  - Place **explicit multiplicities at BOTH ends** of every relationship.

### Core Classes by OOSE Role

#### 1. `<<control>> JobManager`
- **Attributes:**
  - `+ jobs_dir: Path`
  - `+ uploads_dir: Path`
  - `+ backend: ExecutionBackend`
- **Operations:**
  - `+ create_job(media_path: Path, options: Dict): JobStatusResponse`
  - `+ get_status(job_id: str): JobStatusResponse`
  - `+ get_result(job_id: str): PipelineResult`
  - `+ count_active_jobs(): int`

#### 2. `<<control>> <<abstract>> ExecutionBackend`
- **Attributes:** *(Abstract interface — leave attribute compartment empty)*
- **Operations (italic / abstract):**
  - `+ validate_availability(): Tuple[bool, str]`
  - `+ submit_job(job_id: str, media_path: Path, options: Dict): str`
  - `+ check_status(job_id: str): JobStatusResponse`
  - `+ get_result(job_id: str): PipelineResult`

#### 3. `<<control>> LocalGPUBackend`
- **Attributes:**
  - `+ jobs_state: Dict[str, JobStatusResponse]`
  - `+ results_dir: Path`
- **Operations:**
  - `+ validate_availability(): Tuple[bool, str]`
  - `+ submit_job(job_id: str, media_path: Path, options: Dict): str`
  - `+ check_status(job_id: str): JobStatusResponse`
  - `+ get_result(job_id: str): PipelineResult`

#### 4. `<<control>> PipelineRunner`
- **Attributes:**
  - `+ detector: EnsembleGrounder`
  - `+ wiki_client: WikidataClient`
  - `+ vkos_gate: VKOSGate`
  - `+ script_engine: ScriptEngine`
- **Operations:**
  - `+ PipelineRunner()`
  - `+ run(media_path: Path, sample_id: str, options: Dict): PipelineResult`

#### 5. `<<control>> EnsembleGrounder`
- **Attributes:**
  - `+ dino_detector: ObjectDetector`
  - `+ vlm_grounder: VLMGrounder`
- **Operations:**
  - `+ detect(image: Image, text_prompt: str): List[Detection]`
  - `+ release_vram(): None`

#### 6. `<<control>> VKOSGate`
- **Attributes:**
  - `+ threshold: float`
  - `- _model_path: Optional[Path]`
- **Operations:**
  - `+ VKOSGate(model_path: Optional[Path], threshold: float)`
  - `+ decide(features: VKOSFeatures, entity_res: EntityResolution, visual_verif: VisualVerification): VKOSDecision`

#### 7. `<<boundary>> WikidataClient`
- **Attributes:**
  - `+ cache_dir: Path`
  - `+ timeout: float`
  - `+ max_retries: int`
- **Operations:**
  - `+ search_entities(query: str, limit: int): List[KnowledgeCandidate]`
  - `+ get_entity_details(qid: str): Dict[str, Any]`

#### 8. `<<control>> ScriptEngine`
- **Attributes:**
  - `- _fallback: GroundedScriptFallback`
- **Operations:**
  - `+ generate(modality: Modality, vkos_decision: VKOSDecision, enrichment: Optional[EnrichmentResult], style: str): GeneratedScript`
  - `+ build_prompt(modality: Modality, vkos_decision: VKOSDecision, enrichment: Optional[EnrichmentResult], style: str): str`

*(Optional DTO note in corner: `PipelineRunner (1) ..> <<creates>> ..> (1) <<entity>> PipelineResult` holding `script`, `vkos_decision`, `enrichment`, and `provenance`.)*

### Exact Relationships & Both-End Multiplicities
| Source (`End 1`) | UML Relationship | Target (`End 2`) | Role / Note |
|---|---|---|---|
| `LocalGPUBackend` | Generalization (`--\|>`) | `ExecutionBackend` | Realizes abstract execution strategy |
| `JobManager` (`1`) | Aggregation (`o-->`) | `ExecutionBackend` (`1`) | `+ backend` delegates execution |
| `LocalGPUBackend` (`1`) | Dependency (`..>`) | `PipelineRunner` (`0..*`) | Dispatches queued pipeline runs |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `EnsembleGrounder` (`1`) | `+ detector` |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `WikidataClient` (`1`) | `+ wiki_client` |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `VKOSGate` (`1`) | `+ vkos_gate` |
| `PipelineRunner` (`1`) | Composition (`*-->`) | `ScriptEngine` (`1`) | `+ script_engine` |

---

## Fig 6.4 — Sequence Diagram (7 Lifelines, 13 Logical Calls)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_4_sequence.png`
- **OOSE Rules:** Underlined **`obj:Class`** lifeline headers, thin passive **activation bars**, `[guard]` conditions in square brackets, `* [iteration]` prefix for loops, dashed returns only when forwarded downstream.

### Lifelines (7 Total, Left to Right)
1. `:Content Creator` *(Actor)*
2. `router:APIRouter`
3. `jm:JobManager`
4. `runner:PipelineRunner`
5. `wiki:WikidataClient`
6. `gate:VKOSGate`
7. `gen:ScriptEngine`

### Ordered Logical Message Calls (13 Messages, 1 Loop, 2 `alt` Fragments)
1. `:Content Creator` → `router:APIRouter`: `submit_job(media, style, options)`
2. `router:APIRouter` → `router:APIRouter` *(self)*: `validate_request()` *(returns `Validation Error Response` to `:Content Creator` if invalid)*
3. `router:APIRouter` → `jm:JobManager`: `create_job(media_path, options)`
4. `jm:JobManager` → `runner:PipelineRunner`: `run(media_path, sample_id, options)` *(dispatched asynchronously; `router` returns job handle)*
5. `runner:PipelineRunner` → `runner:PipelineRunner` *(self)*: `extract_perceptual_cues()` *(detection, tracking, OCR, candidates)*
6. **Combined Fragment `loop` `* [for query in candidateQueries]`:**
   - `runner:PipelineRunner` → `wiki:WikidataClient`: `search_entities(query, limit)`
   - `wiki:WikidataClient` `-->>` `runner:PipelineRunner`: `KnowledgeCandidate[]`
7. `runner:PipelineRunner` → `runner:PipelineRunner` *(self)*: `resolve_and_verify()` *(OpenCLIP verification & 13 CORE VKOS features)*
8. `runner:PipelineRunner` → `gate:VKOSGate`: `decide(features, entity_res, visual_verif)`
9. `gate:VKOSGate` `-->>` `runner:PipelineRunner`: `vkosDecision: VKOSDecision`
10. **Combined Fragment `alt` *(Conditional Knowledge Enrichment)*:**
    - **`[decision == ENRICH]`:**
      - `runner:PipelineRunner` → `wiki:WikidataClient`: `get_entity_details(qid)`
      - `wiki:WikidataClient` `-->>` `runner:PipelineRunner`: `EnrichmentResult`
    - **`[else]`:**
      - `runner:PipelineRunner` → `runner:PipelineRunner` *(self)*: `withhold_enrichment()`
11. **Combined Fragment `alt` *(Script Generation Mode)*:**
    - **`[GPU Mode]`:**
      - `runner:PipelineRunner` → `gen:ScriptEngine`: `generate(modality, vkos_decision, enrichment, style)`
    - **`[Fallback Mode]`:**
      - `runner:PipelineRunner` → `gen:ScriptEngine`: `generate(..., force_fallback=True)`
12. `gen:ScriptEngine` `-->>` `runner:PipelineRunner`: `script: GeneratedScript`
13. `runner:PipelineRunner` `-->>` `jm:JobManager`: `PipelineResult` → `router:APIRouter` delivers `Script & Provenance` to `:Content Creator`

---

## Fig 6.5 — Swimlane Activity Diagram (4 Vertical Swimlanes)

- **Target Output PNG:** `docs/report/assets/diagrams/fig_6_5_activity.png`
- **OOSE Rules:** 4 vertical swimlanes, elongated-oval activities, solid initial node (`●`), bull's-eye final node (`◉`), heavy fork/join synchronization bars for parallel visual/OCR cues, and mutually exclusive `[guard]` / `[else]` diamond branches.

### 4 Vertical Swimlane Partitions (Left to Right)
1. **Lane 1:** `Content Creator`
2. **Lane 2:** `Service Layer`
3. **Lane 3:** `Business Pipeline`
4. **Lane 4:** `Wikidata Service`

### Control Flow Sequence (12 Concise Activities)
1. *(Lane 1)* **Initial Node (`●`)** → **Activity 1:** `Submit Media & Narration Style`
2. *(Lane 2)* → **Activity 2:** `Validate Request & Access Policy`
3. *(Lane 2)* → **Decision Diamond 1:** `[Valid Request?]`
   - `[invalid]` → **Activity 3:** `Return Validation Error` → **Final Node (`◉`)**
   - `[else]` → **Activity 4:** `Create Job Record & Dispatch Worker`
4. *(Lane 3)* → **Activity 5:** `Prepare Media & Keyframes`
5. *(Lane 3)* → **Fork Synchronization Bar (`▬▬▬`)** *(parallel perceptual cues)*:
   - Branch A — **Activity 6:** `Detect & Track Visual Objects`
   - Branch B — **Activity 7:** `Extract Scene OCR Cues`
   → **Join Synchronization Bar (`▬▬▬`)** → **Activity 8:** `Propose Candidate Entities`
6. *(Lane 4)* → **Activity 9:** `Search Entity Candidates`
7. *(Lane 3)* → **Activity 10:** `Verify Candidate & Score VKOS Gate`
8. *(Lane 3)* → **Decision Diamond 2:** `[decision == ENRICH?]`
   - `[ENRICH]` → *(Lane 4)* **Activity 11:** `Fetch Verified Entity Claims`
   - `[else]` → *(Merge downstream — omit enrichment)*
9. *(Merge → Lane 3)* → **Activity 12:** `Generate Grounded Script (VLM / Fallback)`
10. *(Lane 2 → Lane 1)* → `Deliver Script & Provenance` (merge or flow from Activity 12 via Service Layer) → **Final Node (`◉`)**
