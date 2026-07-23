"""Application service for hybrid BM25 and vector embedding retrieval with Cross-Encoder reranking."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import perf_counter
from typing import Any, Protocol, Sequence

from app.application.services.reranker import create_reranker
from app.core.logging import get_logger
from app.core.metrics import (
    EMBEDDING_ERRORS_TOTAL,
    RAG_BM25_LATENCY_SECONDS,
    RAG_RERANK_LATENCY_SECONDS,
    RAG_RETRIEVAL_LATENCY_SECONDS,
    RAG_RRF_LATENCY_SECONDS,
    RAG_VECTOR_LATENCY_SECONDS,
    RETRIEVAL_ERRORS_TOTAL,
)
from app.domain.models.retrieval import RetrievalResponse, RetrievalSource
from app.domain.models.vector_store import VectorMatch
from app.domain.services.retrieval_service import RetrievalService as RetrievalServiceProtocol
from app.infrastructure.config import Settings
from app.infrastructure.vectorstores.vector_store import VectorStore


class QueryEmbeddingModel(Protocol):
    """Minimal embedding interface for retrieval."""

    def get_text_embedding(self, text: str) -> list[float]:
        """Return a single embedding vector for a query string."""


def tokenize(text: str) -> list[str]:
    """Basic alphanumeric tokenization for BM25 term matching."""
    return [w for w in re.split(r"\W+", text.lower()) if w]


class BM25Retriever:
    """Pure Python implementation of BM25 (Best Matching 25) scoring.

    Dynamically indices document collections matching metadata filters.
    """

    def __init__(self, corpus: Sequence[VectorMatch], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.corpus = corpus
        self.doc_count = len(corpus)

        self.doc_tokens = [tokenize(doc.text) for doc in corpus]
        self.doc_lens = [len(tokens) for tokens in self.doc_tokens]
        self.avg_doc_len = sum(self.doc_lens) / max(1, self.doc_count)

        self.doc_tfs: list[dict[str, int]] = []
        self.df: dict[str, int] = {}
        for tokens in self.doc_tokens:
            tf: dict[str, int] = {}
            for t in tokens:
                tf[t] = tf.get(t, 0) + 1
            self.doc_tfs.append(tf)
            for t in tf.keys():
                self.df[t] = self.df.get(t, 0) + 1

        self.idf: dict[str, float] = {}
        for term, freq in self.df.items():
            # BM25 IDF formula with smoothing to prevent negative values
            self.idf[term] = math.log((self.doc_count - freq + 0.5) / (freq + 0.5) + 1.0)

    def search(self, query: str, top_k: int = 20) -> list[VectorMatch]:
        """Rank corpus documents against a query using BM25."""
        query_tokens = tokenize(query)
        if not query_tokens or not self.corpus:
            return list(self.corpus[:top_k])

        scores = []
        for idx, doc in enumerate(self.corpus):
            score = 0.0
            tf = self.doc_tfs[idx]
            doc_len = self.doc_lens[idx]

            for term in query_tokens:
                if term in tf:
                    term_tf = tf[term]
                    idf_val = self.idf.get(term, 0.0)
                    numerator = term_tf * (self.k1 + 1.0)
                    denominator = term_tf + self.k1 * (1.0 - self.b + self.b * (doc_len / self.avg_doc_len))
                    score += idf_val * (numerator / denominator)
            scores.append((score, doc))

        # Sort by BM25 score descending
        scores.sort(key=lambda x: x[0], reverse=True)

        results = []
        for score, doc in scores[:top_k]:
            # Normalize BM25 score to 0.0-1.0 range for safety
            norm_score = 1.0 - (1.0 / (1.0 + score)) if score >= 0 else 0.0
            results.append(
                VectorMatch(
                    id=doc.id,
                    score=float(round(norm_score, 4)),
                    text=doc.text,
                    metadata=doc.metadata,
                )
            )
        return results


def reciprocal_rank_fusion(
    bm25_results: Sequence[VectorMatch],
    embedding_results: Sequence[VectorMatch],
    k: int = 60,
    bm25_weight: float = 1.0,
    vector_weight: float = 1.0,
) -> list[VectorMatch]:
    """Combines rankings from BM25 and vector search using weighted Reciprocal Rank Fusion (RRF)."""
    rrf_scores: dict[str, float] = {}
    doc_map: dict[str, VectorMatch] = {}

    def process_list(results: Sequence[VectorMatch], weight: float) -> None:
        if weight <= 0.0:
            return
        for rank, match in enumerate(results, start=1):
            doc_id = match.id
            if doc_id not in doc_map:
                doc_map[doc_id] = match
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + (weight * (1.0 / (k + rank)))

    process_list(bm25_results, bm25_weight)
    process_list(embedding_results, vector_weight)

    # Sort doc IDs by their cumulative RRF score descending
    sorted_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)

    fused_results = []
    for doc_id in sorted_ids:
        original = doc_map[doc_id]
        fused_results.append(
            VectorMatch(
                id=original.id,
                score=float(round(rrf_scores[doc_id], 6)),
                text=original.text,
                metadata=original.metadata,
            )
        )
    return fused_results


@dataclass(slots=True)
class VectorRetrievalService(RetrievalServiceProtocol):
    """Hybrid BM25 + Embedding retrieval pipeline with Cross-Encoder re-ranking."""

    embedding_model: QueryEmbeddingModel
    vector_store: VectorStore
    settings: Settings
    llm_service: Any | None = None
    logger: Any | None = None
    _logger: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="retrieval")

    def retrieve(
        self,
        question: str,
        top_k: int | None = None,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> RetrievalResponse:
        """Return best ranked sources for a user question via hybrid search."""
        self._validate_question(question)
        effective_top_k = top_k or self.settings.top_k_retrieval
        filters = self._normalize_filter(metadata_filter)
        retrieval_logger = self._logger.bind(top_k=effective_top_k, metadata_filter=filters, collection=collection)
        retrieval_logger.info("retrieval_started")

        enable_bm25 = getattr(self.settings, "enable_bm25_retrieval", True)
        enable_vector = getattr(self.settings, "enable_vector_retrieval", True)
        candidate_pool_size = getattr(self.settings, "reranker_candidate_pool", 20)
        rrf_k = getattr(self.settings, "rrf_k", 60)
        bm25_weight = getattr(self.settings, "rrf_bm25_weight", 1.0)
        vector_weight = getattr(self.settings, "rrf_vector_weight", 1.0)

        t_ret_start = perf_counter()

        # 1. Embedding vector search
        embedding_matches: list[VectorMatch] = []
        if enable_vector:
            t_vec0 = perf_counter()
            try:
                query_embedding = self.embedding_model.get_text_embedding(question)
                embedding_matches = list(
                    self.vector_store.search(
                        query_embedding=query_embedding,
                        top_k=candidate_pool_size,
                        metadata_filter=filters or None,
                        collection=collection,
                    )
                )
                RAG_VECTOR_LATENCY_SECONDS.observe(perf_counter() - t_vec0)
            except Exception as err:
                EMBEDDING_ERRORS_TOTAL.labels(error_type=type(err).__name__).inc()
                RETRIEVAL_ERRORS_TOTAL.labels(error_type=type(err).__name__).inc()
                retrieval_logger.exception("retrieval_failed")
                raise

        # 2. Fetch candidates for BM25 search
        bm25_matches: list[VectorMatch] = []
        if enable_bm25:
            t_bm250 = perf_counter()
            try:
                candidates = list(
                    self.vector_store.get_all(metadata_filter=filters or None, collection=collection)
                )
            except (AttributeError, Exception):
                candidates = []

            if not candidates and embedding_matches:
                candidates = list(embedding_matches)

            # Filter candidates for custom filters (e.g. page_range, department, date)
            if filters and candidates:
                candidates = [c for c in candidates if self._matches_filter(c.metadata, filters)]

            if candidates:
                bm25_retriever = BM25Retriever(candidates)
                bm25_matches = bm25_retriever.search(question, top_k=candidate_pool_size)
            RAG_BM25_LATENCY_SECONDS.observe(perf_counter() - t_bm250)

        # 3. Score Fusion (RRF)
        t_rrf0 = perf_counter()
        if enable_bm25 and enable_vector and bm25_matches and embedding_matches:
            fused_matches = reciprocal_rank_fusion(
                bm25_matches,
                embedding_matches,
                k=rrf_k,
                bm25_weight=bm25_weight,
                vector_weight=vector_weight,
            )
        elif enable_bm25 and bm25_matches:
            fused_matches = bm25_matches
        elif enable_vector and embedding_matches:
            fused_matches = embedding_matches
        else:
            fused_matches = []
        RAG_RRF_LATENCY_SECONDS.observe(perf_counter() - t_rrf0)

        # If empty candidates after filters
        if not fused_matches and filters:
            response = RetrievalResponse(
                question=question,
                top_k=effective_top_k,
                created_at=datetime.now(tz=UTC),
                sources=(),
                metadata_filter=filters,
            )
            RAG_RETRIEVAL_LATENCY_SECONDS.observe(perf_counter() - t_ret_start)
            retrieval_logger.bind(result_count=0).info("retrieval_completed")
            return response

        # 4. Candidate Pool for Re-ranking
        candidate_subset = fused_matches[:candidate_pool_size]

        # 5. Cross-Encoder Re-ranking
        t_rerank0 = perf_counter()
        reranker = create_reranker(self.settings, self.llm_service)
        reranked_matches = reranker.rerank(question, candidate_subset)
        RAG_RERANK_LATENCY_SECONDS.observe(perf_counter() - t_rerank0)

        # 6. Take final best top_k sources
        final_matches = reranked_matches[:effective_top_k]

        sources = tuple(self._to_source(match, question) for match in final_matches)
        RAG_RETRIEVAL_LATENCY_SECONDS.observe(perf_counter() - t_ret_start)

        response = RetrievalResponse(
            question=question,
            top_k=effective_top_k,
            created_at=datetime.now(tz=UTC),
            sources=sources,
            metadata_filter=filters,
        )
        retrieval_logger.bind(result_count=len(sources)).info("retrieval_completed")
        return response

    @staticmethod
    def _to_source(match: Any, question: str = "") -> RetrievalSource:
        metadata = match.metadata if isinstance(match.metadata, dict) else {}
        document_id = str(metadata.get("document_id", ""))
        filename = str(metadata.get("filename", ""))
        page_number = int(metadata.get("page_number", 0) or 0)
        chunk_index = int(metadata.get("chunk_index", 0) or 0)
        chunk_id = str(getattr(match, "id", ""))
        text = str(getattr(match, "text", ""))
        relevance_score = float(getattr(match, "score", 0.0) or 0.0)

        # Build chunk preview (short 150 char snippet)
        clean_text = " ".join(text.split())
        preview = clean_text[:150] + ("..." if len(clean_text) > 150 else "")

        # Extract highlight words from user question (words > 3 chars)
        q_words = [w.strip().lower() for w in question.split() if len(w.strip()) > 3]
        highlights = tuple(sorted({w for w in q_words if w in clean_text.lower()}))

        return RetrievalSource(
            chunk_id=chunk_id,
            document_id=document_id,
            filename=filename,
            page_number=page_number,
            chunk_index=chunk_index,
            text=text,
            relevance_score=relevance_score,
            chunk_preview=preview,
            highlight_words=highlights,
            metadata={str(key): str(value) for key, value in metadata.items() if value is not None},
        )

    @staticmethod
    def _normalize_filter(metadata_filter: dict[str, str] | None) -> dict[str, str]:
        if not metadata_filter:
            return {}
        normalized = {
            str(key).strip(): str(value).strip()
            for key, value in metadata_filter.items()
            if str(key).strip() and str(value).strip()
        }
        return normalized

    @staticmethod
    def _matches_filter(metadata: dict[str, Any] | None, filters: dict[str, str]) -> bool:
        if not filters:
            return True
        meta = metadata if isinstance(metadata, dict) else {}
        for k, v in filters.items():
            val = v.strip().lower()
            if not val:
                continue
            if k == "page_range":
                try:
                    page_num = int(meta.get("page_number") or meta.get("page") or 0)
                    if "-" in val:
                        start_s, end_s = val.split("-", 1)
                        if not (int(start_s.strip()) <= page_num <= int(end_s.strip())):
                            return False
                    elif "," in val:
                        pages = [int(p.strip()) for p in val.split(",")]
                        if page_num not in pages:
                            return False
                    else:
                        if page_num != int(val):
                            return False
                except ValueError:
                    pass
            elif k in ("document", "filename"):
                doc_val = str(meta.get("filename") or meta.get("document") or "").lower()
                if val not in doc_val:
                    return False
            else:
                meta_val = str(meta.get(k) or "").strip().lower()
                if val != meta_val and val not in meta_val:
                    return False
        return True

    @staticmethod
    def _validate_question(question: str) -> None:
        if not isinstance(question, str):
            raise TypeError("question must be a string")
        if not question.strip():
            raise ValueError("question cannot be empty")
