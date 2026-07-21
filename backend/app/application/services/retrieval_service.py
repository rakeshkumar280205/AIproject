"""Application service for embedding-based retrieval without answer generation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from app.core.logging import get_logger
from app.core.metrics import EMBEDDING_ERRORS_TOTAL
from app.domain.models.retrieval import RetrievalResponse, RetrievalSource
from app.domain.services.retrieval_service import RetrievalService as RetrievalServiceProtocol
from app.infrastructure.config import Settings
from app.infrastructure.vectorstores.vector_store import VectorStore


class QueryEmbeddingModel(Protocol):
    """Minimal embedding interface for retrieval."""

    def get_text_embedding(self, text: str) -> list[float]:
        """Return a single embedding vector for a query string."""


@dataclass(slots=True)
class VectorRetrievalService(RetrievalServiceProtocol):
    """Embed the user question, search the vector store, and return ranked sources.

    The service does not generate answers; it only returns evidence and relevance scores.
    """

    embedding_model: QueryEmbeddingModel
    vector_store: VectorStore
    settings: Settings
    logger: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="retrieval")

    def retrieve(
        self,
        question: str,
        top_k: int | None = None,
        metadata_filter: dict[str, str] | None = None,
    ) -> RetrievalResponse:
        """Return ranked sources for a user question."""

        self._validate_question(question)
        effective_top_k = top_k or self.settings.top_k_retrieval
        filters = self._normalize_filter(metadata_filter)
        retrieval_logger = self._logger.bind(top_k=effective_top_k, metadata_filter=filters)
        retrieval_logger.info("retrieval_started")

        try:
            query_embedding = self.embedding_model.get_text_embedding(question)
            matches = self.vector_store.search(
                query_embedding=query_embedding,
                top_k=effective_top_k,
                metadata_filter=filters or None,
            )
        except Exception as err:
            EMBEDDING_ERRORS_TOTAL.labels(error_type=type(err).__name__).inc()
            retrieval_logger.exception("retrieval_failed")
            raise

        sources = tuple(self._to_source(match, question) for match in matches)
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
        normalized = {str(key).strip(): str(value).strip() for key, value in metadata_filter.items() if str(key).strip() and str(value).strip()}
        return normalized

    @staticmethod
    def _validate_question(question: str) -> None:
        if not isinstance(question, str):
            raise TypeError("question must be a string")
        if not question.strip():
            raise ValueError("question cannot be empty")
