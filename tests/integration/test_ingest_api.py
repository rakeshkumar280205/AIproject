"""Integration tests for POST /api/v1/ingest endpoint."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def test_post_ingest_validation(test_client: TestClient):
    # 1. Non-PDF extension
    resp_non_pdf = test_client.post(
        "/api/v1/ingest",
        files={"file": ("test.txt", b"Hello text file", "text/plain")},
    )
    assert resp_non_pdf.status_code == 400
    assert "Only PDF files are supported" in resp_non_pdf.json()["detail"]

    # 2. Invalid content type
    resp_invalid_type = test_client.post(
        "/api/v1/ingest",
        files={"file": ("test.pdf", b"%PDF-1.4 test", "image/png")},
    )
    assert resp_invalid_type.status_code == 400
    assert "Invalid PDF content type" in resp_invalid_type.json()["detail"]

    # 3. Empty PDF file
    resp_empty = test_client.post(
        "/api/v1/ingest",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert resp_empty.status_code == 400
    assert "Uploaded file is empty" in resp_empty.json()["detail"]


def test_post_ingest_successful_pdf(test_client: TestClient, create_sample_pdf: Path):
    pdf_path = create_sample_pdf("ingest_sample.pdf", "Ingestion test document page text.")

    with pdf_path.open("rb") as f:
        response = test_client.post(
            "/api/v1/ingest",
            files={"file": ("ingest_sample.pdf", f, "application/pdf")},
        )

    assert response.status_code == 200
    data = response.json()
    doc = data["document"]
    assert doc["filename"].endswith("ingest_sample.pdf")
    assert doc["page_count"] == 1
    assert doc["chunk_count"] > 0
    assert doc["status"] == "indexed"
    assert "sha256" in doc


def test_post_ingest_duplicate_pdf_sha256(test_client: TestClient, create_sample_pdf: Path):
    pdf_path = create_sample_pdf("duplicate_sample.pdf", "Identical duplicate PDF content for SHA256 test.")

    # First upload - Success
    with pdf_path.open("rb") as f:
        resp_1 = test_client.post(
            "/api/v1/ingest",
            files={"file": ("duplicate_sample.pdf", f, "application/pdf")},
        )
    assert resp_1.status_code == 200

    # Second upload with identical content - Raises IngestionError due to SQLite sha256 unique constraint
    with pdf_path.open("rb") as f:
        resp_2 = test_client.post(
            "/api/v1/ingest",
            files={"file": ("duplicate_sample.pdf", f, "application/pdf")},
        )
    assert resp_2.status_code == 500 or resp_2.status_code == 400
