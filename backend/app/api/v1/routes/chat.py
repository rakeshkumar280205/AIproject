"""Chat endpoints for source-grounded answers with RBAC security and advanced AI enrichments."""

from __future__ import annotations

import json
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from app.api.dependencies import get_container
from app.api.schemas import (
    ChatRequestSchema,
    ChatResponseSchema,
    ConfidenceBreakdownSchema,
    HallucinationReportSchema,
    RetrievalSourceSchema,
    VerificationSchema,
)
from app.application.container import AppContainer
from app.core.audit import log_audit_event
from app.core.security import require_role
from app.domain.models.rag import (
    ConfidenceBreakdown,
    HallucinationReport,
    RAGResponse,
    VerificationResult,
)
from app.infrastructure.database.models import UserORM

router = APIRouter(tags=["chat"])


def _build_verification_schema(v: VerificationResult | None) -> VerificationSchema | None:
    if v is None:
        return None
    return VerificationSchema(score=v.score, is_faithful=v.is_faithful, issues=list(v.issues))


def _build_hallucination_schema(h: HallucinationReport | None) -> HallucinationReportSchema | None:
    if h is None:
        return None
    return HallucinationReportSchema(
        risk_level=h.risk_level,
        grounded_ratio=h.grounded_ratio,
        ungrounded_claims=list(h.ungrounded_claims),
        grounded_claims=list(h.grounded_claims),
    )


def _build_confidence_schema(c: ConfidenceBreakdown | None) -> ConfidenceBreakdownSchema | None:
    if c is None:
        return None
    return ConfidenceBreakdownSchema(
        score=c.score,
        label=c.label,
        top_source_relevance=c.top_source_relevance,
        avg_source_relevance=c.avg_source_relevance,
        source_coverage=c.source_coverage,
        answer_groundedness=c.answer_groundedness,
        hallucination_penalty=c.hallucination_penalty,
        verification_adjustment=c.verification_adjustment,
        explanation=c.explanation,
    )


def _response_to_schema(rag_response: RAGResponse) -> ChatResponseSchema:
    """Convert a domain RAGResponse to the API schema."""
    return ChatResponseSchema(
        question=rag_response.question,
        answer=rag_response.answer,
        sources=[RetrievalSourceSchema.model_validate(s) for s in rag_response.sources],
        confidence_score=rag_response.confidence_score,
        response_time_seconds=rag_response.response_time_seconds,
        retrieval_time_seconds=rag_response.retrieval_time_seconds,
        prompt_build_time_seconds=rag_response.prompt_build_time_seconds,
        llm_generation_time_seconds=rag_response.llm_generation_time_seconds,
        total_request_time_seconds=rag_response.total_request_time_seconds,
        is_cached=rag_response.is_cached,
        model=rag_response.model,
        rewritten_question=rag_response.rewritten_question,
        verification=_build_verification_schema(rag_response.verification),
        hallucination_report=_build_hallucination_schema(rag_response.hallucination_report),
        followup_questions=list(rag_response.followup_questions),
        confidence_explanation=_build_confidence_schema(rag_response.confidence_explanation),
        is_multi_doc_synthesis=rag_response.is_multi_doc_synthesis,
        adaptive_top_k=rag_response.adaptive_top_k,
    )


@router.post("/chat", response_model=ChatResponseSchema, summary="Generate a grounded answer (Blocking)")
async def chat(
    payload: ChatRequestSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer", "Operator"])),
    container: AppContainer = Depends(get_container),
) -> ChatResponseSchema:
    """Answer a question using the full advanced RAG pipeline with all enrichments."""
    try:
        rag_response = await run_in_threadpool(
            container.rag_service.answer,
            payload.question,
            payload.metadata_filter,
            payload.top_k,
            payload.collection,
            payload.chat_id,
        )
    except ConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Ollama local LLM service is offline or unreachable: {exc}",
        ) from exc
    except Exception as exc:
        container.logger.exception("Chat endpoint failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred during chat generation: {str(exc)}",
        ) from exc

    with container.sqlite_session_factory() as session:
        log_audit_event(
            session=session,
            user_id=current_user.id,
            username=current_user.username,
            action="CHAT_REQUEST",
            resource_type="chat",
            resource_id=payload.chat_id,
            details={"collection": payload.collection, "question": payload.question[:100]},
        )

    return _response_to_schema(rag_response)


@router.post("/chat/stream", summary="Generate a grounded answer (SSE Streaming)")
async def chat_stream(
    payload: ChatRequestSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer", "Operator"])),
    container: AppContainer = Depends(get_container),
) -> StreamingResponse:
    """Stream tokens via SSE; enrichment events (verification, hallucination, followup) follow after 'done'."""

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            stream_gen = container.rag_service.answer_stream(
                question=payload.question,
                metadata_filter=payload.metadata_filter,
                top_k=payload.top_k,
                collection=payload.collection,
                chat_id=payload.chat_id,
            )
            for item in stream_gen:
                event_name = item.get("event", "message")
                data_json = json.dumps(item.get("data", {}))
                yield f"event: {event_name}\ndata: {data_json}\n\n"
        except Exception as exc:
            container.logger.exception("Chat streaming failed")
            yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
