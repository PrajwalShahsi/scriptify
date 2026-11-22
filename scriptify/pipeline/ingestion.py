"""
Video and Image Ingestion Module for Scriptify.

Provides multi-keyframe sampling, temporal downsampling, and frame extraction
for action and panning walkaround videos.
"""

from pathlib import Path
from typing import List, Tuple
import cv2
import numpy as np
from PIL import Image

from scriptify.core.logging import get_logger

logger = get_logger("pipeline.ingestion")


def sample_panning_keyframes(
    video_path: Path,
    ratios: List[float] = [0.05, 0.22, 0.40, 0.58, 0.76, 0.92],
) -> List[Tuple[int, float, Image.Image]]:
    """
    Sample 6 evenly-spaced keyframes across the full duration of a video
    (e.g., at 5%, 22%, 40%, 58%, 76%, and 92% of total frames, skipping blurred end frames).

    Returns:
        List of (frame_index, timestamp_seconds, PIL.Image)
    """
    video_path = Path(video_path)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        logger.error(f"Cannot open video file: {video_path}")
        return []

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    keyframes: List[Tuple[int, float, Image.Image]] = []
    target_indices = [int(round(r * (total_frames - 1))) for r in ratios]
    target_indices = sorted(list(set(max(0, min(total_frames - 1, idx)) for idx in target_indices)))

    for idx in target_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret and frame is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            timestamp = idx / fps
            keyframes.append((idx, timestamp, pil_img))

    cap.release()
    logger.info(f"Sampled {len(keyframes)} panning keyframes across {total_frames} total frames ({total_frames/fps:.2f}s)")
    return keyframes
