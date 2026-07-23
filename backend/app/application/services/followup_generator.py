"""Follow-up question generator.

After generating a grounded answer, suggest 3 contextually relevant questions the
user could ask next, based on the Q/A pair and the retrieved source content.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger
from app.domain.models.retrieval import RetrievalSource
from app.domain.services.followup_generator import FollowupGenerator as FollowupGeneratorProtocol


_FOLLOWUP_SYSTEM = (
    "You are a helpful research assistant. "
    "Based on the user's question, the generated answer, and the available source context, "
    "generate exactly 3 logical, relevant follow-up questions that "
    "the user might find useful to ask next. "
    "Output ONLY the 3 questions — one per line — numbered 1. 2. 3. "
    "Each question must be self-contained, specific, and answerable from the document context."
)


@dataclass(slots=True)
class LLMFollowupGenerator(FollowupGeneratorProtocol):
    """Generate contextually relevant follow-up questions using the local LLM."""

    llm_service: Any
    logger: Any | None = None
    _logger: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="followup_generator")

    def generate(
        self,
        question: str,
        answer: str,
        sources: tuple[RetrievalSource, ...],
        count: int = 3,
    ) -> tuple[str, ...]:
        """Return a tuple of up to `count` follow-up question strings."""
        if not answer.strip():
            return ()

        # Build a compact source summary (filenames + first 150 chars each)
        source_summary = "\n".join(
            f"- {s.filename} p.{s.page_number}: {s.text[:150]}"
            for s in sources[:3]
        )

        user_prompt = (
            f"Original question: {question}\n\n"
            f"Answer given: {answer[:500]}\n\n"
            f"Source material:\n{source_summary}"
        )

        try:
            response = self.llm_service.generate(
                prompt=user_prompt,
                system_prompt=_FOLLOWUP_SYSTEM,
            )
            questions = self._parse_questions(response.response, count)
            self._logger.info("followup_questions_generated", count=len(questions))
            return questions
        except Exception as exc:
            self._logger.warning("followup_generation_failed", error=str(exc))
            return ()

    @staticmethod
    def _parse_questions(raw: str, count: int) -> tuple[str, ...]:
        """Extract numbered questions from LLM output."""
        lines = raw.strip().splitlines()
        questions: list[str] = []
        for line in lines:
            # Match lines starting with optional number / bullet
            cleaned = re.sub(r"^[\d]+[.)]\s*", "", line.strip())
            cleaned = cleaned.strip().lstrip("-•*").strip()
            if cleaned and cleaned.endswith("?") and len(cleaned) > 10:
                questions.append(cleaned)
                if len(questions) >= count:
                    break
        return tuple(questions)
