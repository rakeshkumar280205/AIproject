"""Unit tests for app.application.services.prompt_builder."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.services.prompt_builder import NO_ANSWER_RESPONSE, Qwen3PromptBuilder
from app.domain.models.prompt import PromptBundle
from app.domain.models.retrieval import RetrievalResponse, RetrievalSource


def test_qwen3_prompt_builder_basic():
    builder = Qwen3PromptBuilder(model_name="qwen3-test")
    sources = (
        RetrievalSource(
            chunk_id="c1",
            document_id="d1",
            filename="doc1.pdf",
            page_number=2,
            chunk_index=0,
            text="First sentence about python RAG.",
            relevance_score=0.95,
            chunk_preview="First sentence...",
            highlight_words=("python", "rag"),
            metadata={"filename": "doc1.pdf"},
        ),
    )
    retrieval = RetrievalResponse(
        question="What is python RAG?",
        top_k=3,
        created_at=datetime.now(tz=UTC),
        sources=sources,
        metadata_filter={"filename": "doc1.pdf"},
    )

    bundle = builder.build(retrieval)

    assert isinstance(bundle, PromptBundle)
    assert bundle.model == "qwen3-test"
    assert bundle.question == "What is python RAG?"
    assert bundle.sources_count == 1
    assert bundle.metadata_filter == {"filename": "doc1.pdf"}
    assert NO_ANSWER_RESPONSE in bundle.system_prompt
    assert "[1] File: doc1.pdf | Page: 2" in bundle.user_prompt
    assert "First sentence about python RAG." in bundle.user_prompt


def test_qwen3_prompt_builder_empty_sources():
    builder = Qwen3PromptBuilder()
    retrieval = RetrievalResponse(
        question="Unknown question?",
        top_k=3,
        created_at=datetime.now(tz=UTC),
        sources=(),
        metadata_filter={},
    )
    bundle = builder.build(retrieval)
    assert "No relevant context was retrieved." in bundle.user_prompt


def test_qwen3_prompt_builder_truncation():
    builder = Qwen3PromptBuilder()
    long_text = "Word " * 150  # ~750 chars per chunk
    sources = tuple(
        RetrievalSource(
            chunk_id=f"c{i}",
            document_id=f"d{i}",
            filename=f"long_{i}.pdf",
            page_number=i,
            chunk_index=0,
            text=long_text,
            relevance_score=0.9 - (i * 0.01),
            chunk_preview="Long text...",
            highlight_words=(),
            metadata={},
        )
        for i in range(1, 9)
    )
    retrieval = RetrievalResponse(
        question="Long prompt?",
        top_k=8,
        created_at=datetime.now(tz=UTC),
        sources=sources,
        metadata_filter={},
    )
    bundle = builder.build(retrieval)
    assert "[Context Truncated]" in bundle.user_prompt


def test_qwen3_prompt_builder_type_error():
    builder = Qwen3PromptBuilder()
    with pytest.raises(TypeError) as exc:
        builder.build("not a retrieval response")  # type: ignore
    assert "retrieval must be a RetrievalResponse instance" in str(exc.value)
