"""Strongly typed LLM response models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True, frozen=True)
class LLMGenerationResponse:
    """Structured response returned by a non-streaming LLM call."""

    model: str
    prompt: str
    response: str
    created_at: datetime
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class LLMStreamChunk:
    """Structured chunk emitted during streaming generation."""

    model: str
    prompt: str
    chunk: str
    created_at: datetime
    metadata: dict[str, str] = field(default_factory=dict)
