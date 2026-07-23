"""Configurable Cross-Encoder reranking modules for RAG document retrieval."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any, Protocol

from app.domain.models.vector_store import VectorMatch
from app.infrastructure.config import Settings


class CrossEncoderReranker(Protocol):
    """Protocol defining the interface for document rerankers."""

    def rerank(self, query: str, documents: Sequence[VectorMatch]) -> list[VectorMatch]:
        """Re-rank candidate documents against a query."""


class BypassReranker:
    """Pass-through reranker that does not modify document order."""

    def rerank(self, query: str, documents: Sequence[VectorMatch]) -> list[VectorMatch]:
        return list(documents)


class LocalReranker:
    """Fast, offline-friendly, zero-dependency token-overlap and distance reranker.

    Computes query coverage, exact overlap, and relative token distance heuristics.
    """

    def rerank(self, query: str, documents: Sequence[VectorMatch]) -> list[VectorMatch]:
        query_words = set(w for w in re.split(r"\W+", query.lower()) if len(w) > 2)
        if not query_words or not documents:
            return list(documents)

        scored_docs = []
        for doc in documents:
            doc_text_lower = doc.text.lower()
            doc_words = re.split(r"\W+", doc_text_lower)
            doc_words_set = set(doc_words)

            # 1. Exact word overlap
            overlap = len(query_words.intersection(doc_words_set))
            overlap_ratio = overlap / len(query_words)

            # 2. Relative token distance (proximity bonus)
            # Find the average distance between query keywords in the text
            positions: list[int] = []
            for word in query_words:
                try:
                    pos = doc_text_lower.find(word)
                    if pos != -1:
                        positions.append(pos)
                except Exception:
                    pass

            proximity_bonus = 0.0
            if len(positions) > 1:
                positions.sort()
                span = positions[-1] - positions[0]
                if span > 0:
                    proximity_bonus = 1.0 / (1.0 + (span / 1000.0))

            # Combine scores: overlap ratio (60%), proximity (15%), original similarity (25%)
            score = (0.60 * overlap_ratio) + (0.15 * proximity_bonus) + (0.25 * doc.score)
            scored_docs.append((score, doc))

        scored_docs.sort(key=lambda x: x[0], reverse=True)
        return [
            VectorMatch(
                id=doc.id,
                score=float(round(score, 4)),
                text=doc.text,
                metadata=doc.metadata,
            )
            for score, doc in scored_docs
        ]


class OllamaReranker:
    """Uses a local Ollama LLM to score relevance of documents against a query."""

    def __init__(self, llm_service: Any, model_name: str | None = None) -> None:
        self.llm_service = llm_service
        self.model_name = model_name or "qwen2.5:3b"

    def rerank(self, query: str, documents: Sequence[VectorMatch]) -> list[VectorMatch]:
        if not documents:
            return []

        scored_docs = []
        for doc in documents:
            prompt = (
                "You are an expert system relevance assessor. "
                "Analyze the relevance of the following document chunk to the user's question. "
                "Provide a single score between 0.0 (completely irrelevant) and 1.0 (extremely relevant). "
                "Do not write reasoning, introduction, explanation, or code. "
                "Output ONLY the numeric score (e.g. 0.85).\n\n"
                f"User Question: {query}\n"
                f"Document: {doc.text}\n"
                "Relevance Score:"
            )
            try:
                # Synchronous Ollama call via configured llm_service
                response = self.llm_service.generate(prompt=prompt, system_prompt="")
                resp_text = response.response.strip()
                # Parse numeric score from LLM response
                match = re.search(r"(\d+\.\d+|\d+)", resp_text)
                if match:
                    score = float(match.group(1))
                    score = max(0.0, min(1.0, score))
                else:
                    score = 0.5  # Fallback
            except Exception:
                score = 0.5  # Fallback on LLM failures

            scored_docs.append((score, doc))

        scored_docs.sort(key=lambda x: x[0], reverse=True)
        return [
            VectorMatch(
                id=doc.id,
                score=float(round(score, 4)),
                text=doc.text,
                metadata=doc.metadata,
            )
            for score, doc in scored_docs
        ]


class HuggingFaceReranker:
    """Reranker using SentenceTransformers' CrossEncoder class dynamically."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model = None

    def _load_model(self) -> Any:
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder
                self._model = CrossEncoder(self.model_name)
            except ImportError as err:
                raise ImportError(
                    "sentence-transformers is required to use HuggingFaceReranker. "
                    "Please install it using 'pip install sentence-transformers' "
                    "or change settings.reranker_type to 'local'."
                ) from err
        return self._model

    def rerank(self, query: str, documents: Sequence[VectorMatch]) -> list[VectorMatch]:
        if not documents:
            return []

        model = self._load_model()
        pairs = [[query, doc.text] for doc in documents]
        scores = model.predict(pairs)

        scored_docs = []
        for index, doc in enumerate(documents):
            score = float(scores[index])
            # Normalize scores (often logits) to [0, 1] range using sigmoid if needed,
            # or simple bounding
            normalized_score = 1.0 / (1.0 + re.math.exp(-score)) if score < 0 or score > 1 else score
            scored_docs.append((normalized_score, doc))

        scored_docs.sort(key=lambda x: x[0], reverse=True)
        return [
            VectorMatch(
                id=doc.id,
                score=float(round(score, 4)),
                text=doc.text,
                metadata=doc.metadata,
            )
            for score, doc in scored_docs
        ]


def create_reranker(settings: Settings, llm_service: Any = None) -> CrossEncoderReranker:
    """Factory builder for the active reranker config."""
    if not getattr(settings, "enable_reranker", True):
        return BypassReranker()
    rerank_type = settings.reranker_type.strip().lower()
    if rerank_type == "none":
        return BypassReranker()
    elif rerank_type == "ollama" and llm_service is not None:
        return OllamaReranker(llm_service=llm_service, model_name=settings.ollama_llm_model)
    elif rerank_type == "cross-encoder":
        model_name = settings.reranker_model or "cross-encoder/ms-marco-MiniLM-L-6-v2"
        return HuggingFaceReranker(model_name=model_name)
    else:
        return LocalReranker()
