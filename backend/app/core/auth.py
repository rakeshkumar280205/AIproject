"""Authentication core logic for JWT encoding/decoding and password hashing."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import secrets
import bcrypt

JWT_SECRET = "eka-super-secure-jwt-secret-key-123!"
JWT_ALGORITHM = "HS256"
TOKEN_EXPIRE_SECONDS = 3600
ACCESS_TOKEN_EXPIRE_SECONDS = 3600       # 1 hour
REFRESH_TOKEN_EXPIRE_SECONDS = 604800    # 7 days


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Verify a plain password against its hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def base64url_encode(data: bytes) -> str:
    """Base64url encode bytes as per JWT spec."""
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def base64url_decode(data: str) -> bytes:
    """Base64url decode a string back to bytes."""
    padding = "=" * (4 - (len(data) % 4))
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(username: str, role: str, expires_sec: int | None = None) -> str:
    """Generate a signed JWT access token."""
    ttl = expires_sec if expires_sec is not None else TOKEN_EXPIRE_SECONDS
    header = {"alg": JWT_ALGORITHM, "typ": "JWT"}
    payload = {
        "sub": username,
        "role": role,
        "type": "access",
        "exp": int(time.time()) + ttl,
        "iat": int(time.time()),
        "jti": secrets.token_hex(16),
    }

    header_b64 = base64url_encode(json.dumps(header).encode("utf-8"))
    payload_b64 = base64url_encode(json.dumps(payload).encode("utf-8"))

    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    signature = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    signature_b64 = base64url_encode(signature)

    return f"{header_b64}.{payload_b64}.{signature_b64}"


def create_refresh_token(username: str, role: str, expires_sec: int = REFRESH_TOKEN_EXPIRE_SECONDS) -> str:
    """Generate a signed JWT refresh token."""
    header = {"alg": JWT_ALGORITHM, "typ": "JWT"}
    payload = {
        "sub": username,
        "role": role,
        "type": "refresh",
        "exp": int(time.time()) + expires_sec,
        "iat": int(time.time()),
        "jti": secrets.token_hex(16),
    }

    header_b64 = base64url_encode(json.dumps(header).encode("utf-8"))
    payload_b64 = base64url_encode(json.dumps(payload).encode("utf-8"))

    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    signature = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    signature_b64 = base64url_encode(signature)

    return f"{header_b64}.{payload_b64}.{signature_b64}"


def decode_access_token(token: str) -> dict:
    """Decode and validate a signed JWT token, raising ValueError on failure."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid JWT token format")

    header_b64, payload_b64, signature_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")

    expected_signature = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    expected_signature_b64 = base64url_encode(expected_signature)

    if not hmac.compare_digest(signature_b64, expected_signature_b64):
        raise ValueError("JWT signature verification failed")

    payload = json.loads(base64url_decode(payload_b64).decode("utf-8"))
    if "exp" in payload and payload["exp"] < time.time():
        raise ValueError("JWT access token has expired")

    return payload
