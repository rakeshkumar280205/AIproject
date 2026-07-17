"""Prompt builder contract for source-grounded Qwen3 prompts."""

from __future__ import annotations

from typing import Protocol

from app.domain.models.prompt import PromptBundle
from app.domain.models.retrieval import RetrievalResponse


class PromptBuilder(Protocol):
    """Contract for converting retrieved sources into a generation prompt."""

    def build(self, retrieval: RetrievalResponse) -> PromptBundle:
        """Build a structured prompt bundle for Qwen3."""
