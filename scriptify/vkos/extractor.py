"""
VKOS Feature Extractor for Scriptify.

Computes the 13 CORE features strictly conforming to the 6 VKOS dimensions:
  1. Detection Confidence & Prominence (detection_confidence, object_prominence, modality)
  2. Entity & Resolution Confidence (resolution_score_best, entity_type)
  3. Ambiguity & Retrieval Breadth (resolution_margin, knowledge_candidate_count)
  4. Knowledge Availability (has_wikidata_match, description_length)
  5. Rarity Proxy & Context Grounding (num_objects_in_scene, ocr_evidence_present, ocr_evidence_count)
  6. Visual Uniqueness & Verification (visual_verification_score)

Missingness Policy:
Features whose upstream evidence was genuinely unavailable remain None/NULL,
paired with explicit explanatory provenance.
"""

from typing import Any, Dict, List, Optional, Tuple
from scriptify.core.logging import get_logger
from scriptify.models.schemas import (
    CandidateGenerationResult,
    Detection,
    EntityResolution,
    Modality,
    OCREvidence,
    ResolutionStatus,
    Track,
    VisualVerification,
    VKOSFeatures,
)

logger = get_logger("vkos.extractor")


class VKOSFeatureExtractor:
    """Extracts 13 CORE VKOS features across multimodal pipeline stages."""

    def extract(
        self,
        modality: Modality,
        objects: List[Detection],
        tracks: List[Track],
        ocr_evidence: List[OCREvidence],
        candidate_gen: Optional[CandidateGenerationResult],
        entity_res: Optional[EntityResolution],
        visual_verif: Optional[VisualVerification],
        selected_detection: Optional[Detection] = None,
        selected_track: Optional[Track] = None,
        video_track_verified: bool = False,
        evaluated_candidate: Optional[Any] = None,
    ) -> Tuple[VKOSFeatures, Dict[str, str]]:
        """
        Extract 13 CORE features from pipeline outputs.

        Returns:
            Tuple[VKOSFeatures, missingness_reasons]
        """
        missingness_reasons: Dict[str, str] = {}
        modality_code = 0 if modality == Modality.IMAGE else 1

        # 1. Detection Confidence & Object Prominence
        if modality == Modality.VIDEO:
            if selected_track is not None:
                has_valid_track_obs = (
                    len(selected_track.trajectory) >= 2
                    and (selected_track.detection_confidence or 0.0) >= 0.25
                )
                if video_track_verified:
                    det_conf = selected_track.detection_confidence
                    obj_prom = selected_track.prominence
                elif has_valid_track_obs:
                    # Keyframe-Anchored Video Tracking Alignment:
                    # Preserve keyframe observation features when track has valid detections
                    det_conf = selected_track.detection_confidence
                    if selected_track.trajectory:
                        best_area = max(b.area for b in selected_track.trajectory)
                        obj_prom = round(best_area, 4)
                    else:
                        obj_prom = selected_track.prominence
                    missingness_reasons["track_provenance"] = "KEYFRAME_ANCHORED_OBSERVATION"
                elif selected_detection is not None:
                    det_conf = selected_detection.confidence
                    obj_prom = selected_detection.prominence or selected_detection.box.area
                    missingness_reasons["track_provenance"] = "KEYFRAME_ANCHORED_OBSERVATION"
                else:
                    det_conf = None
                    obj_prom = None
                    missingness_reasons["detection_confidence"] = "video_unverified_object_track_alignment"
                    missingness_reasons["object_prominence"] = "video_unverified_object_track_alignment"
                    missingness_reasons["track_provenance"] = "WITHHELD_UNVERIFIED"
            elif selected_detection is not None:
                det_conf = selected_detection.confidence
                obj_prom = selected_detection.prominence or selected_detection.box.area
                missingness_reasons["track_provenance"] = "KEYFRAME_ANCHORED_OBSERVATION"
            else:
                det_conf = None
                obj_prom = None
                missingness_reasons["detection_confidence"] = "video_unverified_object_track_alignment"
                missingness_reasons["object_prominence"] = "video_unverified_object_track_alignment"
                missingness_reasons["track_provenance"] = "WITHHELD_UNVERIFIED"
        else:
            if selected_detection is not None:
                det_conf = selected_detection.confidence
                obj_prom = selected_detection.prominence or selected_detection.box.area
            else:
                det_conf = None
                obj_prom = None
                missingness_reasons["detection_confidence"] = "no_detection_selected"
                missingness_reasons["object_prominence"] = "no_detection_selected"


        # 2. Visual Verification Score
        if visual_verif is not None and visual_verif.score is not None:
            vv_score = visual_verif.score
        else:
            vv_score = None
            missingness_reasons["visual_verification_score"] = "visual_verification_unavailable_or_unresolved"

        # 3. Entity Resolution & Semantic Features
        if entity_res is not None and entity_res.status != ResolutionStatus.RETRIEVAL_ERROR:
            res_best = entity_res.resolution_score_best
            res_margin = entity_res.resolution_margin
            cand_count = entity_res.candidate_count
            has_wiki = 1 if (entity_res.selected_candidate is not None and (entity_res.resolution_score_best or 0.0) >= 0.40) else 0

            desc_len = 0
            if entity_res.selected_candidate and entity_res.selected_candidate.description:
                desc_len = len(entity_res.selected_candidate.description.strip())
            elif entity_res.candidates and entity_res.candidates[0].description:
                desc_len = len(entity_res.candidates[0].description.strip())
        else:
            res_best = 0.0
            res_margin = None
            cand_count = 0
            has_wiki = 0
            desc_len = 0
            missingness_reasons["resolution_margin"] = "fewer_than_2_candidates"

        # 4. Entity Type
        if evaluated_candidate is not None and hasattr(evaluated_candidate, "candidate_type"):
            entity_type = evaluated_candidate.candidate_type
        elif candidate_gen and candidate_gen.candidates:
            # Prioritize specific candidate types over generic categories
            specific_cands = [c for c in candidate_gen.candidates if c.candidate_type not in ("generic_category", "unknown")]
            if specific_cands:
                entity_type = specific_cands[0].candidate_type
            else:
                entity_type = candidate_gen.candidates[0].candidate_type
        else:
            entity_type = "none"

        # 5. Context & OCR Features
        ocr_count = len(ocr_evidence)
        ocr_present = 1 if ocr_count > 0 else 0
        num_objects = len(objects) if modality == Modality.IMAGE else (len(tracks) if tracks else len(objects))

        features = VKOSFeatures(
            visual_verification_score=vv_score,
            object_prominence=obj_prom,
            detection_confidence=det_conf,
            modality=modality_code,
            resolution_score_best=res_best,
            resolution_margin=res_margin,
            knowledge_candidate_count=cand_count,
            entity_type=entity_type,
            has_wikidata_match=has_wiki,
            description_length=desc_len,
            ocr_evidence_present=ocr_present,
            ocr_evidence_count=ocr_count,
            num_objects_in_scene=num_objects,
        )

        return features, missingness_reasons
