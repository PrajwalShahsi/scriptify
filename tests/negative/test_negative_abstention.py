"""
Negative & Abstention Tests for Scriptify.

Validates that when visual or knowledge evidence is ambiguous, ungrounded,
or contradictory, the system abstains or returns UNKNOWN / SKIP rather
than hallucinating facts, confidence, or entity identities.
"""

from scriptify.candidates.generator import CandidateGenerator
from scriptify.generation.fallback import GroundedScriptFallback
from scriptify.models.schemas import (
    BoundingBox,
    Detection,
    Modality,
    ResolutionStatus,
    VisualVerification,
    VisualVerificationStatus,
    VKOSDecisionType,
    VKOSFeatures,
)
from scriptify.resolution.resolver import EntityResolver
from scriptify.vkos.gate import VKOSGate


def test_abstention_on_generic_ambiguous_image():
    """Generic detection with zero OCR must not invent specific entity."""
    cand_gen = CandidateGenerator()
    box = BoundingBox(x1=0.2, y1=0.2, x2=0.7, y2=0.7)
    det = Detection(detection_id="d1", box=box, label="car", confidence=0.80)

    res = cand_gen.generate_candidates(primary_detection=det, associated_ocr=[])

    # specific_identity_proposed must be False
    assert not res.specific_identity_proposed
    assert len(res.candidates) == 1
    assert res.candidates[0].candidate_type == "generic_category"

    # Evaluate through VKOS Gate
    gate = VKOSGate()
    features = VKOSFeatures(
        has_wikidata_match=0,
        ocr_evidence_present=0,
        ocr_evidence_count=0,
    )
    decision = gate.decide(features, candidate_gen=res)

    # Must be UNKNOWN
    assert decision.decision == VKOSDecisionType.UNKNOWN
    assert decision.enrich_probability == 0.0


def test_abstention_on_visual_incompatibility():
    """Candidate label matches text, but visual verification fails (< 0.18)."""
    gate = VKOSGate()
    features = VKOSFeatures(
        has_wikidata_match=1,
        visual_verification_score=0.10,  # Highly incompatible with visual evidence
        resolution_score_best=0.85,
    )
    cand_gen = CandidateGenerator().generate_candidates(
        primary_detection=Detection(
            detection_id="d1",
            box=BoundingBox(x1=0.1, y1=0.1, x2=0.9, y2=0.9),
            label="aircraft",
            confidence=0.95,
        )
    )

    decision = gate.decide(features, candidate_gen=cand_gen)

    # Invariant: Must suppress enrichment and return SKIP
    assert decision.decision == VKOSDecisionType.SKIP
    assert "below compatibility threshold" in decision.reason


def test_no_fact_hallucination_in_unknown_script():
    """Narration generator in UNKNOWN mode must contain zero facts."""
    generator = GroundedScriptFallback()
    det = Detection(
        detection_id="d1",
        box=BoundingBox(x1=0.1, y1=0.1, x2=0.5, y2=0.5),
        label="structure",
        confidence=0.75,
    )
    gate = VKOSGate()
    decision = gate.decide(VKOSFeatures(has_wikidata_match=0))

    script = generator.generate(
        sample_id="test_abstain",
        modality=Modality.IMAGE,
        vkos_decision=decision,
        objects=[det],
        tracks=[],
        ocr_texts=[],
        enrichment=None,
    )

    assert len(script.facts_referenced) == 0
    assert "unverified" in script.narration_script.lower() or "unknown" in script.narration_script.lower()
