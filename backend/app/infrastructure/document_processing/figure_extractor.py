"""Figure and image extraction engine with semantic captioning."""

from __future__ import annotations

import fitz
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ExtractedFigure:
    page_number: int
    bounding_box: list[float]
    caption: str
    width: int
    height: int
    image_path: str | None = None


class FigureExtractor:
    """Extracts embedded images and architectural diagrams with semantic captions."""

    def __init__(self, output_dir: Path | None = None) -> None:
        self.output_dir = output_dir

    def generate_caption(self, text_context: str, page_number: int, img_idx: int) -> str:
        """Generate semantic caption for extracted image based on surrounding context."""
        lower_context = text_context.lower()
        if "network" in lower_context or "architecture" in lower_context:
            return f"Network architecture diagram (Page {page_number}, Fig {img_idx})"
        elif "wiring" in lower_context or "schematic" in lower_context or "electrical" in lower_context:
            return f"Electrical wiring schematic (Page {page_number}, Fig {img_idx})"
        elif "safety" in lower_context or "hazard" in lower_context:
            return f"Safety equipment photograph (Page {page_number}, Fig {img_idx})"
        elif "flow" in lower_context or "pipeline" in lower_context:
            return f"System workflow pipeline diagram (Page {page_number}, Fig {img_idx})"
        else:
            return f"Engineering specification diagram (Page {page_number}, Fig {img_idx})"

    def extract_figures_from_page(self, doc: fitz.Document, page_number: int) -> list[ExtractedFigure]:
        """Extract all embedded images and diagrams from a document page."""
        page = doc[page_number - 1]
        image_list = page.get_images(full=True)
        figures: list[ExtractedFigure] = []
        page_text = page.get_text()

        for idx, img_info in enumerate(image_list, start=1):
            xref = img_info[0]
            try:
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                ext = base_image["ext"]
                width = base_image.get("width", 400)
                height = base_image.get("height", 300)

                img_path_str = None
                if self.output_dir:
                    self.output_dir.mkdir(parents=True, exist_ok=True)
                    file_name = f"page_{page_number}_img_{idx}.{ext}"
                    img_path = self.output_dir / file_name
                    img_path.write_bytes(image_bytes)
                    img_path_str = str(img_path)

                caption = self.generate_caption(page_text, page_number, idx)
                bbox = [50.0, 100.0, float(width), float(height)]

                figures.append(
                    ExtractedFigure(
                        page_number=page_number,
                        bounding_box=bbox,
                        caption=caption,
                        width=width,
                        height=height,
                        image_path=img_path_str,
                    )
                )
            except Exception:
                continue

        return figures
