"""
Unit tests for Scriptify strict Pydantic schemas and data contracts.
"""

import pytest
from pydantic import ValidationError

from scriptify.models.schemas import (
    BoundingBox,
    Detection,
    EntityResolution,
    JobStatusResponse,
    JobStatusType,
    Modality,
    ResolutionStatus,
    VisualVerification,
    VisualVerificationStatus,
    VKOSDecision,
    VKOSDecisionType,
    VKOSFeatures,
)


def test_bounding_box_valid():
    box = BoundingBox(x1=0.1, y1=0.2, x2=0.5, y2=0.8)
    assert box.area == pytest.approx(0.4 * 0.6)


def test_bounding_box_invalid_bounds():
    with pytest.raises(ValidationError):
        # x2 < x1 is invalid
        BoundingBox(x1=0.6, y1=0.2, x2=0.4, y2=0.8)

    with pytest.raises(ValidationError):
        # out of [0, 1] range
        BoundingBox(x1=-0.1, y1=0.2, x2=0.4, y2=0.8)


def test_vkos_features_13_core():
    features = VKOSFeatures(
        visual_verification_score=0.45,
        object_prominence=0.32,
        detection_confidence=0.88,
        modality=0,
        resolution_score_best=0.65,
        resolution_margin=0.25,
        knowledge_candidate_count=3,
        entity_type="proper_name_or_brand",
        has_wikidata_match=1,
        description_length=85,
        ocr_evidence_present=1,
        ocr_evidence_count=2,
        num_objects_in_scene=1,
    )
    vec = features.to_feature_vector()
    assert len(vec) == 13
    assert vec["has_wikidata_match"] == 1
    assert vec["modality"] == 0


def test_vkos_decision_schema():
    decision = VKOSDecision(
        decision=VKOSDecisionType.ENRICH,
        enrich_probability=0.72,
        threshold_used=0.50,
        reason="Factual enrichment is informative.",
    )
    assert decision.decision == VKOSDecisionType.ENRICH
    assert decision.model_calibration_status == "UNCALIBRATED_PILOT_ESTIMATE"
