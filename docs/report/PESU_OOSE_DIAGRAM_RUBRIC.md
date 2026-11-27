# PESU OOSE (`UQ25CA654A`) Diagram & Print Rubric Reference

> **Purpose:** Authoritative formatting and UML/DFD notation checklist applied across Chapters 5–6 of the Scriptify project report (`docs/report/`), aligning every figure cleanly with PES University OOSE guidelines while preserving Scriptify's real codebase architecture.

---

## 1. Global Visual & Word Print Standards (Chapters 5–6)

1. **No Duplicate Titles Inside Images:** Never place a `Fig X.X — ...` header inside `.drawio` or StarUML PNGs; PESU Word formatting places numbered captions centered **below** each figure.
2. **Print-Legible Canvas Sizing (`<= 1280px` width):** Target `1100–1260px` canvas width so exported PNGs fit cleanly inside a `6.25"` Word page width without text shrinking below readable print size.
3. **Typography:** Use minimum `11.5–12pt` (`12px`) body text and `12.5–13pt` (`13px`) bold headers.
4. **High-Contrast Monochrome / Navy-Slate Palette:** White box fill (`#FFFFFF`), navy primary headers (`fillColor=#1F3A5F`, `fontColor=#FFFFFF`), slate borders (`#475569`), soft light body tint (`#F8FAFC` / `#E2E8F0`). Every `swimlane` header explicitly uses dark fill (`#1F3A5F`) paired with white text (`#FFFFFF`).
5. **Clean Connector Routing:** Orthogonal edges (`edgeStyle=orthogonalEdgeStyle`) travel strictly along open `>= 60px` whitespace corridors when carrying labels, with zero arrow segments crossing non-endpoint boxes.

---

## 2. Diagram-by-Diagram OOSE Notation Rules

| Figure | Diagram Type | Required PESU / OOSE Standard | Applied to Scriptify |
|---|---|---|---|
| **Fig 5.1** | System Architecture | **Hybrid Layered + Client-Server + Pipe-and-Filter** across 4 tiers (`12–16` logical subsystems); no `.py` paths, regexes, or private `_helper()` names. | Client Presentation (3 blocks) → API & Security Gateway (4 blocks) → Orchestration & Persistence (3 blocks) → 13-Stage Pipe-and-Filter Engine (5 logical stage blocks) + 2 External blocks (`Wikidata`, `Local Model Store`). |
| **Fig 5.2** | Level-0 Context DFD | **Single central bubble (`ellipse`)** `0.0 Scriptify System`; rectangular external entities ONLY (no stick figures or internal decomposition); named directional I/O data flows. | Central `0.0 Scriptify System` ellipse surrounded by `Content Creator`, `Research Evaluator`, `Wikidata Knowledge Service`, and `Local Model & Job Store` connected by 8 directional data-flow arrows. |
| **Fig 6.1** | ML Process Flow | Uniform abstraction level (`8–10` aligned methodology blocks), orthogonal perimeter routing without box crossings, compact invariants bar (no Ch. 8 result dumps). | `Multi-Dataset Ingestion [10,000]` → `DEV / Sealed TEST Split [1,500]` → `Evidence Extraction` → `13 CORE Features` → `Human Labeling [N=195]` → `5-Fold CV & 80/20 Eval` → `Frozen VKOS Gate [τ=0.50]` → `3-Arm Live Ablation [N=30]` + bottom invariants bar. |
| **Fig 6.2** | Use Case Diagram | Stick-figure actors outside boundary (`Content Creator`, `Research Evaluator` left; `Wikidata Service` right); `8–10` use cases; `<<include>>` base→included; `<<extend>>` extension→base (`[condition]`); Generalization (`--\|>`). | `Upload Image` / `Upload Video` `--\|>` `Upload Media`; `Upload Media` includes validation & pipeline; `Authenticate Access Token` extends `Upload Media`; `Enrich Entity` extends `VKOS Gate`; `Generate Grounded Script` included in pipeline. |
| **Fig 6.3** | Class Diagram | `7–9` classes tagged by OOSE stereotype (`<<boundary>>`, `<<control>>`, `<<entity>>`); 3 compartments (**Bold Centered Capitalized** name, `3–6` key attributes, `3–5` core public/key methods); `+`/`-`/`#` visibility; **multiplicities at BOTH ends**. | `WikidataClient`, `JobManager`, `ExecutionBackend <<abstract>>`, `LocalGPUBackend`, `PipelineRunner`, `EnsembleGrounder`, `VKOSGate`, `ScriptEngine`, `PipelineResult`. |
| **Fig 6.4** | Sequence Diagram | `6–7` lifelines max with underlined `obj:Class` headers; thin passive activation bars; `12–16` logical messages (zero UI clicks); `[guard]`, `* [iteration]`, `<<create>>`; dashed returns only when passed onward; `alt` fragments. | `creator:ContentCreator` → `router:APIRouter` → `jm:JobManager` (`<<create>> job:JobRecord`) → `runner:PipelineRunner` → `gate:VKOSGate` → `wiki:WikidataClient` → `gen:ScriptEngine`. |
| **Fig 6.5** | Activity Diagram | `4` vertical swimlanes; `11–14` elongated-oval activities; solid start `●`, bull's-eye final `◉`, fork/join bars for parallel perception cues, and mutually exclusive `[guard]` / `[else]` diamond branches. | `Content Creator` \| `API & Security Gateway` \| `13-Stage Pipeline Engine` \| `Wikidata Service`. |
| **Fig 6.6** | Document Structure | Attribute-only **Data Objects** (zero methods), explicit `[PK]` / `[FK]` key tags, nested JSON Data Tree composition (`<= 1260px` width, `>= 70px` label channels). | Production Tree (`JobRecord` → `PipelineResult` → `GeneratedScript`, `VKOSDecision`, `EnrichmentResult`, `ProvenanceRecord`) + Evaluation/Ablation Tree (`VKOSHumanLabelRecord`, `AblationSampleRecord` → `ArmResult`) linked to shared `VKOSFeatures (13 CORE)`. |
