"""
Script Generation Engine for Scriptify.

Coordinates zero-VRAM multimodal script generation hierarchy:
- Tier 1: Cloud Gemini REST API (gemini-2.5-flash / gemini-1.5-flash) - Zero local GPU load.
- Tier 2: Human Content Creator-Grade Grounded Engine (deterministic fallback) - Zero local GPU load.

Strictly adheres to hardware-safe execution: local multi-shard VLM loading is disabled
to eliminate GPU power spikes, thermal throttling, and system instability.

Enforces VKOS decision constraints:
- ENRICH: Incorporates verified facts from Wikidata.
- SKIP: Strictly suppresses external facts to preserve observational focus.
- UNKNOWN: Acknowledges unconfirmed identity without hallucination.
"""

import json
import os
from pathlib import Path
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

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


class ScriptEngine:
    """Multimodal script generation engine with zero-VRAM hardware-safe hierarchy."""

    def __init__(self, force_cpu: bool = False):
        self.force_cpu = force_cpu
        self._fallback = GroundedScriptFallback()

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
    ) -> GeneratedScript:
        """
        Generate narration script honoring the VKOS enrichment decision across zero-VRAM tiers.
        """
        if force_fallback:
            return self._fallback.generate(
                sample_id=sample_id,
                modality=modality,
                vkos_decision=vkos_decision,
                objects=objects,
                tracks=tracks,
                ocr_texts=ocr_texts,
                enrichment=enrichment,
                style=style,
            )

        prompt = self.build_prompt(
            modality=modality,
            vkos_decision=vkos_decision,
            objects=objects,
            ocr_texts=ocr_texts,
            enrichment=enrichment,
            style=style,
        )

        # Tier 1: Cloud Gemini REST API (Zero Local GPU Load)
        gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not gemini_key:
            # Check local .env file if present
            env_file = Path(".env")
            if env_file.exists():
                try:
                    for line in env_file.read_text(encoding="utf-8").splitlines():
                        if line.startswith("GEMINI_API_KEY="):
                            gemini_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                            break
                        elif line.startswith("GOOGLE_API_KEY="):
                            gemini_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                            break
                except Exception:
                    pass

        if gemini_key:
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
            except Exception as e:
                logger.warning(f"Tier 1 Gemini API generation error: {e}. Falling back to Tier 2 creator engine.")

        # Optional Tier 1b: Local Ollama HTTP API (if running externally, zero GPU load inside this process)
        ollama_model = os.getenv("OLLAMA_MODEL")
        if ollama_model:
            try:
                res = self._generate_ollama(
                    prompt=prompt,
                    model=ollama_model,
                    sample_id=sample_id,
                    style=style,
                    vkos_decision=vkos_decision,
                    enrichment=enrichment,
                )
                if res and len(res.narration_script) > 20:
                    return res
            except Exception as e:
                logger.warning(f"Tier 1b Ollama generation error: {e}. Falling back to Tier 2 creator engine.")

        # Tier 2: Grounded Creator Fallback Engine (Zero Local GPU Load)
        return self._fallback.generate(
            sample_id=sample_id,
            modality=modality,
            vkos_decision=vkos_decision,
            objects=objects,
            tracks=tracks,
            ocr_texts=ocr_texts,
            enrichment=enrichment,
            style=style,
        )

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
                    "tier": "tier_1_gemini_api",
                    "vkos_decision": vkos_decision.decision.value,
                },
            )

    def _generate_ollama(
        self,
        prompt: str,
        model: str,
        sample_id: str,
        style: str,
        vkos_decision: VKOSDecision,
        enrichment: Optional[EnrichmentResult],
    ) -> Optional[GeneratedScript]:
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        url = f"{host.rstrip('/')}/api/generate"
        payload = {"model": model, "prompt": prompt, "stream": False}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            text = result.get("response", "").strip()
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
                generation_method=f"ollama_{model}",
                facts_referenced=facts_ref,
                provenance_trace={
                    "tier": "tier_1_ollama",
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
        """Construct structured prompt enforcing VKOS constraints for LLM/VLM."""
        style_descriptions = {
            "youtube_creator": "high-energy, charismatic YouTube creator voiceover with [HOOK (0-3s)], [Visual Cue] tags, spoken-word beats, and an engaging subscriber call-to-action (140-200 words)",
            "instagram_reel": "fast-paced, viral Instagram Reel narration under 60s with instant visual grab, punchy rhythm, [Visual Cue] tags, and a share/comment CTA (60-90 words)",
            "documentary_narration": "cinematic, authoritative documentary narration with atmospheric storytelling, [Visual Cue] tags, and deep emotional resonance (100-150 words)",
        }
        style_desc = style_descriptions.get(
            style,
            f"cinematic creator narration in '{style}' style with [Visual Cue] tags and high emotional engagement",
        )

        lines = [
            f"You are a world-class creator producing a script in the {style_desc}.",
            "TONE & STYLE GUIDELINES:",
            "- Hook the audience instantly: Open with an electrifying, attention-grabbing hook in the first sentence.",
            "- Authentic Human Voice: Speak with genuine emotion, passion, and vivid storytelling. AVOID robotic formulas or dry academic cataloguing (e.g., NEVER say 'The visual composition focuses on a central scene featuring...').",
            "- Use [Visual Cue: ...] bracketed tags to guide camera cuts and viewer attention.",
            "- Seamless Flow: Use conversational transitions and cinematic pacing.",
            f"- Media Modality: {modality.value.upper()}.",
            f"- Visual focal elements: {', '.join(o.label for o in objects[:5]) if objects else 'none'}.",
            f"- Visible scene text (OCR): {', '.join(ocr_texts[:5]) if ocr_texts else 'none'}.",
        ]

        if vkos_decision.decision == VKOSDecisionType.ENRICH and enrichment and enrichment.facts:
            lines.append("VKOS DECISION: ENRICH (Verified External Knowledge Available)")
            lines.append(f"Entity: {enrichment.entity_label}")
            if enrichment.summary:
                lines.append(f"Entity Lore: {enrichment.summary}")
            lines.append("Verified Facts (Ground Truth):")
            for f in enrichment.facts:
                lines.append(f"- {f.property_label}: {f.value_label}")
            lines.append(
                "Instruction: Weave these verified facts naturally into your narration as compelling insider knowledge. "
                "Do NOT recite them like a database printout; bring them alive with narrative flair."
            )
        elif vkos_decision.decision == VKOSDecisionType.SKIP:
            lines.append("VKOS DECISION: SKIP (Suppress External Lore)")
            lines.append(
                "Instruction: DO NOT include external historical lore or unverified trivia. "
                "Focus with pure observational excitement on the physical presence, movement, lighting, texture, and visual drama unfolding before the lens."
            )
        else:
            lines.append("VKOS DECISION: UNKNOWN (Identity Unconfirmed)")
            lines.append(
                "Instruction: The exact identity cannot be confirmed with archival certainty. "
                "Do not invent false names or hallucinate claims. Acknowledge unverified identity honestly while celebrating the authentic visual intrigue."
            )

        lines.append("Deliver a cohesive, high-impact narration script formatted with [Visual Cue] tags.")
        return "\n".join(lines)
