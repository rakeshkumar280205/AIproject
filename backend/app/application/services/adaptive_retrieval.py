"""Adaptive retrieval top-k selector.

Analyzes query complexity to dynamically select the optimal number of
source chunks to retrieve, balancing recall against latency and context size.

Complexity signals:
  - Word count of question
  - Number of distinct question words (who/what/how/when/why/which/compare/vs)
  - Presence of comparative/synthesis keywords
  - Named entity density (heuristic: capitalized words)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger


_QUESTION_WORDS = frozenset({
    "who", "what", "when", "where", "why", "how", "which", "whose",
})
_SYNTHESIS_KEYWORDS = frozenset({
    "compare", "versus", "vs", "difference", "differences", "between",
    "both", "all", "summarize", "overview", "list", "explain all",
    "what are all", "contrast",
})
_TECHNICAL_PATTERNS = [
    re.compile(r"\b(version|release|spec|requirement|procedure|step|steps)\b", re.I),
    re.compile(r"\b\d+[\.,]\d+\b"),           # version numbers
    re.compile(r"\b[A-Z]{2,}\b"),              # acronyms
]


@dataclass(slots=True)
class AdaptiveRetrievalService:
    """Select optimal top-k based on query complexity analysis."""

    base_top_k: int = 3
    min_top_k: int = 2
    max_top_k: int = 8
    logger: Any | None = None
    _logger: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="adaptive_retrieval")

    def select_top_k(self, question: str, requested_top_k: int | None = None) -> int:
        """Return the adaptive top-k value for this query.

        If the caller explicitly requests a top_k, honour it (clamped to bounds).
        Otherwise, compute from question complexity signals.
        """
        if requested_top_k is not None:
            clamped = max(self.min_top_k, min(self.max_top_k, requested_top_k))
            self._logger.debug("adaptive_topk_explicit", top_k=clamped)
            return clamped

        score = self._complexity_score(question)
        top_k = self._score_to_top_k(score)
        self._logger.debug(
            "adaptive_topk_computed",
            question_preview=question[:50],
            complexity=score,
            top_k=top_k,
        )
        return top_k

    def _complexity_score(self, question: str) -> int:
        """Return an integer complexity score (0–6)."""
        q = question.lower().strip()
        words = q.split()
        score = 0

        # Length signal
        if len(words) >= 12:
            score += 2
        elif len(words) >= 7:
            score += 1

        # Multiple question words → multi-aspect
        q_word_count = sum(1 for w in words if w.rstrip("?") in _QUESTION_WORDS)
        if q_word_count >= 2:
            score += 1

        # Synthesis/comparison keywords
        if any(kw in q for kw in _SYNTHESIS_KEYWORDS):
            score += 2

        # Technical patterns (version numbers, acronyms, procedure mentions)
        if any(pat.search(question) for pat in _TECHNICAL_PATTERNS):
            score += 1

        return score

    def _score_to_top_k(self, score: int) -> int:
        """Map complexity score to top-k value."""
        if score <= 1:
            return self.min_top_k          # 2 — simple lookup
        if score <= 3:
            return self.base_top_k         # 3 — standard
        if score <= 5:
            return min(6, self.max_top_k)  # 6 — multi-concept
        return self.max_top_k              # 8 — synthesis/comparison
