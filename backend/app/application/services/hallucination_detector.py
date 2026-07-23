"""Hallucination detection via claim extraction and source cross-referencing.

Strategy:
  1. Extract atomic factual claims from the answer using simple sentence splitting + LLM.
  2. For each claim, check if it is lexically or semantically supported by any source chunk.
  3. Classify grounded vs. ungrounded and compute grounded_ratio.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger
from app.domain.models.rag import HallucinationReport
from app.domain.models.retrieval import RetrievalSource
from app.domain.services.hallucination_detector import HallucinationDetector as HallucinationDetectorProtocol


_CLAIM_EXTRACTION_SYSTEM = (
    "You are an analytical claim extractor. "
    "Extract all distinct factual claims from the provided text into a JSON array of strings. "
    "Include only standalone factual assertions (dates, numbers, specs, actions, causal statements). "
    'Respond ONLY with a valid JSON array, e.g. ["claim 1", "claim 2"]. '
    "Max 8 claims."
)


@dataclass(slots=True)
class LLMHallucinationDetector(HallucinationDetectorProtocol):
    """Detect ungrounded claims in the generated answer."""

    llm_service: Any
    logger: Any | None = None
    similarity_threshold: float = 0.30   # Fraction of claim words that must appear in sources
    _logger: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="hallucination_detector")

    def detect(
        self,
        answer: str,
        sources: tuple[RetrievalSource, ...],
    ) -> HallucinationReport:
        """Cross-reference extracted claims against source text."""
        if not answer.strip() or not sources:
            return HallucinationReport(
                risk_level="none",
                grounded_ratio=1.0,
                ungrounded_claims=(),
                grounded_claims=(),
            )

        claims = self._extract_claims(answer)
        if not claims:
            return HallucinationReport(
                risk_level="none",
                grounded_ratio=1.0,
                ungrounded_claims=(),
                grounded_claims=(),
            )

        # Combine all source text into a searchable corpus
        corpus = " ".join(s.text.lower() for s in sources)

        grounded: list[str] = []
        ungrounded: list[str] = []

        for claim in claims:
            if self._is_grounded(claim, corpus):
                grounded.append(claim)
            else:
                ungrounded.append(claim)

        total = len(claims)
        grounded_ratio = len(grounded) / total if total > 0 else 1.0
        risk_level = self._classify_risk(grounded_ratio)

        self._logger.info(
            "hallucination_detection_complete",
            total_claims=total,
            grounded=len(grounded),
            ungrounded=len(ungrounded),
            risk=risk_level,
        )

        return HallucinationReport(
            risk_level=risk_level,
            grounded_ratio=round(grounded_ratio, 3),
            ungrounded_claims=tuple(ungrounded),
            grounded_claims=tuple(grounded),
        )

    def _extract_claims(self, answer: str) -> list[str]:
        """Use LLM to extract atomic claims; fall back to sentence splitting."""
        try:
            response = self.llm_service.generate(
                prompt=f"Answer:\n{answer[:600]}",
                system_prompt=_CLAIM_EXTRACTION_SYSTEM,
            )
            raw_lines = response.response.strip().splitlines()
            claims = [
                line.strip().lstrip("-•*0123456789). ")
                for line in raw_lines
                if line.strip() and len(line.strip()) > 10
            ]
            return claims[:8]
        except Exception:
            # Fallback: split on sentence boundaries
            sentences = re.split(r"(?<=[.!?])\s+", answer)
            return [s.strip() for s in sentences if len(s.strip()) > 15][:8]

    def _is_grounded(self, claim: str, corpus: str) -> bool:
        """Check if enough claim words appear in the source corpus (lexical overlap)."""
        claim_words = set(
            w.lower()
            for w in re.findall(r"\b[a-z]{4,}\b", claim.lower())
        )
        if not claim_words:
            return True   # Very short / numeric claims pass by default
        matched = sum(1 for w in claim_words if w in corpus)
        return (matched / len(claim_words)) >= self.similarity_threshold

    @staticmethod
    def _classify_risk(grounded_ratio: float) -> str:
        if grounded_ratio >= 0.90:
            return "none"
        if grounded_ratio >= 0.75:
            return "low"
        if grounded_ratio >= 0.50:
            return "medium"
        return "high"
