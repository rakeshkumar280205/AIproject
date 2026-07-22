"""Unit tests for JWT encoding/decoding, password hashing, and authorization endpoints."""

from __future__ import annotations

import time
import pytest
from fastapi import HTTPException
from unittest.mock import MagicMock

from app.core.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.core.security import get_current_user, require_role
from app.infrastructure.database.models import UserORM


def test_password_hashing():
    """Verify password hashing security functions."""
    pw = "super_secret_123"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong_password", hashed) is False


def test_jwt_token_generation_and_decode():
    """Verify access token creation, signatures, and claim parsing."""
    username = "test_engineer"
    role = "Engineer"

    token = create_access_token(username=username, role=role)
    assert isinstance(token, str)
    assert len(token.split(".")) == 3

    payload = decode_access_token(token)
    assert payload["sub"] == username
    assert payload["role"] == role
    assert payload["exp"] > time.time()


def test_jwt_expired_token():
    """Verify decoding fails for expired tokens."""
    # Build token with very short expiration by manually constructing or mocking time
    from app.core import auth
    original_expire = auth.TOKEN_EXPIRE_SECONDS
    try:
        auth.TOKEN_EXPIRE_SECONDS = -10  # expire in past
        token = create_access_token("expired_user", "Operator")
        with pytest.raises(ValueError, match="expired"):
            decode_access_token(token)
    finally:
        auth.TOKEN_EXPIRE_SECONDS = original_expire


def test_jwt_invalid_signature():
    """Verify decoding rejects modified token signatures."""
    token = create_access_token("hacker", "Admin")
    # Corrupt the signature part
    corrupted_token = token[:-5] + "aaaaa"
    with pytest.raises(ValueError, match="signature"):
        decode_access_token(corrupted_token)


def test_require_role_decorator():
    """Verify require_role dependency function logic validation."""
    admin_user = UserORM(username="boss", role="Admin")
    operator_user = UserORM(username="staff", role="Operator")

    admin_checker = require_role(["Admin"])
    # Should complete without throwing exception
    assert admin_checker(admin_user) == admin_user

    # Should raise HTTP 403 error for insufficient permission
    with pytest.raises(HTTPException) as exc:
        admin_checker(operator_user)
    assert exc.value.status_code == 403
    assert "Permission denied" in str(exc.value.detail)


def test_get_current_user_legacy_fallback():
    """Verify get_current_user fallback to legacy admin when no credentials provided (backward compatibility)."""
    # Create request without credentials
    user = get_current_user(credentials=None, container=MagicMock())
    assert user.username == "legacy_admin"
    assert user.role == "Admin"
