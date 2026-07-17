"""Strongly typed vector store payload and result models."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True, frozen=True)
class VectorRecord:
    """A single vector store record to add or update."""

    id: str
    embedding: list[float]
    text: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class VectorMatch:
    """A single vector store search result."""

    id: str
    score: float
    text: str
    metadata: dict[str, str] = field(default_factory=dict)
