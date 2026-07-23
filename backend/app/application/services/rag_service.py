"""Application service that orchestrates the full advanced RAG pipeline.

Pipeline (per request):
  1. Adaptive top-k selection (query complexity analysis)
  2. Query rewriting (LLM rephrase + HyDE expansion)
  3. Hybrid retrieval (BM25 + vector + reranking)
  4. Multi-document synthesis check
  5. Prompt construction (relevance-ranked, synthesis-aware)
  6. LLM generation (streaming or blocking)
  7. Parallel post-generation enrichments:
       a. Answer verification (faithfulness self-eval)
       b. Hallucination detection (claim cross-referencing)
       c. Follow-up question generation
  8. Confidence explanation (composite breakdown)
  9. Cache + persistence
"""

from __future__ import annotations

import json
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import fmean
from time import perf_counter
from typing import Any, Generator

from sqlalchemy import select

from app.application.services.adaptive_retrieval import AdaptiveRetrievalService
from app.application.services.answer_verifier import LLMAnswerVerifier
from app.application.services.cache_service import RAGResponseCache
from app.application.services.confidence_explainer import ConfidenceExplainer
from app.application.services.followup_generator import LLMFollowupGenerator
from app.application.services.hallucination_detector import LLMHallucinationDetector
from app.application.services.llm_service import OllamaLLMService
from app.application.services.multi_doc_synthesizer import MultiDocSynthesizer
from app.application.services.prompt_builder import NO_ANSWER_RESPONSE, Qwen3PromptBuilder
from app.application.services.query_rewriter import LLMQueryRewriter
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
    RAG_TOKENS_GENERATED_TOTAL,
    RAG_TOKENS_PER_SEC,
    RAG_TOTAL_LATENCY_SECONDS,
)
from app.domain.models.rag import (
    ConfidenceBreakdown,
    HallucinationReport,
    RAGResponse,
    VerificationResult,
)
from app.domain.services.rag_service import RAGService as RAGServiceProtocol


# ── Feature flag sentinel (checked at call time, not construction) ─────────────
_SENTINEL = object()


@dataclass(slots=True)
class Qwen3RAGService(RAGServiceProtocol):
    """Orchestrate the full advanced RAG pipeline with all enrichments."""

    retrieval_service: VectorRetrievalService
    prompt_builder: Qwen3PromptBuilder
    llm_service: OllamaLLMService

    # Optional enrichment services (None = feature disabled)
    cache_service: RAGResponseCache | None = None
    query_rewriter: LLMQueryRewriter | None = None
    answer_verifier: LLMAnswerVerifier | None = None
    hallucination_detector: LLMHallucinationDetector | None = None
    followup_generator: LLMFollowupGenerator | None = None
    multi_doc_synthesizer: MultiDocSynthesizer | None = None
    confidence_explainer: ConfidenceExplainer | None = None
    adaptive_retrieval: AdaptiveRetrievalService | None = None

    logger: Any | None = None
    session_factory: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="rag")

    # ─────────────────────────────────────────────────────────────────────────
    # Conversation memory helpers (unchanged from original)
    # ─────────────────────────────────────────────────────────────────────────

    def _load_memory(self, chat_id: str | None) -> str:
        if not chat_id or not self.session_factory:
            return ""
        try:
            from app.infrastructure.database.models import ChatORM
            with self.session_factory() as session:
                chat = session.get(ChatORM, chat_id)
                if chat and chat.memory_summary:
                    return f"Summary of conversation so far:\n{chat.memory_summary}\n\n"
        except Exception as e:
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
        if not chat_id or not self.session_factory:
            return
        try:
            from app.infrastructure.database.models import ChatORM, MessageORM, UserORM

            sources_list = [
                {
                    "chunk_id": str(getattr(s, "chunk_id", "")),
                    "filename": str(getattr(s, "filename", "")),
                    "page_number": int(getattr(s, "page_number", 0)),
                }
                for s in sources
            ]
            sources_json = json.dumps(sources_list)

            with self.session_factory() as session:
                chat = session.scalars(select(ChatORM).where(ChatORM.id == chat_id)).first()
                if not chat:
                    user = session.scalars(select(UserORM).limit(1)).first()
                    if user:
                        user_id = user.id
                    else:
                        legacy_user = UserORM(id=9999, username="legacy_admin", hashed_password="legacy_admin_pass_hash", role="Admin")
                        session.add(legacy_user)
                        session.flush()
                        user_id = legacy_user.id

                    chat = ChatORM(
                        id=chat_id,
                        user_id=user_id,
                        title="New Conversation",
                        collection_name="Engineering",
                        is_pinned=False,
                        is_archived=False,
                        is_deleted=False,
                    )
                    session.add(chat)
                    session.flush()

                session.add(MessageORM(chat_id=chat_id, role="user", content=question))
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

                # Summarize every 4 turns (8 messages)
                messages = session.scalars(
                    select(MessageORM)
                    .where(MessageORM.chat_id == chat_id)
                    .order_by(MessageORM.created_at.asc())
                ).all()

                if len(messages) > 4 and len(messages) % 4 == 0:
                    history_text = "\n".join(
                        f"{m.role.upper()}: {m.content}" for m in messages[-8:]
                    )
                    prev_summary = chat.memory_summary or ""
                    summary_prompt = (
                        "Synthesize the key facts and decisions from this conversation excerpt "
                        "into a compact memory summary (max 150 words). "
                        f"Previous summary: {prev_summary}\n\n"
                        f"Recent conversation:\n{history_text}\n\nUpdated Memory Summary:"
                    )
                    summary_resp = self.llm_service.generate(
                        prompt=summary_prompt, system_prompt=""
                    )
                    chat.memory_summary = summary_resp.response.strip()
                    session.commit()
        except Exception as e:
            self._logger.exception(f"Failed to save messages: {e}")

    # ─────────────────────────────────────────────────────────────────────────
    # Blocking answer
    # ─────────────────────────────────────────────────────────────────────────

    def answer(
        self,
        question: str,
        metadata_filter: dict[str, str] | None = None,
        top_k: int | None = None,
        collection: str = "Engineering",
        chat_id: str | None = None,
    ) -> RAGResponse:
        """Generate a grounded answer with all advanced enrichments."""
        self._validate_question(question)
        start_total = perf_counter()
        RAG_PROMPT_SIZE_CHARS.observe(len(question))
        rag_logger = self._logger.bind(question=question, collection=collection, chat_id=chat_id)
        rag_logger.info("rag_started")

        # ── Greeting fast-path ────────────────────────────────────────────────
        if self._is_greeting(question):
            return self._greeting_response(question, perf_counter() - start_total)

        # ── Cache hit ─────────────────────────────────────────────────────────
        if self.cache_service:
            cached = self.cache_service.get(question, metadata_filter)
            if cached is not None:
                RAG_CACHE_HITS_TOTAL.inc()
                cached_time = round(perf_counter() - start_total, 4)
                RAG_TOTAL_LATENCY_SECONDS.observe(cached_time)
                rag_logger.info(f"Cache hit in {cached_time:.4f}s")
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
            RAG_CACHE_MISSES_TOTAL.inc()

        memory_prefix = self._load_memory(chat_id)

        try:
            # ── 1. Adaptive top-k ─────────────────────────────────────────────
            adaptive_k = self._select_top_k(question, top_k)

            # ── 2. Query rewriting ────────────────────────────────────────────
            rewritten_q = self._rewrite_question(question, memory_prefix)
            retrieval_query = rewritten_q if rewritten_q != question else question

            # ── 3. Retrieval ──────────────────────────────────────────────────
            t_retrieval_start = perf_counter()
            retrieval = self.retrieval_service.retrieve(
                question=retrieval_query,
                top_k=adaptive_k,
                metadata_filter=metadata_filter,
                collection=collection,
            )
            retrieval_time = round(perf_counter() - t_retrieval_start, 4)

            # ── 4. Multi-doc synthesis (may replace LLM step) ─────────────────
            synthesized_answer = ""
            is_multi_doc = False
            if self.multi_doc_synthesizer and self.multi_doc_synthesizer.should_synthesize(retrieval.sources):
                synthesized_answer, is_multi_doc = self.multi_doc_synthesizer.synthesize(
                    question=question, sources=retrieval.sources
                )

            # ── 5. Prompt construction ────────────────────────────────────────
            t_prompt_start = perf_counter()
            prompt_bundle = self.prompt_builder.build(retrieval)
            prompt_build_time = round(perf_counter() - t_prompt_start, 4)

            system_prompt = memory_prefix + prompt_bundle.system_prompt

            # ── 6. LLM generation (skip if synthesis succeeded) ───────────────
            t_llm_start = perf_counter()
            if synthesized_answer:
                answer = synthesized_answer
            else:
                llm_response = self.llm_service.generate(
                    prompt=prompt_bundle.user_prompt,
                    system_prompt=system_prompt,
                )
                answer = llm_response.response.strip()
            llm_gen_time = round(perf_counter() - t_llm_start, 4)

        except Exception:
            rag_logger.exception("rag_pipeline_failed")
            raise

        # ── 7. Parallel post-generation enrichments ───────────────────────────
        verification, hallucination_report, followup_questions = self._run_enrichments_parallel(
            question=question,
            answer=answer,
            sources=retrieval.sources,
        )

        # ── 8. Confidence with full explanation ───────────────────────────────
        confidence_score, confidence_explanation = self._explain_confidence(
            sources=retrieval.sources,
            answer=answer,
            target_top_k=adaptive_k,
            verification=verification,
            hallucination_report=hallucination_report,
        )

        total_time = round(perf_counter() - start_total, 4)

        # ── Prometheus metrics ────────────────────────────────────────────────
        RAG_RETRIEVAL_LATENCY_SECONDS.observe(retrieval_time)
        RAG_PROMPT_BUILD_LATENCY_SECONDS.observe(prompt_build_time)
        RAG_GENERATION_LATENCY_SECONDS.observe(llm_gen_time)
        RAG_TOTAL_LATENCY_SECONDS.observe(total_time)
        RAG_CONTEXT_SIZE_CHARS.observe(sum(len(s.text) for s in retrieval.sources))
        token_count = max(1, len(answer.split()))
        RAG_TOKENS_GENERATED_TOTAL.inc(token_count)
        if llm_gen_time > 0:
            RAG_TOKENS_PER_SEC.observe(token_count / llm_gen_time)

        self._logger.info(
            f"Retrieval: {retrieval_time:.2f}s | Prompt: {prompt_build_time:.2f}s | "
            f"LLM: {llm_gen_time:.2f}s | Total: {total_time:.2f}s | "
            f"Confidence: {confidence_score:.3f}"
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
            rewritten_question=rewritten_q if rewritten_q != question else None,
            verification=verification,
            hallucination_report=hallucination_report,
            followup_questions=followup_questions,
            confidence_explanation=confidence_explanation,
            is_multi_doc_synthesis=is_multi_doc,
            adaptive_top_k=adaptive_k,
        )

        if self.cache_service and not self._is_unavailable_answer(answer):
            self.cache_service.set(question, metadata_filter, response)

        self._save_messages_and_summarize(
            chat_id=chat_id,
            question=question,
            answer=answer,
            sources=retrieval.sources,
            confidence=confidence_score,
            latency=total_time,
        )

        return response

    # ─────────────────────────────────────────────────────────────────────────
    # Streaming answer
    # ─────────────────────────────────────────────────────────────────────────

    def answer_stream(
        self,
        question: str,
        metadata_filter: dict[str, str] | None = None,
        top_k: int | None = None,
        collection: str = "Engineering",
        chat_id: str | None = None,
    ) -> Generator[dict[str, Any], None, None]:
        """Stream tokens with SSE events; enrichments sent after 'done' event."""
        self._validate_question(question)
        start_total = perf_counter()
        RAG_PROMPT_SIZE_CHARS.observe(len(question))
        RAG_STREAMING_SESSIONS_TOTAL.inc()
        RAG_STREAMING_SESSIONS_ACTIVE.inc()

        try:
            # ── Greeting fast-path ────────────────────────────────────────────
            if self._is_greeting(question):
                greeting = (
                    "Hello! I am your Enterprise Knowledge Assistant. "
                    "I can help answer questions from your indexed PDF documents with source citations. "
                    "What would you like to know?"
                )
                yield {"event": "metadata", "data": {"sources": [], "model": self.llm_service.model_name}}
                yield {"event": "token", "data": {"token": greeting}}
                total_t = round(perf_counter() - start_total, 4)
                RAG_TOTAL_LATENCY_SECONDS.observe(total_t)
                yield {"event": "done", "data": {"total_request_time_seconds": total_t, "answer": greeting}}
                return

            # ── 1. Adaptive top-k ─────────────────────────────────────────────
            adaptive_k = self._select_top_k(question, top_k)

            # ── 2. Query rewriting ────────────────────────────────────────────
            rewritten_q = self._rewrite_question(question, "")
            retrieval_query = rewritten_q if rewritten_q != question else question

            if rewritten_q != question:
                yield {"event": "rewrite", "data": {"rewritten_question": rewritten_q}}

            # ── 3. Retrieval ──────────────────────────────────────────────────
            t_retrieval_start = perf_counter()
            retrieval = self.retrieval_service.retrieve(
                question=retrieval_query,
                top_k=adaptive_k,
                metadata_filter=metadata_filter,
                collection=collection,
            )
            retrieval_time = round(perf_counter() - t_retrieval_start, 4)

            # ── 4. Multi-doc synthesis ────────────────────────────────────────
            synthesized_answer = ""
            is_multi_doc = False
            if self.multi_doc_synthesizer and self.multi_doc_synthesizer.should_synthesize(retrieval.sources):
                synthesized_answer, is_multi_doc = self.multi_doc_synthesizer.synthesize(
                    question=question, sources=retrieval.sources
                )

            # ── 5. Metadata event ─────────────────────────────────────────────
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
            t_prompt_start = perf_counter()
            prompt_bundle = self.prompt_builder.build(retrieval)
            prompt_build_time = round(perf_counter() - t_prompt_start, 4)

            yield {
                "event": "metadata",
                "data": {
                    "sources": sources_payload,
                    "retrieval_time_seconds": retrieval_time,
                    "prompt_build_time_seconds": prompt_build_time,
                    "model": prompt_bundle.model,
                    "adaptive_top_k": adaptive_k,
                    "is_multi_doc_synthesis": is_multi_doc,
                },
            }

            # ── 6. Memory + streaming LLM ─────────────────────────────────────
            memory_prefix = self._load_memory(chat_id)
            system_prompt = memory_prefix + prompt_bundle.system_prompt

            t_llm_start = perf_counter()
            collected_tokens: list[str] = []
            first_token_recorded = False

            if synthesized_answer:
                # Emit synthesized answer as a single token batch
                collected_tokens.append(synthesized_answer)
                yield {"event": "token", "data": {"token": synthesized_answer}}
            else:
                for token in self.llm_service.stream_tokens(
                    prompt=prompt_bundle.user_prompt,
                    system_prompt=system_prompt,
                ):
                    if not first_token_recorded:
                        RAG_FIRST_TOKEN_LATENCY_SECONDS.observe(perf_counter() - t_llm_start)
                        first_token_recorded = True
                    collected_tokens.append(token)
                    yield {"event": "token", "data": {"token": token}}

            llm_gen_time = round(perf_counter() - t_llm_start, 4)
            full_answer = "".join(collected_tokens).strip()

            # ── 7. Prometheus ─────────────────────────────────────────────────
            RAG_RETRIEVAL_LATENCY_SECONDS.observe(retrieval_time)
            RAG_PROMPT_BUILD_LATENCY_SECONDS.observe(prompt_build_time)
            RAG_GENERATION_LATENCY_SECONDS.observe(llm_gen_time)
            RAG_CONTEXT_SIZE_CHARS.observe(sum(len(s.text) for s in retrieval.sources))
            st_tokens = max(1, len(collected_tokens))
            RAG_TOKENS_GENERATED_TOTAL.inc(st_tokens)
            if llm_gen_time > 0:
                RAG_TOKENS_PER_SEC.observe(st_tokens / llm_gen_time)

            # ── 8. Parallel enrichments ───────────────────────────────────────
            verification, hallucination_report, followup_questions = self._run_enrichments_parallel(
                question=question,
                answer=full_answer,
                sources=retrieval.sources,
            )

            # ── 9. Confidence ─────────────────────────────────────────────────
            confidence_score, confidence_explanation = self._explain_confidence(
                sources=retrieval.sources,
                answer=full_answer,
                target_top_k=adaptive_k,
                verification=verification,
                hallucination_report=hallucination_report,
            )

            total_time = round(perf_counter() - start_total, 4)
            RAG_TOTAL_LATENCY_SECONDS.observe(total_time)

            self._logger.info(
                f"Stream — Retrieval: {retrieval_time:.2f}s | LLM: {llm_gen_time:.2f}s | "
                f"Total: {total_time:.2f}s | Confidence: {confidence_score:.3f}"
            )

            # ── 10. Done event ────────────────────────────────────────────────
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
                    "rewritten_question": rewritten_q if rewritten_q != question else None,
                    "is_multi_doc_synthesis": is_multi_doc,
                    "adaptive_top_k": adaptive_k,
                },
            }

            # ── 11. Enrichment events (after done — non-blocking for client) ──
            if verification:
                yield {
                    "event": "verification",
                    "data": {
                        "score": verification.score,
                        "is_faithful": verification.is_faithful,
                        "issues": list(verification.issues),
                    },
                }

            if hallucination_report:
                yield {
                    "event": "hallucination",
                    "data": {
                        "risk_level": hallucination_report.risk_level,
                        "grounded_ratio": hallucination_report.grounded_ratio,
                        "ungrounded_claims": list(hallucination_report.ungrounded_claims),
                    },
                }

            if confidence_explanation:
                yield {
                    "event": "confidence_explanation",
                    "data": {
                        "score": confidence_explanation.score,
                        "label": confidence_explanation.label,
                        "explanation": confidence_explanation.explanation,
                        "breakdown": {
                            "top_source_relevance": confidence_explanation.top_source_relevance,
                            "avg_source_relevance": confidence_explanation.avg_source_relevance,
                            "source_coverage": confidence_explanation.source_coverage,
                            "answer_groundedness": confidence_explanation.answer_groundedness,
                            "hallucination_penalty": confidence_explanation.hallucination_penalty,
                            "verification_adjustment": confidence_explanation.verification_adjustment,
                        },
                    },
                }

            if followup_questions:
                yield {
                    "event": "followup",
                    "data": {"questions": list(followup_questions)},
                }

            # ── 12. Persist ───────────────────────────────────────────────────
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

    # ─────────────────────────────────────────────────────────────────────────
    # Internal helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _select_top_k(self, question: str, requested: int | None) -> int:
        if self.adaptive_retrieval:
            return self.adaptive_retrieval.select_top_k(question, requested)
        return requested or 3

    def _rewrite_question(self, question: str, context_hint: str) -> str:
        if self.query_rewriter:
            return self.query_rewriter.rewrite(question, context_hint)
        return question

    def _run_enrichments_parallel(
        self,
        question: str,
        answer: str,
        sources: tuple[Any, ...],
    ) -> tuple[VerificationResult | None, HallucinationReport | None, tuple[str, ...]]:
        """Run verification, hallucination detection, and follow-up generation in parallel."""
        verification: VerificationResult | None = None
        hallucination_report: HallucinationReport | None = None
        followup_questions: tuple[str, ...] = ()

        tasks: dict[str, Any] = {}

        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="rag_enrichment") as pool:
            futures: dict[Future[Any], str] = {}

            if self.answer_verifier and not self._is_unavailable_answer(answer):
                futures[pool.submit(
                    self.answer_verifier.verify, question, answer, sources
                )] = "verification"

            if self.hallucination_detector and not self._is_unavailable_answer(answer):
                futures[pool.submit(
                    self.hallucination_detector.detect, answer, sources
                )] = "hallucination"

            if self.followup_generator and not self._is_unavailable_answer(answer):
                futures[pool.submit(
                    self.followup_generator.generate, question, answer, sources
                )] = "followup"

            for future in as_completed(futures, timeout=15):
                task_name = futures[future]
                try:
                    result = future.result()
                    tasks[task_name] = result
                except Exception as exc:
                    self._logger.warning(f"Enrichment task '{task_name}' failed: {exc}")

        verification = tasks.get("verification")
        hallucination_report = tasks.get("hallucination")
        followup_questions = tasks.get("followup") or ()
        return verification, hallucination_report, followup_questions

    def _explain_confidence(
        self,
        sources: tuple[Any, ...],
        answer: str,
        target_top_k: int,
        verification: VerificationResult | None,
        hallucination_report: HallucinationReport | None,
    ) -> tuple[float, ConfidenceBreakdown | None]:
        if self.confidence_explainer:
            score, breakdown = self.confidence_explainer.explain(
                sources=sources,
                answer=answer,
                target_top_k=target_top_k,
                verification=verification,
                hallucination_report=hallucination_report,
            )
            return score, breakdown
        # Fallback to simple calculation
        return self._calculate_confidence_simple(sources, answer, target_top_k), None

    def _calculate_confidence_simple(
        self, sources: tuple[Any, ...], answer: str, target_top_k: int
    ) -> float:
        if self._is_unavailable_answer(answer) or not sources:
            return 0.0
        scores = [max(0.0, min(1.0, float(s.relevance_score))) for s in sources]
        s_top = max(scores)
        s_avg = fmean(scores)
        coverage = min(1.0, len(sources) / max(1, target_top_k))
        grounded = 1.0 if "[" in answer and "]" in answer else 0.8
        raw = (0.40 * s_top) + (0.30 * s_avg) + (0.15 * coverage) + (0.15 * grounded)
        return round(max(0.0, min(1.0, raw)), 4)

    @staticmethod
    def _is_greeting(question: str) -> bool:
        cleaned = question.strip().lower().rstrip("!?.")
        greetings = {
            "hi", "hello", "hey", "greetings", "good morning", "good afternoon",
            "good evening", "hi there", "hello there", "who are you",
            "what can you do", "help",
        }
        return cleaned in greetings

    def _greeting_response(self, question: str, elapsed: float) -> RAGResponse:
        total_time = round(elapsed, 4)
        RAG_TOTAL_LATENCY_SECONDS.observe(total_time)
        return RAGResponse(
            question=question,
            answer=(
                "Hello! I am your Enterprise Knowledge Assistant. "
                "I can help answer questions from your indexed PDF documents with source citations. "
                "What would you like to know?"
            ),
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

    @staticmethod
    def _is_unavailable_answer(answer: str) -> bool:
        return answer.strip() == NO_ANSWER_RESPONSE

    @staticmethod
    def _validate_question(question: str) -> None:
        if not isinstance(question, str):
            raise TypeError("question must be a string")
        if not question.strip():
            raise ValueError("question cannot be empty")
