"""Multi-document synthesis service.

When retrieved sources span ≥ 2 distinct documents, this service builds a
cross-document synthesis prompt that explicitly compares, contrasts, or combines
findings from multiple documents rather than answering from each in isolation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger
from app.domain.models.retrieval import RetrievalSource


_SYNTHESIS_SYSTEM = (
    "You are a senior technical analyst with expertise in synthesizing information "
    "from multiple documents. "
    "You will receive excerpts from MULTIPLE distinct source documents. "
    "Synthesize the key information into a unified, coherent answer. "
    "Explicitly note agreements, differences, or complementary details across documents. "
    "Cite sources using [Document Name] notation. "
    "Be concise (max 300 words). "
    "Do not speculate beyond the provided sources."
)


@dataclass(slots=True)
class MultiDocSynthesizer:
    """Synthesize answers that span multiple distinct documents."""

    llm_service: Any
    logger: Any | None = None
    min_docs_for_synthesis: int = 2   # Only synthesize if ≥ this many distinct docs
    _logger: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="multi_doc_synthesizer")

    def should_synthesize(self, sources: tuple[RetrievalSource, ...]) -> bool:
        """Check whether sources span multiple distinct document files."""
        unique_docs = {s.filename for s in sources}
        return len(unique_docs) >= self.min_docs_for_synthesis

    def synthesize(
        self,
        question: str,
        sources: tuple[RetrievalSource, ...],
    ) -> tuple[str, bool]:
        """Return (synthesized_answer, is_multi_doc) — falls back gracefully."""
        unique_docs = {s.filename for s in sources}
        if len(unique_docs) < self.min_docs_for_synthesis:
            return "", False

        # Group sources by document
        doc_sections: dict[str, list[str]] = {}
        for source in sources:
            doc_sections.setdefault(source.filename, []).append(
                f"[Page {source.page_number}]: {source.text[:400]}"
            )

        context_parts: list[str] = []
        for doc_name, excerpts in doc_sections.items():
            context_parts.append(
                f"=== Document: {doc_name} ===\n" + "\n".join(excerpts[:2])
            )

        context = "\n\n".join(context_parts)

        user_prompt = (
            f"Question: {question}\n\n"
            f"Sources from {len(unique_docs)} documents:\n{context[:3000]}"
        )

        try:
            response = self.llm_service.generate(
                prompt=user_prompt,
                system_prompt=_SYNTHESIS_SYSTEM,
            )
            answer = response.response.strip()
            self._logger.info(
                "multi_doc_synthesis_complete",
                docs=len(unique_docs),
                answer_length=len(answer),
            )
            return answer, True
        except Exception as exc:
            self._logger.warning("multi_doc_synthesis_failed", error=str(exc))
            return "", False
