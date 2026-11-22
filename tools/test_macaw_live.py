import os
import sys
from pathlib import Path

# Ensure root directory is on PYTHONPATH
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scriptify.pipeline.runner import PipelineRunner

media_file = ROOT / "data" / "uploads" / "download.webp"
if not media_file.exists():
    print(f"Error: {media_file} does not exist!")
    sys.exit(1)

print(f"================================================================================")
print(f"LIVE TEST ON: {media_file.name} ({media_file})")
print(f"================================================================================\n")

# 1. RUN ON LOCAL GPU ENGINE
print("=" * 80)
print("TEST 1: LOCAL GPU ENGINE (force_cpu=False)")
print("=" * 80)
runner_gpu = PipelineRunner(force_cpu=False)

for style in ["instagram_reel", "youtube_creator"]:
    print(f"\n--- STYLE: {style} (GPU MODE) ---")
    res_gpu = runner_gpu.run(
        media_path=media_file,
        sample_id=f"live-gpu-{style}",
        options={"style": style},
    )
    det_lbl = res_gpu.objects[0].label if res_gpu.objects else "None"
    det_conf = res_gpu.objects[0].confidence if res_gpu.objects else 0.0
    print(f"Primary Detection: {det_lbl} ({det_conf:.2%})")

    resolved_label = "None"
    resolved_qid = "N/A"
    if res_gpu.enrichment and res_gpu.enrichment.entity_label:
        resolved_label = res_gpu.enrichment.entity_label
        resolved_qid = res_gpu.enrichment.qid
    elif res_gpu.ranked_entities and res_gpu.ranked_entities[0].selected_candidate:
        resolved_label = res_gpu.ranked_entities[0].selected_candidate.label
        resolved_qid = res_gpu.ranked_entities[0].selected_candidate.qid

    print(f"Resolved Entity:   {resolved_label} ({resolved_qid})")
    prob = res_gpu.vkos_decision.enrich_probability or 0.0
    print(f"VKOS Decision:     {res_gpu.vkos_decision.decision.value} (Probability: {prob:.1%})")
    print(f"Script Generation Method: {res_gpu.script.generation_method}")
    print("\n--- GENERATED SCRIPT ---")
    print(res_gpu.script.narration_script)
    print("------------------------\n")

# 2. RUN ON LOCAL CPU ENGINE
print("=" * 80)
print("TEST 2: LOCAL CPU ENGINE (force_cpu=True)")
print("=" * 80)
runner_cpu = PipelineRunner(force_cpu=True)

for style in ["instagram_reel", "youtube_creator"]:
    print(f"\n--- STYLE: {style} (CPU MODE) ---")
    res_cpu = runner_cpu.run(
        media_path=media_file,
        sample_id=f"live-cpu-{style}",
        options={"style": style},
    )
    det_lbl = res_cpu.objects[0].label if res_cpu.objects else "None"
    det_conf = res_cpu.objects[0].confidence if res_cpu.objects else 0.0
    print(f"Primary Detection: {det_lbl} ({det_conf:.2%})")

    resolved_label = "None"
    resolved_qid = "N/A"
    if res_cpu.enrichment and res_cpu.enrichment.entity_label:
        resolved_label = res_cpu.enrichment.entity_label
        resolved_qid = res_cpu.enrichment.qid
    elif res_cpu.ranked_entities and res_cpu.ranked_entities[0].selected_candidate:
        resolved_label = res_cpu.ranked_entities[0].selected_candidate.label
        resolved_qid = res_cpu.ranked_entities[0].selected_candidate.qid

    print(f"Resolved Entity:   {resolved_label} ({resolved_qid})")
    prob = res_cpu.vkos_decision.enrich_probability or 0.0
    print(f"VKOS Decision:     {res_cpu.vkos_decision.decision.value} (Probability: {prob:.1%})")
    print(f"Script Generation Method: {res_cpu.script.generation_method}")
    print("\n--- GENERATED SCRIPT ---")
    print(res_cpu.script.narration_script)
    print("------------------------\n")
