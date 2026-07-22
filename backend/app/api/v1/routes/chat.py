"""Chat endpoints for source-grounded answers with RBAC security and conversation memory support."""

from __future__ import annotations

import json
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from app.api.dependencies import get_container
from app.api.schemas import ChatRequestSchema, ChatResponseSchema, RetrievalSourceSchema
from app.application.container import AppContainer
from app.core.security import require_role
from app.infrastructure.database.models import UserORM

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponseSchema, summary="Generate a grounded answer (Blocking)")
async def chat(
    payload: ChatRequestSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer", "Operator"])),
    container: AppContainer = Depends(get_container),
) -> ChatResponseSchema:
    """Answer a question using retrieval, prompt building, and local Ollama model (with role permission check)."""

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

    return ChatResponseSchema(
        question=rag_response.question,
        answer=rag_response.answer,
        sources=[RetrievalSourceSchema.model_validate(source) for source in rag_response.sources],
        confidence_score=rag_response.confidence_score,
        response_time_seconds=rag_response.response_time_seconds,
        retrieval_time_seconds=rag_response.retrieval_time_seconds,
        prompt_build_time_seconds=rag_response.prompt_build_time_seconds,
        llm_generation_time_seconds=rag_response.llm_generation_time_seconds,
        total_request_time_seconds=rag_response.total_request_time_seconds,
        is_cached=rag_response.is_cached,
        model=rag_response.model,
    )


@router.post("/chat/stream", summary="Generate a grounded answer (SSE Streaming)")
async def chat_stream(
    payload: ChatRequestSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer", "Operator"])),
    container: AppContainer = Depends(get_container),
) -> StreamingResponse:
    """Stream response tokens and source metadata via Server-Sent Events (SSE)."""

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            # Yield events from synchronous generator using thread pool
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
