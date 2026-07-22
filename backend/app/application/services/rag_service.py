"""Application service that orchestrates retrieval, prompting, and Qwen generation with conversation memory."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import fmean
from time import perf_counter
from typing import Any, Generator

from sqlalchemy import select

from app.application.services.cache_service import RAGResponseCache
from app.application.services.llm_service import OllamaLLMService
from app.application.services.prompt_builder import NO_ANSWER_RESPONSE, Qwen3PromptBuilder
from app.application.services.retrieval_service import VectorRetrievalService
from app.core.logging import get_logger
from app.core.metrics import (
    RAG_CACHE_HITS_TOTAL,
    RAG_CACHE_MISSES_TOTAL,
    RAG_CONTEXT_SIZE_CHARS,
    RAG_FIRST_TOKEN_LATENCY_SECONDS,
    RAG_GENERATION_LATENCY_SECONDS,
    RAG_PROMPT_BUILD_LATENCY_SECONDS,
    RAG_PROMPT_SIZE_CHARS,
    RAG_RETRIEVAL_LATENCY_SECONDS,
    RAG_STREAMING_SESSIONS_ACTIVE,
    RAG_STREAMING_SESSIONS_TOTAL,
    RAG_TOKENS_PER_SEC,
    RAG_TOTAL_LATENCY_SECONDS,
)
from app.domain.models.rag import RAGResponse
from app.domain.services.rag_service import RAGService as RAGServiceProtocol


@dataclass(slots=True)
class Qwen3RAGService(RAGServiceProtocol):
    """Orchestrate full RAG workflow with performance profiling, multi-factor confidence, caching, and memory."""

    retrieval_service: VectorRetrievalService
    prompt_builder: Qwen3PromptBuilder
    llm_service: OllamaLLMService
    cache_service: RAGResponseCache | None = None
    logger: Any | None = None
    session_factory: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="rag")

    def _load_memory(self, chat_id: str | None) -> str:
        """Fetch running conversation summary from SQLite DB."""
        if not chat_id or not self.session_factory:
            return ""
        try:
            from app.infrastructure.database.models import ChatORM
            with self.session_factory() as session:
                chat = session.get(ChatORM, chat_id)
                if chat and chat.memory_summary:
                    return f"Summary of conversation memory so far:\n{chat.memory_summary}\n\n"
        except Exception as e:
            if self._logger:
                self._logger.warning(f"Failed to load conversation memory: {e}")
        return ""

    def _save_messages_and_summarize(
        self,
        chat_id: str | None,
        question: str,
        answer: str,
        sources: tuple[Any, ...],
        confidence: float,
        latency: float,
    ) -> None:
        """Persist message exchange in history and compile a running summary if threshold is crossed."""
        if not chat_id or not self.session_factory:
            return
        try:
            from app.infrastructure.database.models import ChatORM, MessageORM, UserORM

            sources_list = []
            for s in sources:
                sources_list.append({
                    "chunk_id": str(getattr(s, "chunk_id", "")),
                    "filename": str(getattr(s, "filename", "")),
                    "page_number": int(getattr(s, "page_number", 0)),
                })
            sources_json = json.dumps(sources_list)

            with self.session_factory() as session:
                chat = session.get(ChatORM, chat_id)
                if not chat:
                    # Fallback user if none registered
                    user = session.scalars(select(UserORM).limit(1)).first()
                    user_id = user.id if user else 9999
                    chat = ChatORM(id=chat_id, user_id=user_id, collection_name="Engineering")
                    session.add(chat)
                    session.flush()

                # Add User message
                session.add(MessageORM(chat_id=chat_id, role="user", content=question))

                # Add Assistant response
                session.add(
                    MessageORM(
                        chat_id=chat_id,
                        role="assistant",
                        content=answer,
                        sources_json=sources_json,
                        confidence_score=confidence,
                        latency_seconds=latency,
                    )
                )
                session.commit()

                # Synthesize memory summary if exchange count exceeds 6 (3 turns)
                messages = session.scalars(
                    select(MessageORM).where(MessageORM.chat_id == chat_id).order_by(MessageORM.created_at.asc())
                ).all()

                if len(messages) > 6:
                    history_text = "\n".join([f"{m.role.upper()}: {m.content}" for m in messages])
                    summary_prompt = (
                        "You are an expert conversation memory compressor. "
                        "Synthesize the key points and facts from the conversation history below into a concise summary. "
                        "Retain crucial details and state changes. Keep it short (max 200 words).\n\n"
                        f"Conversation History:\n{history_text}\n\n"
                        "Memory Summary:"
                    )
                    summary_resp = self.llm_service.generate(prompt=summary_prompt, system_prompt="")
                    chat.memory_summary = summary_resp.response.strip()
                    session.commit()
        except Exception as e:
            if self._logger:
                self._logger.exception(f"Failed to save messages and compile summary: {e}")

    def answer(
        self,
        question: str,
        metadata_filter: dict[str, str] | None = None,
        top_k: int | None = None,
        collection: str = "Engineering",
        chat_id: str | None = None,
    ) -> RAGResponse:
        """Generate a grounded answer and return supporting sources with full latency instrumentation."""
        self._validate_question(question)
        start_total = perf_counter()
        RAG_PROMPT_SIZE_CHARS.observe(len(question))
        rag_logger = self._logger.bind(question=question, collection=collection, chat_id=chat_id)
        rag_logger.info("rag_started")

        cleaned_question = question.strip().lower().rstrip("!?.")
        greetings = {"hi", "hello", "hey", "greetings", "good morning", "good afternoon", "good evening", "hi there", "hello there", "who are you", "what can you do", "help"}

        if cleaned_question in greetings:
            total_time = round(perf_counter() - start_total, 4)
            RAG_TOTAL_LATENCY_SECONDS.observe(total_time)
            return RAGResponse(
                question=question,
                answer="Hello! I am your Enterprise Knowledge Assistant. I can help answer questions and search through your indexed PDF documentation with source citations. What would you like to know?",
                sources=(),
                confidence_score=1.0,
                response_time_seconds=total_time,
                retrieval_time_seconds=0.0,
                prompt_build_time_seconds=0.0,
                llm_generation_time_seconds=0.0,
                total_request_time_seconds=total_time,
                is_cached=False,
                created_at=datetime.now(tz=UTC),
                metadata_filter={},
                model=self.llm_service.model_name,
            )

        # Check Cache
        if self.cache_service:
            cached = self.cache_service.get(question, metadata_filter)
            if cached is not None:
                RAG_CACHE_HITS_TOTAL.inc()
                cached_time = round(perf_counter() - start_total, 4)
                RAG_TOTAL_LATENCY_SECONDS.observe(cached_time)
                rag_logger.info(f"Returning cached RAG response in {cached_time:.4f}s")
                return RAGResponse(
                    question=cached.question,
                    answer=cached.answer,
                    sources=cached.sources,
                    confidence_score=cached.confidence_score,
                    response_time_seconds=cached_time,
                    retrieval_time_seconds=cached.retrieval_time_seconds,
                    prompt_build_time_seconds=cached.prompt_build_time_seconds,
                    llm_generation_time_seconds=cached.llm_generation_time_seconds,
                    total_request_time_seconds=cached_time,
                    is_cached=True,
                    created_at=cached.created_at,
                    metadata_filter=cached.metadata_filter,
                    model=cached.model,
                )
            else:
                RAG_CACHE_MISSES_TOTAL.inc()

        # Load conversation memory summary
        memory_prefix = self._load_memory(chat_id)

        try:
            # Step 1: Embedding & Vector Retrieval
            t_retrieval_start = perf_counter()
            retrieval = self.retrieval_service.retrieve(
                question=question,
                top_k=top_k,
                metadata_filter=metadata_filter,
                collection=collection,
            )
            retrieval_time = round(perf_counter() - t_retrieval_start, 4)

            # Step 2: Prompt Construction
            t_prompt_start = perf_counter()
            prompt_bundle = self.prompt_builder.build(retrieval)
            prompt_build_time = round(perf_counter() - t_prompt_start, 4)

            # Prepended memory context
            system_prompt = memory_prefix + prompt_bundle.system_prompt

            # Step 3: LLM Generation
            t_llm_start = perf_counter()
            llm_response = self.llm_service.generate(
                prompt=prompt_bundle.user_prompt,
                system_prompt=system_prompt,
            )
            llm_gen_time = round(perf_counter() - t_llm_start, 4)
        except Exception:
            rag_logger.exception("rag_failed")
            raise

        answer = llm_response.response.strip()
        total_time = round(perf_counter() - start_total, 4)

        # Record Prometheus Observability Metrics
        RAG_RETRIEVAL_LATENCY_SECONDS.observe(retrieval_time)
        RAG_PROMPT_BUILD_LATENCY_SECONDS.observe(prompt_build_time)
        RAG_GENERATION_LATENCY_SECONDS.observe(llm_gen_time)
        RAG_TOTAL_LATENCY_SECONDS.observe(total_time)
        RAG_CONTEXT_SIZE_CHARS.observe(sum(len(s.text) for s in retrieval.sources))

        token_count = max(1, len(answer.split()))
        if llm_gen_time > 0:
            RAG_TOKENS_PER_SEC.observe(token_count / llm_gen_time)

        # Calculate multi-factor confidence score
        confidence_score = self._calculate_confidence(
            sources=retrieval.sources,
            answer=answer,
            target_top_k=retrieval.top_k,
        )

        response = RAGResponse(
            question=question,
            answer=answer,
            sources=retrieval.sources,
            confidence_score=confidence_score,
            response_time_seconds=total_time,
            retrieval_time_seconds=retrieval_time,
            prompt_build_time_seconds=prompt_build_time,
            llm_generation_time_seconds=llm_gen_time,
            total_request_time_seconds=total_time,
            is_cached=False,
            created_at=datetime.now(tz=UTC),
            metadata_filter=dict(retrieval.metadata_filter),
            model=prompt_bundle.model,
        )

        # Structured performance profiling output
        self._logger.info(
            f"Retrieval: {retrieval_time:.2f} s | "
            f"Prompt Build: {prompt_build_time:.2f} s | "
            f"LLM Generation: {llm_gen_time:.2f} s | "
            f"Total: {total_time:.2f} s"
        )

        # Save to Cache
        if self.cache_service and not self._is_unavailable_answer(answer):
            self.cache_service.set(question, metadata_filter, response)

        # Persist messages and update conversation memory
        self._save_messages_and_summarize(
            chat_id=chat_id,
            question=question,
            answer=answer,
            sources=retrieval.sources,
            confidence=confidence_score,
            latency=total_time,
        )

        return response

    def answer_stream(
        self,
        question: str,
        metadata_filter: dict[str, str] | None = None,
        top_k: int | None = None,
        collection: str = "Engineering",
        chat_id: str | None = None,
    ) -> Generator[dict[str, Any], None, None]:
        """Yield SSE event structures for real-time response streaming with conversation memory."""
        self._validate_question(question)
        start_total = perf_counter()
        RAG_PROMPT_SIZE_CHARS.observe(len(question))
        RAG_STREAMING_SESSIONS_TOTAL.inc()
        RAG_STREAMING_SESSIONS_ACTIVE.inc()

        try:
            cleaned_question = question.strip().lower().rstrip("!?.")
            greetings = {"hi", "hello", "hey", "greetings", "good morning", "good afternoon", "good evening", "hi there", "hello there", "who are you", "what can you do", "help"}

            if cleaned_question in greetings:
                greeting_msg = "Hello! I am your Enterprise Knowledge Assistant. I can help answer questions and search through your indexed PDF documentation with source citations. What would you like to know?"
                yield {"event": "metadata", "data": {"sources": [], "confidence_score": 1.0, "model": self.llm_service.model_name}}
                yield {"event": "token", "data": {"token": greeting_msg}}
                total_t = round(perf_counter() - start_total, 4)
                RAG_TOTAL_LATENCY_SECONDS.observe(total_t)
                yield {"event": "done", "data": {"total_request_time_seconds": total_t, "answer": greeting_msg}}
                return

            # Step 1: Retrieval
            t_retrieval_start = perf_counter()
            retrieval = self.retrieval_service.retrieve(
                question=question,
                top_k=top_k,
                metadata_filter=metadata_filter,
                collection=collection,
            )
            retrieval_time = round(perf_counter() - t_retrieval_start, 4)

            # Step 2: Prompt Build
            t_prompt_start = perf_counter()
            prompt_bundle = self.prompt_builder.build(retrieval)
            prompt_build_time = round(perf_counter() - t_prompt_start, 4)

            # Initial Metadata Event
            sources_payload = [
                {
                    "chunk_id": s.chunk_id,
                    "document_id": s.document_id,
                    "filename": s.filename,
                    "page_number": s.page_number,
                    "chunk_index": s.chunk_index,
                    "text": s.text,
                    "relevance_score": s.relevance_score,
                    "chunk_preview": s.chunk_preview,
                    "highlight_words": list(s.highlight_words),
                    "metadata": s.metadata,
                }
                for s in retrieval.sources
            ]

            yield {
                "event": "metadata",
                "data": {
                    "sources": sources_payload,
                    "retrieval_time_seconds": retrieval_time,
                    "prompt_build_time_seconds": prompt_build_time,
                    "model": prompt_bundle.model,
                },
            }

            # Load memory prefix
            memory_prefix = self._load_memory(chat_id)
            system_prompt = memory_prefix + prompt_bundle.system_prompt

            # Step 3: Stream LLM Generation
            t_llm_start = perf_counter()
            collected_tokens: list[str] = []
            first_token_recorded = False

            for token in self.llm_service.stream_tokens(
                prompt=prompt_bundle.user_prompt,
                system_prompt=system_prompt,
            ):
                if not first_token_recorded:
                    ttft = perf_counter() - t_llm_start
                    RAG_FIRST_TOKEN_LATENCY_SECONDS.observe(ttft)
                    first_token_recorded = True

                collected_tokens.append(token)
                yield {"event": "token", "data": {"token": token}}

            llm_gen_time = round(perf_counter() - t_llm_start, 4)
            total_time = round(perf_counter() - start_total, 4)
            full_answer = "".join(collected_tokens).strip()

            # Record Prometheus Metrics
            RAG_RETRIEVAL_LATENCY_SECONDS.observe(retrieval_time)
            RAG_PROMPT_BUILD_LATENCY_SECONDS.observe(prompt_build_time)
            RAG_GENERATION_LATENCY_SECONDS.observe(llm_gen_time)
            RAG_TOTAL_LATENCY_SECONDS.observe(total_time)
            RAG_CONTEXT_SIZE_CHARS.observe(sum(len(s.text) for s in retrieval.sources))

            token_count = max(1, len(collected_tokens))
            if llm_gen_time > 0:
                RAG_TOKENS_PER_SEC.observe(token_count / llm_gen_time)

            confidence_score = self._calculate_confidence(
                sources=retrieval.sources,
                answer=full_answer,
                target_top_k=retrieval.top_k,
            )

            self._logger.info(
                f"Retrieval: {retrieval_time:.2f} s | "
                f"Prompt Build: {prompt_build_time:.2f} s | "
                f"LLM Generation: {llm_gen_time:.2f} s | "
                f"Total: {total_time:.2f} s"
            )

            yield {
                "event": "done",
                "data": {
                    "answer": full_answer,
                    "confidence_score": confidence_score,
                    "retrieval_time_seconds": retrieval_time,
                    "prompt_build_time_seconds": prompt_build_time,
                    "llm_generation_time_seconds": llm_gen_time,
                    "total_request_time_seconds": total_time,
                    "is_cached": False,
                },
            }

            # Save chat details to database and update conversation memory
            self._save_messages_and_summarize(
                chat_id=chat_id,
                question=question,
                answer=full_answer,
                sources=retrieval.sources,
                confidence=confidence_score,
                latency=total_time,
            )
        finally:
            RAG_STREAMING_SESSIONS_ACTIVE.dec()

    def _calculate_confidence(self, sources: tuple[Any, ...], answer: str, target_top_k: int) -> float:
        """Calculate a composite multi-factor confidence score normalized to [0, 1]."""
        if self._is_unavailable_answer(answer) or not sources:
            return 0.0

        scores = [max(0.0, min(1.0, float(s.relevance_score))) for s in sources]
        if not scores:
            return 0.0

        s_top = max(scores)
        s_avg = fmean(scores)
        coverage_ratio = min(1.0, len(sources) / max(1, target_top_k))

        is_grounded = 1.0 if "[" in answer and "]" in answer else 0.8

        raw_score = (0.40 * s_top) + (0.30 * s_avg) + (0.15 * coverage_ratio) + (0.15 * is_grounded)
        return round(max(0.0, min(1.0, raw_score)), 4)

    @staticmethod
    def _is_unavailable_answer(answer: str) -> bool:
        return answer.strip() == NO_ANSWER_RESPONSE

    @staticmethod
    def _validate_question(question: str) -> None:
        if not isinstance(question, str):
            raise TypeError("question must be a string")
        if not question.strip():
            raise ValueError("question cannot be empty")
