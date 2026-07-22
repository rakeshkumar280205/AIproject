"""Domain service protocol for query rewriting."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class QueryRewriter(Protocol):
    """Rewrite an ambiguous user query into an optimal retrieval query."""

    def rewrite(self, question: str, context_hint: str = "") -> str:
        """Return a well-formed retrieval query from the original question."""
        ...

    def generate_hyde(self, question: str) -> str:
        """Generate a Hypothetical Document Embedding passage for the question."""
        ...
