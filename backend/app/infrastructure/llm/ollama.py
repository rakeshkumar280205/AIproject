"""Ollama-backed LLM and embedding factory helpers."""

from __future__ import annotations

from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.llms.ollama import Ollama

from app.infrastructure.config import Settings


def create_ollama_llm(settings: Settings) -> Ollama:
    """Create the configured Ollama chat model."""

    return Ollama(
        model=settings.ollama_llm_model,
        base_url=settings.ollama_base_url,
        request_timeout=600.0,
        temperature=0.1,
        additional_kwargs={
            "num_predict": 350,
        },
    )


def create_ollama_embedding_model(settings: Settings) -> OllamaEmbedding:
    """Create the configured Ollama embedding model."""

    return OllamaEmbedding(
        model_name=settings.ollama_embedding_model,
        base_url=settings.ollama_base_url,
        request_timeout=600.0,
    )
