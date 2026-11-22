# Visual2Script — Complete Project Handoff

## Purpose

This is the engineering and research handoff for the **Visual2Script / AI-Powered Environmental Content Script Generator** final-year capstone.

It is intended for a developer who has the project's datasets and model files but needs the complete project history, architecture, methodology, implementation state, evaluation rules, deployment plan, limitations, and continuation order.

**Scientific-integrity rule:** This document distinguishes implemented/validated work from incomplete work and methodological limitations. No historical pilot result should be presented as a final result unless it was obtained under the frozen prospective protocol.

---

# 1. Project Definition

Visual2Script is a multimodal visual-to-script system.

The intended flow is:

```text
IMAGE / VIDEO
    ↓
Input Validation
    ↓
Preprocessing
    ↓
Open-Vocabulary Detection
    ↓
Video Tracking / Deduplication
    ↓
Scene + Evidence Fusion
    ↓
Entity Candidate Generation
    ↓
Knowledge Retrieval
    ↓
Entity Resolution
    ↓
Visual Verification
    ↓
VKOS Feature Extraction
    ↓
ENRICH / SKIP / UNKNOWN
    ↓
Selective Knowledge Enrichment
    ↓
Evidence Verification
    ↓
Context Integration
    ↓
Grounded Script Generation
```

The research question is:

> **Can automatically derived visual, semantic, knowledge, and contextual features predict which detected visual entities should receive external knowledge enrichment, and does selective enrichment produce more useful and factually grounded content scripts than indiscriminate knowledge enrichment?**

The main contribution is therefore **selective knowledge enrichment**, not the generic combination of a detector, knowledge base, VLM and LLM.

---

# 2. Research Contribution

The defensible contribution consists of:

1. **VKOS — Visual Knowledge Opportunity Score**
2. A human-supervised **ENRICH/SKIP** decision
3. A learned classifier for selective enrichment
4. Evidence-aware generation with explicit **UNKNOWN** and withholding behavior
5. Experimental comparison against indiscriminate and heuristic enrichment baselines

Do not claim that open-vocabulary detection, CLIP verification, entity linking, knowledge retrieval, or knowledge-augmented generation are individually novel.

A defensible contribution statement is:

> Visual2Script formulates and evaluates selective knowledge enrichment as a learned decision problem inside an evidence-grounded visual-to-script pipeline.

---

# 3. Functional Requirements

## Video Processing

**FR1 — Upload:** accept image/video input.

**FR2 — Preprocess:** validate and prepare input.

**FR3 — Frame/scene sampling:** sample videos deterministically.

## Entity Discovery

**FR4 — Open-vocabulary detection:** Grounding DINO.

Use the term **open-vocabulary detection**, not open-world detection.

**FR5 — Tracking/deduplication:** ByteTrack for video.

**FR6 — Scene context:** fuse object/track evidence with scene/frame context.

## Entity Understanding

**FR7 — Candidate generation**

**FR8 — Knowledge-base search**

**FR9 — Entity disambiguation/resolution**

**FR10 — Visual verification**

**FR11 — Confidence/probability estimation**

Important: the historical Step13C LogisticRegression artifact is **uncalibrated**. Do not call it calibrated.

## Selective Enrichment

**FR12 — VKOS feature extraction**

**FR13 — ENRICH/SKIP classification**

**FR14 — Selective knowledge retrieval**

**FR15 — Evidence verification**

## Content Generation

**FR16 — Context-aware script generation**

**FR17 — UNKNOWN/all-SKIP handling**

**FR18 — Processing status and error handling**

---

# 4. Critical Semantics

## UNKNOWN

UNKNOWN means the evidence is insufficient to identify the entity.

Never turn UNKNOWN into a guessed identity.

## SKIP

SKIP means:

> Skip entity-specific external enrichment.

It does **not** mean:

> Do not generate a script.

If all entities are SKIP, generate a generic/context-aware script.

## WITHHELD_UNVERIFIED

If video evidence cannot be safely aligned to an entity, entity-specific knowledge must be withheld.

Do not fill missing evidence with guesses.

---

# 5. Dataset

Canonical manifest:

```text
data/splits/master_manifest.json
```

Dataset composition:

| Dataset | Samples |
|---|---:|
| Open Images | 2,500 |
| LVIS | 2,500 |
| iNaturalist | 750 |
| MSR-VTT | 3,250 |
| UCF101 | 1,000 |
| **Total** | **10,000** |

Seed:

```text
42
```

Split:

```text
TRAIN       7,000
VALIDATION  1,500
TEST        1,500
TOTAL      10,000
```

Verified manifest SHA256:

```text
46BC5607215803A19886D1AC846C7EC5A9F8ED9CDFAA19EF1DF68D276A5A6A6A6
```

The 10,000 records are **not 10,000 human-labeled examples**.

Image datasets and video datasets must be described separately in the thesis.

---

# 6. Frozen Prospective Protocol

Files:

```text
data/processed/evaluation/prospective_full_scale_protocol.json
data/processed/evaluation/prospective_full_scale_protocol.md
```

Protocol JSON SHA256:

```text
62920D4DC4CFF82E60B7A25B3DC40FEDA3102BCB27F9579DFAA3DBD762147519
```

## Phase A

Fit on:

```text
TRAIN = 7,000
```

Use:

```text
VALIDATION = 1,500
```

for permitted model/hyperparameter/threshold decisions.

Keep:

```text
TEST = 1,500
```

sealed.

## Phase B

After choices are frozen:

```text
TRAIN + VALIDATION = 8,500
```

refit the final model/preprocessing.

Evaluate once on:

```text
TEST = 1,500
```

Do not tune using TEST.

---

# 7. Human Annotation

The current historical pilot contains:

```text
30 human-labeled records
21 ENRICH
9 SKIP
```

This is a pilot, not a final 10K ground-truth dataset.

Intended annotation plan:

## Identity gold set

Approximately 200–300 records:

- verified entity
- alternative entity
- UNKNOWN

## Enrichment gold set

Approximately 500 records:

Human question:

> Does verified external information materially improve the content?

Labels:

- ENRICH
- SKIP

## Inter-rater subset

Approximately 100–150 records.

Use Cohen's kappa for binary agreement.

If agreement is poor, revise the annotation rubric before final labeling.

## Script quality

Evaluate separately:

- factuality
- relevance
- information richness
- fluency
- creator usefulness
- unsupported-claim rate
- human preference

Do not claim final script quality has been validated until this study is actually completed.

---

# 8. VKOS

VKOS = **Visual Knowledge Opportunity Score**.

Conceptually, six dimensions were proposed:

1. detection confidence
2. entity confidence
3. ambiguity
4. knowledge availability
5. rarity proxy
6. visual uniqueness

However, the audited implementation uses **13 operational/core features**.

Do not replace the operational schema with six raw columns.

---

# 9. The 13 Operational VKOS Features

```text
1.  visual_verification_score
2.  object_prominence
3.  detection_confidence
4.  modality
5.  resolution_score_best
6.  resolution_margin
7.  knowledge_candidate_count
8.  entity_type
9.  has_wikidata_match
10. description_length
11. ocr_evidence_present
12. ocr_evidence_count
13. num_objects_in_scene
```

Important:

`resolution_margin` is the separation between the top and second candidate. It is not itself an ambiguity score whose meaning should automatically be inverted.

The implementation deliberately rejected:

```text
rarity_from_full_dataset
closed_world_category_distance
```

because of leakage/open-world concerns.

---

# 10. VKOS Classifier

Frozen prospective model:

```python
LogisticRegression(
    class_weight="balanced",
    random_state=42,
    max_iter=1000
)
```

Numeric preprocessing:

```text
median imputation
+
missingness indicators
+
StandardScaler
```

Categorical preprocessing:

```text
most_frequent imputation
+
OneHotEncoder(handle_unknown="ignore", sparse_output=False)
```

Default threshold:

```text
0.50
```

If threshold tuning is introduced, it must use permitted development/validation data and be frozen before TEST.

---

# 11. Historical Step13C Leakage

Original artifact:

```text
data/processed/vkos/training_pilot/step13c/vkos_baseline_pipeline.joblib
```

SHA256:

```text
7424EAF21C6FC866628F11565C950D588A1F969D6E68A790C664ABCEB9EA9226
```

Model name:

```text
step13c_logistic_regression_pilot
```

The original model was fitted on all 30 pilot records.

Therefore the historical:

```text
Accuracy = 0.8000
```

is **not a valid held-out generalization result**.

It must not be presented as final accuracy.

The artifact should remain preserved as historical pilot evidence.

---

# 12. Corrected Held-Out Pilot

Corrected evaluator:

```text
scripts/evaluation/evaluate_phase7_held_out.py
```

## Protocol A

Train 19, test 5.

```text
Accuracy      0.6000
Balanced Acc  0.5000
Precision     0.6000
Recall        1.0000
Specificity   0.0000
F1            0.7500
```

Confusion matrix:

```text
TN=0
FP=2
FN=0
TP=3
```

## Protocol B

Train 25, test 5.

```text
Accuracy      0.8000
Balanced Acc  0.7500
Precision     0.7500
Recall        1.0000
Specificity   0.5000
F1            0.8571
```

Confusion:

```text
TN=1
FP=1
FN=0
TP=3
```

These results are still based on only five held-out records and are not sufficient for final research claims.

---

# 13. Baselines

Current core baselines:

## Baseline 1 — Indiscriminate ENRICH

Enrich every entity.

## Baseline 2 — Resolution threshold

```text
resolution_score_best >= 0.50
```

## Baseline 3 — Wiki + visual verification

Require:

```text
knowledge match
+
visual verification >= 0.25
```

A random-enrichment baseline was recommended during critical review, but if it is added to final evaluation it must be incorporated before TEST rather than introduced after seeing TEST results.

---

# 14. Entity Pipeline

The intended entity flow:

```text
Detection
    ↓
Candidate generation
    ↓
Knowledge search
    ↓
Candidate ranking
    ↓
Entity resolution
    ↓
Visual verification
    ↓
Verified / Alternative / UNKNOWN
```

A detector label such as:

```text
car
```

does not prove:

```text
Ferrari F40
```

Fine-grained identity requires additional evidence.

---

# 15. Knowledge Retrieval

Primary external knowledge sources include Wikidata/Wikipedia-style data.

Retrieval should:

1. search candidates
2. preserve identifiers
3. rank candidates
4. resolve candidates
5. preserve provenance
6. expose only permitted evidence downstream

Knowledge richness is not proof of identity.

---

# 16. Visual Verification

Validated model:

```text
OpenCLIP ViT-B/32
laion2b_s34b_b79
```

For video:

```text
similarity =
0.7 × object similarity
+
0.3 × context similarity
```

Supported thresholds:

```text
0.25
0.18 uncertain
```

The 0.18 value was not tuned during Phase 7, so do not describe it as an experimentally optimized threshold.

---

# 17. Video Processing

Validated configuration:

```text
Frame sampling: 5 FPS

Grounding DINO:
box threshold = 0.25
text threshold = 0.20

ByteTrack:
track activation threshold = 0.25
track buffer = 30
match threshold = 0.8

Crop margin = 0.15
```

Representative-frame selection is deterministic.

The purpose of tracking is to convert repeated frame-level detections into track-level reasoning units.

---

# 18. Strict Video Evidence

Video entity claims require alignment between:

```text
track
+
representative evidence
+
candidate entity
+
knowledge
```

If alignment cannot be established:

```text
entity-specific knowledge = withheld
```

Do not force nulls into valid evidence.

---

# 19. Step14 Video Evidence Result

Pilot:

```text
10 video records
```

Result:

```text
VERIFIED               0/10
WITHHELD_UNVERIFIED    8/10
NOT_AVAILABLE          2/10
```

Safety checks:

```text
13/13 passed
```

Interpretation:

This validates the **safety/withholding mechanics**.

It does not demonstrate successful external video knowledge yield. The observed knowledge yield was zero in this pilot.

---

# 20. Qwen Limitation

Qwen2.5-VL was intended for multimodal candidate/entity understanding.

The model/cache existed locally, but Windows inference failed with:

```text
OS error 1455
```

associated with Windows pagefile/commit limitations.

Therefore:

> Qwen local generation success is NOT established.

The fallback mechanism is valid, but the project must not claim Qwen inference works unless it is actually executed successfully in the target environment.

---

# 21. Script Generation

Relevant components:

```text
app/generation/script_engine.py
app/generation/fallback.py
```

The generator receives:

- scene context
- detected entities
- verified entities
- knowledge
- evidence/provenance
- confidence
- UNKNOWN/SKIP states

The generator must not invent facts.

The prompt should explicitly instruct:

- use supplied evidence
- never invent identity
- never invent facts
- preserve UNKNOWN
- do not present unverified claims
- use generic language when evidence is insufficient

---

# 22. Fallback Generation

Fallback generation exists so the application can still produce a safe contextual script if the preferred generation model is unavailable.

Fallback quality is not assumed to equal the intended VLM/LLM.

It should use:

- observations
- verified entities
- supported context
- generic descriptions

and never unsupported entity-specific facts.

---

# 23. Code Architecture

Core modules include:

```text
app/
    pipeline/
        ingestion.py
        detection.py
        tracking.py
        candidate_generation.py
        knowledge_retrieval.py
        candidate_ranking.py
        visual_verification.py
        vkos_gate.py

    generation/
        script_engine.py
        fallback.py

src/
    evidence_fusion/
        fuse.py

    knowledge_retrieval/
        entity_resolver.py

    vkos/
        feature_schema.py
        feature_extractor.py
        step13c_train.py
        video_tracking_reextract.py

scripts/
    extraction/
        extract_full_scale_upstream.py

    evaluation/
        evaluate_phase7_held_out.py
        evaluate_full_scale.py
```

The actual repository is authoritative if files have been added or renamed after this handoff.

---

# 24. Historical Pilot Validation

The project has pilot validation for:

- preprocessing: 25/25 PASS
- candidate generation
- entity resolution
- Wikidata coverage
- visual verification
- VKOS feature/annotation design
- tracking
- Step14 evidence safety
- Kaggle dependency/model loading
- pipeline smoke tests

These do not prove full-scale final performance.

---

# 25. Full-Scale Upstream Extraction

The intended development extraction target is:

```text
TRAIN + VALIDATION = 8,500
```

This is **not** the final classifier test.

Correct order:

```text
1. Complete 8,500 upstream extraction
2. Audit artifacts
3. Train classifier on TRAIN
4. Select permitted choices on VALIDATION
5. Freeze
6. Refit TRAIN+VAL
7. Evaluate sealed TEST
```

---

# 26. Full-Scale Extraction Driver

The production driver is:

```text
scripts/extraction/extract_full_scale_upstream.py
```

Do not use the pilot-specific extractor as if it were the full-scale driver.

Historical pilot extractor:

```text
src/vkos/reextract_upstream_pilot.py
```

contains pilot-specific assumptions and should not be blindly reused for 10K-scale processing.

Reusable components can be reused.

---

# 27. Extraction Failure Semantics

The extractor should distinguish:

```text
SUCCESS
FAILED
FAILED_STAGE_UNAVAILABLE
conditional stage skip
```

A conditional visual-verification skip because there are no candidates is different from a broken implementation.

A known invalid media file must be marked as failed/unusable rather than pretending it is valid.

---

# 28. Production Checkpoint

A historical Kaggle run reached:

```text
5,254 committed
5,253 SUCCESS
1 FAILED
0 TEST
```

Failed record:

```text
MSRVTT_000105
```

The failure was associated with:

```text
._video9560.mp4
```

an AppleDouble metadata sidecar that was not a valid video.

At that checkpoint:

```text
4,392 TRAIN completed
862 VALIDATION completed
```

Remaining DEV:

```text
3,246
```

Historical video completion:

```text
367 / 3,613 videos
```

MSR-VTT:

```text
366 / 2,763
```

UCF101:

```text
1 / 850
```

Images:

```text
4,887 / 4,887
```

These numbers are checkpoint-specific and must be re-audited before continuation.

---

# 29. Checkpoint Recovery

Recovered directory:

```text
migration/kaggle_recovery/version_354919890_checkpoint_5254
```

Recovered:

```text
202 files
~10.36 MB
```

Core artifacts include:

```text
first_checkpoint_report.json
extraction_manifest.json
full_scale_core_features.csv
tracking_manifest.json
object_track_alignment.csv
video_track_features.csv
```

The recovered checkpoint invariant:

```text
committed = 5,254
success = 5,253
failed = 1
test = 0
duplicates = 0
```

Feature CSV:

```text
5,254 rows
17 columns
```

Recovery itself:

- did not modify source code
- did not start a Kaggle kernel
- did not overwrite source data
- did not upload changes

**Important:** recovery existence does not automatically prove resume compatibility. Before continuation, verify checkpoint schema, paths, artifact existence, sample IDs, success semantics, and resume logic.

---

# 30. Resume Rules

Desired resume behavior:

```text
SUCCESS + required artifacts
    → skip

FAILED
    → retry

missing/incomplete
    → process

TEST
    → never process during DEV
```

Checkpointing should be atomic.

Historical production configuration checkpointed approximately every:

```text
50 samples
```

---

# 31. Kaggle Migration

Kaggle was selected because heavy local processing produced workstation thermal/overheat concerns.

Kaggle is an **execution environment for research-scale processing**, not necessarily the final web deployment.

Verified Kaggle runtime:

```text
Python 3.13.15
PyTorch 2.11.0+cu128
CUDA 12.8
2 × Tesla T4
OpenCV 4.14.0
transformers 5.16.1
huggingface_hub 1.29.0
```

Original verified local environment:

```text
Python 3.12.9
PyTorch 2.12.1+cu130
CUDA 13.0
NVIDIA RTX 3060 12 GB
```

Do not use older reports claiming Python 3.10 / RTX 4070 as the actual local environment.

---

# 32. Kaggle Dataset Mounts

Actual mounts were:

```text
/kaggle/input/datasets/prajwalshashi/v2s-code-and-models
/kaggle/input/datasets/prajwalshashi/v2s-raw-videos
```

MSR-VTT:

```text
/kaggle/input/datasets/prajwalshashi/v2s-raw-videos/v2s-msrvtt/MSRVTT/videos/all
```

UCF101:

```text
/kaggle/input/datasets/prajwalshashi/v2s-raw-videos/v2s-ucf101/UCF101/UCF-101
```

---

# 33. Kaggle Dependency Validation

Initial missing packages:

```text
supervision
open_clip_torch
ftfy
pydeprecate
```

Grounding DINO also required:

```text
addict
yapf
```

Final validated wheel bundle:

```text
supervision-0.30.1
open_clip_torch-3.3.0
ftfy-6.3.1
pydeprecate-0.11.0
addict-2.4.0
yapf-0.43.0
```

Recorded SHA256 values:

```text
supervision:
5152F8440B26577E0A4EF3F5DCBE3ECCACD7CD2F50235E7CDCDA0A469C0CC1AC

open_clip_torch:
C549AD5ED6BFC119CC11105033C0A2B9D7A2A4AFEB40A58A09AAB3DA1A0043CE

ftfy:
7C70EB532015CD2F9ADB53F101FB6C7945988D023A085D127D1573DC49DD0083

pydeprecate:
CBD4D39D2DE22A1B284C586C0DAF054EBA6EF7B854904D236ADE49F885B21738

addict:
249BB56BBFD3CDC2A004EA0FF4C2B6DDC84D53BC2194761636EB314D5CFA5DFC

yapf:
224FAFFBC39C428CB095818CF6EF5511FDAB6F7430A10783FDFB292CCF2852CA
```

Final preflight achieved:

```text
KAGGLE_DEPENDENCY_VALIDATED
```

Validated:

- six wheels
- ByteTrack
- OpenCLIP
- Grounding DINO
- pipeline imports
- video smoke test
- CUDA loading
- offline model loading
- zero network calls during preflight

Grounding DINO loaded on CUDA in approximately:

```text
39.58 seconds
```

---

# 34. Hugging Face Offline Setup

The Kaggle preflight configured caches before importing transformer-dependent libraries.

Relevant variables:

```text
HF_HUB_CACHE
HUGGINGFACE_HUB_CACHE
TRANSFORMERS_CACHE
```

Offline flags were enabled.

The goal is deterministic execution without surprise downloads.

---

# 35. Packaging

Core package:

```text
migration/kaggle_package/
```

Approximate sizes:

```text
source                 18.54 MB
checkpoint            151.78 MB
knowledge cache         7.72 MB
Grounding DINO weights 661.85 MB
HF caches              997.82 MB
core payload           ~1.79 GB
```

Raw:

```text
MSR-VTT ~6.26 GB
UCF101  ~6.70 GB
total raw ~12.96 GB
```

Raw counts:

```text
MSR-VTT 10,004 files
UCF101  13,320 files
total   23,324 files
```

The canonical manifest selects the intended 10K records; do not process every raw file automatically.

---

# 36. Archive Hashes

Core:

```text
v2s-code-and-models.tar.gz
367C86091E3CBD7EF5BBC3B01871627981369D22E4509593B49E930D6FBB0694
```

MSR-VTT:

```text
v2s-msrvtt.tar.gz
4939DDAB88FB70907205E70D3E640C0E1D502BE2B1BC4B9C98E3852D2EAAA12B
```

UCF101:

```text
v2s-ucf101.tar.gz
8ED0193C496BF08EEA305093E03352BF6D74B44DB798F922E4930E1CA42AA701
```

---

# 37. Portability Fix

A hardcoded Windows path existed in:

```text
src/vkos/video_tracking_reextract.py
```

The authorized portability change was:

```python
BASE_DIR = Path(__file__).resolve().parents[2]
```

This allows Linux/Kaggle path resolution.

It was intentionally minimal and did not alter the research methodology.

---

# 38. Label Provenance

Authoritative human labels originate from:

```text
Step12 / Step12B
→ vkos_pilot_training_records.json
→ step13c_predictions.csv
```

Ground truth field:

```text
true_binary_target
```

Model prediction columns must be ignored as ground truth.

Current reconciliation:

```text
TRAIN:      19 labeled
VALIDATION:  6 labeled
TEST:        5 labeled
TOTAL:      30 labeled
```

The remaining records are unlabeled.

Do not fabricate labels.

---

# 39. Major Methodological Issue for Final 8,500 Fit

The protocol says the final model may be refit on:

```text
TRAIN + VALIDATION = 8,500
```

but only a small subset currently has human labels.

Before final evaluation, document exactly how supervised labels are obtained for the final training procedure.

Valid approaches could involve:

- collecting the planned human labels
- formally defining a semi-supervised approach
- restricting fitting to labeled records
- revising the protocol before TEST

Do not silently assign ENRICH/SKIP to unlabeled records.

---

# 40. Upstream Scalability

Reusable components are scalable with care:

- Grounding DINO with batching
- evidence fusion
- entity resolution with caching/rate limiting
- OpenCLIP
- VKOS feature extraction

The full-scale driver must be:

- manifest-driven
- resumable
- checkpointed
- deterministic
- rate-limited
- artifact-validating

Historical projected processing time estimates were only estimates. Final performance must be measured.

---

# 41. Data Leakage Risks

Watch for:

- test images in reference banks
- test labels used for threshold selection
- model predictions used as ground truth
- full-dataset statistics including TEST
- prompt tuning after TEST
- generation tuning using TEST scripts
- knowledge/reference material derived from test labels

A dedicated reference collection should not contain test images.

---

# 42. OCR

OCR is evidence, not truth.

It can support:

- candidate generation
- entity resolution
- visual/context interpretation

but OCR may be incorrect.

It must not bypass verification.

---

# 43. Generation Safety

The generator should receive only permitted evidence.

Before generation verify:

```text
[ ] UNKNOWN has not become a named entity
[ ] unsupported knowledge claims are absent
[ ] unverified video evidence is withheld
[ ] SKIP entities do not contribute unsupported facts
[ ] OCR is treated as evidence, not absolute truth
[ ] provenance is preserved
```

---

# 44. Production Web Architecture

Recommended separation:

```text
User
  ↓
Next.js / React frontend
  ↓
FastAPI backend
  ↓
GPU worker
  ├── Grounding DINO
  ├── ByteTrack
  ├── OpenCLIP
  ├── Knowledge retrieval
  ├── VKOS
  └── Generator
  ↓
Result
```

Vercel is suitable for frontend hosting.

Do not put the entire GPU-heavy pipeline inside a serverless Vercel runtime.

Potential GPU hosts:

- RunPod
- Modal
- Hugging Face Spaces
- dedicated NVIDIA GPU VM

Provider selection should follow final benchmark/cost testing.

---

# 45. Privacy

The intended requirement is that uploaded video is not retained after processing.

A real deployment needs:

1. temporary storage
2. job ID
3. processing
4. result delivery
5. automatic deletion
6. deletion monitoring

Do not claim privacy compliance merely because the architecture describes deletion.

---

# 46. API Suggestion

A possible API:

```text
POST /api/v1/process
```

returns:

```json
{
  "job_id": "...",
  "status": "queued"
}
```

Status:

```text
GET /api/v1/process/{job_id}
```

Result:

```text
GET /api/v1/process/{job_id}/result
```

These are recommended deployment interfaces, not current verified API contracts.

---

# 47. Job Processing

For multiple users:

```text
Frontend
   ↓
FastAPI
   ↓
Job queue
   ↓
GPU workers
```

Large models should be loaded once per worker rather than for every request.

Use queueing if simultaneous GPU jobs are expected.

---

# 48. Performance

Previous rough planning estimates were:

```text
single image       ~5–20 sec
10–30 sec video    ~15–60 sec
1 minute video     ~30–120 sec
long video         potentially minutes
```

These are **not measured final benchmarks**.

Measure:

- upload
- decoding
- detection
- tracking
- candidate generation
- knowledge retrieval
- visual verification
- VKOS
- generation
- total latency

---

# 49. Testing

## Unit

Test:

- feature extraction
- missing values
- threshold
- UNKNOWN
- SKIP
- candidate ranking
- evidence validation

## Integration

Test:

```text
input → detection → candidates → knowledge → VKOS → generation
```

## Video

Test:

- frame sampling
- tracking
- representative frames
- crops
- evidence alignment

## Safety

Explicitly test:

```text
UNKNOWN ≠ guessed identity
SKIP ≠ no script
unverified ≠ verified
```

---

# 50. Evaluation

Final evaluation should cover:

## Perception

- detection metrics
- tracking metrics
- visual verification

## Entity resolution

- precision
- recall
- F1
- top-k accuracy where appropriate
- UNKNOWN behavior

## ENRICH/SKIP

- accuracy
- balanced accuracy
- precision
- recall
- F1
- ROC-AUC if appropriate
- PR-AUC if appropriate
- confusion matrix

## Selective enrichment

Compare:

```text
VKOS
vs
indiscriminate enrichment
vs
heuristic baselines
```

## Script quality

Human evaluation:

- factuality
- relevance
- information richness
- fluency
- creator usefulness
- unsupported claims
- preference

---

# 51. Hypotheses

Possible formal hypotheses:

**H1:** Automatically derived features predict human ENRICH/SKIP decisions better than simple baselines.

**H2:** Selective enrichment reduces unnecessary knowledge retrieval.

**H3:** Selective enrichment preserves or improves factuality.

**H4:** Selective enrichment improves useful information per script.

**H5:** Human raters prefer selective-enrichment output over indiscriminate enrichment.

These are hypotheses, not results.

A negative result is scientifically valid.

---

# 52. Ablations

Recommended ablations:

1. remove VKOS → indiscriminate enrichment
2. remove visual verification
3. remove knowledge-availability features
4. remove OCR
5. remove scene context
6. remove tracking for video
7. disable UNKNOWN/abstention

Do not add post-hoc ablations after TEST if their design affects the frozen experiment without documenting the change.

---

# 53. Research Freeze

Before TEST:

Freeze:

- features
- model
- preprocessing
- threshold
- baselines
- prompts
- evidence rules
- dataset split
- labels
- generation strategy

After TEST:

Do not tune the model using TEST results.

If methodology changes, document it and rerun the affected evaluation.

---

# 54. Reproducibility

Record:

```text
seed
model version
dependency versions
GPU
CUDA
manifest hash
protocol hash
source commit
configuration
threshold
run timestamp
```

For extraction:

```text
checkpoint
success count
failure count
artifact count
```

---

# 55. Suggested Project Directory

Conceptually:

```text
Visual2Script/
├── app/
│   ├── pipeline/
│   └── generation/
├── src/
│   ├── evidence_fusion/
│   ├── knowledge_retrieval/
│   └── vkos/
├── scripts/
│   ├── extraction/
│   └── evaluation/
├── data/
│   ├── raw/
│   ├── processed/
│   └── splits/
├── models/
├── migration/
├── tests/
└── README.md
```

The actual repository is authoritative.

---

# 56. Rebuild Requirements

If the friend truly has only datasets and model files, they do **not** yet have enough for exact reproduction.

They also need:

```text
source code
configuration
knowledge retrieval code
entity resolver
VKOS schema
classifier code
fallback generator
annotation data
evaluation scripts
protocol
manifest
dependency definitions
model cache/version information
```

Dataset + model alone is not the whole project.

---

# 57. Minimum Rebuild Checklist

```text
[ ] Repository
[ ] Canonical manifest
[ ] Train/validation/test split
[ ] Protocol
[ ] Grounding DINO weights
[ ] OpenCLIP
[ ] Qwen if used
[ ] Knowledge cache
[ ] Dependencies
[ ] Pilot annotations
[ ] VKOS schema
[ ] Classifier code
[ ] Fallback
[ ] Extraction checkpoint
[ ] Evaluation scripts
[ ] Raw images
[ ] Raw videos
```

---

# 58. Rebuild Order

Start with:

```text
1. Environment
2. Dependency validation
3. Model loading
4. Manifest validation
5. One image
6. One video
7. Detection
8. Tracking
9. Candidate generation
10. Knowledge retrieval
11. Entity resolution
12. Visual verification
13. VKOS
14. Fallback/generation
15. Pilot integration
16. Large-scale DEV extraction
17. Final evaluation
18. Deployment
```

Never start a full 8,500/10,000 run before the one-image/one-video smoke test passes.

---

# 59. Current Project Status

## Substantially implemented / pilot validated

- core architecture
- ingestion
- preprocessing
- Grounding DINO detection
- ByteTrack tracking
- OCR/evidence
- candidate generation
- knowledge retrieval
- entity resolution
- OpenCLIP visual verification
- VKOS feature extraction
- ENRICH/SKIP gate
- fallback generation
- orchestration/CLI
- video evidence safety
- Kaggle dependency validation

## Known limitations / incomplete

- final large-scale DEV extraction is not established as complete
- final classifier TEST evaluation is not established
- original 30-record classifier artifact is contaminated for final evaluation
- Qwen Windows inference was unavailable
- larger human annotation set is required
- final human script-quality study is required
- final end-to-end performance benchmark is required
- production deployment still requires implementation/validation
- checkpoint recovery must be compatibility-checked before continuation

---

# 60. Correct Continuation Order

From the known checkpoint state:

```text
Verify 5,254 checkpoint compatibility
        ↓
Resume DEV extraction
        ↓
Reach 8,500
        ↓
Audit all 8,500
        ↓
Verify label provenance
        ↓
Train on TRAIN
        ↓
Select on VALIDATION
        ↓
Freeze
        ↓
Refit TRAIN + VALIDATION
        ↓
Evaluate sealed TEST
        ↓
Selective-enrichment comparison
        ↓
Human script evaluation
        ↓
Ablation/error analysis
        ↓
End-to-end benchmark
        ↓
Production deployment
```

---

# 61. What Must Never Be Done

Do not:

- call the old 0.8 pilot accuracy final
- call the historical classifier calibrated
- call Grounding DINO open-world
- treat all 10K records as labeled
- fabricate labels
- fabricate evidence
- turn UNKNOWN into a guess
- treat SKIP as "no script"
- process TEST during development
- tune on TEST
- fill missing video evidence
- silently change VKOS features
- silently change thresholds
- overwrite historical artifacts
- assume checkpoint compatibility without testing
- claim Qwen works without an actual successful run
- claim production readiness from a smoke test
- use a rough completion percentage as a scientific metric

---

# 62. What Should Be Done

Always:

- verify artifacts
- preserve hashes
- keep provenance
- separate development from TEST
- document failures
- preserve UNKNOWN
- preserve evidence withholding
- cache external knowledge
- rate-limit APIs
- checkpoint large runs
- use deterministic seeds
- validate dependencies
- benchmark real latency
- conduct human script evaluation
- report limitations honestly

---

# 63. Final One-Sentence Description

> **Visual2Script is an evidence-grounded multimodal visual-to-script system that learns which detected visual entities are worth external knowledge enrichment, selectively enriches those entities, and generates context-aware creator scripts while explicitly abstaining from unsupported identities and facts.**

---

# 64. Final Engineering Principle

If there is a choice between:

```text
A) making the system look complete
B) preserving evidence and explicitly admitting uncertainty
```

choose:

```text
B
```

That is central to the project's research integrity.

---

# Appendix A — Core Hashes

Manifest:

```text
46BC5607215803A19886D1AC846C7EC5A9F8ED9CDFAA19EF1DF68D276A5A6A6A6
```

Protocol:

```text
62920D4DC4CFF82E60B7A25B3DC40FEDA3102BCB27F9579DFAA3DBD762147519
```

Historical Step13C artifact:

```text
7424EAF21C6FC866628F11565C950D588A1F969D6E68A790C664ABCEB9EA9226
```

Core Kaggle archive:

```text
367C86091E3CBD7EF5BBC3B01871627981369D22E4509593B49E930D6FBB0694
```

MSR-VTT archive:

```text
4939DDAB88FB70907205E70D3E640C0E1D502BE2B1BC4B9C98E3852D2EAAA12B
```

UCF101 archive:

```text
8ED0193C496BF08EEA305093E03352BF6D74B44DB798F922E4930E1CA42AA701
```

---

# Appendix B — Validated Video Parameters

```text
Sampling: 5 FPS

Grounding DINO:
  box threshold = 0.25
  text threshold = 0.20

ByteTrack:
  activation threshold = 0.25
  buffer = 30
  match threshold = 0.8

Crop margin = 0.15

OpenCLIP:
  ViT-B/32
  laion2b_s34b_b79

Video similarity:
  0.7 object
  0.3 context

Verification thresholds:
  0.25
  0.18 uncertain
```

---

# Appendix C — VKOS Schema

```text
visual_verification_score
object_prominence
detection_confidence
modality
resolution_score_best
resolution_margin
knowledge_candidate_count
entity_type
has_wikidata_match
description_length
ocr_evidence_present
ocr_evidence_count
num_objects_in_scene
```

---

# Appendix D — Decision States

```text
VERIFIED
    Evidence supports the claim.

UNVERIFIED
    Evidence exists but does not satisfy the verification requirement.

WITHHELD_UNVERIFIED
    Entity-specific information is deliberately withheld.

NOT_AVAILABLE
    Required information/evidence is unavailable.

UNKNOWN
    Identity cannot be established.

ENRICH
    External entity-specific knowledge is justified.

SKIP
    External entity-specific enrichment is not justified,
    while script generation continues.
```

---

# Appendix E — Final Developer Rule

Never optimize the project for appearing complete.

Optimize it for:

```text
reproducibility
+
evidence
+
safety
+
methodological correctness
+
clear limitations
```

That is the standard required to turn Visual2Script from a collection of components into a defensible final-year research system.
