"""
Unit tests for VKOS Tripartite Gate (ENRICH, SKIP, UNKNOWN decisions).
"""

from scriptify.models.schemas import (
    CandidateGenerationResult,
    EntityCandidate,
    EntityResolution,
    KnowledgeCandidate,
    ResolutionStatus,
    VisualVerification,
    VisualVerificationStatus,
    VKOSDecisionType,
    VKOSFeatures,
)
from scriptify.vkos.gate import VKOSGate


def test_gate_unknown_when_no_identity_proposed():
    gate = VKOSGate()
    features = VKOSFeatures(has_wikidata_match=0)
    cand_gen = CandidateGenerationResult(
        candidates=[],
        specific_identity_proposed=False,
    )

    decision = gate.decide(features, candidate_gen=cand_gen)
    assert decision.decision == VKOSDecisionType.UNKNOWN
    assert "No specific entity identity grounded" in decision.reason


def test_gate_visual_incompatibility_override():
    gate = VKOSGate()
    features = VKOSFeatures(
        has_wikidata_match=1,
        visual_verification_score=0.12,  # Low score < 0.18
        resolution_score_best=0.85,
    )
    cand_gen = CandidateGenerationResult(
        candidates=[EntityCandidate(name="Candidate", candidate_type="vehicle")],
        specific_identity_proposed=True,
    )

    decision = gate.decide(features, candidate_gen=cand_gen)
    # Hard override: Incompatible visual evidence forces SKIP
    assert decision.decision == VKOSDecisionType.SKIP
    assert "below compatibility threshold" in decision.reason


def test_gate_enrich_high_confidence():
    gate = VKOSGate()
    features = VKOSFeatures(
        has_wikidata_match=1,
        visual_verification_score=0.80,
        object_prominence=0.80,
        detection_confidence=0.20,
        modality=0,
        resolution_score_best=0.20,
        resolution_margin=0.0,
        knowledge_candidate_count=1,
        entity_type="animal",
        description_length=10,
        num_objects_in_scene=5,
    )
    cand_gen = CandidateGenerationResult(
        candidates=[EntityCandidate(name="Known Subject", candidate_type="animal")],
        specific_identity_proposed=True,
    )

    decision = gate.decide(features, candidate_gen=cand_gen)
    assert decision.decision == VKOSDecisionType.ENRICH
    assert decision.enrich_probability is not None
    assert decision.enrich_probability >= 0.50


def test_gate_empirical_scoring():
    # Test empirical calculation without trained joblib model
    gate = VKOSGate()
    gate._model = None  # Force empirical branch
    features = VKOSFeatures(
        has_wikidata_match=1,
        visual_verification_score=0.40,
        resolution_score_best=0.75,
        description_length=60,
    )
    cand_gen = CandidateGenerationResult(
        candidates=[EntityCandidate(name="Sample", candidate_type="landmark")],
        specific_identity_proposed=True,
    )

    decision = gate.decide(features, candidate_gen=cand_gen)
    assert decision.decision == VKOSDecisionType.ENRICH
    assert decision.model_name == "empirical_feature_combination"

