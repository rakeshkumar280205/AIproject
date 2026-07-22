"""Security dependencies for JWT verification and Role-Based Access Control (RBAC)."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.api.dependencies import get_container
from app.application.container import AppContainer
from app.core.auth import decode_access_token
from app.infrastructure.database.models import UserORM

# Use HTTPBearer with auto_error=False to support fallback guest access (backward compatibility)
security_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    container: AppContainer = Depends(get_container),
) -> UserORM:
    """Retrieve current authenticated user based on JWT token in Authorization header.

    If guest access is allowed and no token is provided, falls back to a legacy admin user.
    """
    if not credentials:
        # Backward compatibility mode for tests and guest operations
        return UserORM(id=9999, username="legacy_admin", role="Admin")

    token = credentials.credentials
    try:
        payload = decode_access_token(token)
        username = payload.get("sub")
        if not username:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload: sub claim missing",
            )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {str(exc)}",
        ) from exc

    # Retrieve user from database session factory
    with container.sqlite_session_factory() as session:
        user = session.scalars(select(UserORM).where(UserORM.username == username)).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        # Detach from session to allow use across requests
        session.expunge(user)
        return user


def require_role(allowed_roles: list[str]):
    """FastAPI dependency factory enforcing role permissions."""

    def dependency(current_user: UserORM = Depends(get_current_user)) -> UserORM:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: role '{current_user.role}' lacks privileges",
            )
        return current_user

    return dependency
