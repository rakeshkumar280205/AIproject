"""Confidence score explainer.

Produces a human-readable breakdown of how the composite confidence score was
computed, including individual factor contributions and an English narrative.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import fmean
from typing import Any

from app.core.logging import get_logger
from app.domain.models.rag import ConfidenceBreakdown, HallucinationReport, VerificationResult
from app.domain.models.retrieval import RetrievalSource


_RISK_PENALTY: dict[str, float] = {
    "none": 0.0,
    "low": 0.03,
    "medium": 0.08,
    "high": 0.18,
}

_SCORE_LABELS = [
    (0.85, "Very High"),
    (0.70, "High"),
    (0.55, "Medium"),
    (0.35, "Low"),
    (0.0,  "Very Low"),
]


@dataclass(slots=True)
class ConfidenceExplainer:
    """Build a detailed confidence breakdown from all pipeline signals."""

    logger: Any | None = None
    _logger: Any = field(init=False, default=None)

    def __post_init__(self) -> None:
        self._logger = self.logger or get_logger(service="confidence_explainer")

    def explain(
        self,
        sources: tuple[RetrievalSource, ...],
        answer: str,
        target_top_k: int,
        verification: VerificationResult | None = None,
        hallucination_report: HallucinationReport | None = None,
    ) -> tuple[float, ConfidenceBreakdown]:
        """Return (final_score, ConfidenceBreakdown) with full factor analysis."""
        if not sources or not answer.strip():
            breakdown = ConfidenceBreakdown(
                score=0.0,
                label="Very Low",
                top_source_relevance=0.0,
                avg_source_relevance=0.0,
                source_coverage=0.0,
                answer_groundedness=0.0,
                hallucination_penalty=0.0,
                verification_adjustment=0.0,
                explanation="No sources retrieved or empty answer.",
            )
            return 0.0, breakdown

        # ── Factor 1: Source relevance ─────────────────────────────────────────
        scores = [max(0.0, min(1.0, float(s.relevance_score))) for s in sources]
        top_rel = max(scores) if scores else 0.0
        avg_rel = fmean(scores) if scores else 0.0

        # ── Factor 2: Coverage (sources retrieved vs. requested) ───────────────
        coverage = min(1.0, len(sources) / max(1, target_top_k))

        # ── Factor 3: Answer groundedness (citation markers present) ──────────
        groundedness = 1.0 if "[" in answer and "]" in answer else 0.8

        # ── Factor 4: Hallucination penalty ───────────────────────────────────
        h_penalty = 0.0
        if hallucination_report:
            h_penalty = _RISK_PENALTY.get(hallucination_report.risk_level, 0.0)

        # ── Factor 5: Verification adjustment ─────────────────────────────────
        v_adjustment = 0.0
        if verification:
            # Positive adjustment for high verification, negative for low
            v_adjustment = round((verification.score - 0.5) * 0.15, 4)

        # ── Weighted composite ─────────────────────────────────────────────────
        raw = (
            (0.35 * top_rel)
            + (0.25 * avg_rel)
            + (0.15 * coverage)
            + (0.15 * groundedness)
            + v_adjustment
            - h_penalty
        )
        final_score = round(max(0.0, min(1.0, raw)), 4)

        label = self._label(final_score)
        explanation = self._narrative(
            label, top_rel, avg_rel, coverage, groundedness, h_penalty, v_adjustment, sources
        )

        breakdown = ConfidenceBreakdown(
            score=final_score,
            label=label,
            top_source_relevance=round(top_rel, 4),
            avg_source_relevance=round(avg_rel, 4),
            source_coverage=round(coverage, 4),
            answer_groundedness=round(groundedness, 4),
            hallucination_penalty=round(h_penalty, 4),
            verification_adjustment=round(v_adjustment, 4),
            explanation=explanation,
        )

        self._logger.debug("confidence_explained", score=final_score, label=label)
        return final_score, breakdown

    @staticmethod
    def _label(score: float) -> str:
        for threshold, label in _SCORE_LABELS:
            if score >= threshold:
                return label
        return "Very Low"

    @staticmethod
    def _narrative(
        label: str,
        top_rel: float,
        avg_rel: float,
        coverage: float,
        groundedness: float,
        h_penalty: float,
        v_adj: float,
        sources: tuple[RetrievalSource, ...],
    ) -> str:
        parts: list[str] = [f"{label} confidence:"]
        parts.append(
            f"top source relevance {top_rel:.2f}, "
            f"average relevance {avg_rel:.2f} across {len(sources)} chunks."
        )
        if coverage < 1.0:
            parts.append(f"Source coverage is partial ({coverage:.0%}).")
        if groundedness < 1.0:
            parts.append("Answer lacks inline citation markers.")
        if h_penalty > 0.05:
            parts.append(f"Hallucination risk detected (penalty -{h_penalty:.2f}).")
        if v_adj > 0.03:
            parts.append("Verification passed — confidence boosted.")
        elif v_adj < -0.03:
            parts.append("Verification flagged issues — confidence reduced.")
        return " ".join(parts)
