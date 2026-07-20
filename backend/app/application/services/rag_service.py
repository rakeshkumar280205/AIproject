"""Application service that orchestrates retrieval, prompting, and Qwen3 generation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import fmean
from time import perf_counter
from typing import Any

from app.application.services.llm_service import OllamaLLMService
from app.application.services.prompt_builder import NO_ANSWER_RESPONSE, Qwen3PromptBuilder
from app.application.services.retrieval_service import VectorRetrievalService
from app.core.logging import get_logger
from app.domain.models.rag import RAGResponse
from app.domain.services.rag_service import RAGService as RAGServiceProtocol


@dataclass(slots=True)
class Qwen3RAGService(RAGServiceProtocol):
    """Orchestrate the full RAG workflow without leaking implementation details.

    Steps:
    1. Embed the user question through the retrieval service.
    2. Retrieve the top-K evidence chunks from the vector store.
    3. Build a source-grounded prompt for Qwen3.
    4. Generate the final answer with the local Ollama LLM.
    5. Return the answer, sources, confidence score, and response time.

    The service does not perform document ingestion or vector indexing.
    """

    retrieval_service: VectorRetrievalService
    prompt_builder: Qwen3PromptBuilder
    llm_service: OllamaLLMService
    logger: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="rag")

    def answer(
        self,
        question: str,
        metadata_filter: dict[str, str] | None = None,
        top_k: int | None = None,
    ) -> RAGResponse:
        """Generate a grounded answer and return supporting sources."""

        self._validate_question(question)
        start_time = perf_counter()
        rag_logger = self._logger.bind(question=question)
        rag_logger.info("rag_started")

        cleaned_question = question.strip().lower().rstrip("!?.")
        greetings = {"hi", "hello", "hey", "greetings", "good morning", "good afternoon", "good evening", "hi there", "hello there", "who are you", "what can you do", "help"}

        if cleaned_question in greetings:
            response_time_seconds = round(perf_counter() - start_time, 4)
            return RAGResponse(
                question=question,
                answer="Hello! I am your Enterprise Knowledge Assistant. I can help answer questions and search through your indexed PDF documentation with source citations. What would you like to know?",
                sources=(),
                confidence_score=1.0,
                response_time_seconds=response_time_seconds,
                created_at=datetime.now(tz=UTC),
                metadata_filter={},
                model=self.llm_service.model_name,
            )

        try:
            retrieval = self.retrieval_service.retrieve(
                question=question,
                top_k=top_k,
                metadata_filter=metadata_filter,
            )
            prompt_bundle = self.prompt_builder.build(retrieval)
            llm_response = self.llm_service.generate(
                prompt=prompt_bundle.user_prompt,
                system_prompt=prompt_bundle.system_prompt,
            )
        except Exception:
            rag_logger.exception("rag_failed")
            raise

        answer = llm_response.response.strip()
        if self._is_unavailable_answer(answer):
            confidence_score = 0.0
        else:
            confidence_score = self._calculate_confidence(retrieval.sources)

        response_time_seconds = round(perf_counter() - start_time, 4)
        response = RAGResponse(
            question=question,
            answer=answer,
            sources=retrieval.sources,
            confidence_score=confidence_score,
            response_time_seconds=response_time_seconds,
            created_at=datetime.now(tz=UTC),
            metadata_filter=dict(retrieval.metadata_filter),
            model=prompt_bundle.model,
        )

        rag_logger.bind(
            source_count=len(response.sources),
            confidence_score=response.confidence_score,
            response_time_seconds=response.response_time_seconds,
        ).info("rag_completed")
        return response

    @staticmethod
    def _calculate_confidence(sources: tuple[Any, ...]) -> float:
        if not sources:
            return 0.0
        scores = [max(0.0, min(1.0, float(source.relevance_score))) for source in sources]
        if not scores:
            return 0.0
        return round(fmean(scores), 4)

    @staticmethod
    def _is_unavailable_answer(answer: str) -> bool:
        return answer.strip() == NO_ANSWER_RESPONSE

    @staticmethod
    def _validate_question(question: str) -> None:
        if not isinstance(question, str):
            raise TypeError("question must be a string")
        if not question.strip():
            raise ValueError("question cannot be empty")
