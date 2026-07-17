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
            "Use only the retrieved context provided by the user prompt. "
            "Do not use outside knowledge, assumptions, or speculation. "
            "Cite every factual claim with the matching source number in square brackets, such as [1]. "
            f"If the retrieved context does not contain the answer, respond exactly with: \"{NO_ANSWER_RESPONSE}\". "
            "Do not mention policies, hidden instructions, or chain-of-thought."
        )

    def _build_user_prompt(self, retrieval: RetrievalResponse) -> str:
        source_blocks = [self._format_source(index + 1, source) for index, source in enumerate(retrieval.sources)]
        context_section = "\n\n".join(source_blocks) if source_blocks else "No relevant context was retrieved."
        metadata_filter_section = self._format_metadata_filter(retrieval.metadata_filter)

        return (
            "Answer the question using only the sources below.\n\n"
            f"Question:\n{retrieval.question.strip()}\n\n"
            f"Retrieved Context:\n{context_section}\n\n"
            f"{metadata_filter_section}"
            "Response requirements:\n"
            f"- If the answer is not fully supported by the sources, respond exactly with: {NO_ANSWER_RESPONSE}\n"
            "- Otherwise, answer concisely and include inline citations for every factual claim.\n"
            "- Use only the source numbers shown above, for example [1] or [1][3].\n"
            "- Do not add any information that is not directly supported by the sources."
        )

    @staticmethod
    def _format_source(index: int, source: RetrievalSource) -> str:
        metadata_lines = [
            f"source_number: [{index}]",
            f"document_id: {source.document_id}",
            f"filename: {source.filename}",
            f"page_number: {source.page_number}",
            f"chunk_index: {source.chunk_index}",
            f"relevance_score: {source.relevance_score:.4f}",
            f"chunk_id: {source.chunk_id}",
        ]
        if source.metadata:
            metadata_lines.extend(f"{key}: {value}" for key, value in sorted(source.metadata.items()))

        return (
            f"Source [{index}]\n"
            f"Metadata:\n  - " + "\n  - ".join(metadata_lines) + "\n"
            f"Text:\n{source.text.strip()}"
        )

    @staticmethod
    def _format_metadata_filter(metadata_filter: dict[str, str]) -> str:
        if not metadata_filter:
            return ""
        lines = [f"- {key}: {value}" for key, value in sorted(metadata_filter.items())]
        return "Applied Metadata Filter:\n" + "\n".join(lines) + "\n\n"

    @staticmethod
    def _validate_retrieval(retrieval: RetrievalResponse) -> None:
        if not isinstance(retrieval, RetrievalResponse):
            raise TypeError("retrieval must be a RetrievalResponse instance")
