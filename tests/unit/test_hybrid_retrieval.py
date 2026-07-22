"""Unit tests for Hybrid RAG Retrieval (BM25, RRF, and Cross-Encoder Reranking)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.application.services.reranker import LocalReranker, OllamaReranker, create_reranker
from app.application.services.retrieval_service import (
    BM25Retriever,
    VectorRetrievalService,
    reciprocal_rank_fusion,
    tokenize,
)
from app.domain.models.vector_store import VectorMatch
from app.infrastructure.config import Settings


def test_tokenize():
    """Verify alphanumeric split tokenization helper."""
    assert tokenize("Python is great, isn't it?!") == ["python", "is", "great", "isn", "t", "it"]
    assert tokenize("   ") == []


def test_bm25_retriever():
    """Verify BM25 ranking mechanics and correct score-based ordering."""
    corpus = [
        VectorMatch(id="doc1", score=0.0, text="Deep learning and neural networks.", metadata={}),
        VectorMatch(id="doc2", score=0.0, text="BM25 search keyword matching algorithms.", metadata={}),
        VectorMatch(id="doc3", score=0.0, text="FastAPI backend enterprise development.", metadata={}),
    ]

    retriever = BM25Retriever(corpus)
    # Search for "FastAPI" -> doc3 should rank 1st
    res_1 = retriever.search("FastAPI", top_k=2)
    assert len(res_1) >= 1
    assert res_1[0].id == "doc3"
    assert res_1[0].score > 0.0

    # Search for "learning search" -> doc1 and doc2 should have positive scores, doc3 zero
    res_2 = retriever.search("learning search", top_k=3)
    assert len(res_2) == 3
    doc_ids = [r.id for r in res_2]
    assert "doc1" in doc_ids
    assert "doc2" in doc_ids
    # doc3 has score 0.0 because there are no matching words
    assert res_2[-1].id == "doc3"
    assert res_2[-1].score == 0.0


def test_rrf_blending():
    """Verify Reciprocal Rank Fusion blended rank scoring."""
    bm25 = [
        VectorMatch(id="d1", score=0.9, text="t1", metadata={}),
        VectorMatch(id="d2", score=0.8, text="t2", metadata={}),
    ]
    vector = [
        VectorMatch(id="d2", score=0.95, text="t2", metadata={}),
        VectorMatch(id="d3", score=0.75, text="t3", metadata={}),
    ]

    fused = reciprocal_rank_fusion(bm25, vector, k=60)
    # d2 is at rank 2 in bm25 (1/62) and rank 1 in vector (1/61) -> highest sum
    # d1 is at rank 1 in bm25 (1/61) and not in vector -> second
    # d3 is at rank 2 in vector (1/62) and not in bm25 -> third
    assert len(fused) == 3
    assert fused[0].id == "d2"
    assert fused[1].id == "d1"
    assert fused[2].id == "d3"


def test_local_reranker():
    """Verify LocalReranker calculates overlap ratio and proximity span bonuses."""
    query = "python programming algorithms"
    documents = [
        VectorMatch(id="d1", score=0.5, text="unrelated topic here", metadata={}),
        VectorMatch(id="d2", score=0.3, text="This chunk mentions python programming algorithms together in sequence.", metadata={}),
        VectorMatch(id="d3", score=0.8, text="Only python here.", metadata={}),
    ]

    reranker = LocalReranker()
    reranked = reranker.rerank(query, documents)

    assert len(reranked) == 3
    # d2 contains all 3 words and has them close together -> must rank 1st despite lower original score
    assert reranked[0].id == "d2"
    # d3 contains 1 word -> second
    assert reranked[1].id == "d3"


def test_ollama_reranker():
    """Verify OllamaReranker LLM request formatting and fallback score parsing."""
    mock_llm = MagicMock()
    mock_response = MagicMock()
    mock_response.response = "Relevance is 0.85"
    mock_llm.generate.return_value = mock_response

    reranker = OllamaReranker(llm_service=mock_llm)
    matches = [VectorMatch(id="d1", score=0.4, text="Sample text", metadata={})]

    res = reranker.rerank("Query", matches)
    assert len(res) == 1
    assert res[0].id == "d1"
    assert res[0].score == 0.85

    # Test Exception fallback
    mock_llm.generate.side_effect = RuntimeError("Ollama Timeout")
    res_err = reranker.rerank("Query", matches)
    assert len(res_err) == 1
    assert res_err[0].score == 0.5  # Fallback score


def test_create_reranker_factory(test_settings: Settings):
    """Verify factory creation of reranker instances."""
    test_settings.reranker_type = "none"
    assert "BypassReranker" in type(create_reranker(test_settings)).__name__

    test_settings.reranker_type = "local"
    assert isinstance(create_reranker(test_settings), LocalReranker)


def test_hybrid_retrieval_service(test_settings: Settings, mock_embedding_model):
    """Test full Hybrid VectorRetrievalService pipeline with BM25, RRF, and LocalReranker."""
    test_settings.reranker_type = "local"
    test_settings.top_k_retrieval = 2

    mock_store = MagicMock()
    # Mock get_all to return corpus candidates
    mock_store.get_all.return_value = [
        VectorMatch(id="c1", score=0.0, text="FastAPI backend", metadata={"filename": "doc.pdf", "page_number": "1"}),
        VectorMatch(id="c2", score=0.0, text="BM25 retrieval", metadata={"filename": "doc.pdf", "page_number": "2"}),
        VectorMatch(id="c3", score=0.0, text="unrelated content", metadata={"filename": "doc.pdf", "page_number": "3"}),
    ]
    # Mock search to return vector matches
    mock_store.search.return_value = [
        VectorMatch(id="c2", score=0.75, text="BM25 retrieval", metadata={"filename": "doc.pdf", "page_number": "2"}),
        VectorMatch(id="c1", score=0.60, text="FastAPI backend", metadata={"filename": "doc.pdf", "page_number": "1"}),
    ]

    service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=mock_store,
        settings=test_settings,
    )

    response = service.retrieve(
        question="Tell me about BM25 retrieval",
        metadata_filter={"filename": "doc.pdf"},
    )

    assert response.question == "Tell me about BM25 retrieval"
    assert response.top_k == 2
    assert len(response.sources) == 2
    # c2 matches "BM25 retrieval" -> must be ranked first
    assert response.sources[0].chunk_id == "c2"
    assert response.sources[1].chunk_id == "c1"
