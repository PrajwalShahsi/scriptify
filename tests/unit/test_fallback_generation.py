"""
Unit tests for deterministic grounded script generation.
"""

from scriptify.generation.fallback import GroundedScriptFallback
from scriptify.models.schemas import (
    BoundingBox,
    Detection,
    EnrichmentFact,
    EnrichmentResult,
    Modality,
    VKOSDecision,
    VKOSDecisionType,
)


def test_generation_enrich_branch():
    generator = GroundedScriptFallback()
    box = BoundingBox(x1=0.1, y1=0.1, x2=0.5, y2=0.5)
    det = Detection(detection_id="d1", box=box, label="steam locomotive", confidence=0.90)

    decision = VKOSDecision(decision=VKOSDecisionType.ENRICH, enrich_probability=0.82)
    enrichment = EnrichmentResult(
        status="ENRICHED",
        qid="Q123",
        entity_label="Flying Scotsman",
        summary="Express passenger train service in the UK",
        facts=[
            EnrichmentFact(property_label="Manufacturer", value_label="Doncaster Works"),
        ],
    )

    script = generator.generate(
        sample_id="test_sample_01",
        modality=Modality.IMAGE,
        vkos_decision=decision,
        objects=[det],
        tracks=[],
        ocr_texts=["LNER 4472"],
        enrichment=enrichment,
    )

    assert "Flying Scotsman" in script.narration_script
    assert "Manufacturer: Doncaster Works" in script.facts_referenced
    assert script.word_count > 15
    assert script.generation_method == "deterministic_grounded_fallback"


def test_generation_skip_branch():
    generator = GroundedScriptFallback()
    box = BoundingBox(x1=0.2, y1=0.2, x2=0.6, y2=0.6)
    det = Detection(detection_id="d2", box=box, label="racing car", confidence=0.85)

    decision = VKOSDecision(decision=VKOSDecisionType.SKIP, enrich_probability=0.25)

    script = generator.generate(
        sample_id="test_sample_02",
        modality=Modality.IMAGE,
        vkos_decision=decision,
        objects=[det],
        tracks=[],
        ocr_texts=[],
        enrichment=None,
    )

    # In SKIP mode, external facts are intentionally suppressed; focus is observational
    assert len(script.facts_referenced) == 0
    assert "racing car" in script.narration_script
    assert "observational" in script.narration_script.lower()


def test_generation_superhero_clash_multi_entity():
    """Verify superhero clash multi-entity script generation weaves both characters seamlessly."""
    generator = GroundedScriptFallback()
    det1 = Detection(
        detection_id="d1",
        box=BoundingBox(x1=0.1, y1=0.1, x2=0.5, y2=0.9),
        label="person",
        confidence=0.92,
    )
    det2 = Detection(
        detection_id="d2",
        box=BoundingBox(x1=0.5, y1=0.1, x2=0.9, y2=0.9),
        label="person",
        confidence=0.88,
    )

    decision = VKOSDecision(decision=VKOSDecisionType.ENRICH, enrich_probability=0.89)
    enrichment = EnrichmentResult(
        status="ENRICHED",
        qid="Q79037",
        entity_label="Spider-Man",
        summary="comic book superhero in Marvel Comics (Scene also features verified presence of The Hulk).",
        facts=[
            EnrichmentFact(property_label="Fictional Universe", value_label="Marvel Universe"),
            EnrichmentFact(property_label="Alter Ego / Real Name", value_label="Peter Parker"),
            EnrichmentFact(property_label="Superpowers", value_label="Superhuman agility, wall-crawling, and precognitive spider-sense"),
            EnrichmentFact(property_label="The Hulk - Alter Ego / Real Name", value_label="Dr. Bruce Banner"),
            EnrichmentFact(property_label="The Hulk - Superpowers", value_label="Superhuman strength, invulnerability, and rage-fueled power"),
        ],
    )

    script = generator.generate(
        sample_id="test_superhero_clash",
        modality=Modality.VIDEO,
        vkos_decision=decision,
        objects=[det1, det2],
        tracks=[],
        ocr_texts=[],
        enrichment=enrichment,
    )

    assert "Spider-Man" in script.narration_script
    assert "The Hulk" in script.narration_script
    assert "Peter Parker" in script.narration_script
    assert "Dr. Bruce Banner" in script.narration_script
    assert "Fictional Universe: Marvel Universe" in script.facts_referenced
    assert "The Hulk - Alter Ego / Real Name: Dr. Bruce Banner" in script.facts_referenced
    # Asserts that raw labels "person, person" are NOT repeated in the narration
    assert "person, person" not in script.narration_script
    assert script.word_count > 40


def test_generation_sports_icon_ronaldo():
    """Verify sports legend script generation captures creator hook and grounded career facts."""
    generator = GroundedScriptFallback()
    det = Detection(
        detection_id="d1",
        box=BoundingBox(x1=0.05, y1=0.05, x2=0.95, y2=0.95),
        label="person",
        confidence=0.97,
    )

    decision = VKOSDecision(decision=VKOSDecisionType.ENRICH, enrich_probability=0.85)
    enrichment = EnrichmentResult(
        status="ENRICHED",
        qid="Q11571",
        entity_label="Cristiano Ronaldo",
        summary="Portuguese professional footballer",
        facts=[
            EnrichmentFact(property_label="Nationality", value_label="Portugal"),
            EnrichmentFact(property_label="Notable Teams", value_label="Al Nassr, Real Madrid, Manchester United"),
            EnrichmentFact(property_label="Honours & Awards", value_label="Ballon d'Or (5-time recipient)"),
        ],
    )

    script = generator.generate(
        sample_id="test_ronaldo",
        modality=Modality.IMAGE,
        vkos_decision=decision,
        objects=[det],
        tracks=[],
        ocr_texts=[],
        enrichment=enrichment,
    )

    assert "Cristiano Ronaldo" in script.narration_script
    assert "Portugal" in script.narration_script
    assert "Real Madrid" in script.narration_script
    assert "titan of world sports" in script.narration_script
    assert len(script.facts_referenced) == 3
