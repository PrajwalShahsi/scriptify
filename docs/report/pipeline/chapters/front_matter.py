"""Front-matter content blocks aligned with PES University MCA Phase-1 Guidelines."""

FRONT_MATTER = {
    "title_page": {
        "university": "PES UNIVERSITY",
        "act_line": "(Established under Karnataka Act No. 16 of 2013)",
        "address": "100 Feet Ring Road, Banashankari III Stage, Bengaluru – 560085, Karnataka, India",
        "logo": "Pesu_logo.png",
        "doc_type": "Capstone Project Report (Phase-1)",
        "title": "Scriptify: Open-World Visual Entity Discovery and Knowledge-Grounded Script Generation for User-Generated Videos",
        "student_line": "Prajwal S - (PES1PG25CA154)",
        "program_line": "3rd Semester, Master of Computer Applications (MCA)",
        "term_line": "August 2026 – December 2026",
        "guide_name": "Dr. Rajani S",
        "guide_designation": "Assistant Professor",
        "guide_dept": "Department of Computer Applications, PES University, Bengaluru – 560085",
    },
    "certificate": {
        "logo": "Pesu_logo.png",
        "faculty": "FACULTY OF ENGINEERING",
        "department": "DEPARTMENT OF COMPUTER APPLICATIONS",
        "program": "PROGRAM – MASTER OF COMPUTER APPLICATIONS",
        "heading": "CERTIFICATE",
        "body_1": "This is to certify that the project entitled",
        "title": "Scriptify: Open-World Visual Entity Discovery and Knowledge-Grounded Script Generation for User-Generated Videos",
        "body_2": "is a bonafide work carried out by",
        "student": "Prajwal S - PES1PG25CA154",
        "body_3": (
            "in partial fulfillment for the completion of Capstone Project, Phase-1 work in the Program of Study MCA "
            "under rules and regulations of PES University, Bengaluru during the period August 2026 – December 2026. "
            "The project report has been approved as it satisfies the academic requirements of 3rd Semester MCA."
        ),
        "guide_block": [
            "Signature with date",
            "Guide",
            "Dr. Rajani S",
            "Assistant Professor",
            "Department of Computer Applications,",
            "PES University, Bengaluru – 560085",
        ],
        "chair_block": [
            "Signature with date & Seal",
            "Chairperson",
            "Dr. Veena S",
            "Department of Computer Applications,",
            "PES University, Bengaluru – 560085",
        ],
        "examiner_1": [
            "External / Internal Examiner 1",
            "Name & Signature with Date",
        ],
        "examiner_2": [
            "External / Internal Examiner 2",
            "Name & Signature with Date",
        ],
    },
    "declaration": {
        "heading": "DECLARATION",
        "body": (
            "I, Prajwal S, bearing SRN PES1PG25CA154, hereby declare that the Capstone Project Phase-1 entitled, "
            "\"Scriptify: Open-World Visual Entity Discovery and Knowledge-Grounded Script Generation for "
            "User-Generated Videos\", is an original work done by me under the guidance of Dr. Rajani S, Assistant "
            "Professor, Department of Computer Applications, PES University, and is being submitted in partial "
            "fulfillment of the requirements for completion of 3rd Semester course in the Program of Study MCA. "
            "All corrections and suggestions indicated during internal assessments have been duly incorporated "
            "into this report. The empirical results, software implementations, and architectural specifications "
            "presented herein have not been submitted to any other university or institution for the award of any "
            "degree or diploma."
        ),
        "place": "PLACE: Bengaluru",
        "date": "DATE: December 2026",
        "sig_name": "Prajwal S",
        "sig_srn": "SRN: PES1PG25CA154",
    },
    "acknowledgement": [
        (
            "I express my sincere gratitude to PES University, Bengaluru, for providing the academic environment, "
            "computational infrastructure guidelines, and structured Capstone Project framework that made this Phase-1 "
            "research and software engineering study possible."
        ),
        (
            "I am deeply indebted to my project guide, Dr. Rajani S, Assistant Professor, Department of Computer "
            "Applications, PES University, for her continuous guidance, rigorous technical feedback, and thoughtful "
            "mentorship throughout the design, implementation, and experimental validation of Scriptify. Her emphasis "
            "on scientific rigor, zero-leakage experimental design, and disciplined software architecture shaped every "
            "milestone of this work."
        ),
        (
            "I extend my respectful thanks to Dr. Veena S, Chairperson, Department of Computer Applications, PES "
            "University, for her encouragement, administrative support, and commitment to maintaining high academic "
            "standards across the Master of Computer Applications program. I also thank the faculty members and "
            "review panel of the Department of Computer Applications for their constructive suggestions during the "
            "Phase-1 reviews."
        ),
        (
            "Finally, I thank my family and peers for their steady support, patience, and encouragement during the "
            "extended annotation, benchmarking, and verification phases of this project."
        ),
    ],
    "abstract": (
        "Digital content creators publishing short-form and documentary videos routinely invest substantial manual "
        "effort identifying visually prominent subjects, verifying factual context, and drafting structured voiceover "
        "scripts. Existing vision-language captioners rely exclusively on parametric memory, frequently hallucinating "
        "unverified entities or attributes, whereas naive retrieval-augmented pipelines issue unconditional external "
        "knowledge queries that inject irrelevant facts for generic scenes and incur avoidable network latency. "
        "This report presents Scriptify, an open-world visual entity discovery and knowledge-grounded script "
        "generation system engineered under a canonical four-layer software architecture comprising a Presentation "
        "Layer, Service Layer, Business Layer, and Data Layer. At its core, Scriptify executes a 13-stage multimodal "
        "pipeline integrating Grounding DINO open-vocabulary detection, ByteTrack video tracking, EasyOCR scene text "
        "extraction, Wikidata candidate retrieval, multi-component entity resolution, and dual-crop OpenCLIP ViT-B/32 "
        "visual verification. Rather than enriching indiscriminately, Scriptify introduces the Visual Knowledge "
        "Opportunity Score (VKOS) tripartite selective gate operating on 13 canonical CORE features across six approved "
        "dimensions to route each specimen to ENRICH, SKIP, or UNKNOWN before invoking 4-bit NF4 quantized "
        "Qwen2.5-VL-3B-Instruct with sequential VRAM handoff and deterministic fallback provenance. The hardened "
        "FastAPI and vanilla JavaScript web application passes all 52 automated tests across unit, negative, "
        "integration, and end-to-end suites in 95.47 s with zero web-runtime dependency CVEs. On an expanded "
        "zero-leakage clean DEV cohort of N = 195 human-annotated samples (165 ENRICH, 30 SKIP; zero overlap with "
        "the 1,500 sealed TEST records), 5-fold stratified cross-validation yields 0.8515 balanced accuracy for "
        "Logistic Regression and Random Forest versus 0.5000 for Always-Enrich. In a live 30-sample, 3-arm RTX 3060 "
        "ablation (90 live Qwen2.5-VL runs, zero fallbacks, 3,670.3 MB peak allocated VRAM), Scriptify reduces "
        "Wikidata detail lookups by 66.7% and achieves 93.3% SKIP specificity while preserving full provenance."
    ),
    "abbreviations": [
        ("API", "Application Programming Interface"),
        ("AUC", "Area Under the Curve (ROC-AUC / PR-AUC)"),
        ("BPE", "Byte-Pair Encoding"),
        ("CLIP", "Contrastive Language-Image Pre-training"),
        ("CORE", "Canonical 13-Feature VKOS Vector Schema"),
        ("CORS", "Cross-Origin Resource Sharing"),
        ("CSP", "Content Security Policy"),
        ("CSPRNG", "Cryptographically Secure Pseudo-Random Number Generator"),
        ("CUDA", "Compute Unified Device Architecture"),
        ("CV", "Cross-Validation"),
        ("CVE", "Common Vulnerabilities and Exposures"),
        ("DEV", "Development Split (TRAIN + VALIDATION, Excluding Sealed TEST)"),
        ("DFD", "Data Flow Diagram"),
        ("DINO", "DETR with Improved DeNoising Anchor Boxes (Grounding DINO)"),
        ("DOM", "Document Object Model"),
        ("DTO", "Data Transfer Object"),
        ("E2E", "End-to-End"),
        ("FURPS", "Functionality, Usability, Reliability, Performance, Supportability"),
        ("GPU", "Graphics Processing Unit"),
        ("HTTP", "Hypertext Transfer Protocol"),
        ("JSON", "JavaScript Object Notation"),
        ("JSONL", "JSON Lines"),
        ("KB", "Knowledge Base"),
        ("LLM", "Large Language Model"),
        ("NF4", "4-Bit NormalFloat Quantization"),
        ("NMS", "Non-Maximum Suppression"),
        ("OCR", "Optical Character Recognition"),
        ("OOF", "Out-of-Fold"),
        ("OOSE", "Object-Oriented Software Engineering"),
        ("QID", "Wikidata Item Identifier (e.g., Q30535)"),
        ("RAG", "Retrieval-Augmented Generation"),
        ("REST", "Representational State Transfer"),
        ("SHA-256", "Secure Hash Algorithm 256-Bit"),
        ("SRS", "Software Requirements Specification"),
        ("UML", "Unified Modeling Language"),
        ("VKOS", "Visual Knowledge Opportunity Score"),
        ("VLM", "Vision-Language Model"),
        ("VRAM", "Video Random Access Memory"),
        ("XSS", "Cross-Site Scripting"),
    ],
}
