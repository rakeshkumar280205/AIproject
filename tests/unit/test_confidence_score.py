"""Unit tests for RAG confidence score calculation using ConfidenceExplainer."""

from __future__ import annotations

from app.application.services.confidence_explainer import ConfidenceExplainer
from app.application.services.prompt_builder import NO_ANSWER_RESPONSE
from app.domain.models.rag import HallucinationReport, VerificationResult
from app.domain.models.retrieval import RetrievalSource


def _make_source(score: float, idx: int = 1) -> RetrievalSource:
    return RetrievalSource(
        chunk_id=f"c{idx}",
        document_id="d1",
        filename="test.pdf",
        page_number=1,
        chunk_index=idx - 1,
        text="Sample text content for retrieval testing.",
        relevance_score=score,
        chunk_preview="Sample...",
        highlight_words=(),
        metadata={},
    )


def test_confidence_explainer_empty_sources():
    explainer = ConfidenceExplainer()
    score, breakdown = explainer.explain(
        sources=(),
        answer="Some answer [1].",
        target_top_k=3,
    )
    assert score == 0.0
    assert breakdown.label == "Very Low"
    assert breakdown.explanation == "No sources retrieved or empty answer."


def test_confidence_explainer_empty_answer():
    explainer = ConfidenceExplainer()
    sources = (_make_source(0.9),)
    score, breakdown = explainer.explain(
        sources=sources,
        answer="   ",
        target_top_k=3,
    )
    assert score == 0.0
    assert breakdown.label == "Very Low"


def test_confidence_explainer_with_citations():
    explainer = ConfidenceExplainer()
    # top=0.9, avg=0.8, coverage=2/3 (~0.6667), grounded=1.0
    # raw = (0.35 * 0.9) + (0.25 * 0.8) + (0.15 * 0.6667) + (0.15 * 1.0) = 0.315 + 0.2 + 0.1 + 0.15 = 0.765
    sources = (_make_source(0.9, 1), _make_source(0.7, 2))
    score, breakdown = explainer.explain(
        sources=sources,
        answer="The python RAG system operates offline [1].",
        target_top_k=3,
    )
    assert 0.75 <= score <= 0.78
    assert breakdown.label in ("High", "Very High")
    assert breakdown.top_source_relevance == 0.9
    assert breakdown.answer_groundedness == 1.0


def test_confidence_explainer_without_citations():
    explainer = ConfidenceExplainer()
    # Same as above but groundedness = 0.8 instead of 1.0
    sources = (_make_source(0.9, 1), _make_source(0.7, 2))
    score, breakdown = explainer.explain(
        sources=sources,
        answer="The python RAG system operates offline without inline citation markers.",
        target_top_k=3,
    )
    assert 0.73 <= score <= 0.75
    assert breakdown.answer_groundedness == 0.8


def test_confidence_explainer_with_verification_and_hallucination():
    explainer = ConfidenceExplainer()
    sources = (_make_source(0.9, 1), _make_source(0.8, 2), _make_source(0.7, 3))
    verif = VerificationResult(score=0.9, is_faithful=True, issues=())
    halluc = HallucinationReport(risk_level="none", grounded_ratio=1.0, ungrounded_claims=(), grounded_claims=())

    score, breakdown = explainer.explain(
        sources=sources,
        answer="Answer with citation [1].",
        target_top_k=3,
        verification=verif,
        hallucination_report=halluc,
    )

    assert score > 0.8
    assert breakdown.verification_adjustment > 0
    assert breakdown.hallucination_penalty == 0.0


def test_confidence_explainer_hallucination_penalty():
    explainer = ConfidenceExplainer()
    sources = (_make_source(0.9, 1),)
    halluc_high = HallucinationReport(risk_level="high", grounded_ratio=0.2, ungrounded_claims=("claim",), grounded_claims=())

    score, breakdown = explainer.explain(
        sources=sources,
        answer="Suspicious claim [1].",
        target_top_k=1,
        hallucination_report=halluc_high,
    )

    assert breakdown.hallucination_penalty == 0.18


def test_confidence_explainer_clamping():
    explainer = ConfidenceExplainer()
    # High scores clamped to 1.0 max per source
    sources = (_make_source(1.5, 1), _make_source(2.0, 2))
    score, _ = explainer.explain(
        sources=sources,
        answer="Perfect answer [1].",
        target_top_k=2,
    )
    assert score == 0.90
