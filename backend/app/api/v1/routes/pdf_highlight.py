"""PDF citation highlighting endpoint.

Locates the exact bounding boxes of a text excerpt within a specific PDF page
using PyMuPDF search, returning coordinates the frontend can use to draw
highlight overlays on top of the PDF page preview image.
"""

from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool

from app.api.dependencies import get_container
from app.api.schemas import BoundingBoxSchema, HighlightResponseSchema
from app.application.container import AppContainer

router = APIRouter(tags=["documents"])


@router.get(
    "/documents/{document_id}/page/{page_number}/highlight",
    response_model=HighlightResponseSchema,
    summary="Get citation highlight bounding boxes",
    description=(
        "Searches for `text` within the given PDF page and returns the bounding box "
        "rectangles (in PDF points) for each match. The frontend can use these to draw "
        "highlight overlays on the page preview image."
    ),
)
async def get_citation_highlight(
    document_id: int,
    page_number: int,
    text: str = Query(
        ...,
        min_length=3,
        max_length=500,
        description="Text excerpt to search for within the page",
    ),
    container: AppContainer = Depends(get_container),
) -> HighlightResponseSchema:
    """Return bounding boxes for all occurrences of `text` on the given PDF page."""

    document = await run_in_threadpool(
        container.document_repository.get_by_id, document_id
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = container.settings.dataset_directory / document.filename
    if not file_path.exists():
        file_path = Path(document.filename)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="PDF file not found on disk")

    def _find_highlights() -> list[BoundingBoxSchema]:
        doc = fitz.open(file_path)
        try:
            if page_number < 1 or page_number > doc.page_count:
                raise HTTPException(status_code=400, detail="Page number out of range")

            page = doc[page_number - 1]
            boxes: list[BoundingBoxSchema] = []

            # PyMuPDF search_for returns a list of Rect objects
            rects = page.search_for(text, quads=False)
            for rect in rects:
                boxes.append(
                    BoundingBoxSchema(
                        x0=round(rect.x0, 2),
                        y0=round(rect.y0, 2),
                        x1=round(rect.x1, 2),
                        y1=round(rect.y1, 2),
                        page=page_number,
                    )
                )

            # If exact search yielded nothing, try shorter phrase segments
            if not boxes and len(text.split()) > 4:
                # Try searching with first 6 words
                short_text = " ".join(text.split()[:6])
                rects = page.search_for(short_text, quads=False)
                for rect in rects:
                    boxes.append(
                        BoundingBoxSchema(
                            x0=round(rect.x0, 2),
                            y0=round(rect.y0, 2),
                            x1=round(rect.x1, 2),
                            y1=round(rect.y1, 2),
                            page=page_number,
                        )
                    )

            return boxes
        finally:
            doc.close()

    try:
        bounding_boxes = await run_in_threadpool(_find_highlights)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Failed to search PDF: {exc}"
        ) from exc

    return HighlightResponseSchema(
        document_id=document_id,
        page_number=page_number,
        query_text=text,
        bounding_boxes=bounding_boxes,
        match_count=len(bounding_boxes),
    )
