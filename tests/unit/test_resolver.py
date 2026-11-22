"""
Unit tests for transparent entity resolver and 5-way scoring.
"""

import pytest
from scriptify.models.schemas import KnowledgeCandidate, OCREvidence, ResolutionStatus
from scriptify.resolution.resolver import EntityResolver


def test_resolver_exact_match():
    resolver = EntityResolver()
    candidates = [
        KnowledgeCandidate(
            qid="Q11435",
            label="Apollo 11",
            description="first crewed mission to land on the Moon",
            aliases=["Apollo-11"],
        ),
        KnowledgeCandidate(
            qid="Q2013",
            label="Apollo",
            description="Greek god of music and poetry",
            aliases=[],
        ),
    ]
    ocr_evidence = [
        OCREvidence(text="Apollo 11", confidence=0.95),
    ]

    res = resolver.resolve(
        candidate_name="Apollo 11",
        object_label="spacecraft",
        knowledge_candidates=candidates,
        ocr_evidence=ocr_evidence,
    )

    assert res.status == ResolutionStatus.RESOLVED_CANDIDATE
    assert res.selected_candidate is not None
    assert res.selected_candidate.qid == "Q11435"
    assert res.resolution_score_best > 0.40
    assert res.resolution_margin is not None
    assert res.resolution_margin > 0.10


def test_resolver_empty_candidates():
    resolver = EntityResolver()
    res = resolver.resolve(
        candidate_name="Unknown Object",
        object_label="object",
        knowledge_candidates=[],
    )
    assert res.status == ResolutionStatus.KNOWLEDGE_NOT_FOUND
    assert res.selected_candidate is None


def test_resolver_retrieval_error():
    resolver = EntityResolver()
    res = resolver.resolve(
        candidate_name="Something",
        object_label="car",
        knowledge_candidates=[],
        retrieval_error="Wikidata API Connection Timeout",
    )
    assert res.status == ResolutionStatus.RETRIEVAL_ERROR
    assert res.selected_candidate is None
