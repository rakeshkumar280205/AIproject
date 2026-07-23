"""Unit tests for Phase 2 Hybrid Retrieval enhancements."""

from __future__ import annotations

from unittest.mock import MagicMock
import pytest

from app.application.services.reranker import BypassReranker, LocalReranker, create_reranker
from app.application.services.retrieval_service import (
    VectorRetrievalService,
    reciprocal_rank_fusion,
)
from app.domain.models.vector_store import VectorMatch
from app.infrastructure.config import Settings


def test_rrf_weighted_scoring():
    """Verify weighted RRF scores BM25 vs Vector candidates properly."""
    bm25 = [VectorMatch(id="d1", score=0.9, text="t1", metadata={})]
    vector = [VectorMatch(id="d2", score=0.9, text="t2", metadata={})]

    # Vector weight 2.0 vs BM25 weight 1.0 -> d2 must rank first
    fused = reciprocal_rank_fusion(bm25, vector, k=60, bm25_weight=1.0, vector_weight=2.0)
    assert fused[0].id == "d2"
    assert fused[1].id == "d1"


def test_retrieval_bm25_only_mode(test_settings: Settings, mock_embedding_model):
    """Test retrieval when vector search is disabled."""
    test_settings.enable_bm25_retrieval = True
    test_settings.enable_vector_retrieval = False

    mock_store = MagicMock()
    mock_store.get_all.return_value = [
        VectorMatch(id="c1", score=0.0, text="BM25 test chunk", metadata={"filename": "doc.pdf"}),
    ]

    service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=mock_store,
        settings=test_settings,
    )

    resp = service.retrieve("BM25 test")
    assert len(resp.sources) == 1
    assert resp.sources[0].chunk_id == "c1"
    mock_store.search.assert_not_called()


def test_retrieval_vector_only_mode(test_settings: Settings, mock_embedding_model):
    """Test retrieval when BM25 search is disabled."""
    test_settings.enable_bm25_retrieval = False
    test_settings.enable_vector_retrieval = True

    mock_store = MagicMock()
    mock_store.search.return_value = [
        VectorMatch(id="c2", score=0.9, text="Vector test chunk", metadata={"filename": "doc.pdf"}),
    ]

    service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=mock_store,
        settings=test_settings,
    )

    resp = service.retrieve("Vector test")
    assert len(resp.sources) == 1
    assert resp.sources[0].chunk_id == "c2"
    mock_store.get_all.assert_not_called()


def test_reranker_enable_disable_flag(test_settings: Settings):
    """Verify enable_reranker flag toggles BypassReranker vs LocalReranker."""
    test_settings.enable_reranker = False
    reranker_disabled = create_reranker(test_settings)
    assert isinstance(reranker_disabled, BypassReranker)

    test_settings.enable_reranker = True
    test_settings.reranker_type = "local"
    reranker_enabled = create_reranker(test_settings)
    assert isinstance(reranker_enabled, LocalReranker)


def test_matches_filter_multi_fields():
    """Verify _matches_filter handles page_range, document, department, date, version."""
    meta = {
        "filename": "MaxDNA_Manual.pdf",
        "page_number": "5",
        "department": "Engineering",
        "version": "2.1",
        "date": "2026-01-15",
    }

    # Range match (5 is within 1-10)
    assert VectorRetrievalService._matches_filter(meta, {"page_range": "1-10"}) is True
    # Range mismatch
    assert VectorRetrievalService._matches_filter(meta, {"page_range": "10-20"}) is False
    # Multi-field match
    assert VectorRetrievalService._matches_filter(meta, {"document": "MaxDNA", "department": "Engineering"}) is True
    # Mismatch
    assert VectorRetrievalService._matches_filter(meta, {"department": "HR"}) is False
