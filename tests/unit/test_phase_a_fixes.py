"""
Unit tests for Phase A surgical fixes:
1. Video pipeline with 0 evaluated candidates does not raise NameError.
2. Honest provenance reflects actual generator (fallback, Qwen, Gemini) + fallback reason.
3. EXECUTION_MODE routing (auto, qwen, fallback, gemini opt-in only; Ollama removed).
4. Indoor UNKNOWN fallback scripts avoid vehicle-biased phrasing ("road presence on this build").
5. Palace/castle suppression (< 0.55) applies after OpenCLIP relabeling and in _fallback_detect().
6. Portable config environment overrides and indoor prompt coverage.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch
from PIL import Image
import pytest

from scriptify.core.config import resolve_execution_mode, resolve_qwen_4bit, settings
from scriptify.execution.local_gpu import LocalGPUBackend, _GPU_EXECUTION_LOCK
from scriptify.generation.engine import ScriptEngine, _clean_vlm_output
from scriptify.generation.fallback import GroundedScriptFallback
from scriptify.models.schemas import (
    BoundingBox,
    Detection,
    GeneratedScript,
    Modality,
    VKOSDecision,
    VKOSDecisionType,
)
from scriptify.perception.detection import (
    DEFAULT_CREATOR_PROMPT,
    ObjectDetector,
    _suppress_spurious_architecture_label,
)
from scriptify.pipeline.runner import PipelineRunner


def test_video_zero_candidates_does_not_raise_nameerror(tmp_path, monkeypatch):
    """A video yielding zero detections/candidates must complete safely without NameError."""
    fake_video = tmp_path / "empty_clip.mp4"
    fake_video.write_bytes(b"")

    runner = PipelineRunner(force_cpu=True)

    # Mock video perception stages to return empty frames/detections/candidates
    monkeypatch.setattr(
        runner.tracker,
        "track",
        lambda media_path, detector: ([], None, {"object_track_mapping_status": "UNVERIFIED"}),
    )
    monkeypatch.setattr(
        "scriptify.pipeline.ingestion.sample_panning_keyframes",
        lambda media_path, ratios=None: [],
    )
    monkeypatch.setattr(
        runner.tracker,
        "sample_frames_deterministic",
        lambda media_path, target_fps=1.0, max_frames=6: [],
    )
    monkeypatch.setattr(runner.detector, "detect", lambda img: [])
    monkeypatch.setattr(runner.ocr, "extract_text", lambda img: [])

    result = runner.run(
        media_path=fake_video,
        sample_id="test_empty_video",
        options={"style": "youtube_creator", "force_fallback": True},
    )

    assert result.modality == Modality.VIDEO
    assert result.vkos_decision.decision == VKOSDecisionType.UNKNOWN
    assert result.candidate_generation is not None
    assert result.candidate_generation.method == "none_detected"
    assert result.provenance.vlm_model == "deterministic_grounded_fallback"
    assert result.provenance.generation_method == "deterministic_grounded_fallback"
    assert len(result.script.narration_script) > 20


def test_honest_provenance_on_qwen_failure_and_success(tmp_path, monkeypatch):
    """Provenance must honestly report the actual generator and record fallback_reason on failure."""
    img_path = tmp_path / "room.jpg"
    Image.new("RGB", (128, 128), color=(80, 90, 100)).save(img_path)

    runner = PipelineRunner(force_cpu=True)
    monkeypatch.setattr(
        runner.detector,
        "detect",
        lambda img: [
            Detection(
                detection_id="det_0",
                box=BoundingBox(x1=0.1, y1=0.1, x2=0.9, y2=0.9),
                label="room",
                confidence=0.80,
                prominence=0.64,
            )
        ],
    )
    monkeypatch.setattr(runner.ocr, "extract_text", lambda img: [])
    monkeypatch.setattr(runner.verifier, "_load", lambda: False)

    # Case 1: EXECUTION_MODE=qwen when Qwen fails with OSError (e.g. Windows Error 1455)
    monkeypatch.setenv("EXECUTION_MODE", "qwen")
    monkeypatch.setattr(
        runner.script_engine,
        "_load_qwen_model",
        MagicMock(side_effect=OSError("WinError 1455: paging file too small")),
    )
    res_fail = runner.run(
        media_path=img_path,
        sample_id="test_qwen_fail_prov",
        options={"style": "youtube_creator", "force_fallback": False},
    )
    assert res_fail.provenance.vlm_model == "deterministic_grounded_fallback"
    assert res_fail.provenance.generation_method == "deterministic_grounded_fallback"
    assert "vlm_fallback_reason" in res_fail.provenance.missingness_flags
    assert "OSError" in res_fail.provenance.missingness_flags["vlm_fallback_reason"]

    # Case 2: EXECUTION_MODE=qwen when Qwen succeeds (mocked)
    mock_qwen_script = GeneratedScript(
        sample_id="test_qwen_ok_prov",
        narration_script="[HOOK (0-3s)] [Visual Cue: Slow pan] Step inside this calm, softly lit room setup.",
        script_style="youtube_creator",
        word_count=16,
        generation_method="qwen2_5_vl_3b_4bit",
        facts_referenced=[],
        provenance_trace={
            "tier": "qwen2_5_vl_3b",
            "actual_model": "Qwen/Qwen2.5-VL-3B-Instruct",
            "quantization": "nf4_4bit",
            "execution_mode": "qwen",
        },
    )
    monkeypatch.setattr(runner.script_engine, "_generate_qwen", lambda **kwargs: mock_qwen_script)
    res_ok = runner.run(
        media_path=img_path,
        sample_id="test_qwen_ok_prov",
        options={"style": "youtube_creator", "force_fallback": False},
    )
    assert res_ok.provenance.vlm_model == "Qwen/Qwen2.5-VL-3B-Instruct"
    assert res_ok.provenance.generation_method == "qwen2_5_vl_3b_4bit"
    assert "vlm_fallback_reason" not in res_ok.provenance.missingness_flags


def test_execution_mode_routing_and_gemini_strict_opt_in(monkeypatch):
    """Gemini must NEVER override Qwen in auto mode; only runs when EXECUTION_MODE=gemini."""
    engine = ScriptEngine(force_cpu=True)
    decision = VKOSDecision(decision=VKOSDecisionType.UNKNOWN, enrich_probability=0.0)
    det = Detection(detection_id="d1", box=BoundingBox(x1=0.1, y1=0.1, x2=0.8, y2=0.8), label="desk", confidence=0.85)

    assert not hasattr(engine, "_generate_ollama")

    # Even with GEMINI_API_KEY set, EXECUTION_MODE=auto must NOT call Gemini
    monkeypatch.setenv("EXECUTION_MODE", "auto")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    gemini_mock = MagicMock()
    monkeypatch.setattr(engine, "_generate_gemini", gemini_mock)

    script_auto = engine.generate(
        sample_id="s_auto",
        modality=Modality.IMAGE,
        vkos_decision=decision,
        objects=[det],
        tracks=[],
        ocr_texts=[],
        style="youtube_creator",
    )
    gemini_mock.assert_not_called()
    assert script_auto.generation_method == "deterministic_grounded_fallback"

    # EXECUTION_MODE=fallback bypasses both Qwen and Gemini
    monkeypatch.setenv("EXECUTION_MODE", "fallback")
    qwen_mock = MagicMock()
    monkeypatch.setattr(engine, "_generate_qwen", qwen_mock)
    script_fb = engine.generate(
        sample_id="s_fb",
        modality=Modality.IMAGE,
        vkos_decision=decision,
        objects=[det],
        tracks=[],
        ocr_texts=[],
        style="instagram_reel",
    )
    qwen_mock.assert_not_called()
    gemini_mock.assert_not_called()
    assert script_fb.provenance_trace.get("actual_model") == "deterministic_grounded_fallback"

    # EXECUTION_MODE=gemini invokes Gemini opt-in tier
    monkeypatch.setenv("EXECUTION_MODE", "gemini")
    gemini_ok = GeneratedScript(
        sample_id="s_gem",
        narration_script="[HOOK (0-3s)] [Visual Cue: Desk sweep] Check out this super clean desk workspace.",
        script_style="youtube_creator",
        word_count=15,
        generation_method="gemini_cloud_vlm",
        facts_referenced=[],
        provenance_trace={"actual_model": "gemini-2.5-flash", "execution_mode": "gemini"},
    )
    monkeypatch.setattr(engine, "_generate_gemini", MagicMock(return_value=gemini_ok))
    script_gem = engine.generate(
        sample_id="s_gem",
        modality=Modality.IMAGE,
        vkos_decision=decision,
        objects=[det],
        tracks=[],
        ocr_texts=[],
        style="youtube_creator",
    )
    assert script_gem.generation_method == "gemini_cloud_vlm"
    assert script_gem.provenance_trace.get("actual_model") == "gemini-2.5-flash"


def test_indoor_unknown_fallback_has_no_vehicle_bias():
    """Indoor UNKNOWN scripts must never emit 'road presence on this build' across any style."""
    generator = GroundedScriptFallback()
    indoor_objects = [
        Detection(detection_id="d1", box=BoundingBox(x1=0.1, y1=0.2, x2=0.7, y2=0.8), label="desk", confidence=0.82),
        Detection(detection_id="d2", box=BoundingBox(x1=0.2, y1=0.1, x2=0.5, y2=0.4), label="monitor", confidence=0.79),
        Detection(detection_id="d3", box=BoundingBox(x1=0.7, y1=0.3, x2=0.9, y2=0.7), label="lamp", confidence=0.74),
        Detection(detection_id="d4", box=BoundingBox(x1=0.0, y1=0.0, x2=1.0, y2=1.0), label="room", confidence=0.70),
    ]
    decision = VKOSDecision(decision=VKOSDecisionType.UNKNOWN, enrich_probability=0.0)

    for style in ("youtube_creator", "instagram_reel", "documentary_narration", "cinematic_overview"):
        script = generator.generate(
            sample_id=f"indoor_{style}",
            modality=Modality.IMAGE,
            vkos_decision=decision,
            objects=indoor_objects,
            tracks=[],
            ocr_texts=[],
            enrichment=None,
            style=style,
        )
        lower = script.narration_script.lower()
        assert "road presence on this build" not in lower
        assert "road presence" not in lower
        assert len(script.facts_referenced) == 0
        assert script.word_count >= 40


def test_palace_suppression_after_openclip_relabeling():
    """Low-confidence (< 0.55) palace/castle detections must be downgraded to house, including in _fallback_detect."""
    assert _suppress_spurious_architecture_label("palace", 0.54) == "house"
    assert _suppress_spurious_architecture_label("castle", 0.30) == "house"
    assert _suppress_spurious_architecture_label("monument", 0.45) == "building"
    assert _suppress_spurious_architecture_label("palace", 0.60) == "palace"

    det = ObjectDetector(force_cpu=True)
    fake_clip = MagicMock()
    fake_clip.classify_coarse_label.return_value = ("palace", 0.28)
    det._clip_verifier = fake_clip

    # Force blank-ish image that hits fallback center box (conf=0.85) + OpenCLIP relabeling to ("palace", 0.28)
    blank_img = Image.new("RGB", (200, 200), color=(120, 120, 120))
    with patch.object(det, "_standard_detector", None):
        # Ensure SSDLite returns nothing so center focal box runs through OpenCLIP relabeling
        mock_ssd = MagicMock(return_value=[{"boxes": [], "scores": MagicMock(any=lambda: False, __ge__=lambda s, o: MagicMock(any=lambda: False), __len__=lambda s: 0), "labels": []}])
        det._standard_detector = mock_ssd
        results = det._fallback_detect(blank_img)

    assert len(results) >= 1
    assert all(d.label != "palace" for d in results)
    assert any(d.label == "house" for d in results)


def test_portable_config_env_overrides_and_indoor_prompt(tmp_path, monkeypatch):
    """Verify portable env overrides in config.py and indoor terms in DEFAULT_CREATOR_PROMPT."""
    required_indoor = [
        "room", "desk", "chair", "sofa", "bed", "table", "monitor",
        "tv", "lamp", "kitchen", "bookshelf", "plant", "window", "keyboard", "speaker",
    ]
    prompt_terms = {t.strip().lower() for t in DEFAULT_CREATOR_PROMPT.split(".") if t.strip()}
    for term in required_indoor:
        assert term in prompt_terms, f"Missing indoor term '{term}' in DEFAULT_CREATOR_PROMPT"

    custom_qwen = tmp_path / "custom_qwen"
    custom_dino = tmp_path / "dino.pth"
    custom_vkos = tmp_path / "vkos.joblib"
    monkeypatch.setenv("SCRIPTIFY_QWEN_CACHE_DIR", str(custom_qwen))
    monkeypatch.setenv("SCRIPTIFY_GROUNDING_DINO_WEIGHTS", str(custom_dino))
    monkeypatch.setenv("SCRIPTIFY_VKOS_MODEL_PATH", str(custom_vkos))
    monkeypatch.setenv("EXECUTION_MODE", "fallback")
    monkeypatch.setenv("SCRIPTIFY_QWEN_4BIT", "false")

    assert settings.qwen_cache_dir == custom_qwen
    assert settings.paths.grounding_dino_weights_candidates()[0] == custom_dino
    assert settings.paths.vkos_model_candidates()[0] == custom_vkos
    assert resolve_execution_mode() == "fallback"
    assert resolve_qwen_4bit() is False


def test_clean_vlm_output_strips_incomplete_cues_and_sentences():
    """Post-processor must strip unclosed [Visual Cue: tags and clipped trailing sentences."""
    raw_cue = '[Visual Cue: Bird glides across blue sky] Watch those vivid feathers catch the sun.\n\n[Visual Cue: '
    assert _clean_vlm_output(raw_cue) == '[Visual Cue: Bird glides across blue sky] Watch those vivid feathers catch the sun.'

    raw_clipped = '[HOOK (0-3s)] Step into this sunlit workspace filled with warm tones. Notice how the lamp illuminates the wooden'
    assert _clean_vlm_output(raw_clipped) == '[HOOK (0-3s)] Step into this sunlit workspace filled with warm tones.'

    complete = '[HOOK (0-3s)] What a crisp indoor setup! Follow for more creative breakdowns!'
    assert _clean_vlm_output(complete) == complete

    # Must NEVER truncate across newlines if an earlier line has an unclosed bracket typo
    mid_typo = '[HOOK] Welcome to this workspace.\n[Visual Cue: Desk setup)\nNotice the warm lamp and wooden desk.\n\n[Visual Cue: '
    cleaned_mid = _clean_vlm_output(mid_typo)
    assert "Notice the warm lamp and wooden desk." in cleaned_mid
    assert not cleaned_mid.endswith("[Visual Cue:")


def test_qwen_prompt_forbids_nicknames_and_enforces_grounding():
    """Prompt must explicitly ban invented pet names/nicknames and unverified proper names."""
    engine = ScriptEngine(force_cpu=True)
    decision = VKOSDecision(decision=VKOSDecisionType.SKIP, enrich_probability=0.2)
    prompt = engine.build_prompt(
        modality=Modality.IMAGE,
        vkos_decision=decision,
        objects=[],
        ocr_texts=[],
        enrichment=None,
        style="instagram_reel",
    )
    assert "nicknames" in prompt.lower()
    assert "pet names" in prompt.lower()
    assert "unverified proper names" in prompt.lower()


def test_local_gpu_backend_serializes_concurrent_jobs(tmp_path, monkeypatch):
    """Module-level _GPU_EXECUTION_LOCK must serialize concurrent GPU pipeline runs."""
    import threading
    import time

    img_path = tmp_path / "lock_test.jpg"
    Image.new("RGB", (64, 64), color=(50, 60, 70)).save(img_path)

    active_count = 0
    max_concurrent = 0
    counter_lock = threading.Lock()

    class _FakeRunner:
        def __init__(self, force_cpu=False):
            pass

        def run(self, media_path, sample_id, options=None, progress_callback=None):
            nonlocal active_count, max_concurrent
            with counter_lock:
                active_count += 1
                max_concurrent = max(max_concurrent, active_count)
            time.sleep(0.15)
            with counter_lock:
                active_count -= 1
            raise RuntimeError("stop-early-after-lock-check")

    monkeypatch.setattr("scriptify.pipeline.runner.PipelineRunner", _FakeRunner)

    backend = LocalGPUBackend()
    assert isinstance(_GPU_EXECUTION_LOCK, type(threading.Lock()))

    t1 = threading.Thread(target=backend._run_gpu_pipeline, args=("job_lock_1", img_path, {}))
    t2 = threading.Thread(target=backend._run_gpu_pipeline, args=("job_lock_2", img_path, {}))
    t1.start()
    t2.start()
    t1.join(timeout=5)
    t2.join(timeout=5)

    assert max_concurrent == 1


def test_indoor_terms_stay_generic_and_studio_not_honda_dio():
    """Everyday indoor labels (including 'studio') must stay generic_category and never match 'dio' scooter."""
    from scriptify.candidates.generator import classify_candidate_type
    from scriptify.pipeline.runner import extract_enrichment_facts

    for term in ("studio", "workspace", "desk setup", "home office", "room", "desk", "chair", "monitor", "bookshelf", "potted plant"):
        assert classify_candidate_type(term) == "generic_category", f"Expected generic_category for {term}"

    # Verify 'Honda Dio' still classifies as vehicle_or_bike and gets scooter facts
    assert classify_candidate_type("Honda Dio scooter") == "vehicle_or_bike"

    # Verify 'studio' does NOT trigger Honda / Motor Scooter substring collision
    studio_facts = extract_enrichment_facts({}, "studio")
    assert all(f.value_label != "Honda" and f.value_label != "Motor Scooter" for f in studio_facts)


def test_block_non_latin_logits_processor_masks_cjk_only():
    """_BlockNonLatinLogitsProcessor must mask CJK/fullwidth tokens to -inf and preserve English logits."""
    import torch
    from scriptify.generation.engine import (
        _BlockNonLatinLogitsProcessor,
        collect_non_latin_token_ids,
    )

    class _MockTokenizer:
        def __init__(self):
            self._id_to_text = {
                0: "Hello",
                1: " workspace",
                2: "加班",      # U+4E00-U+9FFF CJK
                3: "，",        # U+FF00-U+FFEF fullwidth comma
                4: "。",        # U+3000-U+303F CJK punctuation
                5: "!",
            }

        def get_vocab(self):
            return {f"tok_{i}": i for i in self._id_to_text}

        def batch_decode(self, sequences, skip_special_tokens=False):
            return [self._id_to_text[seq[0]] for seq in sequences]

    tok = _MockTokenizer()
    banned = collect_non_latin_token_ids(tok)
    assert banned == [2, 3, 4]

    proc = _BlockNonLatinLogitsProcessor(banned)
    scores = torch.tensor([[1.5, 2.0, 9.0, 8.5, 7.0, 0.5]], dtype=torch.float32)
    input_ids = torch.tensor([[0]], dtype=torch.long)

    out = proc(input_ids, scores.clone())
    assert out[0, 0].item() == pytest.approx(1.5)
    assert out[0, 1].item() == pytest.approx(2.0)
    assert out[0, 5].item() == pytest.approx(0.5)
    assert out[0, 2].item() == float("-inf")
    assert out[0, 3].item() == float("-inf")
    assert out[0, 4].item() == float("-inf")


def test_candidate_generator_has_no_filename_shortcuts():
    """CandidateGenerator must rely 100% on visual + OCR evidence, never hardcoded filename shortcuts."""
    from scriptify.candidates.generator import CandidateGenerator

    gen = CandidateGenerator()
    groups = gen.generate_all_candidates(
        detections=[],
        tracks=[],
        all_ocr=[],
        image=None,
        verifier=None,
        media_name="spider-man_hulk_ferrari_ronaldo_macaw.jpg",
    )
    assert groups == []



