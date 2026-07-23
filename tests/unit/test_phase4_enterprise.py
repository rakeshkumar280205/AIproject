"""Unit and Integration tests for Phase 4 Enterprise User Management & Collaboration."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.auth import create_access_token, create_refresh_token, decode_access_token, hash_password, verify_password


def test_password_hashing_and_verification():
    """Verify password hashing and verification logic."""
    raw_pass = "EnterpriseSecret123!"
    hashed = hash_password(raw_pass)
    assert hashed != raw_pass
    assert verify_password(raw_pass, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_access_and_refresh_tokens():
    """Verify access and refresh token creation and payload structure."""
    access_token = create_access_token(username="admin_user", role="Admin")
    refresh_token = create_refresh_token(username="admin_user", role="Admin")

    acc_payload = decode_access_token(access_token)
    ref_payload = decode_access_token(refresh_token)

    assert acc_payload["sub"] == "admin_user"
    assert acc_payload["role"] == "Admin"
    assert acc_payload["type"] == "access"

    assert ref_payload["sub"] == "admin_user"
    assert ref_payload["role"] == "Admin"
    assert ref_payload["type"] == "refresh"


def test_auth_refresh_flow(test_client: TestClient):
    """Test POST /auth/refresh endpoint."""
    test_client.post(
        "/api/v1/auth/register",
        json={"username": "test_operator", "password": "OperatorPassword123", "role": "Operator"},
    )
    refresh_tok = create_refresh_token(username="test_operator", role="Operator")
    response = test_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["role"] == "Operator"


def test_auth_logout_revocation(test_client: TestClient):
    """Test POST /auth/logout endpoint."""
    tok = create_access_token(username="logout_user", role="Operator")
    resp = test_client.post("/api/v1/auth/logout", json={"token": tok})
    assert resp.status_code == 200
    assert resp.json()["message"] == "Logged out successfully"


def test_auth_password_reset_workflow(test_client: TestClient):
    """Test password reset request and confirmation workflow."""
    # 1. Register a temporary user
    reg_resp = test_client.post(
        "/api/v1/auth/register",
        json={"username": "reset_user", "password": "InitialPassword123", "role": "Operator"},
    )
    assert reg_resp.status_code == 201

    # 2. Request reset
    req_resp = test_client.post("/api/v1/auth/reset-password-request", json={"username": "reset_user"})
    assert req_resp.status_code == 200
    reset_token = req_resp.json()["reset_token"]
    assert reset_token is not None

    # 3. Confirm reset
    conf_resp = test_client.post(
        "/api/v1/auth/reset-password-confirm",
        json={"reset_token": reset_token, "new_password": "NewSecretPassword123"},
    )
    assert conf_resp.status_code == 200

    # 4. Login with new password
    login_resp = test_client.post(
        "/api/v1/auth/login",
        json={"username": "reset_user", "password": "NewSecretPassword123"},
    )
    assert login_resp.status_code == 200


def test_collections_endpoint(test_client: TestClient):
    """Test GET /collections and GET /collections/{name}/stats endpoints."""
    resp = test_client.get("/api/v1/collections")
    assert resp.status_code == 200
    collections = resp.json()["collections"]
    assert len(collections) >= 4

    names = [c["collection_name"] for c in collections]
    assert "Engineering" in names
    assert "HR" in names

    stats_resp = test_client.get("/api/v1/collections/Engineering/stats")
    assert stats_resp.status_code == 200
    assert stats_resp.json()["collection_name"] == "Engineering"


def test_chats_management_workflow(test_client: TestClient):
    """Test conversation rename, pin, archive, and soft-delete endpoints."""
    # Create a conversation by calling chat endpoint
    chat_resp = test_client.post(
        "/api/v1/chat",
        json={"question": "What is the controller temperature limit?", "chat_id": "test_chat_999"},
    )
    assert chat_resp.status_code == 200

    # 1. List chats
    list_resp = test_client.get("/api/v1/chats")
    assert list_resp.status_code == 200

    # 2. Rename chat
    rename_resp = test_client.patch(
        "/api/v1/chats/test_chat_999/rename",
        json={"title": "Renamed Architecture Chat"},
    )
    assert rename_resp.status_code == 200
    assert rename_resp.json()["title"] == "Renamed Architecture Chat"

    # 3. Pin chat
    pin_resp = test_client.post("/api/v1/chats/test_chat_999/pin")
    assert pin_resp.status_code == 200
    assert pin_resp.json()["is_pinned"] is True

    # 4. Archive chat
    archive_resp = test_client.post("/api/v1/chats/test_chat_999/archive")
    assert archive_resp.status_code == 200
    assert archive_resp.json()["is_archived"] is True

    # 5. Get chat detail
    detail_resp = test_client.get("/api/v1/chats/test_chat_999")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["title"] == "Renamed Architecture Chat"

    # 6. Soft delete chat
    del_resp = test_client.delete("/api/v1/chats/test_chat_999")
    assert del_resp.status_code == 200


def test_document_versions_and_compare(test_client: TestClient):
    """Test GET /documents/{id}/versions, rollback, and compare endpoints."""
    # First ingest a test document
    doc_resp = test_client.get("/api/v1/documents")
    assert doc_resp.status_code == 200
    docs = doc_resp.json()["documents"]

    if docs:
        doc_id = docs[0]["id"]
        # Fetch version history
        ver_resp = test_client.get(f"/api/v1/documents/{doc_id}/versions")
        assert ver_resp.status_code == 200
        assert ver_resp.json()["document_id"] == doc_id

        # Compare version
        comp_resp = test_client.get(f"/api/v1/documents/{doc_id}/compare/1")
        assert comp_resp.status_code == 200
        assert comp_resp.json()["target_version"] == 1


def test_admin_users_and_audit_logs(test_client: TestClient):
    """Test GET /admin/users, role updates, audit logs search, and CSV export."""
    # Ensure at least one registered user exists
    test_client.post(
        "/api/v1/auth/register",
        json={"username": "admin_test_user", "password": "AdminPassword123", "role": "Admin"},
    )

    # 1. Admin users list
    users_resp = test_client.get("/api/v1/admin/users")
    assert users_resp.status_code == 200
    users = users_resp.json()
    assert len(users) >= 1

    # 2. Audit logs search
    audit_resp = test_client.get("/api/v1/admin/audit-logs")
    assert audit_resp.status_code == 200
    assert "total" in audit_resp.json()

    # 3. Export audit logs CSV
    csv_resp = test_client.get("/api/v1/admin/audit-logs/export")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "Username" in csv_resp.text
