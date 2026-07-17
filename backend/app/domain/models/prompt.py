"""Strongly typed prompt bundle models."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True, frozen=True)
class PromptBundle:
    """Structured prompt payload for Qwen3 generation."""

    model: str
    system_prompt: str
    user_prompt: str
    question: str
    sources_count: int
    metadata_filter: dict[str, str] = field(default_factory=dict)
