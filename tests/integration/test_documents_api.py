"""Integration tests for GET /api/v1/documents and DELETE /api/v1/documents/{id}."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def test_get_documents_empty(test_client: TestClient):
    response = test_client.get("/api/v1/documents")
    assert response.status_code == 200
    data = response.json()
    assert "documents" in data
    assert data["documents"] == []


def test_get_and_delete_documents_flow(test_client: TestClient, create_sample_pdf: Path):
    # 1. Ingest a document
    pdf_path = create_sample_pdf("doc_to_delete.pdf", "Document to be deleted.")
    with pdf_path.open("rb") as f:
        ingest_resp = test_client.post(
            "/api/v1/ingest",
            files={"file": ("doc_to_delete.pdf", f, "application/pdf")},
        )
    assert ingest_resp.status_code == 200
    doc_id = ingest_resp.json()["document"]["id"]

    # 2. List documents -> Should contain 1 document
    list_resp_1 = test_client.get("/api/v1/documents")
    assert list_resp_1.status_code == 200
    docs = list_resp_1.json()["documents"]
    assert len(docs) == 1
    assert docs[0]["id"] == doc_id
    assert docs[0]["filename"].endswith("doc_to_delete.pdf")

    # 3. Delete document
    del_resp = test_client.delete(f"/api/v1/documents/{doc_id}")
    assert del_resp.status_code == 200
    del_data = del_resp.json()
    assert del_data["id"] == doc_id
    assert del_data["deleted"] is True
    assert del_data["message"] == "Document deleted"

    # 4. List documents -> Should be empty
    list_resp_2 = test_client.get("/api/v1/documents")
    assert list_resp_2.status_code == 200
    assert len(list_resp_2.json()["documents"]) == 0

    # 5. Delete again -> Should return 404
    del_resp_404 = test_client.delete(f"/api/v1/documents/{doc_id}")
    assert del_resp_404.status_code == 404
    assert "Document not found" in del_resp_404.json()["detail"]
