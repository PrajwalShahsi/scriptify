"""
Perceptual Evidence Fusion Adapter.

Associates OCR textual evidence to spatial object detections or video tracks
based on bounding box containment and intersection over union.
"""

from typing import List, Tuple
from scriptify.models.schemas import BoundingBox, Detection, OCREvidence, Track


class PerceptualFusionAdapter:
    """Fuses multi-modal perceptual evidence (detections, tracks, OCR)."""

    @staticmethod
    def fuse_ocr_with_detections(
        detections: List[Detection],
        ocr_evidence: List[OCREvidence],
    ) -> List[Tuple[Detection, List[OCREvidence]]]:
        """
        Associate OCR detections to object bounding boxes.
        An OCR region belongs to a detection if:
          1. The OCR box centroid falls inside the object box, OR
          2. The IoU / containment ratio is >= 0.30.
        """
        fused = []
        for det in detections:
            associated = []
            for ocr in ocr_evidence:
                if ocr.box is None:
                    continue
                if PerceptualFusionAdapter._is_inside_or_overlapping(ocr.box, det.box):
                    ocr.associated_object_id = det.detection_id
                    associated.append(ocr)
            fused.append((det, associated))
        return fused

    @staticmethod
    def fuse_ocr_with_track(
        track: Track,
        ocr_evidence: List[OCREvidence],
    ) -> List[OCREvidence]:
        """Associate OCR evidence to a video track using its representative or average box."""
        if not track.trajectory:
            return []
        # Use median / representative box
        rep_idx = track.representative_frame_idx or (len(track.trajectory) // 2)
        box_idx = min(rep_idx, len(track.trajectory) - 1)
        track_box = track.trajectory[box_idx]

        associated = []
        for ocr in ocr_evidence:
            if ocr.box is not None and PerceptualFusionAdapter._is_inside_or_overlapping(ocr.box, track_box):
                ocr.associated_object_id = f"track_{track.track_id}"
                associated.append(ocr)
        return associated

    @staticmethod
    def _is_inside_or_overlapping(inner: BoundingBox, outer: BoundingBox) -> bool:
        """Check if inner centroid is in outer box or if area intersection is significant."""
        cx = (inner.x1 + inner.x2) / 2.0
        cy = (inner.y1 + inner.y2) / 2.0

        if outer.x1 <= cx <= outer.x2 and outer.y1 <= cy <= outer.y2:
            return True

        # Intersection ratio relative to inner box area
        ix1 = max(inner.x1, outer.x1)
        iy1 = max(inner.y1, outer.y1)
        ix2 = min(inner.x2, outer.x2)
        iy2 = min(inner.y2, outer.y2)
        iw = max(0.0, ix2 - ix1)
        ih = max(0.0, iy2 - iy1)
        inter_area = iw * ih

        if inner.area > 0 and (inter_area / inner.area) >= 0.40:
            return True

        return False
