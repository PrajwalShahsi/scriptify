"""
Isolated Qwen2.5-VL-3B-Instruct 4-bit Safety & Memory Benchmark.

Loads Qwen/Qwen2.5-VL-3B-Instruct offline in 4-bit NF4 from settings.qwen_cache_dir
on a single sample image (data/uploads/download.webp), reporting:
- Resolved offline snapshot path
- Peak CUDA VRAM allocated & reserved
- Load latency and generation latency
- Generated creator script snippet

Gracefully catches and reports any OS / pagefile / CUDA error without crashing.
"""

import gc
import os
from pathlib import Path
import time
from PIL import Image

os.environ.setdefault("EXECUTION_MODE", "qwen")
os.environ.setdefault("SCRIPTIFY_QWEN_4BIT", "true")

from scriptify.core.config import settings
from scriptify.generation.engine import ScriptEngine, release_qwen_vram
from scriptify.models.schemas import (
    BoundingBox,
    Detection,
    Modality,
    VKOSDecision,
    VKOSDecisionType,
)


def main() -> int:
    image_path = settings.upload_dir / "download.webp"
    print("=" * 80)
    print("ISOLATED QWEN2.5-VL-3B-INSTRUCT (4-BIT NF4) SAFETY TEST")
    print("=" * 80)
    print(f"Configured qwen_cache_dir : {settings.qwen_cache_dir}")
    print(f"Resolved offline snapshot : {settings.paths.resolve_qwen_snapshot_path()}")
    print(f"EXECUTION_MODE            : {settings.execution_mode}")
    print(f"SCRIPTIFY_QWEN_4BIT       : {settings.qwen_4bit}")
    print(f"Target image              : {image_path} (exists={image_path.exists()})")

    if not image_path.exists():
        print("ERROR: Sample image data/uploads/download.webp not found.")
        return 1

    import torch

    if not torch.cuda.is_available():
        print("ERROR: CUDA GPU is not available in this interpreter.")
        return 1

    gpu_name = torch.cuda.get_device_name(0)
    total_vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
    print(f"GPU Device                : {gpu_name} ({total_vram_gb:.2f} GB VRAM)")

    gc.collect()
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    image = Image.open(image_path).convert("RGB")
    engine = ScriptEngine(force_cpu=False)

    try:
        t0 = time.perf_counter()
        model, processor, use_4bit, source = engine._load_qwen_model()
        load_sec = time.perf_counter() - t0
        load_alloc_mb = torch.cuda.memory_allocated() / (1024 ** 2)
        load_res_mb = torch.cuda.memory_reserved() / (1024 ** 2)
        print(f"Load status               : SUCCESS ({'4-bit NF4' if use_4bit else 'float16'})")
        print(f"Load time                 : {load_sec:.2f} s")
        print(f"Post-load VRAM            : allocated={load_alloc_mb:.1f} MB, reserved={load_res_mb:.1f} MB")

        det = Detection(
            detection_id="det_0",
            box=BoundingBox(x1=0.1, y1=0.1, x2=0.9, y2=0.9),
            label="macaw",
            confidence=0.92,
            prominence=0.64,
        )
        decision = VKOSDecision(
            decision=VKOSDecisionType.SKIP,
            enrich_probability=0.30,
            reason="Isolated visual-only Qwen test (SKIP mode).",
        )

        t1 = time.perf_counter()
        script = engine.generate(
            sample_id="qwen_isolated_test",
            modality=Modality.IMAGE,
            vkos_decision=decision,
            objects=[det],
            tracks=[],
            ocr_texts=[],
            enrichment=None,
            style="instagram_reel",
            force_fallback=False,
            representative_image=image,
        )
        gen_sec = time.perf_counter() - t1

        peak_alloc_mb = torch.cuda.max_memory_allocated() / (1024 ** 2)
        peak_res_mb = torch.cuda.max_memory_reserved() / (1024 ** 2)

        print(f"Generation time           : {gen_sec:.2f} s")
        print(f"Peak VRAM                 : allocated={peak_alloc_mb:.1f} MB ({peak_alloc_mb/1024:.2f} GB), reserved={peak_res_mb:.1f} MB ({peak_res_mb/1024:.2f} GB)")
        print(f"Generation method         : {script.generation_method}")
        print(f"Actual model              : {script.provenance_trace.get('actual_model')}")
        print(f"Word count                : {script.word_count}")
        print("-" * 80)
        print("GENERATED SCRIPT SNIPPET:")
        print(script.narration_script[:700])
        print("-" * 80)
        return 0

    except (OSError, RuntimeError, Exception) as exc:
        print(f"QWEN LOAD/INFERENCE BLOCKED: {type(exc).__name__}: {exc}")
        return 0
    finally:
        release_qwen_vram()


if __name__ == "__main__":
    raise SystemExit(main())
