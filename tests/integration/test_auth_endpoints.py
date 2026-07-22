"""Integration tests for JWT Authentication and RBAC endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_auth_registration_and_login_flow(test_client: TestClient):
    # 1. Register user - Success
    reg_payload = {
        "username": "alice_operator",
        "password": "alice_secret_password",
        "role": "Operator",
    }
    reg_resp = test_client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["username"] == "alice_operator"
    assert reg_data["role"] == "Operator"

    # 2. Register duplicate user - Fail
    reg_dup_resp = test_client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_dup_resp.status_code == 400
    assert "already registered" in reg_dup_resp.json()["detail"]

    # 3. Register invalid role - Fail
    reg_invalid_payload = {
        "username": "hacker",
        "password": "hacker_password",
        "role": "SuperUser",
    }
    reg_inv_resp = test_client.post("/api/v1/auth/register", json=reg_invalid_payload)
    assert reg_inv_resp.status_code == 400
    assert "Invalid role" in reg_inv_resp.json()["detail"]

    # 4. Login - Fail (incorrect password)
    login_fail_payload = {
        "username": "alice_operator",
        "password": "wrong_password",
    }
    login_fail_resp = test_client.post("/api/v1/auth/login", json=login_fail_payload)
    assert login_fail_resp.status_code == 401
    assert "Incorrect username" in login_fail_resp.json()["detail"]

    # 5. Login - Success
    login_payload = {
        "username": "alice_operator",
        "password": "alice_secret_password",
    }
    login_resp = test_client.post("/api/v1/auth/login", json=login_payload)
    assert login_resp.status_code == 200
    token_data = login_resp.json()
    assert "access_token" in token_data
    token = token_data["access_token"]

    # 6. Access /me profile - Success
    headers = {"Authorization": f"Bearer {token}"}
    me_resp = test_client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["username"] == "alice_operator"
    assert me_data["role"] == "Operator"

    # 7. Access /me profile - Fail (invalid token)
    bad_headers = {"Authorization": "Bearer invalid_token_value"}
    bad_me_resp = test_client.get("/api/v1/auth/me", headers=bad_headers)
    assert bad_me_resp.status_code == 401
