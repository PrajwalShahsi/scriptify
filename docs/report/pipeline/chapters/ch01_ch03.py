"""Chapters 1, 2, and 3 content modules for Scriptify Capstone Phase-1 Report."""

CHAPTER_1 = {
    "title": "CHAPTER 1: INTRODUCTION",
    "blocks": [
        ("h1", "1.1 Background and Motivation"),
        (
            "p",
            "User-generated visual media drives modern educational channels, wildlife reels, automotive showcases, "
            "and independent documentaries. Producing accurate scripts requires creators to identify prominent "
            "subjects, verify factual context, and synthesize visually synchronized narration. While vision-language "
            "models (VLMs) such as Qwen2.5-VL [6] describe scenes fluently from pixels, benchmarks like POPE [12] "
            "show that parametric decoders frequently hallucinate entities and attributes when visual cues are "
            "ambiguous. Retrieval-Augmented Generation (RAG) [8] grounds text in external repositories like Wikidata "
            "[11], yet unconditional lookup in open-world video workflows triggers visual knowledge over-search: "
            "everyday rooms, garments, or blurred frames waste API calls and inject spurious trivia. "
            "Inspired by adaptive retrieval in Self-RAG [9] and Active RAG [10], Scriptify integrates open-vocabulary "
            "perception with a learned Visual Knowledge Opportunity Score (VKOS) tripartite selective gate and 4-bit "
            "quantized local VLM synthesis on a 12 GB RTX 3060 GPU, treating SKIP and UNKNOWN abstention as "
            "first-class outcomes."
        ),
        ("h1", "1.2 Problem Statement"),
        (
            "p",
            "Given a user-uploaded image or video and a narration style (YouTube Creator, Instagram Reel, "
            "Documentary Narration, or Cinematic Overview), Scriptify must discover visually salient entities "
            "without closed-set taxonomies or filename shortcuts, verify Wikidata candidates cross-modally to block "
            "visually incompatible homonyms, selectively route specimens into ENRICH, SKIP, or UNKNOWN using 13 "
            "interpretable CORE features, and synthesize grounded scripts under 12 GB VRAM and hardened web-security "
            "constraints with honest provenance."
        ),
        ("h1", "1.3 Research Objectives"),
        (
            "p",
            "Phase-1 establishes six measurable objectives: (1) architect a four-layer client-server system wrapping "
            "a frozen 13-stage pipeline combining Grounding DINO [1], ByteTrack [4], EasyOCR [5], Wikidata [11], "
            "OpenCLIP [2], [3], VKOS gating, and 4-bit Qwen2.5-VL-3B-Instruct [6], [7]; (2) enforce the 13 canonical "
            "CORE features with visual incompatibility overrides (S_{vis} < 0.18) and explicit UNKNOWN/SKIP semantics; "
            "(3) guarantee zero CUDA OOM failures on 12 GB GPUs via sequential VRAM handoff, serialized GPU locking, "
            "and deterministic fallback; (4) harden the FastAPI and vanilla JavaScript web stack against XSS, spoofed "
            "uploads, path traversal, unbounded queues, and wildcard CORS with zero web-runtime CVEs; (5) expand "
            "human DEV supervision to N = 195 zero-leakage records keeping the 1,500-sample TEST split sealed; and "
            "(6) evaluate gating offline via 5-fold CV and live via a 30-sample, 3-arm RTX 3060 ablation."
        ),
        ("h1", "1.4 Scope and Key Contributions"),
        (
            "p",
            "Phase-1 covers full system architecture, hardened web deployment, 52 automated tests, N = 195 clean DEV "
            "labeling, offline classifier benchmarking, and 90 live RTX 3060 ablation runs. The 1,500-sample TEST "
            "split remains strictly sealed for Phase-2, and the historical pilot model "
            "(data/models/vkos_baseline_pipeline.joblib, SHA-256 7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226) "
            "remains frozen. Key contributions include: (1) a 13-stage multimodal platform operating within 3.58 GB "
            "peak allocated VRAM; (2) tripartite VKOS gating cutting Wikidata detail calls by 66.7% and raising SKIP "
            "specificity to 93.3%; (3) a CSP-compliant, zero-innerHTML Kiln Shelf evaluator UI; and (4) an isolated, "
            "zero-leakage research harness for Phase-2 calibration and blind script grading."
        ),
        ("h1", "1.5 Report Organization"),
        (
            "p",
            "Chapter 2 surveys related literature across perception, VLMs, adaptive RAG, and knowledge graphs. "
            "Chapter 3 contrasts existing baselines against Scriptify. Chapter 4 specifies functional and FURPS "
            "non-functional requirements. Chapter 5 details the four-layer architecture, context DFD, and VRAM "
            "handoff. Chapter 6 covers ML methodology, UML 2.5 models, JSON schema design, Equations (6.1)–(6.3), "
            "and Algorithms 6.1–6.2. Chapter 7 documents implementation, the 13 CORE features, security hardening, "
            "and live RTX 3060 walkthroughs. Chapter 8 presents OOSE testing (52 tests) and Phase D1–D3 evaluations. "
            "Chapter 9 concludes with the Phase-2 roadmap, followed by IEEE References and Appendix A."
        ),
    ],
}

CHAPTER_2 = {
    "title": "CHAPTER 2: LITERATURE SURVEY",
    "blocks": [
        ("h1", "2.1 Open-Vocabulary Object Detection, Tracking, and Scene Text Extraction"),
        (
            "p",
            "Closed-set object detectors fail on long-tail creator subjects such as rare bird species, motorcycles, "
            "or specialized workspace gear. Liu et al. introduced Grounding DINO [1], fusing language and visual "
            "representations across backbone, neck, and query selection to localize arbitrary natural-language prompts; "
            "however, its BERT token cap and susceptibility to whole-frame venue overlays require structured prompts "
            "and pre-NMS filtering. For video, Zhang et al. proposed ByteTrack [4], associating both high- and "
            "low-confidence detections via Kalman motion prediction, though cross-stage track-to-entity identity "
            "correspondence remains fragile under camera pans. Complementing visual cues, Baek et al. developed CRAFT "
            "[5] for character-level scene text detection (integrated in EasyOCR), providing high-precision brand and "
            "signage anchors once social-media watermarks and URLs are filtered."
        ),
        ("h1", "2.2 Vision-Language Alignment and Compact Quantized Multimodal Models"),
        (
            "p",
            "Cross-modal verification relies on strong image-text alignment. Radford et al. introduced CLIP [2], "
            "training dual encoders contrastively on 400M image-text pairs for zero-shot recognition, while Cherti et "
            "al. established reproducible open-weight scaling laws in OpenCLIP [3] (including ViT-B/32 pretrained on "
            "laion2b_s34b_b79k). Dual-crop verification combining tight foreground boxes and expanded context crops "
            "rejects lexically plausible but visually mismatched entities. For generation, Bai et al. introduced "
            "Qwen2.5-VL [6], whose 3B instruction-tuned model (Qwen2.5-VL-3B-Instruct) supports dynamic-resolution "
            "images and multi-frame keyframes. To run alongside upstream detectors inside 12 GB consumer VRAM, "
            "Dettmers et al. introduced 4-bit NormalFloat (NF4) quantization in QLoRA [7], reducing memory footprints "
            "roughly fourfold while preserving generative fidelity."
        ),
        ("h1", "2.3 Retrieval-Augmented Generation, Adaptive Retrieval, and Hallucination Control"),
        (
            "p",
            "Lewis et al. formalized Retrieval-Augmented Generation (RAG) [8] to ground language decoders in "
            "non-parametric external knowledge. Because unconditional retrieval injects noise on generic inputs, "
            "Jiang et al. proposed Active RAG (FLARE) [10] to retrieve only under low token confidence, and Asai et "
            "al. proposed Self-RAG [9] using learned reflection tokens to gate retrieval and critique support. "
            "Multimodal hallucination is even more severe: Li et al. introduced POPE [12], demonstrating systematic "
            "object hallucination driven by VLM language priors rather than visual grounding. Yet text-only adaptive "
            "RAG frameworks ignore visual prominence, entity resolution margins, and CLIP compatibility."
        ),
        ("h1", "2.4 Structured Knowledge Bases and Entity Grounding"),
        (
            "p",
            "Vrandečić and Krötzsch described Wikidata [11], an open collaborative knowledge graph indexing "
            "real-world items by canonical QIDs and typed claims (such as taxonomic names, IUCN conservation status, "
            "and manufacturers). Grounding open-world video entities in Wikidata requires explicit lexical and "
            "semantic disambiguation so homonyms and media adaptations (video games, films, albums) do not override "
            "physical animals, vehicles, or landmarks."
        ),
        ("h1", "2.5 Comparative Summary of Reviewed Literature"),
        (
            "p",
            "Table 2.1 synthesizes the twelve foundational works surveyed in this study, highlighting their core "
            "contributions, operational strengths, and specific limitations relative to grounded creator script "
            "generation."
        ),
        (
            "table",
            "Table 2.1: Comparative Literature Matrix of Multimodal Perception, RAG, and Hallucination Benchmarks",
            ["Ref", "Authors & Year", "Core Method / System", "Key Strengths", "Limitations Addressed by Scriptify"],
            [
                ["[1]", "Liu et al., 2024", "Grounding DINO (ECCV)", "Open-set text-conditioned object detection without fixed class lists.", "Susceptible to whole-frame venue false positives and token-cap truncation."],
                ["[2]", "Radford et al., 2021", "CLIP (ICML)", "Strong zero-shot image-text alignment via contrastive pre-training.", "Lacks structured knowledge lookup and explicit abstention policy."],
                ["[3]", "Cherti et al., 2023", "OpenCLIP Scaling (CVPR)", "Reproducible open-weight ViT-B/32 visual-semantic verification.", "Requires dual-crop fusion and decision thresholds to gate enrichment."],
                ["[4]", "Zhang et al., 2022", "ByteTrack (ECCV)", "High-recall multi-object tracking associating low-score boxes.", "Track-to-entity identity alignment can fail under unverified pans."],
                ["[5]", "Baek et al., 2019", "CRAFT Scene Text (CVPR)", "Robust character-level scene text detection for arbitrary orientations.", "Captures social watermarks/URLs unless domain-filtered downstream."],
                ["[6]", "Bai et al., 2025", "Qwen2.5-VL (arXiv)", "Dynamic-resolution 3B VLM supporting images and video keyframes.", "Can hallucinate unverified entity lore or emit CJK tokens without guards."],
                ["[7]", "Dettmers et al., 2023", "QLoRA / NF4 (NeurIPS)", "4-bit NormalFloat quantization cuts GPU VRAM ~4x cleanly.", "Requires sequential perception offload to share a 12 GB consumer GPU."],
                ["[8]", "Lewis et al., 2020", "RAG (NeurIPS)", "Grounds generation in non-parametric external knowledge.", "Retrieve-always strategy incurs unnecessary API calls and off-topic lore."],
                ["[9]", "Asai et al., 2024", "Self-RAG (ICLR)", "Adaptive retrieve/critique reflection tokens reduce over-retrieval.", "Text-only; does not incorporate visual prominence or CLIP verification."],
                ["[10]", "Jiang et al., 2023", "FLARE / Active RAG (EMNLP)", "Confidence-triggered active retrieval during generation.", "Relies on LM token probabilities rather than multimodal entity cues."],
                ["[11]", "Vrandečić & Krötzsch, 2014", "Wikidata (CACM)", "Structured QID-indexed facts with transparent provenance.", "Lexical search returns ambiguous homonyms and media adaptations."],
                ["[12]", "Li et al., 2023", "POPE Benchmark (EMNLP)", "Quantifies systematic object hallucination in large VLMs.", "Diagnostic benchmark only; does not supply a grounded creator workflow."],
            ],
            [0.42, 1.05, 1.25, 1.60, 1.68],
        ),
        ("h1", "2.6 Identified Research Gaps Bridged by Scriptify"),
        (
            "p",
            "Cross-examination of Table 2.1 reveals four actionable gaps that Scriptify directly bridges. First, "
            "existing adaptive RAG mechanisms [9], [10] operate purely on textual token uncertainty and ignore visual "
            "signals such as bounding-box prominence, open-set detection confidence, OCR corroboration, and OpenCLIP "
            "visual compatibility. Second, binary retrieve-versus-skip formulations conflate generic everyday scenes "
            "(SKIP) with ungrounded or failed entity resolutions (UNKNOWN), hiding provenance ambiguity from users. "
            "Third, multi-model research prototypes rarely solve single-GPU VRAM contention when combining Grounding "
            "DINO, OpenCLIP, EasyOCR, and Qwen2.5-VL on a 12 GB workstation. Fourth, academic prototypes seldom pair "
            "multimodal inference with hardened web-layer security controls, automated regression verification, and "
            "strictly leakage-audited evaluation splits."
        ),
    ],
}

CHAPTER_3 = {
    "title": "CHAPTER 3: EXISTING SYSTEM AND PROPOSED SYSTEM",
    "blocks": [
        ("h1", "3.1 Limitations of Existing Creator Scripting Workflows"),
        (
            "p",
            "Existing creator scripting tools divide into manual research, ungrounded VLM captioning, and "
            "unconditional retrieval-augmented pipelines. Manual verification yields strong accuracy but scales poorly "
            "across high-volume creator shoots. Ungrounded VLM captioners synthesize rapid prose yet fabricate model "
            "specifications, species names, or dates [12], while cloud-only APIs incur recurring usage costs, forfeit "
            "local media privacy, and hide visual-to-factual provenance."
        ),
        ("h1", "3.2 Failure Modes of Unconditional Lookup and Ungrounded VLM Captioning"),
        (
            "p",
            "Empirical evaluation exposes two symmetric failure modes. First, unconditional lookup (Always-Enrich) "
            "forces every detected label into Wikidata retrieval regardless of specificity, wasting API round-trips "
            "and injecting lexically collided trivia on generic rooms, clothing, or blurred video frames—producing "
            "15/15 false-positive enrichments (0.0% SKIP specificity) in our Phase D3 ablation. Second, ungrounded "
            "3B VLMs either remain generic on rare species (such as Falco peregrinus or Anthracothorax prevostii) or "
            "hallucinate names and stray non-Latin/CJK tokens unless explicitly constrained."
        ),
        ("h1", "3.3 Proposed Scriptify Selective Multimodal Grounding Architecture"),
        (
            "p",
            "Scriptify inserts an auditable selective verification and gating boundary between perception and "
            "generation across a 13-stage Business Layer pipeline: media ingestion and 6-keyframe sampling (Stage 1), "
            "Grounding DINO open-set detection with pre-NMS venue filtering (Stage 2), ByteTrack tracking (Stage 3), "
            "EasyOCR with watermark/URL filtering (Stage 4), evidence fusion (Stage 5), visual-and-OCR candidate "
            "proposal free of filename shortcuts (Stage 6), Wikidata search (Stage 7), 5-component resolution with "
            "media-work penalties (Stage 8), dual-crop OpenCLIP ViT-B/32 verification (Stage 9), 13 CORE VKOS feature "
            "extraction (Stage 10), tripartite ENRICH/SKIP/UNKNOWN gating (Stage 11), ENRICH-only Wikidata claim "
            "retrieval (Stage 12), and 4-bit NF4 Qwen2.5-VL-3B-Instruct generation with sequential VRAM handoff, "
            "25,857-token CJK logit masking, and deterministic fallback with honest provenance (Stage 13). ENRICH "
            "injects only supplied QID-verified facts; SKIP preserves clean observational narration; UNKNOWN declares "
            "ungrounded identity transparently without guessing proper names."
        ),
        ("h1", "3.4 Comparative Analysis of Existing versus Proposed Systems"),
        (
            "p",
            "Table 3.1 summarizes the architectural, scientific, and operational differences between existing "
            "ungrounded or unconditional baselines and the proposed Scriptify system."
        ),
        (
            "table",
            "Table 3.1: Architectural and Operational Comparison of Existing Baselines versus Scriptify",
            ["Dimension", "Ungrounded VLM Captioner", "Unconditional Lookup (Always-Enrich)", "Proposed Scriptify System"],
            [
                ["Entity Discovery", "Implicit parametric vision-text decoding; no bounding boxes.", "Open/closed detection with naive label-to-KB lookup.", "13-stage Grounding DINO + ByteTrack + EasyOCR + dual-crop OpenCLIP."],
                ["Knowledge Selectivity", "None (no external KB retrieval).", "Retrieve-always (0.0% SKIP specificity; high noise).", "Learned 13-feature VKOS tripartite gate (ENRICH / SKIP / UNKNOWN)."],
                ["Hallucination Control", "High risk on rare species, brands, and figures [12].", "Spurious homonym injection on generic scenes.", "Visual incompatibility guard (S_{vis} < 0.18), CJK logit mask, supplied-facts-only prompt."],
                ["External API Efficiency", "0 external calls (no factual grounding).", "30/30 Wikidata detail calls (0.0% saved).", "66.7% fewer Wikidata detail calls (10 vs. 30 in live Phase D3 ablation)."],
                ["Hardware Footprint", "Often cloud API-bound or unserialized VRAM.", "Multi-model GPU OOM risk on 12 GB cards.", "Sequential VRAM handoff + 4-bit NF4 Qwen2.5-VL (3.58 GB peak allocated)."],
                ["Provenance & Auditability", "Opaque prose output; no QID traceability.", "Unfiltered lookup dumps; weak abstention semantics.", "Full ProvenanceRecord JSON, QID shelf, 13-feature audit, honest fallback flags."],
                ["Web Security Posture", "Typically prototype UI lacking upload/XSS guards.", "Rarely hardened for public tunnel exposure.", "Hardened FastAPI + zero-innerHTML UI, magic-byte check, rate limit, CSP, 0 CVEs."],
            ],
            [1.15, 1.48, 1.57, 1.80],
        ),
    ],
}
