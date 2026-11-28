# Scriptify — Capstone Phase-1 Presentation Speaker Script

> Auto-generated from slide speaker notes.

## Slide 1: Title Slide

Welcome the panel and introduce the project. Scriptify is a 13-stage selective multimodal grounding pipeline that decides when to enrich a visual entity with structured knowledge from Wikidata versus when to skip unnecessary lookups. This Phase-1 presentation covers the architecture, the VKOS tripartite gate, experimental validation on 195 human-annotated samples and 90 live GPU runs, and our security-hardened web deployment. Likely question: Why not use a larger VLM like GPT-4V? Answer: Our 4-bit NF4 Qwen2.5-VL-3B fits in 3.58 GB VRAM, runs fully offline on a consumer RTX 3060, and the selective gate avoids the hallucination problem entirely by withholding enrichment for unverifiable entities.

---

## Slide 2: Executive Abstract & Phase-1 Impact

This slide previews the four headline results. The 13-stage pipeline chains open-vocabulary detection, multi-object tracking, scene-text OCR, OpenCLIP visual verification, Wikidata entity resolution, and the novel VKOS tripartite gate before generating grounded scripts with a local 4-bit NF4 Qwen2.5-VL-3B. The gate cut Wikidata lookups by 66.7 percent while achieving 93.3 percent SKIP specificity in live ablation. All 52 automated tests pass and the web layer has zero runtime CVEs. Likely question: What is SKIP specificity? Answer: It measures how accurately the gate withholds enrichment for entities that truly should not be enriched—14 out of 15 true SKIPs were correctly identified by Arm C.

---

## Slide 3: Problem Context & Proposed Solution

Frame the problem in three acts. First, ungrounded vision-language models like those benchmarked in POPE [12] hallucinate factual claims about rare wildlife and vehicles because they lack external verification. Second, retrieval-augmented approaches that always fetch knowledge waste API calls on generic objects like desks, trees, and roads—this is the over-search problem. Third, Scriptify's VKOS gate provides a principled middle path: it scores 13 perceptual features across 6 dimensions and routes entities to ENRICH, SKIP, or UNKNOWN with 93.3 percent specificity. Likely question: How does UNKNOWN differ from SKIP? Answer: SKIP generates a pure visual script; UNKNOWN honestly abstains from naming the entity, preventing hallucination when confidence is insufficient.

---

## Slide 4: Literature Survey & Research Gap

Walk through the four literature themes mapped to our twelve IEEE references. Perception anchors on Grounding DINO for open-vocabulary detection, ByteTrack for multi-object tracking, and CRAFT for scene-text extraction. Vision-language alignment uses CLIP and OpenCLIP for visual verification, while Qwen2.5-VL with QLoRA-style 4-bit quantization powers the local VLM. Adaptive RAG covers Lewis et al.'s foundational RAG, Self-RAG's reflection tokens, FLARE's active retrieval, and POPE's hallucination benchmark. Wikidata provides the structured knowledge base with 100M+ items. The key gap: no prior system combines selective retrieval gating with grounded local VLM generation. Likely question: Why not use Self-RAG's self-reflection? Answer: Self-RAG operates at the token level during generation; VKOS gates entire entities before generation, which is complementary.

---

## Slide 5: Requirements (SRS / FURPS) & Verified Stack

Cover the requirements chapter. Twelve functional requirements span the full pipeline from FR-01 open-vocabulary detection through FR-12 honest provenance logging. Non-functional requirements follow the FURPS framework: Functionality covers the 13-stage grounding pipeline; Usability includes responsive mobile UI with zero horizontal overflow at 390 by 844 pixels; Reliability demands deterministic fallback when Qwen fails; Performance targets sub-120-second median latency on a single RTX 3060; Supportability ensures reproducible builds with frozen SHA-256 artifacts. The stack card shows exact verified versions. Likely question: Why FastAPI over Django? Answer: FastAPI's async ASGI model handles concurrent GPU job submissions with thread-safe execution locks without Django's ORM overhead, and Pydantic provides schema validation natively.

---

## Slide 6: Canonical Four-Layer System Architecture

Present the canonical four-layer architecture diagram. The Presentation Layer handles the FastAPI web endpoints and responsive Jinja2 UI. The Service Layer orchestrates job lifecycle, threading, and the GPU execution lock. The Business Layer contains the 13-stage perception-to-generation pipeline—Grounding DINO, ByteTrack, EasyOCR, OpenCLIP, Wikidata client, VKOS gate, and Qwen2.5-VL engine. The Data Layer manages the unstructured JSON document store and frozen model artifacts. The VRAM handoff card highlights how perception models are explicitly offloaded with gc.collect and torch.cuda.empty_cache before Qwen loads, keeping peak allocation at 3,670.3 MB. Likely question: Why not use model parallelism? Answer: The RTX 3060 has only 12 GB; sequential offloading is simpler and guaranteed to fit, with zero OOMs across all 90 ablation runs.

---

## Slide 7: System Context (DFD) & UML Use Cases

Show the two complementary views side by side. The Level-0 Context DFD identifies three external entities—Content Creator, Wikidata SPARQL Endpoint, and the Local File System—with data flows entering and leaving the central Scriptify system process. The UML Use Case diagram maps three actors—Content Creator, System Administrator, and Annotation Reviewer—to their respective use cases: Submit Media, View Results, Configure Backend, and Label VKOS Samples. The include relationship between Submit Media and Run 13-Stage Pipeline shows the mandatory processing chain. Likely question: Why only three actors? Answer: Phase-1 targets single-user local deployment; Phase-2 will add a Remote API Consumer actor for the Modal T4 serverless endpoint.

---

## Slide 8: Object-Oriented Class Design (UML 2.5)

Walk through the class diagram focusing on three OOSE design patterns. The Strategy pattern: ExecutionBackend defines the interface, with LocalGPUBackend, ModalBackend, and LocalCPUBackend as concrete strategies selected by configuration. The Composition pattern: PipelineRunner aggregates GroundingDINODetector, ByteTracker, EasyOCRReader, OpenCLIPVerifier, WikidataClient, VKOSGate, and ScriptEngine—each independently testable. The DTO pattern: PipelineResult is an immutable data transfer object carrying the 13 VKOS features, enrichment data, generated script, and provenance metadata across layer boundaries. Likely question: Why composition over inheritance for PipelineRunner? Answer: Composition allows hot-swapping individual stage implementations—for example, replacing EasyOCR with PaddleOCR—without modifying the runner.

---

## Slide 9: VKOS Tripartite Selective Gate

This is the core novelty slide. Walk through the VKOS gate flow left to right. Six approved dimensions produce 13 CORE features—detection confidence, OpenCLIP dual-crop similarity, OCR text evidence, Wikidata resolution score and top-2 margin, brand and entity signals, and visual support indicators. These feed into safety guards: if visual incompatibility S_vis is below 0.18, the gate forces SKIP regardless of the classifier. Otherwise, a LogisticRegression model trained on 161 samples with threshold tau equals 0.50 produces three outcomes: ENRICH fetches Wikidata facts and grounds the VLM script; SKIP generates a pure visual script without any external lookup; UNKNOWN honestly abstains, never inventing entity names. Likely question: Why LogisticRegression over gradient boosting? Answer: Both achieved identical 0.8515 balanced accuracy; LR is simpler, more interpretable, and matches RF exactly on this cohort size.

---

## Slide 10: Zero-Leakage ML Protocol & Dataset Partitioning

Explain the zero-leakage ML protocol diagram. The master manifest contains 10,000 samples across five datasets: 2,500 Open Images, 2,500 LVIS, 750 iNaturalist, 3,250 MSR-VTT, and 1,000 UCF101. The DEV checkpoint extracted 5,254 rows with seed 42. From this pool, Phase D1 human annotation produced N equals 195 clean labeled samples: 25 from the original pilot plus 170 new annotations, yielding 165 ENRICH and 30 SKIP labels across 162 images and 33 videos. Critically, zero of these 195 samples overlap with the sealed 1,500 TEST partition, which remains completely untouched for Phase-2 evaluation. Likely question: Why only 195 samples? Answer: This is a Phase-1 pilot; the calibration status is explicitly marked UNCALIBRATED_PILOT_ESTIMATE. Phase-2 plans minority SKIP expansion and post-hoc calibration before unsealing TEST.

---

## Slide 11: Visual Labeling Studio (N = 195)

Show the split-screen labeling UI screenshot. The left pane displays the original media with bounding-box overlays; the right pane shows the pipeline's candidate predictions, OpenCLIP similarity scores, and Wikidata resolution results. The annotator assigns ENRICH or SKIP based on whether the entity truly warrants knowledge enrichment. The cohort card summarizes Phase D1: 195 clean labels split 165 ENRICH and 30 SKIP across 162 images and 33 videos. The displayed sample INAT_000459 shows Anthracothorax prevostii (Green-breasted Mango hummingbird) with OpenCLIP similarity 0.2973. Likely question: What about inter-annotator agreement? Answer: Phase-1 used a single expert annotator; Phase-2 plans a blind 90-script review panel to establish inter-rater reliability before unsealing TEST.

---

## Slide 12: Security Hardening & Automated Testing

Cover security hardening and testing. The left card lists eight security controls: magic-byte file validation with 100 MB upload cap, path traversal guards, rate limiting, Content Security Policy, X-Frame-Options DENY, nosniff headers, public-mode CORS without credentials, and zero innerHTML usage preventing XSS. pip-audit confirmed zero known CVEs across all production dependencies. The right screenshot shows the pytest verification log: 52 tests passed across four suites—26 unit, 5 negative, 6 integration, and 1 end-to-end plus 10 dedicated security tests—in 95.47 seconds with zero failures. Likely question: Why negative tests? Answer: Negative tests verify that the system correctly rejects malformed inputs, path traversal attempts, and oversized uploads, ensuring defense-in-depth beyond positive-path testing.

---

## Slide 13: Studio & 13-Stage Pipeline Telemetry

Walk through the live demo screenshots. The left screenshot shows the desktop studio workspace in READY state with the ENGINE: LOCAL RTX indicator, displaying the specimen thumbnail for LVIS_001578. The right screenshot shows the 13-stage pipeline telemetry after the job completes: all 13 stages show DONE status with individual stage timings. The bottom strip summarizes the run: job-f46d05f0c698a5 processed LVIS_001578 in 77.05 seconds total elapsed time, producing an ENRICH decision with VKOS probability 0.94. This is a fully authentic RTX 3060 live GPU run—no mocked responses. Likely question: Why 77 seconds for a single image? Answer: Most time is Qwen 4-bit model loading on first run; warm subsequent runs complete generation in under 10 seconds, as verified in Phase B testing.

---

## Slide 14: Grounding, Script Output & Mobile UI

Three-panel live demo walkthrough. The left panel shows the predictions canvas with the Peregrine Falcon detection (Wikidata Q30535) and 9 verified knowledge facts on the shelf, including Falco peregrinus as the scientific name and Least Concern conservation status. The center panel shows the generated YouTube Creator script—207 words produced by Qwen2.5-VL-3B-Instruct in 4-bit NF4 mode with zero CJK characters (25,857 CJK tokens masked to negative infinity) and zero fallbacks. The right panel demonstrates the responsive mobile viewport at 390 by 844 pixels with zero horizontal overflow. Likely question: What prevents CJK leakage? Answer: A custom BlockNonLatinLogitsProcessor masks 25,857 CJK and fullwidth tokens to negative infinity during generation, guaranteeing 100 percent English output.

---

## Slide 15: Offline Benchmark: 5-Fold Stratified CV

Present the Phase D2 offline benchmark results. The chart shows 5-fold stratified cross-validation on the full N equals 195 clean DEV cohort. LogisticRegression and RandomForest both achieve 0.8515 balanced accuracy and 0.9313 F1-score, outperforming the Rule AlwaysEnrich baseline by +0.3515 balanced accuracy. HistGradientBoosting reaches 0.8091 balanced accuracy but achieves the highest ROC-AUC at 0.8587 and PR-AUC at 0.9651. The ConfidenceThreshold rule achieves only 0.5351 F1 despite 0.6515 balanced accuracy. The video insight card notes that all 33 video samples were classified as SKIP in out-of-fold predictions, yielding 0.0 F1 for the video-only subgroup. Likely question: Is the model overfitting? Answer: The near-identical 5-fold CV and 80/20 holdout results argue against overfitting, but we explicitly mark calibration status as UNCALIBRATED_PILOT_ESTIMATE pending Phase-2 expansion.

---

## Slide 16: Live RTX 3060 Ablation (90 GPU Runs)

Present the Phase D3 live ablation chart. The left panel shows Wikidata detail lookups decreasing from 30 in Arm A Always-Enrich to 11 in Arm B Confidence-Threshold to 10 in Arm C Scriptify VKOS Gate—a 66.7 percent reduction. The right panel shows SKIP specificity rising from 0.0 percent in Arm A to 73.3 percent in Arm B to 93.3 percent in Arm C, meaning 14 out of 15 true SKIPs were correctly identified. All 90 live GPU runs completed without fallbacks or errors in 5,236.48 seconds total wall time, with peak VRAM at 3,670.3 MB allocated. The honest limitations card acknowledges frozen pilot weights (N=30, uncalibrated), conservative ENRICH recall at 26.7 percent, and the video subgroup performance gap. Likely question: Why is ENRICH recall so low? Answer: The gate conservatively routes uncertain entities to UNKNOWN rather than risking hallucinated enrichment—this is a deliberate design choice favoring precision over recall.

---

## Slide 17: Phase-1 Summary & Phase-2 Roadmap

Summarize Phase-1 achievements and preview Phase-2. Five Phase-1 milestones are complete: the 13-stage pipeline, VKOS tripartite gate with 93.3 percent SKIP specificity, local 4-bit NF4 Qwen2.5-VL running in 3.58 GB VRAM, 52 passing tests with zero CVEs, and 195 human-annotated samples with zero sealed TEST overlap. Phase-2 plans five milestones: first, a blind review panel for the 90 generated scripts; second, post-hoc calibration with minority SKIP expansion targeting N greater than or equal to 400; third, video track-to-entity linking for panning sequences; fourth, one-time unsealing of the 1,500 TEST partition; and fifth, Modal T4 serverless deployment. Likely question: When will TEST be unsealed? Answer: Only after post-hoc calibration and minority expansion are complete, ensuring a single uncontaminated final evaluation.

---

## Slide 18: Key References [1]–[12]

This slide lists all twelve IEEE-formatted references that support the work. References 1 through 6 on the left cover perception and VLM foundations: Grounding DINO, CLIP, OpenCLIP, ByteTrack, CRAFT OCR, and Qwen2.5-VL. References 7 through 12 on the right cover quantization, RAG frameworks, and hallucination benchmarks: QLoRA, Lewis et al. RAG, Self-RAG, FLARE, Wikidata, and POPE. All citations are cross-verified with in-text references for citation F1 of 1.0. Likely question: Are there additional references not listed? Answer: These twelve are the core references cited in the report; the full literature survey in Chapter 2 discusses additional context but these twelve carry the primary evidence chain.

---

## Slide 19: Thank You & Questions

Thank the panel for their time and invite questions or a live demo. Remind them of the three headline results on the proof pills: 52 out of 52 tests passing, 66.7 percent reduction in Wikidata lookups, and 93.3 percent SKIP specificity. If they request a live demo, the system is ready to run on the RTX 3060 with a fresh sample—the UI shows real-time stage telemetry, predictions, knowledge facts, and the generated script. The three backup slides that follow cover the swimlane activity diagram, the runtime sequence diagram, and the JSON provenance schema with frozen artifact hashes. Likely question: Can we see a live run? Answer: Absolutely—the server is configured to run on localhost:8000 with the LOCAL RTX backend, and I can submit any image or video from the manifest.

---

## Slide 20 (Backup B1): Swimlane Activity Workflow (Backup B1)

Backup slide for deeper activity flow discussion. The swimlane diagram partitions the system into four lanes matching the four architectural layers. The Presentation lane handles upload and result rendering. The Service lane manages job dispatch and status polling. The Business lane shows the critical path: parallel perception extracts detections, tracks, and OCR text; OpenCLIP verifies candidates; the VKOS gate conditionally routes to Wikidata enrichment or pure visual scripting; and Qwen2.5-VL generates the final grounded script with an automatic fallback guard. The Data lane persists results as JSON documents. Likely question: What triggers the fallback? Answer: Any exception during Qwen generation—CUDA OOM, tokenizer error, or empty output—triggers the deterministic grounded fallback template, logged with honest provenance.

---

## Slide 21 (Backup B2): Runtime Sequence Diagram (Backup B2)

Backup slide for sequence diagram deep dive. The lifelines represent ContentCreator, FastAPI Routes, PipelineRunner, PerceptionEngine, VKOSGate, WikidataClient, and ScriptEngine. The async dispatch pattern shows the creator receiving an immediate job ID while the pipeline runs asynchronously. The critical branch point is the VKOS gate alt fragment: if ENRICH, the sequence enters the Wikidata HTTP API loop to resolve QIDs and fetch facts; if SKIP or UNKNOWN, it bypasses the loop entirely. The ScriptEngine lifeline shows the try-catch with automatic fallback. Likely question: How does the async dispatch handle multiple concurrent jobs? Answer: A module-level threading.Lock serializes GPU pipeline runs; concurrent submissions queue behind the lock, preventing VRAM conflicts on the single RTX 3060.

---

## Slide 22 (Backup B3): JSON Provenance & Frozen Artifacts (Backup B3)

Backup slide for provenance and reproducibility discussion. The JSON document schema shows the runtime data model: JobRecord with status lifecycle, PipelineResult containing the 13-key VKOSFeatures payload, EnrichmentResult with Wikidata QID and facts, and ProvenanceRecord logging the actual VLM model used, fallback reason if any, and generation method. The frozen artifact card lists the two critical SHA-256 hashes: the VKOS pilot model at 7424eaf2 and the 10,000-sample master manifest at 46bc5607. Both are version-controlled and verified on every build. Zero sealed TEST overlap and seed 42 deterministic splits ensure full reproducibility. Likely question: What happens if the joblib model is retrained? Answer: Phase-1 locks this artifact permanently; Phase-2 will train a new model with expanded labels and save it under a new filename with a fresh SHA-256, never overwriting the pilot.

---

