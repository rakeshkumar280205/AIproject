"""Unit tests for app.application.services.hallucination_detector."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.application.services.hallucination_detector import LLMHallucinationDetector
from app.domain.models.retrieval import RetrievalSource


def _make_source(text: str) -> RetrievalSource:
    return RetrievalSource(
        chunk_id="c1",
        document_id="d1",
        filename="doc.pdf",
        page_number=1,
        chunk_index=0,
        text=text,
        relevance_score=0.9,
        chunk_preview="...",
        highlight_words=(),
        metadata={},
    )


def test_hallucination_detector_grounded_answer():
    mock_llm = MagicMock()
    mock_resp = MagicMock()
    mock_resp.response = "1. The controller operates up to 70C\n2. Forced air cooling required"
    mock_llm.generate.return_value = mock_resp

    detector = LLMHallucinationDetector(llm_service=mock_llm)
    sources = (_make_source("The controller operates up to 70C with forced air cooling required."),)

    report = detector.detect("The controller operates up to 70C.", sources)

    assert report.risk_level in ("none", "low")
    assert report.grounded_ratio >= 0.5


def test_hallucination_detector_ungrounded_claims():
    mock_llm = MagicMock()
    mock_resp = MagicMock()
    mock_resp.response = "1. Quantum superposition is used in controller\n2. Powered by solar plasma energy"
    mock_llm.generate.return_value = mock_resp

    detector = LLMHallucinationDetector(llm_service=mock_llm)
    sources = (_make_source("Standard 24V power supply requirement."),)

    report = detector.detect("Fake sci-fi claims.", sources)

    assert report.risk_level == "high"
    assert len(report.ungrounded_claims) == 2


def test_hallucination_detector_empty_answer_or_sources():
    detector = LLMHallucinationDetector(llm_service=MagicMock())

    rep1 = detector.detect("  ", (_make_source("text"),))
    assert rep1.risk_level == "none"

    rep2 = detector.detect("Some answer", ())
    assert rep2.risk_level == "none"


def test_hallucination_detector_exception_fallback():
    mock_llm = MagicMock()
    mock_llm.generate.side_effect = RuntimeError("Claim extraction error")

    detector = LLMHallucinationDetector(llm_service=mock_llm)
    report = detector.detect("Some answer", (_make_source("text"),))

    # Should fallback gracefully without throwing
    assert report.risk_level == "none"
