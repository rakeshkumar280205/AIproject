"""LLM-based query rewriting and HyDE passage generation.

Two strategies:
  1. Rewrite: Rephrase short/ambiguous queries into complete retrieval-optimised questions.
  2. HyDE: Generate a hypothetical document snippet to improve dense-retrieval recall.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger


_REWRITE_SYSTEM = (
    "You are a search query optimizer. "
    "Rewrite the user's question into a single, self-contained retrieval query. "
    "Keep it concise (≤ 25 words). "
    "Output ONLY the rewritten query — no explanation, no prefix, no quotes."
)

_HYDE_SYSTEM = (
    "You are a technical writer. "
    "Write a 2-sentence hypothetical excerpt from a document that would answer the user's question. "
    "Output ONLY the excerpt — no explanation, no prefix."
)


@dataclass(slots=True)
class LLMQueryRewriter:
    """Rewrite queries using the local Ollama LLM."""

    llm_service: Any
    logger: Any | None = None
    min_rewrite_length: int = 15   # Only rewrite queries shorter than this
    _logger: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="query_rewriter")

    def rewrite(self, question: str, context_hint: str = "") -> str:
        """Return an expanded, well-formed retrieval query.

        Short, well-formed questions are returned as-is to avoid redundant LLM calls.
        """
        stripped = question.strip()

        # Heuristic: skip rewrite for already-detailed questions (>= 8 words)
        if len(stripped.split()) >= 8 and stripped.endswith("?"):
            self._logger.debug("query_rewrite_skipped", question=stripped[:60])
            return stripped

        try:
            user_prompt = f"Original question: {stripped}"
            if context_hint:
                user_prompt += f"\nConversation context: {context_hint}"
            response = self.llm_service.generate(
                prompt=user_prompt,
                system_prompt=_REWRITE_SYSTEM,
            )
            rewritten = self._clean_output(response.response)
            self._logger.info(
                "query_rewritten",
                original=stripped[:60],
                rewritten=rewritten[:60],
            )
            return rewritten or stripped
        except Exception as exc:
            self._logger.warning("query_rewrite_failed", error=str(exc))
            return stripped

    def generate_hyde(self, question: str) -> str:
        """Generate a HyDE passage — returns empty string on failure (non-blocking)."""
        try:
            response = self.llm_service.generate(
                prompt=f"Question: {question.strip()}",
                system_prompt=_HYDE_SYSTEM,
            )
            passage = self._clean_output(response.response)
            self._logger.debug("hyde_generated", length=len(passage))
            return passage
        except Exception as exc:
            self._logger.warning("hyde_generation_failed", error=str(exc))
            return ""

    @staticmethod
    def _clean_output(raw: str) -> str:
        """Strip leading label patterns like 'Rewritten query: ...'."""
        cleaned = raw.strip()
        # Remove common prefixes that models sometimes add
        cleaned = re.sub(
            r"^(Rewritten( query)?:|Query:|Question:|Result:)\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        return cleaned.strip().strip('"').strip("'")
