"""LLM service contract for prompt generation and streaming."""

from __future__ import annotations

from typing import Protocol

from app.domain.models.llm import LLMGenerationResponse, LLMStreamChunk


class LLMService(Protocol):
    """Contract for local Ollama-backed text generation.

    This contract intentionally excludes retrieval behavior so it can stay reusable outside RAG.
    """

    def generate(self, prompt: str, system_prompt: str | None = None) -> LLMGenerationResponse:
        """Generate a structured completion for a prompt."""

    def stream(self, prompt: str, system_prompt: str | None = None) -> tuple[LLMStreamChunk, ...]:
        """Stream a structured completion as chunks."""
