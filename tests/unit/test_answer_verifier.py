"""Unit tests for app.application.services.answer_verifier."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.application.services.answer_verifier import LLMAnswerVerifier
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


def test_answer_verifier_faithful():
    mock_llm = MagicMock()
    mock_resp = MagicMock()
    mock_resp.response = '{"score": 0.95, "is_faithful": true, "issues": []}'
    mock_llm.generate.return_value = mock_resp

    verifier = LLMAnswerVerifier(llm_service=mock_llm)
    sources = (_make_source("Python runs on Windows."),)

    result = verifier.verify("OS support?", "Python runs on Windows [1].", sources)

    assert result.score == 0.95
    assert result.is_faithful is True
    assert len(result.issues) == 0


def test_answer_verifier_unfaithful():
    mock_llm = MagicMock()
    mock_resp = MagicMock()
    mock_resp.response = '{"score": 0.20, "is_faithful": false, "issues": ["Claim not in context"]}'
    mock_llm.generate.return_value = mock_resp

    verifier = LLMAnswerVerifier(llm_service=mock_llm)
    sources = (_make_source("Python runs on Windows."),)

    result = verifier.verify("OS support?", "Python runs on Quantum computers [1].", sources)

    assert result.score == 0.20
    assert result.is_faithful is False
    assert "Claim not in context" in result.issues


def test_answer_verifier_empty_answer_or_sources():
    verifier = LLMAnswerVerifier(llm_service=MagicMock())

    res1 = verifier.verify("q", "   ", (_make_source("text"),))
    assert res1.score == 0.5

    res2 = verifier.verify("q", "answer", ())
    assert res2.score == 0.5


def test_answer_verifier_exception_fallback():
    mock_llm = MagicMock()
    mock_llm.generate.side_effect = RuntimeError("Verification LLM error")

    verifier = LLMAnswerVerifier(llm_service=mock_llm)
    result = verifier.verify("q", "answer", (_make_source("text"),))

    # Should fallback gracefully to neutral verification
    assert result.score == 0.5
    assert result.is_faithful is True
