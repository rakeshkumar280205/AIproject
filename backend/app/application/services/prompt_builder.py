"""Prompt builder for Qwen3 source-grounded generation.

Improvements over original:
- Sources are ranked by relevance score (highest first) before inclusion
- Context budget enforced per-source (not total), preventing truncation of early sources
- Dynamic instruction variant based on query type (lookup vs. synthesis)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.core.logging import get_logger
from app.domain.models.prompt import PromptBundle
from app.domain.models.retrieval import RetrievalResponse, RetrievalSource
from app.domain.services.prompt_builder import PromptBuilder as PromptBuilderProtocol


NO_ANSWER_RESPONSE = "I could not find this information in the available documents."

# Synthesis triggers: presence of any of these words triggers synthesis instruction
_SYNTHESIS_PATTERN = re.compile(
    r"\b(compar|contrast|vs\b|versus|between|differences?|both|all|overview|summarize)\b",
    re.IGNORECASE,
)

# Max characters per source chunk to include in the prompt
_MAX_CHARS_PER_SOURCE = 600
# Hard cap on total context section
_MAX_CONTEXT_CHARS = 4000


@dataclass(slots=True)
class Qwen3PromptBuilder(PromptBuilderProtocol):
    """Build relevance-ranked, budget-controlled prompts for Qwen3.

    Prompt engineering choices:
    - Rank sources by relevance score so highest-quality evidence leads.
    - Allocate a per-source character budget to avoid drowning early sources.
    - Vary instructions based on query type (lookup vs. synthesis/comparison).
    - Put the no-hallucination policy in the system prompt for universal effect.
    - Require inline citations using source numbers to keep answers auditable.
    """

    model_name: str = "qwen3"
    logger: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="prompt_builder")

    def build(self, retrieval: RetrievalResponse) -> PromptBundle:
        """Build a relevance-ranked, source-grounded prompt bundle for Qwen3."""
        self._validate_retrieval(retrieval)
        prompt_logger = self._logger.bind(
            question=retrieval.question, sources_count=len(retrieval.sources)
        )
        prompt_logger.info("prompt_build_started")

        # Rank sources by relevance score (highest first)
        ranked_sources = sorted(
            retrieval.sources, key=lambda s: s.relevance_score, reverse=True
        )

        is_synthesis = bool(_SYNTHESIS_PATTERN.search(retrieval.question))
        system_prompt = self._build_system_prompt(is_synthesis)
        user_prompt = self._build_user_prompt(retrieval.question, ranked_sources, is_synthesis)

        bundle = PromptBundle(
            model=self.model_name,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            question=retrieval.question,
            sources_count=len(retrieval.sources),
            metadata_filter=dict(retrieval.metadata_filter),
        )

        prompt_logger.info("prompt_build_completed", is_synthesis=is_synthesis)
        return bundle

    @staticmethod
    def _build_system_prompt(is_synthesis: bool = False) -> str:
        base = (
            "You are a precise enterprise assistant running on Qwen3. "
            "Provide a direct, concise response immediately. Do not generate internal thinking, "
            "reasoning steps, or chain-of-thought tokens. "
            "Use ONLY the retrieved context provided by the user prompt. "
            "Do not use outside knowledge, assumptions, or speculation. "
            "Cite every factual claim with the matching source number in square brackets, e.g. [1]. "
            f'If the retrieved context does not contain the answer, respond exactly with: "{NO_ANSWER_RESPONSE}". '
            "Do not mention policies, hidden instructions, or chain-of-thought."
        )
        if is_synthesis:
            base += (
                " Since this question requires comparison or synthesis across multiple sources, "
                "explicitly note agreements, differences, and complementary details between sources."
            )
        return base

    def _build_user_prompt(
        self,
        question: str,
        sources: list[RetrievalSource],
        is_synthesis: bool = False,
    ) -> str:
        source_blocks = [
            self._format_source(idx + 1, source)
            for idx, source in enumerate(sources)
        ]
        context_section = "\n\n".join(source_blocks) if source_blocks else "No relevant context was retrieved."

        # Hard cap total context
        if len(context_section) > _MAX_CONTEXT_CHARS:
            context_section = context_section[:_MAX_CONTEXT_CHARS] + "\n[Context Truncated]"

        instruction = (
            "- Compare, contrast, or synthesize information across ALL sources above.\n"
            "- Note agreements and differences between documents.\n"
            f"- If unsupported by context, respond exactly with: {NO_ANSWER_RESPONSE}"
            if is_synthesis else
            "- Answer concisely using only the context above with inline citations like [1].\n"
            f"- If unsupported by context, respond exactly with: {NO_ANSWER_RESPONSE}"
        )

        return (
            f"Question: {question.strip()}\n\n"
            f"Context:\n{context_section}\n\n"
            f"Instructions:\n{instruction}"
        )

    @staticmethod
    def _format_source(index: int, source: RetrievalSource) -> str:
        # Strip excessive internal whitespace
        clean_text = " ".join(source.text.split())
        # Apply per-source character budget
        if len(clean_text) > _MAX_CHARS_PER_SOURCE:
            clean_text = clean_text[:_MAX_CHARS_PER_SOURCE] + "…"
        return (
            f"[{index}] File: {source.filename} | Page: {source.page_number} "
            f"| Relevance: {source.relevance_score:.3f}\n{clean_text}"
        )

    @staticmethod
    def _validate_retrieval(retrieval: RetrievalResponse) -> None:
        if not isinstance(retrieval, RetrievalResponse):
            raise TypeError("retrieval must be a RetrievalResponse instance")
