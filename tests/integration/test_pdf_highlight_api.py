"""Integration tests for GET /api/v1/documents/{id}/page/{page}/highlight endpoint."""

from __future__ import annotations

from pathlib import Path
import fitz
from fastapi.testclient import TestClient

from app.domain.models.vector_store import VectorRecord
from app.infrastructure.database.models import DocumentORM


def test_pdf_highlight_endpoint(test_client: TestClient, mock_container, tmp_path: Path):
    # 1. Create a sample PDF file in test dataset dir
    pdf_dir = mock_container.settings.dataset_directory
    pdf_dir.mkdir(parents=True, exist_ok=True)
    pdf_file = pdf_dir / "sample_highlight.pdf"

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Operating temperature range: -20C to 70C for controller unit.")
    doc.save(str(pdf_file))
    doc.close()

    # 2. Add document record to SQLite database
    with mock_container.sqlite_session_factory() as session:
        doc_orm = DocumentORM(
            filename="sample_highlight.pdf",
            sha256="fake_sha_highlight_123",
            page_count=1,
            chunk_count=1,
            collection="Engineering",
            status="indexed",
        )
        session.add(doc_orm)
        session.commit()
        doc_id = doc_orm.id

    # 3. Call highlight API
    response = test_client.get(
        f"/api/v1/documents/{doc_id}/page/1/highlight",
        params={"text": "Operating temperature range"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["document_id"] == doc_id
    assert data["page_number"] == 1
    assert data["match_count"] >= 1
    assert len(data["bounding_boxes"]) >= 1
    assert data["bounding_boxes"][0]["page"] == 1


def test_pdf_highlight_not_found(test_client: TestClient):
    response = test_client.get("/api/v1/documents/99999/page/1/highlight?text=sample")
    assert response.status_code == 404
    assert "Document not found" in response.json()["detail"]
