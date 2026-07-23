"""Unit tests for app.application.services.multi_doc_synthesizer."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.application.services.multi_doc_synthesizer import MultiDocSynthesizer
from app.domain.models.retrieval import RetrievalSource


def _make_source(filename: str, doc_id: str) -> RetrievalSource:
    return RetrievalSource(
        chunk_id=f"c_{doc_id}",
        document_id=doc_id,
        filename=filename,
        page_number=1,
        chunk_index=0,
        text=f"Content from {filename}",
        relevance_score=0.9,
        chunk_preview="...",
        highlight_words=(),
        metadata={},
    )


def test_multi_doc_synthesizer_should_synthesize():
    synthesizer = MultiDocSynthesizer(llm_service=MagicMock(), min_docs_for_synthesis=2)

    single_doc_sources = (_make_source("doc1.pdf", "d1"), _make_source("doc1.pdf", "d1"))
    assert synthesizer.should_synthesize(single_doc_sources) is False

    multi_doc_sources = (_make_source("doc1.pdf", "d1"), _make_source("doc2.pdf", "d2"))
    assert synthesizer.should_synthesize(multi_doc_sources) is True


def test_multi_doc_synthesizer_synthesize():
    mock_llm = MagicMock()
    mock_resp = MagicMock()
    mock_resp.response = "Synthesized comparison answer between doc1 and doc2."
    mock_llm.generate.return_value = mock_resp

    synthesizer = MultiDocSynthesizer(llm_service=mock_llm)
    sources = (_make_source("doc1.pdf", "d1"), _make_source("doc2.pdf", "d2"))

    ans, is_multi = synthesizer.synthesize("Compare docs", sources)

    assert "Synthesized comparison" in ans
    assert is_multi is True
    mock_llm.generate.assert_called_once()


def test_multi_doc_synthesizer_exception_fallback():
    mock_llm = MagicMock()
    mock_llm.generate.side_effect = RuntimeError("Synthesis error")

    synthesizer = MultiDocSynthesizer(llm_service=mock_llm)
    sources = (_make_source("doc1.pdf", "d1"), _make_source("doc2.pdf", "d2"))

    ans, is_multi = synthesizer.synthesize("Compare docs", sources)

    assert ans == ""
    assert is_multi is False
