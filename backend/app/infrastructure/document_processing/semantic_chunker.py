"""Semantic Structural Chunker enforcing document hierarchy."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class HierarchicalChunk:
    chunk_index: int
    page_number: int
    text: str
    hierarchy_path: str  # e.g. "Document > Section 1 > Heading 1.2"
    structural_type: str  # Heading, Subheading, Paragraph, Table, Figure
    metadata: dict[str, Any] = field(default_factory=dict)


class SemanticChunker:
    """Structure-aware chunking preserving headings, lists, tables, and paragraphs."""

    HEADING_REGEX = re.compile(r"^#{1,6}\s+.*|^[0-9]{1,2}\.[0-9]{0,2}\s+[A-Z].*", re.MULTILINE)

    def chunk_document_structurally(self, text: str, page_number: int = 1) -> list[HierarchicalChunk]:
        """Parse text into hierarchical chunks respecting structural section headers."""
        chunks: list[HierarchicalChunk] = []
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        current_heading = "General"
        current_subheading = "Introduction"
        chunk_idx = 1

        for p in paragraphs:
            lines = p.split("\n")
            first_line = lines[0].strip()

            if first_line.startswith("# ") or first_line.startswith("1.") or "overview" in first_line.lower():
                current_heading = first_line.lstrip("#").strip()
                structural_type = "Heading"
            elif first_line.startswith("## ") or first_line.startswith("1.1") or "section" in first_line.lower():
                current_subheading = first_line.lstrip("#").strip()
                structural_type = "Subheading"
            elif p.startswith("|") and p.endswith("|"):
                structural_type = "Table"
            elif "figure" in p.lower() or "diagram" in p.lower():
                structural_type = "Figure"
            else:
                structural_type = "Paragraph"

            hierarchy = f"Document > Page {page_number} > {current_heading} > {current_subheading}"

            chunks.append(
                HierarchicalChunk(
                    chunk_index=chunk_idx,
                    page_number=page_number,
                    text=p,
                    hierarchy_path=hierarchy,
                    structural_type=structural_type,
                    metadata={"page": page_number, "hierarchy": hierarchy, "type": structural_type},
                )
            )
            chunk_idx += 1

        return chunks
