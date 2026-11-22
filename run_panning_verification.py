"""
Multi-Keyframe Video Panning & Vehicle Accuracy Verification Script.
Evaluates PipelineRunner on:
1. WhatsApp Video 2026-11-02 at 4.57.09 PM.mp4 (Multi-vehicle panning walkaround)
2. download.webp (Scarlet Macaw single-box species test)
3. test_ferrari_spyder.jpg (Ferrari 458 Spider single-object test)
4. Spider-Man Vs Hulk video clip (Multi-subject showdown test)
"""

import sys
import gc
from pathlib import Path
import torch

from scriptify.pipeline.runner import PipelineRunner
from scriptify.models.schemas import Modality

def purge_gpu():
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

def print_separator(title: str):
    print("\n" + "=" * 90)
    print(f" >>> {title}")
    print("=" * 90)

def test_panning_video(runner: PipelineRunner, video_path: Path):
    print_separator(f"TEST 1: PANNING WALKAROUND VIDEO ({video_path.name})")
    if not video_path.exists():
        print(f"Error: {video_path} not found.")
        return

    # Run documentary narration
    res_doc = runner.run(
        media_path=video_path,
        sample_id="panning_walkaround_doc",
        options={"style": "documentary_narration", "force_fallback": True},
    )

    print("\n[1] DETECTIONS & TRACKS:")
    print(f"  Total keyframe detections: {len(res_doc.objects)}")
    for i, obj in enumerate(res_doc.objects[:10]):
        print(f"    - Detection [{i+1}]: {obj.detection_id} | Label: '{obj.label}' (conf: {obj.confidence:.2f})")

    print("\n[2] VKOS DECISION:")
    dec = res_doc.vkos_decision
    print(f"  Decision: {dec.decision.value} ({dec.enrich_probability * 100:.1f}%)")
    print(f"  Reason: {dec.reason}")

    print("\n[3] ENRICHMENT CONTEXT:")
    if res_doc.enrichment:
        print(f"  Primary Entity: {res_doc.enrichment.entity_label} ({res_doc.enrichment.qid})")
        print(f"  Summary: {res_doc.enrichment.summary}")
        print("  Facts:")
        for f in res_doc.enrichment.facts:
            print(f"    * {f.property_label}: {f.value_label}")
    else:
        print("  None (VKOS decision did not enrich)")

    print("\n[4] GENERATED SCRIPT (documentary_narration):")
    print(f"  Word count: {res_doc.script.word_count}")
    print(res_doc.script.narration_script)

    # Run YouTube Creator style
    purge_gpu()
    res_yt = runner.run(
        media_path=video_path,
        sample_id="panning_walkaround_yt",
        options={"style": "youtube_creator", "force_fallback": True},
    )
    print("\n[5] GENERATED SCRIPT (youtube_creator):")
    print(f"  Word count: {res_yt.script.word_count}")
    print(res_yt.script.narration_script)

    # Run Instagram Reel style
    purge_gpu()
    res_ig = runner.run(
        media_path=video_path,
        sample_id="panning_walkaround_ig",
        options={"style": "instagram_reel", "force_fallback": True},
    )
    print("\n[6] GENERATED SCRIPT (instagram_reel):")
    print(f"  Word count: {res_ig.script.word_count}")
    print(res_ig.script.narration_script)


def test_macaw_image(runner: PipelineRunner, image_path: Path):
    print_separator(f"TEST 2: SCARLET MACAW IMAGE ({image_path.name})")
    if not image_path.exists():
        print(f"Error: {image_path} not found.")
        return

    purge_gpu()
    res = runner.run(
        media_path=image_path,
        sample_id="macaw_test",
        options={"style": "youtube_creator", "force_fallback": True},
    )

    print("\n[1] DETECTIONS:")
    for obj in res.objects:
        print(f"  - {obj.label} (conf: {obj.confidence:.2f})")

    print("\n[2] VKOS DECISION:")
    dec = res.vkos_decision
    print(f"  Decision: {dec.decision.value} ({dec.enrich_probability * 100:.1f}%)")

    print("\n[3] ENRICHMENT:")
    if res.enrichment:
        print(f"  Entity: {res.enrichment.entity_label}")
        for f in res.enrichment.facts:
            print(f"    * {f.property_label}: {f.value_label}")

    print("\n[4] SCRIPT (youtube_creator):")
    print(res.script.narration_script)


def test_ferrari_image(runner: PipelineRunner, image_path: Path):
    print_separator(f"TEST 3: FERRARI SPYDER IMAGE ({image_path.name})")
    if not image_path.exists():
        print(f"Error: {image_path} not found.")
        return

    purge_gpu()
    res = runner.run(
        media_path=image_path,
        sample_id="ferrari_test",
        options={"style": "youtube_creator", "force_fallback": True},
    )

    print("\n[1] DETECTIONS:")
    for obj in res.objects:
        print(f"  - {obj.label} (conf: {obj.confidence:.2f})")

    print("\n[2] VKOS DECISION:")
    dec = res.vkos_decision
    print(f"  Decision: {dec.decision.value} ({dec.enrich_probability * 100:.1f}%)")

    print("\n[3] ENRICHMENT:")
    if res.enrichment:
        print(f"  Entity: {res.enrichment.entity_label}")
        for f in res.enrichment.facts:
            print(f"    * {f.property_label}: {f.value_label}")

    print("\n[4] SCRIPT (youtube_creator):")
    print(res.script.narration_script)


def test_spiderman_hulk_video(runner: PipelineRunner, video_path: Path):
    print_separator(f"TEST 4: SPIDER-MAN VS HULK VIDEO ({video_path.name})")
    if not video_path.exists():
        print(f"Error: {video_path} not found.")
        return

    purge_gpu()
    res = runner.run(
        media_path=video_path,
        sample_id="spiderman_hulk_test",
        options={"style": "youtube_creator", "force_fallback": True},
    )

    print("\n[1] VKOS DECISION:")
    dec = res.vkos_decision
    print(f"  Decision: {dec.decision.value} ({dec.enrich_probability * 100:.1f}%)")

    print("\n[2] ENRICHMENT:")
    if res.enrichment:
        print(f"  Entity: {res.enrichment.entity_label}")
        for f in res.enrichment.facts:
            print(f"    * {f.property_label}: {f.value_label}")

    print("\n[3] SCRIPT (youtube_creator):")
    print(res.script.narration_script)


if __name__ == "__main__":
    purge_gpu()
    runner = PipelineRunner(force_cpu=False)

    base_dir = Path("D:/My Drive/Scriptify/data/uploads")
    panning_video = base_dir / "WhatsApp Video 2026-11-02 at 4.57.09 PM.mp4"
    macaw_image = base_dir / "download.webp"
    ferrari_image = base_dir / "test_ferrari_spyder.jpg"

    hulk_videos = list(base_dir.glob("*Spider-Man Vs Hulk*.mp4"))
    hulk_video = hulk_videos[0] if hulk_videos else None

    # Run tests one by one
    test_panning_video(runner, panning_video)
    test_macaw_image(runner, macaw_image)
    test_ferrari_image(runner, ferrari_image)
    if hulk_video:
        test_spiderman_hulk_video(runner, hulk_video)
