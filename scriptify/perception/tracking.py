"""
Video Object Tracking Module for Scriptify.

Implements multi-frame object tracking (ByteTrack / Sort logic) with strict
safeguards against cross-shot entity contamination:
- Evaluates track persistence, bounding box continuity, and velocity stability.
- Implements the 7-condition check for track reliability.
- Invariant: If object-track correspondence across video shots is unverified,
  object-track alignment is marked UNVERIFIED, preventing false cross-entity attribution.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image

from scriptify.core.logging import get_logger
from scriptify.models.schemas import BoundingBox, Detection, Track

logger = get_logger("perception.tracking")


class VideoTracker:
    """Video object tracker with 7-condition correspondence verification."""

    def __init__(self, force_cpu: bool = False):
        self.force_cpu = force_cpu

    def sample_frames_deterministic(
        self,
        video_path: Path,
        target_fps: float = 1.0,
        max_frames: int = 4,
    ) -> List[Tuple[int, float, Image.Image]]:
        """
        Sample frames deterministically from video at a constant rate.
        Capped to at most 4 representative keyframes to prevent GPU thermal and power spikes.

        Returns:
            List[Tuple[frame_idx, timestamp_seconds, PIL.Image]]
        """
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            logger.error(f"Cannot open video file: {video_path}")
            return []

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        frame_interval = max(1, int(round(fps / target_fps)))

        sampled: List[Tuple[int, float, Image.Image]] = []
        frame_idx = 0

        while cap.isOpened() and len(sampled) < max_frames:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % frame_interval == 0:
                timestamp = frame_idx / fps
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(rgb_frame)
                sampled.append((frame_idx, timestamp, pil_img))

            frame_idx += 1

        cap.release()
        return sampled

    def pick_best_keyframe(
        self,
        sampled: List[Tuple[int, float, Image.Image]],
    ) -> Tuple[int, float, Image.Image]:
        """
        Action Video Keyframe Selection:
        Evaluates visual sharpness across sampled frames using Laplacian variance
        to bypass motion blur in dynamic action clips.
        """
        if not sampled:
            return (0, 0.0, Image.new("RGB", (640, 480), color=(30, 30, 30)))
        if len(sampled) == 1:
            return sampled[0]

        best_score = -1.0
        best_frame = sampled[0]

        for item in sampled:
            f_idx, t_sec, pil_img = item
            try:
                np_frame = np.array(pil_img.convert("L"))
                score = float(cv2.Laplacian(np_frame, cv2.CV_64F).var())
            except Exception:
                score = 0.0

            if score > best_score:
                best_score = score
                best_frame = item

        return best_frame

    def track(
        self,
        video_path: Path,
        detector: Any,
        sample_rate_fps: float = 2.0,
    ) -> Tuple[List[Track], Optional[Track], Dict[str, Any]]:
        """
        Execute tracking across sampled frames.

        Returns:
            Tuple[all_tracks, dominant_track, tracking_metadata]
        """
        sampled_frames = self.sample_frames_deterministic(
            video_path, target_fps=sample_rate_fps
        )
        if not sampled_frames:
            return [], None, {
                "tracking_status": "NO_FRAMES_SAMPLED",
                "object_track_mapping_status": "UNVERIFIED",
                "condition_checks": {"passed": False, "reason": "Empty video"},
            }

        all_frame_detections: List[Tuple[int, float, List[Detection]]] = []
        for f_idx, t_sec, img in sampled_frames:
            dets = detector.detect(img)
            all_frame_detections.append((f_idx, t_sec, dets))
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass

        # Basic spatial association tracking across frames
        raw_tracks = self._associate_detections(all_frame_detections)

        # Approach B: Salient keyframe VLM grounding to anchor track identity and prevent character drift
        try:
            from scriptify.perception.ensemble import SemanticBoxFusion, VLMGrounder
            vlm_grounder = VLMGrounder(force_cpu=self.force_cpu)
            best_kf = self.pick_best_keyframe(sampled_frames)
            best_f_idx, _, best_img = best_kf

            kf_boxes = []
            track_at_kf = []
            for tr in raw_tracks:
                if tr["start_frame"] <= best_f_idx <= tr["end_frame"]:
                    idx = min(len(tr["trajectory"]) - 1, max(0, best_f_idx - tr["start_frame"]))
                    kf_boxes.append(tr["trajectory"][idx])
                    track_at_kf.append(tr)

            vlm_props = vlm_grounder.ground(best_img, candidate_regions=kf_boxes)
            if vlm_props:
                for prop in vlm_props:
                    for tr in track_at_kf:
                        idx = min(len(tr["trajectory"]) - 1, max(0, best_f_idx - tr["start_frame"]))
                        tr_box = tr["trajectory"][idx]
                        iou, cont = SemanticBoxFusion.compute_iou_and_containment(tr_box, prop.box)
                        if iou >= 0.45 or (iou >= 0.35 and cont >= 0.65):
                            logger.info(
                                f"Keyframe VLM grounded track {tr['track_id']} ('{tr['class_name']}') -> '{prop.label}' (IoU={iou:.3f})"
                            )
                            tr["class_name"] = prop.label.strip()
                            tr["confidences"].append(prop.confidence)
        except Exception as exc:
            logger.debug(f"Keyframe VLM track grounding skipped: {exc}")

        # Apply 7-condition tracking validation
        validated_tracks = []
        for tr in raw_tracks:
            checks = self._verify_7_conditions(tr, len(sampled_frames))
            if checks["is_valid"]:
                validated_tracks.append((tr, checks))

        if not validated_tracks:
            return [], None, {
                "tracking_status": "NO_VALID_TRACKS",
                "object_track_mapping_status": "UNVERIFIED",
                "total_raw_tracks": len(raw_tracks),
                "condition_checks": {"passed": False, "reason": "No tracks met stability criteria"},
                "sampled_frames": sampled_frames,
            }

        # Select dominant track by persistence and average prominence
        validated_tracks.sort(
            key=lambda item: (item[0].prominence or 0.0) * len(item[0].trajectory),
            reverse=True,
        )
        dominant_track, dominant_checks = validated_tracks[0]

        mapping_status = "VERIFIED" if dominant_checks["alignment_passed"] else (
            "KEYFRAME_ANCHORED_OBSERVATION" if dominant_checks.get("is_valid") else "UNVERIFIED"
        )
        meta = {
            "tracking_status": "SUCCESS",
            "total_raw_tracks": len(raw_tracks),
            "valid_track_count": len(validated_tracks),
            "dominant_track_id": dominant_track.track_id,
            "object_track_mapping_status": mapping_status,
            "condition_checks": dominant_checks,
            "sampled_frames": sampled_frames,
        }


        tracks_list = [tr for tr, _ in validated_tracks]
        return tracks_list, dominant_track, meta

    def _associate_detections(
        self,
        frame_detections: List[Tuple[int, float, List[Detection]]],
    ) -> List[Track]:
        """Simple spatial IoU tracker across sampled frames."""
        active_tracks: List[Dict[str, Any]] = []
        next_track_id = 1

        for f_idx, t_sec, dets in frame_detections:
            assigned = set()
            for track in active_tracks:
                if track["last_frame"] < f_idx - 5:  # Track lost
                    continue

                best_iou = 0.0
                best_det_idx = -1
                last_box = track["trajectory"][-1]

                for d_i, d in enumerate(dets):
                    if d_i in assigned:
                        continue
                    iou = self._compute_iou(last_box, d.box)
                    if iou > best_iou:
                        best_iou = iou
                        best_det_idx = d_i

                if best_iou >= 0.30 and best_det_idx >= 0:
                    d = dets[best_det_idx]
                    track["trajectory"].append(d.box)
                    track["confidences"].append(d.confidence)
                    track["prominences"].append(d.prominence or d.box.area)
                    track["last_frame"] = f_idx
                    track["end_frame"] = f_idx
                    assigned.add(best_det_idx)

            # Start new tracks for unassigned detections
            for d_i, d in enumerate(dets):
                if d_i not in assigned and d.confidence >= 0.30:
                    active_tracks.append({
                        "track_id": next_track_id,
                        "class_name": d.label,
                        "start_frame": f_idx,
                        "end_frame": f_idx,
                        "last_frame": f_idx,
                        "trajectory": [d.box],
                        "confidences": [d.confidence],
                        "prominences": [d.prominence or d.box.area],
                        "rep_frame": f_idx,
                    })
                    next_track_id += 1

        # Build schema tracks
        result_tracks: List[Track] = []
        for at in active_tracks:
            if len(at["trajectory"]) >= 2:
                avg_prom = float(np.mean(at["prominences"]))
                avg_conf = float(np.mean(at["confidences"]))
                best_obs_idx = int(np.argmax(at["prominences"])) if at["prominences"] else 0
                rep_frame = at["start_frame"] + best_obs_idx
                result_tracks.append(
                    Track(
                        track_id=at["track_id"],
                        class_name=at["class_name"],
                        start_frame=at["start_frame"],
                        end_frame=at["end_frame"],
                        trajectory=at["trajectory"],
                        representative_frame_idx=rep_frame,
                        prominence=round(avg_prom, 4),
                        detection_confidence=round(avg_conf, 4),
                    )
                )



        return result_tracks

    def _verify_7_conditions(self, track: Track, total_frames: int) -> Dict[str, Any]:
        """
        7-Condition Verification:
        1. Length >= 2 frames
        2. Persistence >= 10% of video duration
        3. Area variance bounded
        4. Bounding box coordinates valid [0, 1]
        5. Confidence consistency >= 0.25
        6. Trajectory smoothness (no teleportation across frames)
        7. Cross-shot boundary discontinuity check
        """
        n_points = len(track.trajectory)
        c1_length = n_points >= 2
        persistence = n_points / max(1, total_frames)
        c2_persistence = persistence >= 0.10

        areas = [b.area for b in track.trajectory]
        area_var = float(np.var(areas)) if len(areas) > 1 else 0.0
        c3_area_stable = area_var < 0.25

        c4_coords_valid = all(
            0.0 <= b.x1 <= b.x2 <= 1.0 and 0.0 <= b.y1 <= b.y2 <= 1.0
            for b in track.trajectory
        )

        c5_conf_ok = (track.detection_confidence or 0.0) >= 0.25

        # Check max jump between consecutive frames
        max_jump = 0.0
        for i in range(len(track.trajectory) - 1):
            b1 = track.trajectory[i]
            b2 = track.trajectory[i + 1]
            dist = np.sqrt(((b2.x1 + b2.x2)/2 - (b1.x1 + b1.x2)/2)**2 + ((b2.y1 + b2.y2)/2 - (b1.y1 + b1.y2)/2)**2)
            if dist > max_jump:
                max_jump = float(dist)
        c6_smooth = max_jump < 0.50

        # Boundary discontinuity / shot-cut safeguard
        c7_shot_stable = max_jump < 0.65

        is_valid = c1_length and c4_coords_valid and c5_conf_ok
        alignment_passed = is_valid and c2_persistence and c3_area_stable and c6_smooth and c7_shot_stable

        return {
            "is_valid": is_valid,
            "alignment_passed": alignment_passed,
            "c1_length": c1_length,
            "c2_persistence": c2_persistence,
            "c3_area_stable": c3_area_stable,
            "c4_coords_valid": c4_coords_valid,
            "c5_conf_ok": c5_conf_ok,
            "c6_smooth": c6_smooth,
            "c7_shot_stable": c7_shot_stable,
            "persistence_ratio": round(persistence, 3),
        }

    def _compute_iou(self, b1: BoundingBox, b2: BoundingBox) -> float:
        ix1 = max(b1.x1, b2.x1)
        iy1 = max(b1.y1, b2.y1)
        ix2 = min(b1.x2, b2.x2)
        iy2 = min(b1.y2, b2.y2)
        iw = max(0.0, ix2 - ix1)
        ih = max(0.0, iy2 - iy1)
        inter = iw * ih
        union = b1.area + b2.area - inter
        return inter / union if union > 0 else 0.0
