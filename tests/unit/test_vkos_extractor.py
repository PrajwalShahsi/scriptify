"""
Unit tests for VKOS 13 CORE feature extraction and missingness handling.
"""

from scriptify.models.schemas import (
    BoundingBox,
    CandidateGenerationResult,
    Detection,
    EntityCandidate,
    EntityResolution,
    KnowledgeCandidate,
    Modality,
    OCREvidence,
    ResolutionStatus,
    Track,
    VisualVerification,
    VisualVerificationStatus,
)
from scriptify.vkos.extractor import VKOSFeatureExtractor


def test_extractor_image_complete_evidence():
    extractor = VKOSFeatureExtractor()

    box = BoundingBox(x1=0.1, y1=0.1, x2=0.5, y2=0.5)
    det = Detection(detection_id="det_1", box=box, label="bus", confidence=0.88, prominence=0.16)
    ocr = [OCREvidence(text="Transit Express", confidence=0.92)]

    cand_gen = CandidateGenerationResult(
        candidates=[EntityCandidate(name="Transit Express", candidate_type="brand")],
        specific_identity_proposed=True,
    )

    selected_cand = KnowledgeCandidate(
        qid="Q12345",
        label="Transit Express",
        description="Public transportation bus system in Canada",
    )
    entity_res = EntityResolution(
        status=ResolutionStatus.RESOLVED_CANDIDATE,
        selected_candidate=selected_cand,
        candidates=[selected_cand],
        resolution_score_best=0.75,
        resolution_margin=0.30,
        candidate_count=1,
    )

    vis_verif = VisualVerification(
        status=VisualVerificationStatus.VISUALLY_SUPPORTED,
        score=0.42,
    )

    features, missingness = extractor.extract(
        modality=Modality.IMAGE,
        objects=[det],
        tracks=[],
        ocr_evidence=ocr,
        candidate_gen=cand_gen,
        entity_res=entity_res,
        visual_verif=vis_verif,
        selected_detection=det,
    )

    assert features.modality == 0
    assert features.detection_confidence == 0.88
    assert features.object_prominence == 0.16
    assert features.has_wikidata_match == 1
    assert features.description_length > 0
    assert features.visual_verification_score == 0.42
    assert features.ocr_evidence_present == 1
    assert features.ocr_evidence_count == 1
    assert features.num_objects_in_scene == 1


def test_extractor_video_unverified_alignment():
    extractor = VKOSFeatureExtractor()

    track = Track(
        track_id=1,
        class_name="person",
        start_frame=0,
        end_frame=10,
        detection_confidence=0.78,
        prominence=0.20,
    )

    features, missingness = extractor.extract(
        modality=Modality.VIDEO,
        objects=[],
        tracks=[track],
        ocr_evidence=[],
        candidate_gen=None,
        entity_res=None,
        visual_verif=None,
        selected_track=track,
        video_track_verified=False,  # Unverified object-track correspondence
    )

    assert features.modality == 1
    # Safeguard: If video track correspondence is unverified, features are NULL
    assert features.detection_confidence is None
    assert features.object_prominence is None
    assert "detection_confidence" in missingness
    assert "object_prominence" in missingness
