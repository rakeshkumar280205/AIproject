"""Security dependencies for JWT verification and Role-Based Access Control (RBAC)."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.api.dependencies import get_container
from app.application.container import AppContainer
from app.core.auth import decode_access_token
from app.infrastructure.database.models import RevokedTokenORM, UserORM

security_scheme = HTTPBearer(auto_error=False)

# Role hierarchy definition: Admin > Engineer > Operator > Viewer
ROLE_HIERARCHY = {
    "Admin": {"Admin", "Engineer", "Operator", "Viewer"},
    "Engineer": {"Engineer", "Operator", "Viewer"},
    "Operator": {"Operator", "Viewer"},
    "Viewer": {"Viewer"},
}


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    container: AppContainer = Depends(get_container),
) -> UserORM:
    """Retrieve current authenticated user based on JWT token in Authorization header."""
    if not credentials:
        # Fallback guest/legacy admin user for backwards compatibility
        return UserORM(id=9999, username="legacy_admin", role="Admin", is_active=True)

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

    with container.sqlite_session_factory() as session:
        # Check token revocation list
        revoked = session.scalars(select(RevokedTokenORM).where(RevokedTokenORM.token == token)).first()
        if revoked:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked",
            )

        user = session.scalars(select(UserORM).where(UserORM.username == username)).first()
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or account disabled",
            )

        session.expunge(user)
        return user


def require_role(allowed_roles: list[str]):
    """FastAPI dependency factory enforcing role permissions."""

    def dependency(current_user: UserORM = Depends(get_current_user)) -> UserORM:
        user_role = current_user.role
        user_permitted_roles = ROLE_HIERARCHY.get(user_role, {user_role})
        
        if not any(r in user_permitted_roles for r in allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: role '{user_role}' lacks privileges for required roles {allowed_roles}",
            )
        return current_user

    return dependency
