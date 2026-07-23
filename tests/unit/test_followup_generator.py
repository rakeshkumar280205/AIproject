"""Unit tests for app.application.services.followup_generator."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.application.services.followup_generator import LLMFollowupGenerator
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


def test_followup_generator_success():
    mock_llm = MagicMock()
    mock_resp = MagicMock()
    mock_resp.response = (
        "1. What is the minimum operating temperature?\n"
        "2. What cooling accessories are available?\n"
        "3. How to configure forced air cooling?"
    )
    mock_llm.generate.return_value = mock_resp

    generator = LLMFollowupGenerator(llm_service=mock_llm)
    sources = (_make_source("Operating temp: -20C to 70C."),)

    questions = generator.generate("What is max temp?", "Max temp is 70C [1].", sources)

    assert len(questions) == 3
    assert "minimum operating temperature" in questions[0]
    assert "cooling accessories" in questions[1]


def test_followup_generator_empty_answer():
    generator = LLMFollowupGenerator(llm_service=MagicMock())
    assert generator.generate("q", "  ", ()) == ()


def test_followup_generator_llm_exception_fallback():
    mock_llm = MagicMock()
    mock_llm.generate.side_effect = RuntimeError("Followup LLM error")

    generator = LLMFollowupGenerator(llm_service=mock_llm)
    questions = generator.generate("q", "ans", (_make_source("text"),))

    assert questions == ()
