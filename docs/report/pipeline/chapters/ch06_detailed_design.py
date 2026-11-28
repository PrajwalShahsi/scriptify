"""Chapter 6: Detailed Design and Methodology for Scriptify Capstone Phase-1 Report."""

CHAPTER_6 = {
    "title": "CHAPTER 6: DETAILED DESIGN AND METHODOLOGY",
    "blocks": [
        ("h1", "6.1 Machine Learning Design Methodology and Zero-Leakage Partitioning"),
        (
            "p",
            "Rigorous evaluation of selective knowledge gating requires eliminating data leakage between upstream "
            "feature engineering, human supervision, model selection, and final benchmarking. Figure 6.1 depicts "
            "Scriptify's eight-stage end-to-end machine learning workflow, beginning with multi-dataset curation "
            "across five public benchmarks unified in master_manifest.json (10,000 total samples: 2,500 Open Images, "
            "2,500 LVIS, 750 iNaturalist, 3,250 MSR-VTT, and 1,000 UCF101; 5,750 images and 4,250 videos). The "
            "manifest enforces deterministic stratification (random_seed = 42) into 7,000 TRAIN, 1,500 VALIDATION, "
            "and 1,500 strictly sealed TEST samples."
        ),
        (
            "figure",
            "diagrams/fig_6_1_ml_process_flow.png",
            "Figure 6.1: End-to-End Machine Learning Process Flow and Zero-Leakage Protocol",
            5.75,
            1.95,
        ),
        (
            "p",
            "Because five historical 30-record pilot IDs intersected the manifest's TEST split prior to formal "
            "sealing, all Phase D1–D3 scripts programmatically enforce sealed_test_overlap == 0 against all 1,500 "
            "TEST IDs, merging 25 clean DEV pilot records with 170 new DEV labels from the 5,254-row DEV checkpoint "
            "(4,887 images, 367 videos; 4,392 TRAIN, 862 VALIDATION) under strictly in-fold scikit-learn preprocessing."
        ),
        ("h1", "6.2 UML 2.5 Behavioral and Structural Modeling"),
        ("h2", "6.2.1 Use Case Model"),
        (
            "p",
            "Figure 6.2 models Scriptify's three external actors and nine use cases. Content Creator triggers Upload "
            "Media (generalizing Upload Image and Upload Video) and consumes Generate & Audit Script alongside "
            "Research Evaluator. Mandatory <<include>> flows link validation, pipeline execution, VKOS gating, and "
            "script auditing, while conditional <<extend>> flows model Authenticate Access Token ([Access Token "
            "Enabled]) and Enrich Entity via Wikidata ([decision == ENRICH])."
        ),
        (
            "figure",
            "diagrams/fig_6_2_use_case.png",
            "Figure 6.2: UML 2.5 Use Case Diagram for Scriptify Actors and Workflows",
            5.30,
            2.50,
        ),
        ("h2", "6.2.2 Core Object-Oriented Class Diagram"),
        (
            "p",
            "Figure 6.3 specifies the eight core OOSE control and boundary classes with both-end multiplicities. "
            "JobManager aggregates ExecutionBackend (realized by LocalGPUBackend) and dispatches PipelineRunner, "
            "which composes (1-to-1) EnsembleGrounder, WikidataClient (<<boundary>>), VKOSGate, and ScriptEngine to "
            "construct an immutable PipelineResult DTO."
        ),
        (
            "figure",
            "diagrams/fig_6_3_class_diagram.png",
            "Figure 6.3: UML 2.5 Class Diagram of Core OOSE Control and Boundary Components",
            5.30,
            2.80,
        ),
        ("h2", "6.2.3 Runtime Sequence Diagram"),
        (
            "p",
            "Figure 6.4 traces 13 ordered collaborations across seven lifelines: APIRouter validation, JobManager "
            "dispatch, PipelineRunner perception, loop-based WikidataClient search (* [for query in candidateQueries]), "
            "OpenCLIP verification, VKOSGate decision, and two alt fragments gating ENRICH claim lookup versus "
            "withhold_enrichment() and GPU versus Fallback script synthesis."
        ),
        (
            "figure",
            "diagrams/fig_6_4_sequence.png",
            "Figure 6.4: UML 2.5 Sequence Diagram for Asynchronous Grounded Script Generation",
            5.20,
            3.80,
        ),
        ("h2", "6.2.4 Swimlane Activity Diagram"),
        (
            "p",
            "Figure 6.5 partitions control flow across four swimlanes (Content Creator, Service Layer, Business "
            "Pipeline, Wikidata Service), using a UML fork/join bar for concurrent detection/tracking and OCR cues "
            "and a guarded diamond routing [ENRICH] through Wikidata claim retrieval while merging [else] directly "
            "into script generation."
        ),
        (
            "figure",
            "diagrams/fig_6_5_activity.png",
            "Figure 6.5: UML 2.5 Swimlane Activity Diagram Across System Partitions",
            5.30,
            2.65,
        ),
        ("h1", "6.3 Unstructured JSON Document Store Design"),
        (
            "p",
            "Scriptify persists typed Pydantic v2 JSON documents under data/jobs/{job_id}.json and "
            "data/results/{job_id}_result.json. Figure 6.6 links JobDocument ([PK] job_id) to PipelineResult ([FK] "
            "sample_id), embedding GeneratedScript, VKOSDecision, conditional EnrichmentResult, and ProvenanceRecord "
            "containing the 13-key VKOSFeatures payload."
        ),
        (
            "figure",
            "diagrams/fig_6_6_document_structure.png",
            "Figure 6.6: Runtime Unstructured JSON Document Schema and Relationships",
            5.35,
            2.50,
        ),
        ("h1", "6.4 Mathematical Formulation of Verification, Resolution, and VKOS Gating"),
        (
            "p",
            "Three transparent mathematical formulations govern Scriptify's verification, resolution, and selective "
            "enrichment boundaries. First, in Stage 9 (scriptify/verification/openclip.py), given an input image I, "
            "normalized bounding box b, and retrieved Wikidata candidate c with natural-language prompt ensemble T(c) "
            "(combining label and concise description templates), OpenCLIP ViT-B/32 (laion2b_s34b_b79k) [3] computes "
            "L_{2}-normalized image embeddings for the tight object crop I_{obj} and a 15%-margin expanded context crop "
            "I_{ctx} against text embeddings φ_{T}(t), yielding the dual-crop verification similarity in Equation (6.1):"
        ),
        (
            "equation",
            [
                "S_{vis}(I, b, c) = 0.7 · max_{t ∈ T(c)} cos(φ_{I}(I_{obj}), φ_{T}(t)) + 0.3 · max_{t ∈ T(c)} cos(φ_{I}(I_{ctx}), φ_{T}(t))"
            ],
            "(6.1)",
        ),
        (
            "p",
            "Candidates achieving S_{vis} ≥ 0.25 are classified as VISUALLY_SUPPORTED; scores in [0.18, 0.25) are "
            "marked VISUAL_VERIFICATION_UNCERTAIN; and scores strictly below τ_{vis} = 0.18 trigger hard "
            "VISUALLY_INCOMPATIBLE suppression."
        ),
        (
            "p",
            "Second, in Stage 8 (scriptify/resolution/resolver.py), EntityResolver scores each Wikidata search "
            "candidate c across five transparent signals: best label/alias lexical similarity s_{lex}(c), coarse "
            "category-to-description type compatibility s_{type}(c), filtered OCR token overlap s_{ocr}(c), search rank "
            "decay s_{rank}(c) = max(0, 1 − 0.20 · (rank − 1)), and description availability s_{desc}(c) ∈ {0, 1}, "
            "minus a media-work disambiguation penalty 1_{media}(c) ∈ {0, 1} that prevents film, video-game, or song "
            "entries from hijacking physical animals, vehicles, or people. When OCR evidence is absent, weights "
            "re-normalize to (0.45, 0.30, 0.10, 0.15). Candidate score R(c) and top-2 margin ΔR follow Equation (6.2):"
        ),
        (
            "equation",
            [
                "R(c) = clamp_{[0,1]}( 0.35·s_{lex}(c) + 0.20·s_{type}(c) + 0.25·s_{ocr}(c) + 0.10·s_{rank}(c) + 0.10·s_{desc}(c) − 0.50·1_{media}(c) )",
                "ΔR = max(0, R(c_{1}) − R(c_{2}))   [RESOLVED if R(c_{1}) ≥ 0.40 and ΔR ≥ 0.05]"
            ],
            "(6.2)",
        ),
        (
            "p",
            "Third, in Stage 11 (scriptify/vkos/gate.py), the serialized Step 13C logistic pipeline maps the 13 CORE "
            "features x through median imputation with missing-value indicators, z-score standardization, and one-hot "
            "encoding into a 23-dimensional vector z(x) ∈ **{R}**^{23}, computing the uncalibrated pilot probability "
            "P(ENRICH | x) and tripartite decision D(x) at threshold τ = 0.50 as formulated in Equation (6.3):"
        ),
        (
            "equation",
            [
                "P(ENRICH | x) = σ(w^{T} z(x) + b) = 1 / (1 + exp(−(w^{T} z(x) + b)))",
                "D(x) = SKIP if S_{vis} < 0.18 or generic-only; UNKNOWN if ungrounded/error; ENRICH if P(ENRICH | x) ≥ 0.50 else SKIP"
            ],
            "(6.3)",
        ),
        ("h1", "6.5 Formal Pipeline and Gating Algorithms"),
        (
            "p",
            "Algorithms 6.1 and 6.2 formalize the end-to-end 13-stage orchestration inside PipelineRunner and the "
            "tripartite selective gating plus deterministic fallback protocol inside VKOSGate and ScriptEngine."
        ),
        (
            "algorithm",
            "Algorithm 6.1: 13-Stage Selective Multimodal Grounding Pipeline (PipelineRunner.run)",
            [
                "Input : Validated media_path M, sample_id s, options O (style, max_objects, force_fallback)",
                "Output: PipelineResult containing GeneratedScript, VKOSDecision, EnrichmentResult?, ProvenanceRecord",
                " 1: Acquire _GPU_EXECUTION_LOCK; ingest M and extract MediaMetadata (Stage 1).",
                " 2: If M is video, sample up to 6 chronological keyframes; else load primary RGB frame.",
                " 3: Run Grounding DINO Swin-T with indoor/outdoor prompt and pre-NMS venue filter (Stage 2).",
                " 4: Execute ByteTrack association for video keyframes if applicable (Stage 3).",
                " 5: Run EasyOCR on sampled frames and strip watermarks/URLs via is_watermark_or_url() (Stage 4).",
                " 6: Fuse visual detections, tracks, and filtered OCR into spatial evidence groups (Stage 5).",
                " 7: Propose entity candidates strictly from visual and OCR evidence (zero filename rules) (Stage 6).",
                " 8: For each candidate query q, call WikidataClient.search_entities(q, limit=5) (Stage 7).",
                " 9: Rank candidates via Equation (6.2) -> EntityResolution (status, score, margin) (Stage 8).",
                "10: Verify top candidate against tight + 15% context crop via OpenCLIP Equation (6.1) (Stage 9).",
                "11: Assemble 13 canonical CORE VKOSFeatures across 6 approved dimensions (Stage 10).",
                "12: Invoke D ← VKOSGate.decide(features, candidate_gen, entity_res, visual_verif) (Stage 11).",
                "13: If D.decision == ENRICH: fetch verified claims via get_entity_details(qid) (Stage 12); else None.",
                "14: Release DINO/OpenCLIP/EasyOCR off CUDA; invoke gc.collect() + torch.cuda.empty_cache().",
                "15: Generate style-aligned script via Qwen2.5-VL-3B-Instruct (4-bit NF4 + CJK mask) or fallback (Stage 13).",
                "16: Assemble honest ProvenanceRecord with actual vlm_model and missingness_flags; release lock; return."
            ],
        ),
        (
            "algorithm",
            "Algorithm 6.2: VKOS Tripartite Selective Gate and Deterministic Fallback Guard",
            [
                "Input : VKOSFeatures x, CandidateGenerationResult C, EntityResolution E, VisualVerification V, τ = 0.50",
                "Output: VKOSDecision D in {ENRICH, SKIP, UNKNOWN} and honest GeneratedScript G",
                " 1: If x.visual_verification_score is not None and x.visual_verification_score < 0.18:",
                " 2:     Return VKOSDecision(SKIP, prob=x.visual_verification_score, status=UNCALIBRATED_PILOT_ESTIMATE).",
                " 3: specific ← C.specific_identity_proposed OR (x.has_wikidata_match == 1 AND x.visual_verification_score >= 0.25",
                "               AND x.resolution_score_best >= 0.70 AND x.entity_type != 'generic_category').",
                " 4: If not specific:",
                " 5:     Return VKOSDecision(UNKNOWN, prob=0.0) if x.has_wikidata_match == 0 else VKOSDecision(SKIP, prob=0.15).",
                " 6: If E.status in {RETRIEVAL_ERROR, UNRESOLVED, KNOWLEDGE_NOT_FOUND}: Return VKOSDecision(UNKNOWN).",
                " 7: Compute p ← max(P_logit(ENRICH | x), S_empirical(x)) via serialized pipeline (Equation 6.3).",
                " 8: D ← ENRICH if p >= τ else SKIP; record status = UNCALIBRATED_PILOT_ESTIMATE.",
                " 9: In ScriptEngine.generate(M, D, enrichment, style, force_fallback):",
                "10:     Build strict prompt: supplied-facts-only if ENRICH; pure visual narration if SKIP/UNKNOWN.",
                "11:     If EXECUTION_MODE in {'auto','qwen'} and CUDA available and not force_fallback:",
                "12:         Try Qwen2.5-VL-3B-Instruct (NF4, _BlockNonLatinLogitsProcessor masking 25,857 CJK tokens).",
                "13:         Clean trailing fragment via _clean_vlm_output(); return G with vlm_model='Qwen/Qwen2.5-VL-3B-Instruct'.",
                "14:     On CPU-only host, fallback mode, or any exception:",
                "15:         Invoke GroundedScriptFallback; record vlm_model='deterministic_grounded_fallback' + fallback_reason."
            ],
        ),
    ],
}
