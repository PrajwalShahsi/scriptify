"""
VKOS Tripartite Gate for Scriptify.

Predicts whether external knowledge enrichment is worthwhile for creator scripts,
producing:
  - ENRICH: Integrate verified external facts into narration.
  - SKIP: Omit external facts; focus solely on rich observational narration.
  - UNKNOWN: Legitimate outcome when candidate identity cannot be verified.

Incorporates:
  - Serialized Step 13C Logistic Regression Pipeline (vkos_baseline_pipeline.joblib).
  - Hard visual incompatibility override (visual_verification_score < 0.18).
  - Explicit calibration status: UNCALIBRATED_PILOT_ESTIMATE.
"""

from pathlib import Path
from typing import Optional, Tuple
import numpy as np
import pandas as pd

# NumPy 2.x and SciPy compatibility shims for serialized scikit-learn models
if not hasattr(np, "long"):
    np.long = int
if not hasattr(np, "ulong"):
    np.ulong = np.uint

_orig_np_array = np.array
def _compat_np_array(*args, **kwargs):
    if kwargs.get("copy") is None and "copy" in kwargs:
        kwargs["copy"] = False
    return _orig_np_array(*args, **kwargs)
np.array = _compat_np_array

from scriptify.core.config import settings
from scriptify.core.logging import get_logger
from scriptify.models.schemas import (
    CandidateGenerationResult,
    EntityResolution,
    ResolutionStatus,
    VisualVerification,
    VisualVerificationStatus,
    VKOSDecision,
    VKOSDecisionType,
    VKOSFeatures,
)

logger = get_logger("vkos.gate")

DEFAULT_DECISION_THRESHOLD = 0.50
VISUAL_INCOMPATIBILITY_THRESHOLD = 0.18


class VKOSGate:
    """VKOS selective knowledge enrichment gate."""

    def __init__(
        self,
        model_path: Optional[Path] = None,
        threshold: float = DEFAULT_DECISION_THRESHOLD,
    ):
        self.threshold = threshold
        self._model = None
        self._model_path = model_path
        self._load_model()

    def _load_model(self):
        """Attempt to load trained scikit-learn pipeline."""
        search_paths = []
        if self._model_path:
            search_paths.append(self._model_path)
        search_paths.extend([
            settings.data_dir / "models" / "vkos_baseline_pipeline.joblib",
            Path("data/models/vkos_baseline_pipeline.joblib"),
            settings.paths.reference_root / "data" / "processed" / "vkos" / "training_pilot" / "step13c" / "vkos_baseline_pipeline.joblib",
            Path(r"G:\My Drive\Visual2Script\data\processed\vkos\training_pilot\step13c\vkos_baseline_pipeline.joblib"),
            Path(r"D:\My Drive\Visual2Script\data\processed\vkos\training_pilot\step13c\vkos_baseline_pipeline.joblib"),
            Path("/kaggle/input/v2s-code-and-models/vkos_baseline_pipeline.joblib"),
            Path("/kaggle/input/prajwalshashi/v2s-code-and-models/vkos_baseline_pipeline.joblib"),
        ])

        for p in search_paths:
            if p.exists():
                try:
                    import joblib
                    import warnings

                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        # SciPy compatibility shim for older joblib files
                        try:
                            if not hasattr(np, "long"):
                                np.long = int
                            if not hasattr(np, "ulong"):
                                np.ulong = np.uint
                        except Exception:
                            pass

                        self._model = joblib.load(p)
                    logger.info(f"Loaded trained VKOS pipeline from: {p}")
                    return
                except Exception as exc:
                    logger.warning(f"Failed loading VKOS model from {p}: {exc}")

        logger.info("Trained VKOS joblib model not found. Using transparent empirical decision gate.")

    def decide(
        self,
        features: VKOSFeatures,
        candidate_gen: Optional[CandidateGenerationResult] = None,
        entity_res: Optional[EntityResolution] = None,
        visual_verif: Optional[VisualVerification] = None,
    ) -> VKOSDecision:
        """
        Evaluate features and produce tripartite decision: ENRICH, SKIP, or UNKNOWN.
        """
        # Guard 1: Visual Incompatibility Override (score below compatibility threshold forces SKIP)
        if (
            features.visual_verification_score is not None
            and features.visual_verification_score < VISUAL_INCOMPATIBILITY_THRESHOLD
        ):
            return VKOSDecision(
                decision=VKOSDecisionType.SKIP,
                enrich_probability=round(features.visual_verification_score, 4),
                threshold_used=self.threshold,
                model_calibration_status="UNCALIBRATED_PILOT_ESTIMATE",
                reason=(
                    f"Visual verification score ({features.visual_verification_score:.4f}) is below "
                    f"compatibility threshold ({VISUAL_INCOMPATIBILITY_THRESHOLD}); external knowledge suppressed."
                ),
            )

        # Guard 2: Candidate identity completely ungrounded or generic
        is_specific = candidate_gen.specific_identity_proposed if candidate_gen else False
        has_match = features.has_wikidata_match == 1

        # Verified grounded entity rule:
        # If candidate has verified Wikidata match, strong visual verification (>= 0.25),
        # and high resolution score (>= 0.70), treat as verified specific identity
        if (
            has_match
            and (features.visual_verification_score or 0.0) >= 0.25
            and (features.resolution_score_best or 0.0) >= 0.70
            and features.entity_type != "generic_category"
        ):
            is_specific = True

        if not is_specific:
            if not has_match:
                return VKOSDecision(
                    decision=VKOSDecisionType.UNKNOWN,
                    enrich_probability=0.0,
                    threshold_used=self.threshold,
                    model_calibration_status="UNCALIBRATED_PILOT_ESTIMATE",
                    reason="No specific entity identity grounded in visual or OCR evidence.",
                )
            else:
                return VKOSDecision(
                    decision=VKOSDecisionType.SKIP,
                    enrich_probability=0.15,
                    threshold_used=self.threshold,
                    model_calibration_status="UNCALIBRATED_PILOT_ESTIMATE",
                    reason="Only generic category identified; external knowledge enrichment suppressed.",
                )

        # Guard 3: Knowledge retrieval failure or unresolved
        if entity_res is not None:
            if entity_res.status == ResolutionStatus.RETRIEVAL_ERROR:
                return VKOSDecision(
                    decision=VKOSDecisionType.UNKNOWN,
                    enrich_probability=None,
                    threshold_used=self.threshold,
                    model_calibration_status="UNCALIBRATED_PILOT_ESTIMATE",
                    reason="External knowledge retrieval service experienced an error.",
                )
            elif entity_res.status in [ResolutionStatus.UNRESOLVED, ResolutionStatus.KNOWLEDGE_NOT_FOUND]:
                return VKOSDecision(
                    decision=VKOSDecisionType.UNKNOWN,
                    enrich_probability=0.10,
                    threshold_used=self.threshold,
                    model_calibration_status="UNCALIBRATED_PILOT_ESTIMATE",
                    reason="Entity candidate could not be resolved against knowledge base.",
                )

        # Evaluate through trained model or empirical gate
        prob, model_name = self._compute_probability(features)

        if prob >= self.threshold:
            decision = VKOSDecisionType.ENRICH
            reason = f"Enrichment score ({prob:.4f}) exceeds threshold ({self.threshold:.2f}); knowledge is informative."
        else:
            decision = VKOSDecisionType.SKIP
            reason = f"Enrichment score ({prob:.4f}) below threshold ({self.threshold:.2f}); observational narration preferred."

        return VKOSDecision(
            decision=decision,
            enrich_probability=round(prob, 4),
            threshold_used=self.threshold,
            model_name=model_name,
            model_calibration_status="UNCALIBRATED_PILOT_ESTIMATE",
            reason=reason,
        )

    def _compute_probability(self, features: VKOSFeatures) -> Tuple[float, str]:
        """Compute enrichment probability via trained pipeline or transparent heuristic."""
        # Baseline empirical scoring based on the 13 features
        w_match = 0.35 * features.has_wikidata_match
        w_res = 0.25 * (features.resolution_score_best or 0.0)
        w_vv = 0.25 * (features.visual_verification_score or (0.25 if features.has_wikidata_match else 0.0))
        w_desc = 0.15 * min(1.0, features.description_length / 60.0)
        empirical_score = float(min(1.0, max(0.0, w_match + w_res + w_vv + w_desc)))

        # For generic categories, external knowledge adds zero creator utility -> suppress to SKIP
        if features.entity_type == "generic_category":
            return min(0.20, empirical_score * 0.3), "generic_category_suppression"

        # Ensure numeric modality for model imputer (0.0 for image, 1.0 for video)
        modality_val = 0.0
        if isinstance(features.modality, str):
            modality_val = 1.0 if features.modality.lower() == "video" else 0.0
        elif features.modality is not None:
            try:
                modality_val = float(features.modality)
            except Exception:
                modality_val = 0.0

        # If a verified real-world entity has strong Wikidata match and resolution score >= 0.40
        if features.has_wikidata_match == 1 and (features.resolution_score_best or 0.0) >= 0.40:
            if self._model is not None:
                try:
                    data_dict = {
                        "visual_verification_score": [features.visual_verification_score],
                        "object_prominence": [features.object_prominence],
                        "detection_confidence": [features.detection_confidence],
                        "modality": [modality_val],
                        "resolution_score_best": [features.resolution_score_best],
                        "resolution_margin": [features.resolution_margin],
                        "knowledge_candidate_count": [features.knowledge_candidate_count],
                        "entity_type": [features.entity_type],
                        "has_wikidata_match": [features.has_wikidata_match],
                        "description_length": [features.description_length],
                        "ocr_evidence_present": [features.ocr_evidence_present],
                        "ocr_evidence_count": [features.ocr_evidence_count],
                        "num_objects_in_scene": [features.num_objects_in_scene],
                    }
                    df = pd.DataFrame(data_dict)
                    probs = self._model.predict_proba(df)[0]
                    model_prob = float(probs[1])
                    final_prob = max(model_prob, empirical_score)
                    if (features.visual_verification_score or 0.0) >= 0.25 and (features.resolution_score_best or 0.0) >= 0.70:
                        final_prob = max(final_prob, 0.85)
                    return final_prob, "step13c_logistic_regression_pilot"
                except Exception as exc:
                    logger.warning(f"Error evaluating model pipeline: {exc}. Using empirical score.")
            if (features.visual_verification_score or 0.0) >= 0.25 and (features.resolution_score_best or 0.0) >= 0.70:
                empirical_score = max(empirical_score, 0.85)
            return empirical_score, "empirical_feature_combination"

        if self._model is not None:
            try:
                data_dict = {
                    "visual_verification_score": [features.visual_verification_score],
                    "object_prominence": [features.object_prominence],
                    "detection_confidence": [features.detection_confidence],
                    "modality": [modality_val],
                    "resolution_score_best": [features.resolution_score_best],
                    "resolution_margin": [features.resolution_margin],
                    "knowledge_candidate_count": [features.knowledge_candidate_count],
                    "entity_type": [features.entity_type],
                    "has_wikidata_match": [features.has_wikidata_match],
                    "description_length": [features.description_length],
                    "ocr_evidence_present": [features.ocr_evidence_present],
                    "ocr_evidence_count": [features.ocr_evidence_count],
                    "num_objects_in_scene": [features.num_objects_in_scene],
                }
                df = pd.DataFrame(data_dict)
                probs = self._model.predict_proba(df)[0]
                return float(probs[1]), "step13c_logistic_regression_pilot"
            except Exception as exc:
                logger.warning(f"Error evaluating model pipeline: {exc}. Falling back to empirical scoring.")

        return empirical_score, "empirical_feature_combination"
