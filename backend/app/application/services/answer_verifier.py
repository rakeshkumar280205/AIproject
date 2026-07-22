"""Self-evaluation answer verifier.

Sends a structured critique prompt to the LLM and parses the faithfulness score.
Runs in the background after generation — does not block streaming tokens.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.core.logging import get_logger
from app.domain.models.rag import VerificationResult
from app.domain.models.retrieval import RetrievalSource


_VERIFY_SYSTEM = (
    "You are a rigorous answer quality evaluator. "
    "Given a question, an answer, and retrieved source passages, evaluate the answer. "
    "Respond ONLY with a JSON object (no markdown, no explanation) with these keys:\n"
    '  "score": float between 0.0 (completely unfaithful) and 1.0 (perfectly faithful)\n'
    '  "is_faithful": boolean — true if every claim is supported by the sources\n'
    '  "issues": array of strings — each issue detected (empty array if none)\n'
    "Focus on: (1) factual accuracy vs. sources, (2) claims not present in context, "
    "(3) hallucinated specifics."
)


@dataclass(slots=True)
class LLMAnswerVerifier:
    """Evaluate the generated answer against retrieved sources using the LLM."""

    llm_service: Any
    logger: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="answer_verifier")

    def verify(
        self,
        question: str,
        answer: str,
        sources: tuple[RetrievalSource, ...],
    ) -> VerificationResult:
        """Return a VerificationResult with score and issues list."""
        if not sources or not answer.strip():
            return VerificationResult(score=0.5, is_faithful=True, issues=())

        # Build compact source context (first 300 chars per source)
        source_text = "\n".join(
            f"[{i + 1}] {s.filename} p.{s.page_number}: {s.text[:300]}"
            for i, s in enumerate(sources)
        )

        user_prompt = (
            f"Question: {question}\n\n"
            f"Answer to evaluate:\n{answer[:800]}\n\n"
            f"Retrieved sources:\n{source_text[:1500]}"
        )

        try:
            response = self.llm_service.generate(
                prompt=user_prompt,
                system_prompt=_VERIFY_SYSTEM,
            )
            result = self._parse_response(response.response)
            self._logger.info(
                "answer_verified",
                score=result.score,
                is_faithful=result.is_faithful,
                issues_count=len(result.issues),
            )
            return result
        except Exception as exc:
            self._logger.warning("answer_verification_failed", error=str(exc))
            # Return neutral result on failure — don't block response
            return VerificationResult(score=0.5, is_faithful=True, issues=())

    def _parse_response(self, raw: str) -> VerificationResult:
        """Extract JSON from LLM output, handle markdown fences robustly."""
        # Strip markdown code fences
        cleaned = re.sub(r"```(?:json)?", "", raw).strip()
        # Find first JSON object
        match = re.search(r"\{.*?\}", cleaned, re.DOTALL)
        if not match:
            return VerificationResult(score=0.5, is_faithful=True, issues=())

        try:
            data = json.loads(match.group())
            score = float(data.get("score", 0.5))
            score = max(0.0, min(1.0, score))
            is_faithful = bool(data.get("is_faithful", score >= 0.7))
            issues = tuple(str(i) for i in data.get("issues", [])[:5])
            return VerificationResult(score=score, is_faithful=is_faithful, issues=issues)
        except (json.JSONDecodeError, KeyError, ValueError):
            return VerificationResult(score=0.5, is_faithful=True, issues=())
