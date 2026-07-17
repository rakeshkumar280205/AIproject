"""Chat endpoint for source-grounded Qwen3 answers."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool

from app.api.dependencies import get_container
from app.api.schemas import ChatRequestSchema, ChatResponseSchema, RetrievalSourceSchema
from app.application.container import AppContainer

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponseSchema, summary="Generate a grounded answer")
async def chat(
    payload: ChatRequestSchema,
    container: AppContainer = Depends(get_container),
) -> ChatResponseSchema:
    """Answer a question using retrieval, prompt building, and the local Qwen3 model."""

    rag_response = await run_in_threadpool(
        container.rag_service.answer,
        payload.question,
        payload.metadata_filter,
        payload.top_k,
    )
    return ChatResponseSchema(
        question=rag_response.question,
        answer=rag_response.answer,
        sources=[RetrievalSourceSchema.model_validate(source) for source in rag_response.sources],
        confidence_score=rag_response.confidence_score,
        response_time_seconds=rag_response.response_time_seconds,
        model=rag_response.model,
    )
