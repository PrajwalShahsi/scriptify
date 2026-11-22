"""
Script Generation Engine for Scriptify.

Canonical VLM: Qwen/Qwen2.5-VL-3B-Instruct (offline-first from settings.qwen_cache_dir).
Supports explicit EXECUTION_MODE routing:
- auto (default): Attempt Qwen2.5-VL-3B-Instruct on CUDA (4-bit NF4 on <=12 GB GPUs,
  float16 on >=15 GB Linux GPUs); automatically fall back to deterministic creator engine
  on CPU-only hosts or any loading/runtime error.
- qwen: Attempt Qwen2.5-VL-3B-Instruct with automatic try/except fallback + logged reason.
- fallback: Directly invoke deterministic grounded creator engine (fallback.py).
- gemini: Strictly opt-in cloud Gemini REST API (gemini-2.5-flash) when GEMINI_API_KEY
  is configured; falls back to fallback.py on error.

Enforces VKOS decision constraints across ALL indoor and outdoor environments:
- ENRICH: Incorporates ONLY supplied verified Wikidata facts naturally.
- SKIP: Strictly suppresses external lore to preserve pure observational storytelling.
- UNKNOWN: Describes real visible scene naturally without inventing proper names or facts.
"""

import gc
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import urllib.error
import urllib.request
from PIL import Image

from scriptify.core.config import settings
from scriptify.core.logging import get_logger
from scriptify.generation.fallback import GroundedScriptFallback
from scriptify.models.schemas import (
    Detection,
    EnrichmentResult,
    GeneratedScript,
    Modality,
    Track,
    VKOSDecision,
    VKOSDecisionType,
)

logger = get_logger("generation.engine")

# Module-level singleton cache: {(model_source, use_4bit): (model, processor)}
_SHARED_QWEN_MODELS: Dict[Tuple[str, bool], Tuple[Any, Any]] = {}
# Cached per-model LogitsProcessorList blocking CJK/fullwidth tokens (built once at load time)
_SHARED_QWEN_LOGITS_PROCESSORS: Dict[str, Any] = {}

_NON_LATIN_CJK_RE = re.compile(r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]")


def collect_non_latin_token_ids(tokenizer: Any) -> List[int]:
    """
    Scan tokenizer.get_vocab() once to collect CJK & fullwidth token IDs
    (U+3000-U+303F, U+4E00-U+9FFF, U+FF00-U+FFEF). Decodes byte-BPE tokens via
    batch_decode when available so UTF-8 byte-mapped CJK tokens are reliably caught.
    """
    vocab = tokenizer.get_vocab()
    if not vocab:
        return []

    items = list(vocab.items())
    ids = [int(tid) for _, tid in items]

    if hasattr(tokenizer, "batch_decode"):
        try:
            decoded = tokenizer.batch_decode([[tid] for tid in ids], skip_special_tokens=False)
            return sorted({tid for tid, text in zip(ids, decoded) if text and _NON_LATIN_CJK_RE.search(text)})
        except Exception as exc:
            logger.debug(f"batch_decode CJK vocab scan failed ({exc}); falling back to raw vocab keys.")

    return sorted({int(tid) for tok_str, tid in items if isinstance(tok_str, str) and _NON_LATIN_CJK_RE.search(tok_str)})


class _BlockNonLatinLogitsProcessor:
    """
    Lightweight LogitsProcessor that masks CJK / fullwidth token logits to -inf
    during generation so Qwen2.5-VL-3B outputs strictly clean English scripts.
    """

    def __init__(self, banned_token_ids: List[int]):
        self.banned_token_ids: List[int] = sorted(set(int(i) for i in banned_token_ids if i >= 0))
        self._device_index_cache: Dict[Tuple[Any, int], Any] = {}

    def __call__(self, input_ids: Any, scores: Any) -> Any:
        if not self.banned_token_ids:
            return scores
        import torch

        vocab_size = int(scores.shape[-1])
        cache_key = (scores.device, vocab_size)
        idx_tensor = self._device_index_cache.get(cache_key)
        if idx_tensor is None:
            valid_ids = [i for i in self.banned_token_ids if i < vocab_size]
            idx_tensor = torch.tensor(valid_ids, dtype=torch.long, device=scores.device)
            self._device_index_cache[cache_key] = idx_tensor
        if idx_tensor.numel() > 0:
            scores.index_fill_(dim=-1, index=idx_tensor, value=float("-inf"))
        return scores


def release_qwen_vram() -> None:
    """Release cached Qwen2.5-VL model/processor from GPU VRAM (utility for tests/cleanup)."""
    global _SHARED_QWEN_MODELS, _SHARED_QWEN_LOGITS_PROCESSORS
    for key in list(_SHARED_QWEN_MODELS.keys()):
        bundle = _SHARED_QWEN_MODELS.pop(key, None)
        del bundle
    _SHARED_QWEN_LOGITS_PROCESSORS.clear()
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def _prepare_vlm_image(image: Image.Image, max_side: int = 512, min_side: int = 28) -> Image.Image:
    """Convert to RGB and resize cleanly for fast Qwen2.5-VL vision tokenization."""
    rgb = image.convert("RGB")
    w, h = rgb.size
    if w < min_side or h < min_side:
        scale = max(min_side / max(1, w), min_side / max(1, h))
        rgb = rgb.resize((max(min_side, int(round(w * scale))), max(min_side, int(round(h * scale)))), Image.Resampling.BICUBIC)
        w, h = rgb.size
    if max(w, h) > max_side:
        scale = max_side / float(max(w, h))
        new_w = max(min_side, int(round(w * scale)))
        new_h = max(min_side, int(round(h * scale)))
        rgb = rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
    return rgb


def _clear_cuda_memory() -> None:
    """Reclaim Python references and CUDA allocator cache before VLM loading."""
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def _clean_vlm_output(text: str) -> str:
    """
    Strip incomplete trailing [Visual Cue: ... fragments or unclosed trailing sentences
    if VLM generation terminates at the token cap.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return ""

    # 1. Strip any unclosed bracket fragment on the final line only (e.g. "[Visual Cue: slow pan" or "[Visual Cue:")
    cleaned = re.sub(r"[ \t]*\[[^\]\n]*$", "", cleaned).rstrip()

    # 2. If text ends cleanly with terminal punctuation or a closed cue tag, keep it
    if not cleaned:
        return ""
    if cleaned[-1] in '.!?"”’])':
        # Guard against an orphan opening quote left after trimming
        if cleaned.count('"') % 2 == 1 and cleaned.endswith('"'):
            cleaned = cleaned[:-1].rstrip()
        return cleaned

    # 3. Otherwise trim back to the last complete sentence boundary (. ! ? or ])
    last_end = -1
    for m in re.finditer(r'(?:[.!?](?:["”’\'])?|\])(?=\s|$)', cleaned):
        last_end = m.end()

    if last_end >= max(20, int(len(cleaned) * 0.40)):
        cleaned = cleaned[:last_end].rstrip()
    return cleaned


class ScriptEngine:
    """Multimodal script generation engine with Qwen2.5-VL-3B-Instruct and deterministic fallback."""

    def __init__(self, force_cpu: bool = False):
        self.force_cpu = force_cpu
        self._fallback = GroundedScriptFallback()

    def _run_fallback(
        self,
        sample_id: str,
        modality: Modality,
        vkos_decision: VKOSDecision,
        objects: List[Detection],
        tracks: List[Track],
        ocr_texts: List[str],
        enrichment: Optional[EnrichmentResult],
        style: str,
        execution_mode: str,
        fallback_reason: Optional[str] = None,
    ) -> GeneratedScript:
        script = self._fallback.generate(
            sample_id=sample_id,
            modality=modality,
            vkos_decision=vkos_decision,
            objects=objects,
            tracks=tracks,
            ocr_texts=ocr_texts,
            enrichment=enrichment,
            style=style,
        )
        script.provenance_trace["execution_mode"] = execution_mode
        script.provenance_trace["actual_model"] = "deterministic_grounded_fallback"
        if fallback_reason:
            script.provenance_trace["fallback_reason"] = fallback_reason
        return script

    def generate(
        self,
        sample_id: str,
        modality: Modality,
        vkos_decision: VKOSDecision,
        objects: List[Detection],
        tracks: List[Track],
        ocr_texts: List[str],
        enrichment: Optional[EnrichmentResult] = None,
        style: str = "documentary_narration",
        force_fallback: bool = False,
        representative_image: Optional[Image.Image] = None,
        images: Optional[List[Image.Image]] = None,
    ) -> GeneratedScript:
        """
        Generate narration script honoring EXECUTION_MODE and VKOS enrichment constraints.
        """
        mode = settings.execution_mode

        if force_fallback:
            return self._run_fallback(
                sample_id=sample_id,
                modality=modality,
                vkos_decision=vkos_decision,
                objects=objects,
                tracks=tracks,
                ocr_texts=ocr_texts,
                enrichment=enrichment,
                style=style,
                execution_mode=mode,
                fallback_reason="force_fallback_requested",
            )

        if mode == "fallback":
            return self._run_fallback(
                sample_id=sample_id,
                modality=modality,
                vkos_decision=vkos_decision,
                objects=objects,
                tracks=tracks,
                ocr_texts=ocr_texts,
                enrichment=enrichment,
                style=style,
                execution_mode="fallback",
            )

        prompt = self.build_prompt(
            modality=modality,
            vkos_decision=vkos_decision,
            objects=objects,
            ocr_texts=ocr_texts,
            enrichment=enrichment,
            style=style,
        )

        # Strictly opt-in cloud Gemini tier (ONLY when EXECUTION_MODE=gemini)
        if mode == "gemini":
            gemini_key = self._resolve_gemini_api_key()
            if not gemini_key:
                reason = "GEMINI_API_KEY not configured for EXECUTION_MODE=gemini"
                logger.warning(f"{reason}. Falling back to deterministic creator engine.")
                return self._run_fallback(
                    sample_id=sample_id,
                    modality=modality,
                    vkos_decision=vkos_decision,
                    objects=objects,
                    tracks=tracks,
                    ocr_texts=ocr_texts,
                    enrichment=enrichment,
                    style=style,
                    execution_mode="gemini",
                    fallback_reason=reason,
                )
            try:
                res = self._generate_gemini(
                    prompt=prompt,
                    api_key=gemini_key,
                    sample_id=sample_id,
                    style=style,
                    vkos_decision=vkos_decision,
                    enrichment=enrichment,
                )
                if res and len(res.narration_script) > 20:
                    return res
                reason = "Gemini API returned empty or overly short response"
            except Exception as exc:
                reason = f"Gemini API error ({type(exc).__name__}: {exc})"
                logger.warning(f"{reason}. Falling back to deterministic creator engine.")
            return self._run_fallback(
                sample_id=sample_id,
                modality=modality,
                vkos_decision=vkos_decision,
                objects=objects,
                tracks=tracks,
                ocr_texts=ocr_texts,
                enrichment=enrichment,
                style=style,
                execution_mode="gemini",
                fallback_reason=reason,
            )

        # Primary canonical VLM path: EXECUTION_MODE in ("auto", "qwen")
        vlm_images: List[Image.Image] = []
        if images:
            vlm_images = [img for img in images if img is not None][:3]
        elif representative_image is not None:
            vlm_images = [representative_image]

        if mode == "auto" and self.force_cpu:
            return self._run_fallback(
                sample_id=sample_id,
                modality=modality,
                vkos_decision=vkos_decision,
                objects=objects,
                tracks=tracks,
                ocr_texts=ocr_texts,
                enrichment=enrichment,
                style=style,
                execution_mode="auto",
                fallback_reason="force_cpu_enabled_in_auto_mode",
            )

        try:
            res = self._generate_qwen(
                prompt=prompt,
                images=vlm_images,
                sample_id=sample_id,
                style=style,
                vkos_decision=vkos_decision,
                enrichment=enrichment,
                execution_mode=mode,
            )
            if res and len(res.narration_script.strip()) > 20:
                return res
            reason = "Qwen2.5-VL-3B-Instruct returned empty or overly short script"
        except (OSError, RuntimeError, ImportError, Exception) as exc:
            reason = f"Qwen2.5-VL-3B-Instruct failed ({type(exc).__name__}: {exc})"
            logger.warning(f"{reason}. Falling back to deterministic creator engine.")

        return self._run_fallback(
            sample_id=sample_id,
            modality=modality,
            vkos_decision=vkos_decision,
            objects=objects,
            tracks=tracks,
            ocr_texts=ocr_texts,
            enrichment=enrichment,
            style=style,
            execution_mode=mode,
            fallback_reason=reason,
        )

    def _load_qwen_model(self) -> Tuple[Any, Any, bool, str]:
        """
        Load Qwen/Qwen2.5-VL-3B-Instruct offline-first into a process-wide singleton cache.

        Returns:
            Tuple[model, processor, use_4bit, model_source]
        """
        import torch

        if self.force_cpu or not torch.cuda.is_available():
            raise RuntimeError("CUDA GPU unavailable for Qwen/Qwen2.5-VL-3B-Instruct")

        use_4bit = settings.qwen_4bit
        snapshot_path = settings.paths.resolve_qwen_snapshot_path()
        if snapshot_path is not None:
            model_source = str(snapshot_path)
            local_files_only = True
        else:
            model_source = settings.models.vlm_model_id
            local_files_only = False

        cache_key = (model_source, use_4bit)
        if cache_key in _SHARED_QWEN_MODELS:
            model, processor = _SHARED_QWEN_MODELS[cache_key]
            return model, processor, use_4bit, model_source

        # Sequential VRAM cleanup before loading VLM weights
        _clear_cuda_memory()

        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

        cache_dir_str = str(settings.qwen_cache_dir)
        proc_kwargs: Dict[str, Any] = {"local_files_only": local_files_only}
        if not local_files_only:
            proc_kwargs["cache_dir"] = cache_dir_str

        logger.info(
            f"Loading Qwen/Qwen2.5-VL-3B-Instruct (4-bit={use_4bit}, offline={local_files_only}, source={model_source})"
        )
        processor = AutoProcessor.from_pretrained(model_source, **proc_kwargs)

        load_kwargs: Dict[str, Any] = {
            "low_cpu_mem_usage": True,
            "local_files_only": local_files_only,
            "device_map": {"": 0},
        }
        if not local_files_only:
            load_kwargs["cache_dir"] = cache_dir_str

        if use_4bit:
            from transformers import BitsAndBytesConfig

            load_kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.float16,
            )
        else:
            # Explicit float16 (NOT bfloat16) for Turing T4 16 GB compatibility
            load_kwargs["dtype"] = torch.float16

        model = Qwen2_5_VLForConditionalGeneration.from_pretrained(model_source, **load_kwargs)
        model.eval()

        # Build & cache CJK/fullwidth logit-blocking processor ONCE at load time
        if model_source not in _SHARED_QWEN_LOGITS_PROCESSORS:
            try:
                from transformers import LogitsProcessorList

                tok = getattr(processor, "tokenizer", processor)
                banned_ids = collect_non_latin_token_ids(tok)
                if banned_ids:
                    _SHARED_QWEN_LOGITS_PROCESSORS[model_source] = LogitsProcessorList(
                        [_BlockNonLatinLogitsProcessor(banned_ids)]
                    )
                    logger.info(f"Cached _BlockNonLatinLogitsProcessor masking {len(banned_ids)} CJK/fullwidth tokens.")
            except Exception as exc:
                logger.warning(f"Could not initialize CJK logit guard: {exc}")

        _SHARED_QWEN_MODELS[cache_key] = (model, processor)
        logger.info(
            f"Loaded Qwen/Qwen2.5-VL-3B-Instruct successfully (quantization={'nf4_4bit' if use_4bit else 'float16'})."
        )
        return model, processor, use_4bit, model_source

    def _generate_qwen(
        self,
        prompt: str,
        images: List[Image.Image],
        sample_id: str,
        style: str,
        vkos_decision: VKOSDecision,
        enrichment: Optional[EnrichmentResult],
        execution_mode: str,
    ) -> Optional[GeneratedScript]:
        """Run multimodal inference with Qwen/Qwen2.5-VL-3B-Instruct."""
        import torch

        model, processor, use_4bit, model_source = self._load_qwen_model()
        prepared_images = [_prepare_vlm_image(img) for img in images[:3]]

        content: List[Dict[str, Any]] = [{"type": "image"} for _ in prepared_images]
        content.append({"type": "text", "text": prompt})
        messages = [{"role": "user", "content": content}]

        chat_text = processor.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )

        proc_inputs = processor(
            text=[chat_text],
            images=prepared_images if prepared_images else None,
            padding=True,
            return_tensors="pt",
        )

        target_device = getattr(model, "device", torch.device("cuda:0"))
        proc_inputs = {
            k: (v.to(target_device) if hasattr(v, "to") else v)
            for k, v in proc_inputs.items()
        }

        max_tokens_by_style = {
            "instagram_reel": 280,
            "documentary_narration": 420,
            "cinematic_overview": 420,
            "youtube_creator": 420,
        }
        max_new_tokens = max_tokens_by_style.get(style, 420)

        logits_processor = _SHARED_QWEN_LOGITS_PROCESSORS.get(model_source)

        generated_ids = None
        try:
            gen_kwargs: Dict[str, Any] = {
                "max_new_tokens": max_new_tokens,
                "do_sample": True,
                "temperature": 0.65,
                "top_p": 0.9,
                "repetition_penalty": 1.08,
            }
            if logits_processor is not None:
                gen_kwargs["logits_processor"] = logits_processor

            with torch.inference_mode():
                generated_ids = model.generate(
                    **proc_inputs,
                    **gen_kwargs,
                )
            input_len = proc_inputs["input_ids"].shape[1]
            trimmed_ids = generated_ids[:, input_len:]
            decoded = processor.batch_decode(
                trimmed_ids,
                skip_special_tokens=True,
                clean_up_tokenization_spaces=False,
            )
            text = _clean_vlm_output(decoded[0] if decoded else "")
        finally:
            del proc_inputs
            if generated_ids is not None:
                del generated_ids
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

        facts_ref: List[str] = []
        if vkos_decision.decision == VKOSDecisionType.ENRICH and enrichment:
            for f in enrichment.facts:
                if f.property_label != "Summary":
                    facts_ref.append(f"{f.property_label}: {f.value_label}")

        gen_method = "qwen2_5_vl_3b_4bit" if use_4bit else "qwen2_5_vl_3b_fp16"
        return GeneratedScript(
            sample_id=sample_id,
            narration_script=text,
            script_style=style,
            word_count=len(text.split()),
            generation_method=gen_method,
            facts_referenced=facts_ref,
            provenance_trace={
                "tier": "qwen2_5_vl_3b",
                "actual_model": "Qwen/Qwen2.5-VL-3B-Instruct",
                "quantization": "nf4_4bit" if use_4bit else "float16",
                "model_source": model_source,
                "execution_mode": execution_mode,
                "images_supplied": len(prepared_images),
                "vkos_decision": vkos_decision.decision.value,
            },
        )

    @staticmethod
    def _resolve_gemini_api_key() -> Optional[str]:
        gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if gemini_key:
            return gemini_key
        env_file = Path(".env")
        if env_file.exists():
            try:
                for line in env_file.read_text(encoding="utf-8").splitlines():
                    if line.startswith("GEMINI_API_KEY="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
                    if line.startswith("GOOGLE_API_KEY="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
            except Exception:
                pass
        return None

    def _generate_gemini(
        self,
        prompt: str,
        api_key: str,
        sample_id: str,
        style: str,
        vkos_decision: VKOSDecision,
        enrichment: Optional[EnrichmentResult],
    ) -> Optional[GeneratedScript]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 800},
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
            facts_ref = []
            if vkos_decision.decision == VKOSDecisionType.ENRICH and enrichment:
                for f in enrichment.facts:
                    if f.property_label != "Summary":
                        facts_ref.append(f"{f.property_label}: {f.value_label}")
            return GeneratedScript(
                sample_id=sample_id,
                narration_script=text,
                script_style=style,
                word_count=len(text.split()),
                generation_method="gemini_cloud_vlm",
                facts_referenced=facts_ref,
                provenance_trace={
                    "tier": "opt_in_gemini_api",
                    "actual_model": "gemini-2.5-flash",
                    "execution_mode": "gemini",
                    "vkos_decision": vkos_decision.decision.value,
                },
            )

    def build_prompt(
        self,
        modality: Modality,
        vkos_decision: VKOSDecision,
        objects: List[Detection],
        ocr_texts: List[str],
        enrichment: Optional[EnrichmentResult] = None,
        style: str = "documentary_narration",
    ) -> str:
        """Construct structured grounded prompt enforcing VKOS constraints across indoor & outdoor scenes."""
        style_descriptions = {
            "youtube_creator": (
                "high-energy, charismatic YouTube creator voiceover with [HOOK (0-3s)], "
                "[Visual Cue: ...] tags, spoken-word beats, and an engaging subscriber call-to-action (140-200 words)"
            ),
            "instagram_reel": (
                "fast-paced, viral Instagram Reel narration under 60s with instant visual grab, "
                "punchy rhythm, [Visual Cue: ...] tags, and a share/comment CTA (60-90 words)"
            ),
            "documentary_narration": (
                "cinematic, authoritative documentary narration with atmospheric storytelling, "
                "[Visual Cue: ...] tags, and deep emotional resonance (100-150 words)"
            ),
            "cinematic_overview": (
                "sweeping, atmospheric cinematic overview with vivid visual phrasing, "
                "[Visual Cue: ...] tags, and smooth narrative flow (100-150 words)"
            ),
        }
        style_desc = style_descriptions.get(
            style,
            f"cinematic creator narration in '{style}' style with [Visual Cue: ...] tags and high engagement",
        )

        unique_obj_labels: List[str] = []
        for o in objects:
            lbl = (o.label or "").strip()
            if lbl and lbl not in unique_obj_labels:
                unique_obj_labels.append(lbl)
            if len(unique_obj_labels) >= 6:
                break

        lines = [
            f"You are a world-class video/photo content creator writing a spoken narration script in the {style_desc}.",
            "GROUNDING & SCENE RULES (STRICT):",
            "- Base your visual descriptions directly on what is genuinely visible in the supplied image(s)/keyframes—whether an indoor room, desk/workspace, kitchen, studio, street, vehicle, wildlife, or landmark.",
            "- Hook the audience instantly in the first sentence with an authentic human voice.",
            "- Use [Visual Cue: ...] tags to guide framing and attention.",
            "- AVOID robotic boilerplate (never say 'The visual composition focuses on...' or 'Archival records reveal...').",
            "- STRICTLY FORBIDDEN: NEVER invent pet names, fictional character names, or nicknames (for example, never invent names like 'Maco', 'Max', 'Buddy', etc.).",
            "- Write strictly in natural English only (no foreign-language words).",
            "- NEVER invent brand names, model numbers, species names, locations, people, or historical facts that are not explicitly listed under Verified Facts below.",
            "- Finish cleanly with a complete closing sentence or call-to-action; never end mid-sentence or with an unclosed [Visual Cue: tag.",
            f"- Media Modality: {modality.value.upper()}.",
            f"- Detected visual elements: {', '.join(unique_obj_labels) if unique_obj_labels else 'general scene'}.",
            f"- Visible scene text (OCR): {', '.join(ocr_texts[:5]) if ocr_texts else 'none'}.",
        ]

        if vkos_decision.decision == VKOSDecisionType.ENRICH and enrichment and enrichment.facts:
            lines.append("VKOS DECISION: ENRICH (Verified External Knowledge Available)")
            lines.append(f"Verified Entity: {enrichment.entity_label}")
            if enrichment.summary:
                lines.append(f"Verified Summary: {enrichment.summary}")
            lines.append("Verified Facts (Ground Truth — use ONLY these external facts):")
            for f in enrichment.facts:
                lines.append(f"- {f.property_label}: {f.value_label}")
            lines.append(
                "Instruction: Use ONLY the Verified Entity name and the supplied Verified Facts naturally in your "
                "creator narration alongside what you directly see in the image(s). Do NOT invent extra specs, "
                "unlisted entities, or nicknames."
            )
        elif vkos_decision.decision == VKOSDecisionType.SKIP:
            lines.append("VKOS DECISION: SKIP (Suppress External Lore)")
            lines.append(
                "Instruction: DO NOT include external historical lore, brand trivia, unverified proper names, "
                "specific species/model names, or fictional nicknames. Focus purely on vivid, authentic human "
                "creator narration of the visible scene, colors, lighting, motion, layout, textures, and atmosphere."
            )
        else:
            lines.append("VKOS DECISION: UNKNOWN (Identity Unconfirmed)")
            lines.append(
                "Instruction: No specific proper-name identity is confirmed. STRICTLY WITHHOLD unverified proper names, "
                "species names, brand names, model names, person names, and fictional nicknames. Describe the visible "
                "indoor or outdoor scene, colors, lighting, motion, and environment naturally in human creator style "
                "while keeping specific identities unconfirmed."
            )

        lines.append("Output ONLY the complete narration script formatted with [Visual Cue: ...] tags.")
        return "\n".join(lines)
