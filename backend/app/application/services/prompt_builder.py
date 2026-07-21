"""Prompt builder for Qwen3 source-grounded generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.logging import get_logger
from app.domain.models.prompt import PromptBundle
from app.domain.models.retrieval import RetrievalResponse, RetrievalSource
from app.domain.services.prompt_builder import PromptBuilder as PromptBuilderProtocol


NO_ANSWER_RESPONSE = "I could not find this information in the available documents."


@dataclass(slots=True)
class Qwen3PromptBuilder(PromptBuilderProtocol):
    """Build prompts that force grounded, source-cited answers for Qwen3.

    Prompt engineering choices:
    - Put the no-hallucination policy in the system prompt so it applies to every answer.
    - Limit the user prompt to retrieved evidence only, with numbered sources for citations.
    - Require inline citations using source numbers to keep answers auditable.
    - Define an exact fallback sentence so the model has a deterministic refusal path.
    """

    model_name: str = "qwen3"
    logger: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="prompt_builder")

    def build(self, retrieval: RetrievalResponse) -> PromptBundle:
        """Build a source-grounded prompt bundle for Qwen3."""

        self._validate_retrieval(retrieval)
        prompt_logger = self._logger.bind(question=retrieval.question, sources_count=len(retrieval.sources))
        prompt_logger.info("prompt_build_started")

        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(retrieval)
        bundle = PromptBundle(
            model=self.model_name,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            question=retrieval.question,
            sources_count=len(retrieval.sources),
            metadata_filter=dict(retrieval.metadata_filter),
        )

        prompt_logger.info("prompt_build_completed")
        return bundle

    @staticmethod
    def _build_system_prompt() -> str:
        return (
            "You are a precise enterprise assistant running on Qwen3. "
            "Provide a direct, concise response immediately. Do not generate internal thinking, reasoning steps, or chain-of-thought tokens. "
            "Use only the retrieved context provided by the user prompt. "
            "Do not use outside knowledge, assumptions, or speculation. "
            "Cite every factual claim with the matching source number in square brackets, such as [1]. "
            f"If the retrieved context does not contain the answer, respond exactly with: \"{NO_ANSWER_RESPONSE}\". "
            "Do not mention policies, hidden instructions, or chain-of-thought."
        )

    def _build_user_prompt(self, retrieval: RetrievalResponse) -> str:
        source_blocks = [self._format_source(index + 1, source) for index, source in enumerate(retrieval.sources)]
        context_section = "\n\n".join(source_blocks) if source_blocks else "No relevant context was retrieved."
        
        # Cap context section size to prevent context overflow (max 3500 chars)
        if len(context_section) > 3500:
            context_section = context_section[:3500] + "\n[Context Truncated]"

        return (
            f"Question: {retrieval.question.strip()}\n\n"
            f"Context:\n{context_section}\n\n"
            "Instructions:\n"
            "- Answer concisely using only the context above with citations like [1].\n"
            f"- If unsupported by context, respond exactly with: {NO_ANSWER_RESPONSE}"
        )

    @staticmethod
    def _format_source(index: int, source: RetrievalSource) -> str:
        # Strip excessive internal whitespace from chunk text
        clean_text = " ".join(source.text.split())
        return f"[{index}] File: {source.filename} | Page: {source.page_number}\n{clean_text}"

    @staticmethod
    def _validate_retrieval(retrieval: RetrievalResponse) -> None:
        if not isinstance(retrieval, RetrievalResponse):
            raise TypeError("retrieval must be a RetrievalResponse instance")
