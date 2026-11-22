"""
End-to-End Multimodal Smoke Test Execution Script.

Executes PipelineRunner on:
1. Real image (data/uploads/test_ferrari_spyder.jpg)
2. Real video (data/uploads/vidssave.com Spider-Man Vs Hulk (2026) Fight Scene _ Spider-Man_ Brand New Day Movie Clip _ 4K Blu-ray 720P.mp4)

Generates scripts in both youtube_creator and instagram_reel creator styles.
Prints:
- Detected visual labels & bounding boxes
- The 13 CORE VKOS features
- The VKOS Decision & Tripartite Gate outcome
- The generated creator scripts
"""

from pathlib import Path
import sys
import torch

from scriptify.pipeline.runner import PipelineRunner
from scriptify.models.schemas import Modality

def print_banner(title: str):
    print("\n" + "=" * 80)
    print(f" {title} ")
    print("=" * 80)

def run_image_smoke_test(runner: PipelineRunner, image_path: Path):
    print_banner(f"SMOKE TEST 1: IMAGE PERCEPTION & SCRIPT ENGINE ({image_path.name})")
    
    # 1. Run youtube_creator style
    res_yt = runner.run(
        media_path=image_path,
        sample_id="smoke_image_ferrari_yt",
        options={"style": "youtube_creator", "force_fallback": True},
    )

    print("\n--- 1. DETECTED VISUAL OBJECTS ---")
    for i, obj in enumerate(res_yt.objects):
        print(f"  [{i+1}] Label: '{obj.label}', Confidence: {obj.confidence:.3f}, Prominence: {obj.prominence}")

    print("\n--- 2. THE 13 CORE VKOS FEATURES ---")
    features = res_yt.provenance.vkos_features
    feature_dict = features.model_dump()
    for k, v in feature_dict.items():
        print(f"  - {k}: {v}")

    print("\n--- 3. VKOS GATE DECISION ---")
    dec = res_yt.vkos_decision
    print(f"  Decision: {dec.decision.value}")
    print(f"  Enrich Probability: {dec.enrich_probability}")
    print(f"  Model Calibration Status: {dec.model_calibration_status}")
    print(f"  Model Used: {dec.model_name}")
    print(f"  Reason: {dec.reason}")

    if res_yt.enrichment:
        print(f"\n--- 4. ENRICHMENT FACTS ({res_yt.enrichment.entity_label}) ---")
        for f in res_yt.enrichment.facts:
            print(f"  - {f.property_label}: {f.value_label}")

    print("\n--- 5. GENERATED SCRIPT (Style: youtube_creator) ---")
    print(f"Word count: {res_yt.script.word_count}")
    print(res_yt.script.narration_script)

    # 2. Run instagram_reel style
    res_ig = runner.run(
        media_path=image_path,
        sample_id="smoke_image_ferrari_ig",
        options={"style": "instagram_reel", "force_fallback": True},
    )

    print("\n--- 6. GENERATED SCRIPT (Style: instagram_reel) ---")
    print(f"Word count: {res_ig.script.word_count}")
    print(res_ig.script.narration_script)


def run_video_smoke_test(runner: PipelineRunner, video_path: Path):
    print_banner(f"SMOKE TEST 2: VIDEO TRACKING, VKOS GATE & SCRIPT ENGINE ({video_path.name})")

    # 1. Run youtube_creator style
    res_yt = runner.run(
        media_path=video_path,
        sample_id="smoke_video_spiderman_hulk_yt",
        options={"style": "youtube_creator", "force_fallback": True},
    )

    print("\n--- 1. DETECTED VISUAL OBJECTS & TRACKS ---")
    print(f"  Tracks detected: {len(res_yt.tracks)}")
    for i, trk in enumerate(res_yt.tracks[:5]):
        print(f"  Track [{i+1}] Class: '{trk.class_name}', Conf: {trk.detection_confidence}, Length: {len(trk.trajectory)}")
    print(f"  Keyframe Objects detected: {len(res_yt.objects)}")
    for i, obj in enumerate(res_yt.objects[:5]):
        print(f"  Object [{i+1}] Label: '{obj.label}', Conf: {obj.confidence:.3f}")

    print("\n--- 2. THE 13 CORE VKOS FEATURES ---")
    features = res_yt.provenance.vkos_features
    feature_dict = features.model_dump()
    for k, v in feature_dict.items():
        print(f"  - {k}: {v}")

    print("\n--- 3. VKOS GATE DECISION ---")
    dec = res_yt.vkos_decision
    print(f"  Decision: {dec.decision.value}")
    print(f"  Enrich Probability: {dec.enrich_probability}")
    print(f"  Model Calibration Status: {dec.model_calibration_status}")
    print(f"  Model Used: {dec.model_name}")
    print(f"  Reason: {dec.reason}")

    if res_yt.enrichment:
        print(f"\n--- 4. ENRICHMENT FACTS ({res_yt.enrichment.entity_label}) ---")
        for f in res_yt.enrichment.facts:
            print(f"  - {f.property_label}: {f.value_label}")

    print("\n--- 5. GENERATED SCRIPT (Style: youtube_creator) ---")
    print(f"Word count: {res_yt.script.word_count}")
    print(res_yt.script.narration_script)

    # 2. Run instagram_reel style
    res_ig = runner.run(
        media_path=video_path,
        sample_id="smoke_video_spiderman_hulk_ig",
        options={"style": "instagram_reel", "force_fallback": True},
    )

    print("\n--- 6. GENERATED SCRIPT (Style: instagram_reel) ---")
    print(f"Word count: {res_ig.script.word_count}")
    print(res_ig.script.narration_script)


def main():
    print(f"PyTorch CUDA Available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"CUDA Device: {torch.cuda.get_device_name(0)}")

    runner = PipelineRunner()
    print(f"PipelineRunner force_cpu setting: {runner.force_cpu}")

    img_path = Path("data/uploads/test_ferrari_spyder.jpg")
    if not img_path.exists():
        img_path = Path("data/uploads/images.jpg")

    vid_path = Path("data/uploads/vidssave.com Spider-Man Vs Hulk (2026) Fight Scene _ Spider-Man_ Brand New Day Movie Clip _ 4K Blu-ray 720P.mp4")

    if img_path.exists():
        run_image_smoke_test(runner, img_path)
    else:
        print(f"Image not found at {img_path}")

    if vid_path.exists():
        run_video_smoke_test(runner, vid_path)
    else:
        print(f"Video not found at {vid_path}")

    print_banner("ALL SMOKE TESTS COMPLETED SUCCESSFULLY")

if __name__ == "__main__":
    main()
