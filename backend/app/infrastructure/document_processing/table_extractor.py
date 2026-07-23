"""Table extraction engine for structured data parsing."""

from __future__ import annotations

import csv
import io
import fitz
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ExtractedTable:
    page_number: int
    bounding_box: list[float]
    rows_count: int
    cols_count: int
    headers: list[str]
    markdown_content: str
    csv_content: str
    cells: list[list[str]] = field(default_factory=list)


class TableExtractor:
    """Parses tabular structures from document pages."""

    def extract_tables_from_page(self, doc: fitz.Document, page_number: int) -> list[ExtractedTable]:
        """Extract all tables from a single document page."""
        page = doc[page_number - 1]
        tables: list[ExtractedTable] = []

        try:
            tabs = page.find_tables()
            for idx, tab in enumerate(tabs):
                extract = tab.extract()
                if not extract or len(extract) == 0:
                    continue

                headers = [str(cell or "").strip() for cell in extract[0]]
                rows = extract[1:] if len(extract) > 1 else []

                # Build Markdown representation
                md_lines = []
                md_lines.append("| " + " | ".join(headers) + " |")
                md_lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
                for r in rows:
                    row_cells = [str(cell or "").strip() for cell in r]
                    md_lines.append("| " + " | ".join(row_cells) + " |")
                markdown_content = "\n".join(md_lines)

                # Build CSV representation
                csv_out = io.StringIO()
                writer = csv.writer(csv_out)
                writer.writerow(headers)
                for r in rows:
                    writer.writerow([str(cell or "").strip() for cell in r])
                csv_content = csv_out.getvalue()

                bbox = list(tab.bbox) if hasattr(tab, "bbox") else [0.0, 0.0, 500.0, 300.0]

                tables.append(
                    ExtractedTable(
                        page_number=page_number,
                        bounding_box=bbox,
                        rows_count=len(extract),
                        cols_count=len(headers),
                        headers=headers,
                        markdown_content=markdown_content,
                        csv_content=csv_content,
                        cells=[headers] + [[str(c or "").strip() for c in r] for r in rows],
                    )
                )
        except Exception:
            pass

        return tables
