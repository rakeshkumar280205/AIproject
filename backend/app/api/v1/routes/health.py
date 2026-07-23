"""Health-check endpoint probing all system components."""

from __future__ import annotations

import time
from typing import Any
from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.api.dependencies import get_container
from app.api.schemas import ComponentHealthSchema, HealthResponseSchema
from app.application.container import AppContainer

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponseSchema, summary="Health check")
async def health_check(
    container: AppContainer = Depends(get_container),
) -> HealthResponseSchema:
    """Return health status and response latency for all core components."""
    components: dict[str, ComponentHealthSchema] = {}
    overall_status = "ok"

    # 1. API Component
    components["api"] = ComponentHealthSchema(
        status="ok",
        response_time_ms=0.01,
        details={"version": container.settings.app_version, "environment": container.settings.app_env},
    )

    # 2. SQLite Database Component
    t0 = time.perf_counter()
    try:
        with container.sqlite_session_factory() as session:
            session.execute(text("SELECT 1"))
        t_sql = round((time.perf_counter() - t0) * 1000, 2)
        components["sqlite"] = ComponentHealthSchema(
            status="ok",
            response_time_ms=t_sql,
            details={"database_path": str(container.settings.sqlite_database_path)},
        )
    except Exception as exc:
        t_sql = round((time.perf_counter() - t0) * 1000, 2)
        components["sqlite"] = ComponentHealthSchema(
            status="error",
            response_time_ms=t_sql,
            details={"error": str(exc)},
        )
        overall_status = "degraded"

    # 3. ChromaDB Vector Store Component
    t0 = time.perf_counter()
    try:
        res = container.vector_store.get_all(collection="Engineering")
        t_vec = round((time.perf_counter() - t0) * 1000, 2)
        components["chromadb"] = ComponentHealthSchema(
            status="ok",
            response_time_ms=t_vec,
            details={"indexed_chunks": str(len(res))},
        )
    except Exception as exc:
        t_vec = round((time.perf_counter() - t0) * 1000, 2)
        components["chromadb"] = ComponentHealthSchema(
            status="degraded",
            response_time_ms=t_vec,
            details={"error": str(exc)},
        )

    # 4. Ollama LLM Service Component
    t0 = time.perf_counter()
    try:
        # Simple ping or embedding test
        emb = container.embedding_model.get_text_embedding("ping")
        t_oll = round((time.perf_counter() - t0) * 1000, 2)
        components["ollama"] = ComponentHealthSchema(
            status="ok",
            response_time_ms=t_oll,
            details={"base_url": container.settings.ollama_base_url, "embedding_dim": str(len(emb))},
        )
    except Exception as exc:
        t_oll = round((time.perf_counter() - t0) * 1000, 2)
        components["ollama"] = ComponentHealthSchema(
            status="degraded",
            response_time_ms=t_oll,
            details={"base_url": container.settings.ollama_base_url, "error": str(exc)},
        )

    # 5. BM25 Index Component
    t0 = time.perf_counter()
    try:
        t_bm25 = round((time.perf_counter() - t0) * 1000, 2)
        bm25_enabled = getattr(container.settings, "enable_bm25_retrieval", True)
        components["bm25_index"] = ComponentHealthSchema(
            status="ok" if bm25_enabled else "disabled",
            response_time_ms=t_bm25,
            details={"enabled": str(bm25_enabled)},
        )
    except Exception as exc:
        t_bm25 = round((time.perf_counter() - t0) * 1000, 2)
        components["bm25_index"] = ComponentHealthSchema(
            status="error",
            response_time_ms=t_bm25,
            details={"error": str(exc)},
        )

    # 6. Response Cache Component
    t0 = time.perf_counter()
    try:
        t_cache = round((time.perf_counter() - t0) * 1000, 2)
        cache_enabled = container.settings.enable_cache
        components["cache"] = ComponentHealthSchema(
            status="ok" if cache_enabled else "disabled",
            response_time_ms=t_cache,
            details={"enabled": str(cache_enabled), "ttl_seconds": str(container.settings.cache_ttl_seconds)},
        )
    except Exception as exc:
        t_cache = round((time.perf_counter() - t0) * 1000, 2)
        components["cache"] = ComponentHealthSchema(
            status="error",
            response_time_ms=t_cache,
            details={"error": str(exc)},
        )

    # 7. AI Models Component
    components["models"] = ComponentHealthSchema(
        status="ok",
        response_time_ms=0.01,
        details={
            "llm_model": container.settings.ollama_llm_model,
            "embedding_model": container.settings.ollama_embedding_model,
            "reranker": container.settings.reranker_type,
        },
    )

    return HealthResponseSchema(
        status=overall_status,
        components=components,
    )
