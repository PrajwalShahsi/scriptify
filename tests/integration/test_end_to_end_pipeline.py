"""
Integration test executing the complete Scriptify pipeline end-to-end.
"""

from pathlib import Path
from PIL import Image
import pytest

from scriptify.models.schemas import Modality, PipelineResult
from scriptify.pipeline.runner import PipelineRunner


def test_end_to_end_pipeline_execution(tmp_path):
    # 1. Create a dummy synthetic test image
    test_image_path = tmp_path / "test_synth_image.jpg"
    img = Image.new("RGB", (320, 240), color=(50, 100, 150))
    img.save(test_image_path)

    # 2. Instantiate pipeline runner on CPU
    runner = PipelineRunner(force_cpu=True)

    progress_log = []
    def track_progress(stage: str, pct: int):
        progress_log.append((stage, pct))

    # 3. Run pipeline
    result = runner.run(
        media_path=test_image_path,
        sample_id="test_e2e_sample_01",
        options={"style": "documentary_narration", "force_fallback": True},
        progress_callback=track_progress,
    )

    # 4. Verify contracts
    assert isinstance(result, PipelineResult)
    assert result.sample_id == "test_e2e_sample_01"
    assert result.modality == Modality.IMAGE
    assert len(progress_log) >= 5

    # Verify script output
    assert len(result.script.narration_script) > 20
    assert result.script.word_count > 5

    # Verify VKOS decision
    assert result.vkos_decision.decision in ["ENRICH", "SKIP", "UNKNOWN"]
    assert result.vkos_decision.model_calibration_status == "UNCALIBRATED_PILOT_ESTIMATE"

    # Verify provenance
    assert result.provenance.sample_id == "test_e2e_sample_01"
    assert result.provenance.pipeline_version == "0.1.0"
    assert result.provenance.vkos_features is not None
    vec = result.provenance.vkos_features.to_feature_vector()
    assert len(vec) == 13


def test_real_media_visual_detection_and_safe_grounding():
    """Verify that real media detects objects and safely grounds the narration."""
    media_path = Path("data/uploads/images.jpg")
    if not media_path.exists():
        pytest.skip("data/uploads/images.jpg not found")

    runner = PipelineRunner(force_cpu=True)
    result = runner.run(
        media_path=media_path,
        sample_id="test_media_sample",
        options={"style": "documentary_narration", "force_fallback": True},
    )

    assert result.sample_id == "test_media_sample"
    assert len(result.objects) >= 1
    assert any(any(k in o.label for k in ["car", "sports car", "race car", "racing car", "bird", "parrot", "vehicle", "person", "man", "woman"]) for o in result.objects)
    assert len(result.script.narration_script) > 20
    assert result.vkos_decision.decision.value in ["ENRICH", "UNKNOWN", "SKIP"]


def test_real_signage_entity_resolution_and_enrichment():
    """Verify that media with visible environmental signage dynamically resolves and enriches via Wikidata."""
    media_path = Path("data/uploads/test_institutional_sign.jpg")
    if not media_path.exists():
        pytest.skip("data/uploads/test_institutional_sign.jpg not found")

    runner = PipelineRunner(force_cpu=True)
    result = runner.run(
        media_path=media_path,
        sample_id="test_sign_sample",
        options={"style": "documentary_narration", "force_fallback": True},
    )

    assert result.sample_id == "test_sign_sample"
    assert len(result.ocr_texts) >= 1

    # Must resolve the entity and decide ENRICH via VKOS gate
    assert result.vkos_decision.decision.value == "ENRICH"
    assert result.enrichment is not None
    assert result.enrichment.status == "ENRICHED"
    assert len(result.enrichment.facts) >= 2

    # Script must integrate the enriched entity facts
    assert result.enrichment.entity_label in result.script.narration_script

