"""Near-duplicate detection and document revision similarity scoring."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DuplicateMatch:
    document_id: int
    similar_document_id: int
    similarity_score: float
    recommendation: str


class NearDuplicateDetector:
    """Detects updated revisions, copied manuals, and near-duplicate content."""

    def compute_jaccard_similarity(self, text1: str, text2: str) -> float:
        """Calculate Jaccard similarity coefficient between two document texts."""
        words1 = set(w.lower() for w in text1.split() if len(w) > 3)
        words2 = set(w.lower() for w in text2.split() if len(w) > 3)
        if not words1 or not words2:
            return 0.0
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        return round(len(intersection) / len(union), 4)

    def detect_duplicates(
        self, target_id: int, target_text: str, candidate_docs: list[tuple[int, str]]
    ) -> list[DuplicateMatch]:
        """Find near-duplicate matches for a target document among candidate documents."""
        matches: list[DuplicateMatch] = []
        for cand_id, cand_text in candidate_docs:
            if cand_id == target_id:
                continue
            sim = self.compute_jaccard_similarity(target_text, cand_text)
            if sim >= 0.70:
                rec = "Consider archiving older revision" if sim < 0.95 else "Identical copy detected"
                matches.append(
                    DuplicateMatch(
                        document_id=target_id,
                        similar_document_id=cand_id,
                        similarity_score=sim,
                        recommendation=rec,
                    )
                )
        return matches
