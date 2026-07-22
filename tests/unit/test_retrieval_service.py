"""Unit tests for app.application.services.retrieval_service."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.application.services.retrieval_service import VectorRetrievalService
from app.domain.models.vector_store import VectorMatch
from app.infrastructure.config import Settings


def test_vector_retrieval_service_retrieve(test_settings: Settings, mock_embedding_model):
    mock_store = MagicMock()
    mock_store.search.return_value = [
        VectorMatch(
            id="chunk-1",
            score=0.88,
            text="Python is a programming language used for RAG pipelines.",
            metadata={
                "document_id": "1",
                "filename": "python_guide.pdf",
                "page_number": "3",
                "chunk_index": "0",
            },
        )
    ]

    service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=mock_store,
        settings=test_settings,
    )

    response = service.retrieve(
        question="Tell me about python language",
        top_k=2,
        metadata_filter={"filename": "python_guide.pdf"},
    )

    assert response.question == "Tell me about python language"
    assert response.top_k == 2
    assert len(response.sources) == 1

    source = response.sources[0]
    assert source.chunk_id == "chunk-1"
    assert source.document_id == "1"
    assert source.filename == "python_guide.pdf"
    assert source.page_number == 3
    assert source.chunk_index == 0
    assert source.relevance_score > 0.0
    assert "python" in source.highlight_words
    assert source.chunk_preview.startswith("Python is a programming language")


def test_vector_retrieval_service_top_k_fallback(test_settings: Settings, mock_embedding_model):
    mock_store = MagicMock()
    mock_store.search.return_value = []

    service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=mock_store,
        settings=test_settings,
    )

    response = service.retrieve(question="Fallback top_k query")
    assert response.top_k == test_settings.top_k_retrieval
    mock_store.search.assert_called_once_with(
        query_embedding=[0.1] * mock_embedding_model.dimension,
        top_k=20,
        metadata_filter=None,
        collection="Engineering",
    )


def test_vector_retrieval_service_filter_normalization(test_settings: Settings, mock_embedding_model):
    mock_store = MagicMock()
    mock_store.search.return_value = []

    service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=mock_store,
        settings=test_settings,
    )

    service.retrieve(
        question="Query with filters",
        metadata_filter={" filename ": " doc.pdf ", "empty": "  "},
    )

    mock_store.search.assert_called_once_with(
        query_embedding=[0.1] * mock_embedding_model.dimension,
        top_k=20,
        metadata_filter={"filename": "doc.pdf"},
        collection="Engineering",
    )


def test_vector_retrieval_service_validation(test_settings: Settings, mock_embedding_model):
    mock_store = MagicMock()
    service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=mock_store,
        settings=test_settings,
    )

    with pytest.raises(TypeError):
        service.retrieve(123)  # type: ignore

    with pytest.raises(ValueError):
        service.retrieve("   ")


def test_vector_retrieval_service_exception(test_settings: Settings, mock_embedding_model):
    mock_store = MagicMock()
    mock_store.search.side_effect = RuntimeError("Vector DB offline")

    service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=mock_store,
        settings=test_settings,
    )

    with pytest.raises(RuntimeError) as exc:
        service.retrieve("Test question")
    assert "Vector DB offline" in str(exc.value)
