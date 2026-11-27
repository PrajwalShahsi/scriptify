# Scriptify — Phase D-0 Research Data, Artifact & Evaluation Audit

> **Document Type:** Factual technical & scientific audit (NO research paper prose).
> **Audit Date:** 2026-11-23 · **Production Pipeline Lock:** Commit `15a8606` (`scriptify/**` 100% frozen) · **Reference Archive:** `D:\My Drive\Visual2Script` (strictly read-only).
> **Sealed Split Policy:** `TEST = 1,500` records in `master_manifest.json` remain strictly sealed. Zero sealed `TEST` features or labels were inspected during this audit; only manifest `sample_id` and `split` counts were verified for leakage prevention.

---

## 1. Verified Dataset & Artifact Inventory (Disk Facts Only)

### 1.1 Canonical Master Manifest (`10,000` Samples)
| Field | Verified Fact |
|---|---|
| **Path** | `D:\My Drive\Visual2Script\data\splits\master_manifest.json` |
| **Format & Encoding** | JSON object with UTF-8 BOM (`utf-8-sig`), `manifest_version = 1.0`, `random_seed = 42` |
| **File Size / SHA-256** | `4,568,550 B` · `46bc5607215803a19886d1ac846c7ec5a9f8ed9cdfaa19ef1df68d276a5a6a6a` |
| **Total Records** | `10,000` (`5,750` images, `4,250` videos) |
| **Datasets** | Open Images (`2,500`), LVIS (`2,500`), iNaturalist (`750`), MSR-VTT (`3,250`), UCF101 (`1,000`) |
| **TRAIN Split** | `7,000` (`4,025` images, `2,975` videos) |
| **VALIDATION Split** | `1,500` (`862` images, `638` videos) |
| **Sealed TEST Split** | **`1,500`** (`863` images, `637` videos) — **SEALED; zero access permitted during DEV labeling/training** |

### 1.2 Recovered Full-Scale DEV Feature Extraction Checkpoint (`5,254` Records)
| Field | Verified Fact |
|---|---|
| **Primary Feature CSV** | `D:\My Drive\Visual2Script\migration\kaggle_recovery\version_354919890_checkpoint_5254\full_scale_core_features.csv` |
| **File Size / SHA-256** | `462,951 B` · `8ce8311eb1fe8705b4cd1f6f3a18cd81720160a6f3c938c8ae85929763ace877` |
| **Shape & Columns** | `5,254 rows × 17 columns` (`sample_id`, `split`, `dataset`, `status` + exact 13 CORE VKOS features) |
| **Extraction Status** | `5,253 SUCCESS`, `1 FAILED` (`MSRVTT_000105` — macOS AppleDouble `._video9560.mp4`) |
| **Modality Counts** | **`4,887` images** (`modality = 0`: `100%` of DEV images) + **`367` videos** (`modality = 1`: `366 SUCCESS`, `1 FAILED`) |
| **Dataset Breakdown (All / SUCCESS)** | Open Images: `2,125` (`2,125`), LVIS: `2,125` (`2,125`), iNaturalist: `637` (`637`), MSR-VTT: `366` (`365`), UCF101: `1` (`1`) |
| **Manifest Split Breakdown** | **`4,392 TRAIN`**, **`862 VALIDATION`**, **`0 TEST`** |
| **Sealed TEST Overlap** | **`0 / 5,254`** (programmatically verified against all `1,500` sealed TEST IDs) |
| **Remaining DEV Target** | `3,246` DEV video records not yet extracted (`8,500 DEV target − 5,254 committed`) |
| **Companion Metadata Artifacts** | Per-sample `entity_resolution/` (`5,247` files in `data/processed/vkos/full_scale_upstream/` + `49` video files in `checkpoint_5254/`), `evidence_fusion/` (`5,246` + `49`), `visual_verification/` (`5,247` + `49`), `grounding_dino/` (`4,887` images), plus `tracking/object_track_alignment.csv` (`367` videos) and `extraction_manifest.json` (`4,972,472 B`). |

> [!NOTE]
> An earlier partial snapshot exists at `D:\My Drive\Visual2Script\data\processed\vkos\full_scale_upstream\features\full_scale_core_features.csv` (`5,205` rows: `4,887` images + `318` videos, `0` TEST overlap). `checkpoint_5254` supersedes it by `+49` video records (`MSRVTT_000318`–`MSRVTT_000366`) and is the canonical DEV feature source for Phase D.

#### DEV Checkpoint (`N = 5,254`) Structural & Missingness Facts
- **Video entity-feature withholding (`367 / 367` videos):** `object_track_alignment.csv` reports `366 NOT_AVAILABLE` and `1 UNVERIFIED`. Per the Step 13B alignment invariant (`TRACKING SUCCESS + NO VERIFIED OBJECT↔TRACK CORRESPONDENCE = ENTITY-SPECIFIC EVIDENCE WITHHELD`), all 11 entity-specific CORE features are legitimately `NULL` for all `367` video rows; only `modality` and `num_objects_in_scene` are populated.
- **Image feature distributions (`4,887` images):**
  - `has_wikidata_match`: `4,866` matched (`1.0`), `21` unmatched (`0.0`).
  - `resolution_score_best`: mean `0.6467` (std `0.0432`, range `0.00–0.71`; concentrated around `0.65`).
  - `visual_verification_score`: `4,849` non-null (`38` image nulls), mean `0.2270`, std `0.0633`, range `0.0691–0.3981` (p25 `0.1746`, median `0.2264`, p75 `0.2784`).
  - `description_length`: mean `60.25` chars (p25 `18`, median `55`, p75 `98`, max `218`).
  - `object_prominence` & `detection_confidence`: `17` image nulls (`0.35%` of images).
  - `resolution_margin`: `28` image nulls (`0.57%` of images; `< 2` Wikidata candidates).
  - **`ocr_evidence_present` & `ocr_evidence_count`**: `0.0` across all `4,887` DEV images (`0/200` sampled `evidence_fusion` JSONs contained OCR text).
  - **`entity_type`**: `'none'` across all `4,887` DEV images (Step 9 `candidate_type` was not populated in this Kaggle upstream pass; human labelers inspect real detected labels and Wikidata candidate labels/descriptions from companion `evidence_fusion/` and `entity_resolution/` JSONs).

---

### 1.3 Existing Human-Labeled VKOS Pilot Dataset (`N = 30`)
| Field | Verified Fact |
|---|---|
| **Authoritative Labels JSON** | `D:\My Drive\Visual2Script\data\processed\vkos\training_pilot\vkos_pilot_training_records.json` (`10,044 B`, SHA-256 `dc3ac5efa683d79bfe981eb795f0c6465fdb764dbbc9...`) |
| **Authoritative Labels CSV** | `D:\My Drive\Visual2Script\data\processed\vkos\training_pilot\vkos_pilot_training_records.csv` (`3,160 B`, SHA-256 `7fe812aea21af129ed2581e02985a8b03ff4ef05d8df489ac3f593eed7b2394a`) |
| **Feature Matrix CSV** | `D:\My Drive\Visual2Script\data\processed\vkos\training_pilot\step13c_feature_matrix.csv` (`7,843 B`, SHA-256 `d1deb25962dddf519116426fa464ed39a7944c42e807b75fb081f424db347cb6`, `30 rows × 41 cols`) |
| **Historical Step 13C Predictions** | `D:\My Drive\Visual2Script\data\processed\vkos\training_pilot\step13c\step13c_predictions.csv` (`2,183 B`, SHA-256 `148690eb434db4c9c41beb0d1f044e6ccfe1b808b4183d6d09fe247e12a955e2`) |
| **Total Records & Class Split** | **`N = 30`** · **`21 ENRICH` (`70.0%`)**, **`9 SKIP` (`30.0%`)** · `0 ABSTAIN`, `0 QUARANTINE` (`21` dual-annotator agreement-confirmed + `9` senior-adjudicated binary) |
| **Modality Split** | `20` images (`14 ENRICH`, `6 SKIP`) · `10` videos (`7 ENRICH`, `3 SKIP`; `0/10` verified object↔track alignment) |
| **Dataset Confounding (Severe)** | Open Images: `1 ENRICH / 5 SKIP` (`16.7%` ENRICH) · LVIS: `9 / 1` (`90.0%`) · iNaturalist: `4 / 0` (`100.0%`) · MSR-VTT: `2 / 3` (`40.0%`) · UCF101: `5 / 0` (`100.0%`) |
| **Manifest Split Provenance (CRITICAL)** | **`19 TRAIN`**, **`6 VALIDATION`**, **`5 TEST`** (overlap with `checkpoint_5254`: `18` DEV IDs) |

> [!WARNING]
> **Historical Pilot `TEST`-Split Contamination Finding:** Five (`5`) of the `30` historical Step 12B/13C pilot records belong to `split == "TEST"` in `master_manifest.json` (selected before the sealed-TEST isolation rule was formalized). Accordingly:
> 1. `experiments/label_vkos_cli.py` programmatically excludes **all `1,500` sealed `TEST` IDs** AND all `30` pilot IDs (asserting `sealed_test_overlap == 0`).
> 2. `experiments/train_eval_vkos.py` enforces **strict exclusion** of any `split == "TEST"` ID during merged Phase D training (`N = 25` clean DEV pilot + new DEV labels → `0` sealed `TEST` overlap). In `--pilot-only` audit mode, it reproduces both the exact historical `N = 30` Step 13C benchmark AND the clean `N = 25` DEV-only (`TEST`-excluded) subset.

#### Exact 13 CORE VKOS Feature Missingness in Pilot (`N = 30`, Step 13C Aligned)
> Note: `step13c_feature_matrix.csv` stores un-withheld zeros for video semantic/knowledge/OCR columns, whereas canonical `step13c_train.py` enforces Step 13B withholding (setting all 11 entity-specific columns to `NULL` for the `10` unverified video records). Both `vkos_baseline_pipeline.joblib` and `experiments/train_eval_vkos.py` enforce the canonical Step 13B alignment rule below:

| # | CORE Feature | Group | Type | Available (`N=30`) | Missing (`N=30`) | Image Missing (`N=20`) | Video Missing (`N=10`) | Reason |
|---|---|---|---|---:|---:|---:|---:|---|
| 1 | `visual_verification_score` | visual | float | 19 | 11 (`36.67%`) | 1 (`5.0%`) | 10 (`100.0%`) | 10 unverified video alignment; 1 image crop unavailable |
| 2 | `object_prominence` | visual | float | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment |
| 3 | `detection_confidence` | visual | float | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment |
| 4 | `modality` | visual | binary | 30 | 0 (`0.00%`) | 0 (`0.0%`) | 0 (`0.0%`) | Complete scene-level feature |
| 5 | `resolution_score_best` | semantic | float | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment |
| 6 | `resolution_margin` | semantic | float | 19 | 11 (`36.67%`) | 1 (`5.0%`) | 10 (`100.0%`) | 10 unverified video alignment; 1 image `< 2` candidates |
| 7 | `knowledge_candidate_count` | semantic | int | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment |
| 8 | `entity_type` | semantic | categorical | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment (all 20 images `'none'`) |
| 9 | `has_wikidata_match` | knowledge | binary | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment |
| 10 | `description_length` | knowledge | int | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment |
| 11 | `ocr_evidence_present` | context | binary | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment |
| 12 | `ocr_evidence_count` | context | int | 20 | 10 (`33.33%`) | 0 (`0.0%`) | 10 (`100.0%`) | 10 unverified video alignment |
| 13 | `num_objects_in_scene` | context | int | 30 | 0 (`0.00%`) | 0 (`0.0%`) | 0 (`0.0%`) | Complete scene-level feature |

---

## 2. Production Pilot Artifact (`vkos_baseline_pipeline.joblib`) & Baseline Audit

### 2.1 Frozen Model Artifact Inspection (Read-Only)
| Property | Verified Fact |
|---|---|
| **Production Path (LOCKED)** | `D:\My Drive\Scriptify\data\models\vkos_baseline_pipeline.joblib` (`5,754 B`) |
| **Reference Copy (Read-Only)** | `D:\My Drive\Visual2Script\data\processed\vkos\training_pilot\step13c\vkos_baseline_pipeline.joblib` (`5,754 B`) |
| **SHA-256 (100% Identical)** | `7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226` |
| **Calibration Status** | **`UNCALIBRATED_PILOT_ESTIMATE`** (`PILOT_METHODOLOGY_VALIDATION_NOT_PRODUCTION`) |
| **Pipeline Step 1 (`preprocessor`)** | `ColumnTransformer`: (a) `num` (`12` numeric CORE features) → `SimpleImputer(strategy='median', add_indicator=True)` → `StandardScaler()`; (b) `cat` (`entity_type`) → `SimpleImputer(strategy='most_frequent')` → `OneHotEncoder(handle_unknown='ignore', sparse_output=False)` → `23` transformed columns (`12` scaled numeric + `10` missing indicators + `1` OHE `entity_type_none`) |
| **Pipeline Step 2 (`classifier`)** | `LogisticRegression(C=1.0, class_weight='balanced', max_iter=1000, random_state=42, solver='lbfgs')` (`intercept = +0.3449`) |
| **In-Sample Fitting Caveat** | The serialized `.joblib` was fitted on **all `30` pilot records** after CV; scoring the serialized `.joblib` directly on those 30 records measures **in-sample training fit**, NOT generalization. All unbiased estimates MUST come from strictly in-fold CV or held-out splits. |

### 2.2 Historical Step 13C Reference Metrics (`step13c_metrics.json`, 5-Fold Stratified CV, `N = 30`)
- **All 30 Records (OOF):** Accuracy `0.4667`, Balanced Accuracy `0.4286`, Precision `0.6471`, Recall `0.5238`, F1 `0.5789`, ROC-AUC `0.5317`, PR-AUC `0.7373`, Confusion Matrix `TN=3, FP=6, FN=10, TP=11`.
- **Image Subgroup (`N = 20`: 14 ENRICH, 6 SKIP):** Accuracy `0.6000`, Balanced Accuracy `0.5714`, Precision `0.7500`, Recall `0.6429`, F1 `0.6923`, ROC-AUC `0.6667`, PR-AUC `0.8404` (`TN=3, FP=3, FN=5, TP=9`).
- **Video Subgroup (`N = 10`: 7 ENRICH, 3 SKIP — 11/13 features NULL):** Accuracy `0.2000`, Balanced Accuracy `0.1429`, Precision `0.4000`, Recall `0.2857`, F1 `0.3333`, ROC-AUC `0.1190` (`TN=0, FP=3, FN=5, TP=2`).
- **Statistical Limitations Flagged:**
  1. Severe small-sample variance (`N = 30`, only `6` validation rows per fold; fold ROC-AUC swings from `0.375` to `1.000`).
  2. Class imbalance (`70%` ENRICH vs `30%` SKIP) compounded by severe dataset-level confounding (`iNaturalist` and `UCF101` are `100%` ENRICH; `Open Images` is `83.3%` SKIP).
  3. Zero OCR variation (`ocr_evidence_present == 0`) and constant `entity_type == 'none'` in the pilot features, causing zero-weight coefficients on OCR features.
  4. `5/30` pilot IDs fall inside `master_manifest.json` `split == "TEST"`, requiring clean `TEST`-excluded training in Phase D.
  5. Probability outputs remain strictly **`UNCALIBRATED_PILOT_ESTIMATE`**.

### 2.3 Reproduced `--pilot-only` Baseline Audit (`experiments/train_eval_vkos.py --pilot-only`)
Verified live on `2026-11-22T19:26:22Z` (`random_state = 42`, in-fold `ColumnTransformer` + `Pipeline`, `calibration_status = UNCALIBRATED_PILOT_ESTIMATE`, production `vkos_baseline_pipeline.joblib` SHA-256 `7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226` verified untouched).

#### A. Historical Step 13C Reproduction (`N = 30`: `21 ENRICH / 9 SKIP`, includes 5 pre-seal `TEST` IDs)
**5-Fold Stratified CV (Out-of-Fold Pooled):**

| Model / Baseline | Acc | BalAcc | Prec | Rec | F1 (Fold Mean±SD) | ROC-AUC | PR-AUC | Brier | CM (TN/FP/FN/TP) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `LogisticRegression` | 0.4667 | 0.4286 | 0.6471 | 0.5238 | 0.5789 (`0.522±0.274`) | 0.5503 | 0.7718 | 0.2693 | `3/6/10/11` |
| `RandomForest` | 0.5333 | 0.4762 | 0.6842 | 0.6190 | 0.6500 (`0.615±0.174`) | 0.5503 | 0.7543 | 0.2419 | `3/6/8/13` |
| `HistGradientBoosting` | 0.5333 | 0.4762 | 0.6842 | 0.6190 | 0.6500 (`0.615±0.174`) | 0.5926 | 0.8025 | 0.2780 | `3/6/8/13` |
| `RuleBaseline_AlwaysEnrich` | 0.7000 | 0.5000 | 0.7000 | 1.0000 | 0.8235 (`0.822±0.044`) | 0.5000 | 0.7000 | 0.3000 | `0/9/0/21` |
| `RuleBaseline_ConfidenceThreshold` | 0.5333 | 0.6032 | 0.8182 | 0.4286 | 0.5625 (`0.539±0.131`) | 0.5556 | 0.7892 | 0.3994 | `7/2/12/9` |

- **Exact Step 13C Class Match:** `LogisticRegression` reproduces `step13c_metrics.json` `30/30` on predicted classes (`Acc=0.4667`, `BalAcc=0.4286`, `Prec=0.6471`, `Rec=0.5238`, `F1=0.5789`, `TN=3, FP=6, FN=10, TP=11`), image subgroup (`N=20`: `Acc=0.6000, BalAcc=0.5714, F1=0.6923, ROC-AUC=0.6548, Brier=0.2479`), and video subgroup (`N=10`: `Acc=0.2000, BalAcc=0.1429, F1=0.3333, ROC-AUC=0.0952, Brier=0.3121`).
- **80/20 Stratified Held-Out Split (`24 train / 6 test`):** `LogisticRegression` Acc `0.5000`, BalAcc `0.5000`, F1 `0.5714`, ROC-AUC `0.6250`, Brier `0.2768`; `RandomForest` Acc `0.6667`, BalAcc `0.6250`, F1 `0.7500`, ROC-AUC `0.7500`, Brier `0.1904`; `HistGradientBoosting` Acc `0.8333`, BalAcc `0.7500`, F1 `0.8889`, ROC-AUC `0.8750`, Brier `0.1266`; `AlwaysEnrich` Acc `0.6667`, BalAcc `0.5000`, F1 `0.8000`, ROC-AUC `0.5000`, Brier `0.3333`; `ConfidenceThreshold` Acc `0.5000`, BalAcc `0.6250`, F1 `0.4000`, ROC-AUC `0.5000`, Brier `0.4470`.
- **Frozen Production `.joblib` In-Sample Reference (NOT Generalization):** Acc `0.6667`, BalAcc `0.7619`, Prec `1.0000`, Rec `0.5238`, F1 `0.6875`, ROC-AUC `0.8122`, Brier `0.1739` (`TN=9, FP=0, FN=10, TP=11`) — contrast against OOF `BalAcc = 0.4286` / `ROC-AUC = 0.5503` proves severe small-sample overfitting when fitted on `N = 30`.

#### B. Clean DEV-Only Pilot Subset (`N = 25`: `18 ENRICH / 7 SKIP`, `0` Sealed `TEST` Overlap)
**5-Fold Stratified CV (Out-of-Fold Pooled — `19 TRAIN + 6 VALIDATION`, `17` images / `8` videos):**

| Model / Baseline | Acc | BalAcc | Prec | Rec | F1 (Fold Mean±SD) | ROC-AUC | PR-AUC | Brier | CM (TN/FP/FN/TP) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `LogisticRegression` | 0.5200 | 0.4048 | 0.6667 | 0.6667 | 0.6667 (`0.662±0.080`) | 0.4246 | 0.7352 | 0.2779 | `1/6/6/12` |
| `RandomForest` | 0.6000 | 0.4603 | 0.7000 | 0.7778 | 0.7368 (`0.736±0.092`) | 0.4405 | 0.6979 | 0.2554 | `1/6/4/14` |
| `HistGradientBoosting` | 0.6000 | 0.4167 | 0.6818 | 0.8333 | 0.7500 (`0.742±0.101`) | 0.5833 | 0.8092 | 0.2382 | `0/7/3/15` |
| `RuleBaseline_AlwaysEnrich` | 0.7200 | 0.5000 | 0.7200 | 1.0000 | 0.8372 (`0.833±0.068`) | 0.5000 | 0.7200 | 0.2800 | `0/7/0/18` |
| `RuleBaseline_ConfidenceThreshold` | 0.5200 | 0.5794 | 0.8000 | 0.4444 | 0.5714 (`0.551±0.190`) | 0.5397 | 0.7861 | 0.3857 | `5/2/10/8` |

- **80/20 Stratified Held-Out Split (`20 train / 5 test`):** `LogisticRegression` Acc `0.4000`, BalAcc `0.2500`, F1 `0.5714`, ROC-AUC `0.3750`, Brier `0.3922`; `RandomForest` Acc `0.4000`, BalAcc `0.2500`, F1 `0.5714`, ROC-AUC `0.1250`, Brier `0.2929`; `HistGradientBoosting` Acc `0.6000`, BalAcc `0.3750`, F1 `0.7500`, ROC-AUC `0.6250`, Brier `0.3069`; `AlwaysEnrich` Acc `0.8000`, BalAcc `0.5000`, F1 `0.8889`, ROC-AUC `0.5000`, Brier `0.2000`; `ConfidenceThreshold` Acc `0.8000`, BalAcc `0.8750`, F1 `0.8571`, ROC-AUC `0.8750`, Brier `0.2810`.
- **Dry-Run Labeling Pool Verified (`experiments/label_vkos_cli.py --dry-run`):** `170` stratified DEV candidates across `30` unique strata (`145` images: `49` LVIS, `48` iNaturalist, `48` Open Images + `25` videos: `24` MSR-VTT, `1` UCF101; `142 TRAIN / 28 VALIDATION`), **`0` sealed `TEST` overlap**, **`0` pilot ID overlap**.

---

## 3. Exact Numbered Phase D Execution Sequence

### Phase D1 — Stratified Human Annotation of `120–170` DEV Records (Target `N = 150–200`)
- **Goal:** Expand binary human-labeled DEV supervision from `N = 25` clean DEV pilot records (`N = 30` historical) to `N = 150–200` total binary `ENRICH`/`SKIP` records with balanced representation across datasets, modalities, and resolution/visual-verification strata.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe experiments/label_vkos_cli.py --dry-run --target-count 170
  .\.venv\Scripts\python.exe experiments/label_vkos_cli.py --target-count 170
  ```
- **Output:** `experiments/data/vkos_human_labels_v2.jsonl` (append-only, incremental flush after every single label, resumable across sessions).
- **Guardrails:**
  1. Programmatically asserts `0` overlap with all `1,500` sealed `TEST` IDs in `master_manifest.json`.
  2. Excludes all `30` historical pilot IDs and all previously saved IDs in `vkos_human_labels_v2.jsonl`.
  3. Zero synthetic/heuristic/LLM labels — human keystroke decisions (`e` = `ENRICH`, `s` = `SKIP`, `u` = `AMBIGUOUS/SKIP_REVIEW`, `q` = save & quit) only.
- **Acceptance Criteria:** `>= 120` newly labeled binary DEV records (`ENRICH` + `SKIP`, excluding `AMBIGUOUS`), with every source dataset represented across both classes where applicable (eliminating single-class dataset confounding).

### Phase D2 — Reproducible Model Training, Calibration & Baseline Comparison
- **Goal:** Evaluate multiple classifier families and simple rule baselines on the expanded clean DEV cohort (`N = 150–200`, strictly `0` sealed `TEST` overlap) using in-fold scikit-learn `Pipeline` preprocessing.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe experiments/train_eval_vkos.py
  ```
- **Models & Baselines Compared:**
  1. `LogisticRegression(class_weight="balanced", random_state=42, max_iter=1000)` (canonical frozen model family)
  2. `RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42)`
  3. `HistGradientBoostingClassifier(random_state=42)`
  4. `RuleBaseline_AlwaysEnrich` (predicts `ENRICH` for all records)
  5. `RuleBaseline_ConfidenceThreshold` (`has_wikidata_match == 1` & `resolution_score_best >= 0.50` & `visual_verification_score >= 0.25`)
- **Validation & Metrics:** 5-fold Stratified CV (`random_state=42`) + 80/20 Stratified Held-Out Split reporting `Accuracy`, `Balanced Accuracy`, `Precision`, `Recall`, `F1`, `ROC-AUC`, `PR-AUC`, `Brier Score` (calibration), and Confusion Matrix (`TN, FP, FN, TP`).
- **Outputs (Isolated under `experiments/results/`):**
  - `experiments/results/vkos_eval_metrics.json`
  - `experiments/results/vkos_eval_metrics.csv`
  - `experiments/results/vkos_eval_summary.md`
  - `experiments/results/candidate_vkos_pipeline.joblib` (NEVER overwrites production `data/models/vkos_baseline_pipeline.joblib`)

### Phase D3 — Isolated 30–50 Sample Live End-to-End Ablation Benchmark
- **Goal:** Quantify real-world end-to-end creator impact of selective knowledge gating across `30–50` mixed real images/videos without modifying any file in `scriptify/`.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe experiments/run_ablation_benchmark.py --media-dir <path_to_30_50_media> --max-samples 50 --style youtube_creator
  ```
- **Arms Compared (Same Frozen Perception & VLM Stack):**
  - **Arm A (`always_enrich`):** Enrich whenever any resolved/retrieved Wikidata candidate exists (no selectivity gate).
  - **Arm B (`confidence_threshold`):** Enrich iff `has_wikidata_match == 1` and `resolution_score_best >= 0.50` and `visual_verification_score >= 0.25`.
  - **Arm C (`scriptify_vkos_gate`):** Production frozen `VKOSGate` tripartite decision (`ENRICH` / `SKIP` / `UNKNOWN`).
- **Telemetry Logged & Exported (`experiments/results/`):**
  - Per-arm Wikidata enrichment calls (`get_entity_details`) & calls saved vs. Arm A, `ENRICH` / `SKIP` / `UNKNOWN` counts & abstention rate, end-to-end latency (s), peak CUDA VRAM (`torch.cuda.max_memory_allocated`, MB/GB).
  - `experiments/results/ablation_metrics.json` & `experiments/results/ablation_summary.md`.
  - `experiments/results/ablation_blind_review.csv` (randomized blind arm labels `Arm_1`/`Arm_2`/`Arm_3` for human unsupported-claim auditing) + `experiments/results/ablation_blind_key.json`.

---

## 4. Phase D2 Verified Results (`N = 195` Clean DEV Cohort, `0` Sealed `TEST` Overlap)

| Property | Verified Fact (`experiments/results/vkos_eval_summary.md`) |
|---|---|
| **Generated (UTC)** | `2026-11-27T16:14:43.536857+00:00` (`mode = merged_dev_human_labels`, `random_state = 42`) |
| **Cohort Composition** | **`N = 195`** (`25` clean DEV pilot + `170` new human DEV annotations in `experiments/data/vkos_human_labels_v2.jsonl`: `147 ENRICH`, `23 SKIP`, `0` ambiguous) |
| **Target Class Split** | **`165 ENRICH` (`84.62%`)** / **`30 SKIP` (`15.38%`)** |
| **Splits / Modality / Datasets** | Splits: `{'TRAIN': 161, 'VALIDATION': 34}` · Modality: `{'image': 162, 'video': 33}` · Datasets: `{'LVIS': 58, 'Open Images': 53, 'iNaturalist': 51, 'MSR-VTT': 28, 'UCF101': 5}` |
| **Sealed `TEST` Overlap** | **`0`** (`1,500` sealed `TEST` records in `master_manifest.json` strictly untouched) |
| **Calibration Status** | **`RAW_UNSPECIFIED_POSTHOC_CALIBRATION_REQUIRED`** — raw uncalibrated classifier probabilities; post-hoc calibration (e.g., Platt / isotonic) has not been applied |
| **Isolated Candidate Artifact** | `experiments/results/candidate_vkos_pipeline.joblib` (`HistGradientBoosting`; strictly isolated inside gitignored `experiments/results/`) |
| **Frozen Production Model** | `data/models/vkos_baseline_pipeline.joblib` — **100% UNTOUCHED** (SHA-256 `7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226`) |

### 4.1 5-Fold Stratified CV (Out-of-Fold Pooled, `N = 195`)

| Model / Baseline | Acc | BalAcc | Prec | Rec | F1 (Fold Mean±SD) | ROC-AUC | PR-AUC | Brier | CM (TN/FP/FN/TP) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `LogisticRegression` | 0.8872 | 0.8515 | 0.9613 | 0.9030 | 0.9313 (0.931±0.016) | 0.8480 | 0.9390 | 0.1117 | 24/6/16/149 |
| `RandomForest` | 0.8872 | 0.8515 | 0.9613 | 0.9030 | 0.9313 (0.931±0.016) | 0.8395 | 0.9283 | 0.1045 | 24/6/16/149 |
| `HistGradientBoosting` | 0.8615 | 0.8091 | 0.9481 | 0.8848 | 0.9154 (0.915±0.028) | 0.8587 | 0.9651 | 0.1046 | 22/8/19/146 |
| `RuleBaseline_AlwaysEnrich` | 0.8462 | 0.5000 | 0.8462 | 1.0000 | 0.9167 (0.917±0.000) | 0.5000 | 0.8462 | 0.1538 | 0/30/0/165 |
| `RuleBaseline_ConfidenceThreshold` | 0.4564 | 0.6515 | 0.9683 | 0.3697 | 0.5351 (0.530±0.095) | 0.8566 | 0.9570 | 0.2482 | 28/2/104/61 |

### 4.2 80/20 Stratified Held-Out Split (`156` Train / `39` Test)

| Model / Baseline | Train/Test | Acc | BalAcc | Prec | Rec | F1 | ROC-AUC | PR-AUC | Brier | CM (TN/FP/FN/TP) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `LogisticRegression` | 156/39 | 0.8718 | 0.8561 | 0.9667 | 0.8788 | 0.9206 | 0.8460 | 0.9475 | 0.1148 | 5/1/4/29 |
| `RandomForest` | 156/39 | 0.8718 | 0.8561 | 0.9667 | 0.8788 | 0.9206 | 0.8207 | 0.9261 | 0.1022 | 5/1/4/29 |
| `HistGradientBoosting` | 156/39 | 0.8462 | 0.8409 | 0.9655 | 0.8485 | 0.9032 | 0.8813 | 0.9696 | 0.1009 | 5/1/5/28 |
| `RuleBaseline_AlwaysEnrich` | 156/39 | 0.8462 | 0.5000 | 0.8462 | 1.0000 | 0.9167 | 0.5000 | 0.8462 | 0.1538 | 0/6/0/33 |
| `RuleBaseline_ConfidenceThreshold` | 156/39 | 0.4872 | 0.6970 | 1.0000 | 0.3939 | 0.5652 | 0.8485 | 0.9589 | 0.2724 | 6/0/20/13 |

### 4.3 `LogisticRegression` OOF Subgroup Breakdown (`N = 195`)

| Subgroup | N (ENRICH/SKIP) | Acc | BalAcc | Prec | Rec | F1 | ROC-AUC | Brier | CM (TN/FP/FN/TP) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `image_only` | 162 (151/11) | 0.9506 | 0.7207 | 0.9613 | 0.9868 | 0.9739 | 0.6623 | 0.0755 | 5/6/2/149 |
| `video_only` | 33 (14/19) | 0.5758 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.7350 | 0.2897 | 19/0/14/0 |

- **Video Subgroup (`N = 33`):** Because all 11 entity-specific CORE features are legitimately withheld (`NULL`) for unverified object↔track alignment under Step 13B, `LogisticRegression` conservatively abstains to `SKIP` across all video samples (`TN=19, FP=0, FN=14, TP=0`; `ROC-AUC=0.7350` on raw scores).
- **Image Subgroup (`N = 162`):** With complete visual, entity-resolution, and OpenCLIP features present, `LogisticRegression` still catches `5/11` `SKIP` records (`TN=5, FP=6, FN=2, TP=149`), achieving `BalAcc = 0.7207` vs. `0.5000` for `RuleBaseline_AlwaysEnrich` (`Prec = 0.9613`, `Rec = 0.9868`, `F1 = 0.9739`, `Brier = 0.0755`).

> [!IMPORTANT]
> **Calibration & Artifact Isolation Note:** Output probabilities for all `N = 195` candidate models carry status `RAW_UNSPECIFIED_POSTHOC_CALIBRATION_REQUIRED` (uncalibrated raw probabilities; post-hoc calibration not yet applied). The serialized `candidate_vkos_pipeline.joblib` remains strictly quarantined inside gitignored `experiments/results/` and does NOT replace or modify production `data/models/vkos_baseline_pipeline.joblib` (SHA-256 `7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226`).

---

## 5. Phase D3 Verified Live RTX 3060 Ablation Results (`N = 30` Balanced Clean DEV Cohort, `0` Sealed `TEST` Overlap)

### 5.1 Cohort Composition & Execution Provenance
| Property | Verified Fact (`experiments/results/ablation_metrics.json`) |
|---|---|
| **Generated (UTC)** | `2026-11-27T19:04:32.979493+00:00` (`status = COMPLETE`, `total_wall_seconds = 5,236.48 s`) |
| **Manifest Path** | `experiments/data/ablation_dev30_manifest.json` (`random_seed = 42`, `30/30` source files read-only inside `D:\My Drive\Visual2Script`) |
| **Human Ground-Truth Balance** | **`15 ENRICH` (`50.0%`)** / **`15 SKIP` (`50.0%`)** (`10` image + `5` video per class) |
| **Modality / Split Breakdown** | Modality: **`20` images**, **`10` videos** · Manifest Splits: **`25 TRAIN`**, **`5 VALIDATION`**, **`0 TEST`** |
| **Dataset Breakdown** | `LVIS: 9`, `Open Images: 7`, `iNaturalist: 4`, `MSR-VTT: 8`, `UCF101: 2` |
| **Sealed `TEST` Overlap** | **`0`** (programmatically asserted against all `1,500` sealed `TEST` IDs in `master_manifest.json`) |
| **Hardware & Stack** | `NVIDIA GeForce RTX 3060` (`12 GB VRAM`, `cuda = True`), frozen 13-stage `PipelineRunner` (`Grounding DINO Swin-T` + `OpenCLIP ViT-B/32` + `EasyOCR` + `vkos_baseline_pipeline.joblib` + `Qwen/Qwen2.5-VL-3B-Instruct` 4-bit NF4), `style = youtube_creator`, `EXECUTION_MODE = auto`, `force_cpu = False` |
| **Shared Upstream Wikidata Search Calls** | `253` (identical upstream perception/search pass shared across all 3 arms per sample) |
| **Frozen Production Model** | `data/models/vkos_baseline_pipeline.joblib` — **100% UNTOUCHED** (SHA-256 `7424eaf21c6fc866628f11565c950d588a1f969d6e68a790c664abceb9ea9226`, `UNCALIBRATED_PILOT_ESTIMATE`) |

### 5.2 Three-Arm Live End-to-End Comparison (`N = 30` × `3` Arms = `90` Live GPU Generations)

| Arm | ENRICH | SKIP | UNKNOWN (Abstain Rate) | Wikidata Detail Calls | Calls Saved vs. Always | Human Agreement (BalAcc; TN/FP/FN/TP) | Latency Mean / Med / P95 (s) | Mean Words | Peak CUDA VRAM Alloc / Res (MB / GB) | Fallbacks / Errors |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|---:|
| **Arm A: Always Enrich** | 30 | 0 | 0 (`0.0%`) | 30 | 0 (`0.0%`) | `15/30` (`50.0%`, BalAcc `0.500`; `0/15/0/15`) | `134.07 / 88.21 / 356.43` | `202.1` | `3,670.3 MB (3.58 GB) / 3,748.0 MB (3.66 GB)` | `0 / 0` |
| **Arm B: Fixed Confidence Threshold** (`res >= 0.50`, `vv >= 0.25`) | 11 | 19 | 0 (`63.3%`) | 11 | 19 (`63.3%`) | `18/30` (`60.0%`, BalAcc `0.600`; `11/4/8/7`) | `118.23 / 62.73 / 347.47` | `208.4` | `3,670.3 MB (3.58 GB) / 3,748.0 MB (3.66 GB)` | `0 / 0` |
| **Arm C: Scriptify VKOS Gate** (Frozen Production) | 5 | 6 | 19 (`83.3%`) | 10 | 20 (`66.7%`) | `18/30` (`60.0%`, BalAcc `0.600`; `14/1/11/4`) | `120.96 / 71.55 / 349.14` | `228.3` | `3,670.3 MB (3.58 GB) / 3,748.0 MB (3.66 GB)` | `0 / 0` |

### 5.3 Modality Telemetry & Factual Audit Notes
- **Modality Latency & VRAM Split (`N = 20` images / `N = 10` videos):**
  - **Images (`n = 20`):** peak VRAM allocated `3,670.3 MB` (`3.58 GB`); median E2E latency `77.71 s` (Arm A), `61.03 s` (Arm B), `69.60 s` (Arm C).
  - **Videos (`n = 10`):** peak VRAM allocated `3,109.2 MB` (`3.04 GB`); median E2E latency `103.62 s` (Arm A), `77.82 s` (Arm B), `80.90 s` (Arm C).
- **Selectivity & False-Positive Enrichment Suppression:**
  - `Arm A (Always Enrich)` enriches `15/15` human-labeled `SKIP` records (`FP = 15`, `0.0%` specificity).
  - `Arm B (Fixed Confidence Threshold)` reduces false positives to `4/15` (`TN = 11`, `73.3%` specificity, `63.6%` `ENRICH` precision `7/11`), but cannot distinguish `SKIP` from ungrounded `UNKNOWN`.
  - `Arm C (Scriptify VKOS Gate)` reduces false-positive enrichments to **`1/15`** (`TN = 14`, **`93.3%` specificity**, **`80.0%` `ENRICH` precision `4/5`**), explicitly routing `19` ungrounded scenes to `UNKNOWN` and `6` generic/incompatible scenes to `SKIP`, at the tradeoff of higher `FN = 11` (conservative recall `4/15 = 26.7%`).
- **Arm C Detail-Call Accounting (`10` calls across `5` `ENRICH` samples; `0` across all `25` `SKIP`/`UNKNOWN` samples):**
  - Multi-entity enrichment on the `5` `ENRICH` decisions accounts for all `10` Wikidata `get_entity_details` calls: `INAT_000459` (`1` call, `Trochilidae`, `GT=ENRICH`), `OI_001884` (`2` calls, `Ralf`, `GT=ENRICH`), `LVIS_001578` (`3` calls, `Peregrine Falcon`, `GT=ENRICH`), `UCF_000401` (`3` calls, `LeBron James`, `GT=ENRICH`), and `OI_001899` (`1` call, `Iron Man`, `GT=SKIP` — sole FP). All `25` `SKIP`/`UNKNOWN` samples issued `0` detail calls (`66.7%` total detail-call reduction vs. Arm A).
- **Zero Degraded Runs:** All `90 / 90` arm executions (`30 × 3`) completed with real `Grounding DINO`, real `vkos_baseline_pipeline.joblib`, and real `Qwen/Qwen2.5-VL-3B-Instruct` 4-bit NF4 (`0` fallbacks, `0` errors), enforced by fail-fast preflight and per-sample guards in `experiments/run_ablation_benchmark.py`.

### 5.4 Blind Human Review Artifacts (Gitignored under `experiments/results/`)
| Artifact | Path | Verified Count |
|---|---|---|
| **Blind Human Review CSV** | `experiments/results/ablation_blind_review.csv` | **`90` rows** (`30` unique samples × `3` randomized blind arms `Arm_1`–`Arm_3`) |
| **Blind Decode Key JSON** | `experiments/results/ablation_blind_key.json` | **`90` entries** |
| **Full Per-Sample Metrics JSON** | `experiments/results/ablation_metrics.json` | `30` complete records (`status = COMPLETE`, `sealed_test_overlap = 0`) |
| **Markdown Summary** | `experiments/results/ablation_summary.md` | Generated directly by `experiments/run_ablation_benchmark.py` |
