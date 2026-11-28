# PESU OOSE (`UQ25CA654A`) Diagram & Print Rubric Reference

> **Purpose:** Authoritative executive design and UML/DFD notation rubric applied across Chapters 5–6 of the Scriptify project report (`docs/report/`), aligning every figure cleanly with PES University OOSE guidelines while preserving Scriptify's real codebase architecture.

---

## 1. Global Visual & Word Print Standards (Chapters 5–6)

1. **No Duplicate Titles Inside Images:** Never place a `Fig X.X — ...` header inside `.drawio` or StarUML PNGs; PESU Word formatting places numbered captions centered **below** each figure.
2. **Print-Legible Canvas Sizing (`<= 1240px` width):** Keep every diagram canvas width `<= 1240px` so exported PNGs scale cleanly onto a `6.25"` Word page without shrinking text below readable print size.
3. **Typography:** Use minimum `12pt` (`12px`) body text and `13pt` (`13px`) bold headers.
4. **High-Contrast Pure Monochrome Palette:** Pure white box fill (`#FFFFFF`), pure black primary headers (`fillColor=#000000`, `fontColor=#FFFFFF`), crisp black borders and arrows (`#000000`), charcoal secondary dividers (`#333333`), neutral grayscale accents (`#F2F2F2` external/highlight fills, `#FAFAFA` / `#FFFFFF` swimlane bodies), and `#000000` text. Every `swimlane` header explicitly uses pure black fill (`#000000`) paired with white text (`#FFFFFF`).
5. **Clean Connector Routing & Restraint:** Orthogonal edges (`edgeStyle=orthogonalEdgeStyle`) travel strictly along open whitespace corridors with zero arrow segments crossing non-endpoint boxes. Communicate architectural structure and domain contracts — omit rate limits, byte caps, helper lock variables, source filenames, and prose notes inside diagrams.

---

## 2. Canonical 4-Layer System Architecture Naming (Fig 5.1)

Every architectural reference and `Fig 5.1` must use these exact 4 layer headings from top to bottom:
1. **`Presentation Layer`** — Web Studio UI, Pipeline Telemetry View, Script & Audit Display
2. **`Service Layer`** — REST API Endpoints, Security & Validation Middleware, Job Dispatch Service
3. **`Business Layer`** — Media Prep & Perception, Entity Resolution & Verification, VKOS Selective Gate, Grounded Script Generator
4. **`Data Layer`** — Job & Result Document Store (JSON), Uploaded Media Store, Local Model Weights & Cache, Wikidata Knowledge Service (External)

---

## 3. Diagram-by-Diagram OOSE Notation Rules

| Figure | Diagram Type | Required PESU / OOSE Standard | Applied to Scriptify |
|---|---|---|---|
| **Fig 5.1** | System Architecture | Canonical 4-layer architecture (`<= 15` blocks), strict top-down flow + clean return paths; zero code filenames, lock names, or rate limits. | Exact 4 layers: **`Presentation Layer`**, **`Service Layer`**, **`Business Layer`**, **`Data Layer`** (14 cohesive subsystems with external Wikidata integration). |
| **Fig 5.2** | Level-0 Context DFD | Single central `ellipse` (`0.0 Scriptify System`), 4 rectangular external entities ONLY, 8 concise domain-level data-flow arrows. | `0.0 Scriptify System` bounded by `Content Creator`, `Research Evaluator`, `Wikidata Knowledge Service`, and `Local Model & Job Store`. |
| **Fig 6.1** | ML Process Flow | Uniform 2-row flow (`8` aligned methodology blocks, `<= 3` short lines/box); no bottom essay box or internal experiment file paths. | `Multi-Dataset Collection` → `Strict Data Partitioning` → `Multimodal Evidence Extraction` → `VKOS Feature Engineering` → `Human Ground-Truth Annotation` → `Model Training & Stratified CV` → `Selective Gating Policy` → `End-to-End Live Ablation`. |
| **Fig 6.2** | Use Case Diagram | `3` stick-figure actors outside boundary (`Content Creator`, `Research Evaluator` left; `Wikidata Knowledge Service` right); `8–9` use cases; `<<include>>`, `<<extend>>` (`[condition]`), Generalization (`--\|>`). | `Upload Image` / `Upload Video` `--\|>` `Upload Media`; `Authenticate Access Token` extends `Upload Media` (`[Access Token Enabled]`); `Enrich Entity via Wikidata` extends `Evaluate VKOS Selective Gate` (`[decision == ENRICH]`). |
| **Fig 6.3** | Class Diagram | `8` real classes tagged by OOSE stereotype (`<<boundary>>`, `<<control>>`, `<<entity>>`); 3 compartments (`3–4` domain attributes, `2–4` clean methods); `+`/`-` visibility; **multiplicities at BOTH ends**. | `JobManager`, `ExecutionBackend <<abstract>>`, `LocalGPUBackend`, `PipelineRunner`, `EnsembleGrounder`, `VKOSGate`, `WikidataClient`, `ScriptEngine` (plus optional `<<entity>> PipelineResult` contract). |
| **Fig 6.4** | Sequence Diagram | `7` lifelines max with underlined `obj:Class` headers, passive activation bars, `12–13` logical calls, `* [iteration]` loop, 2 `alt` fragments (`[ENRICH]` vs `[else]`; `[GPU Mode]` vs `[Fallback Mode]`). | `:Content Creator` → `router:APIRouter` → `jm:JobManager` → `runner:PipelineRunner` → `wiki:WikidataClient` → `gate:VKOSGate` → `gen:ScriptEngine` (returns `Validation Error Response` when invalid). |
| **Fig 6.5** | Activity Diagram | `4` vertical swimlanes; `11–12` concise activities; start `●`, final `◉`, fork/join bars for concurrent perception cues, mutually exclusive `[guard]` / `[else]` branches. | `Content Creator` \| `Service Layer` \| `Business Pipeline` \| `Wikidata Service`. |
| **Fig 6.6** | Document Structure | Core runtime JSON Data Objects ONLY (`6–7` attribute/type cards, `0` methods), `[PK]`/`[FK]`/`[EMBED]` key tags, `>= 75px` routing channels. | `JobDocument` → `PipelineResult` → `GeneratedScript`, `VKOSDecision`, `EnrichmentResult`, `ProvenanceRecord` → `VKOSFeatures` (13 CORE keys). |
