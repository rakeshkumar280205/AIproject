"""Authentication endpoints for User registration, login, token refresh, logout, and password management."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.dependencies import get_container
from app.application.container import AppContainer
from app.core.audit import log_audit_event
from app.core.auth import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.core.security import get_current_user
from app.infrastructure.database.models import PasswordResetTokenORM, RevokedTokenORM, UserORM

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)
    role: str = Field("Operator", description="User role permissions tier (Admin, Engineer, Operator, Viewer)")


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    username: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    token: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=6)


class ResetPasswordRequest(BaseModel):
    username: str


class ResetPasswordConfirm(BaseModel):
    reset_token: str
    new_password: str = Field(..., min_length=6)


class UserMeResponse(BaseModel):
    id: int
    username: str
    role: str


@router.post("/register", response_model=UserMeResponse, status_code=status.HTTP_201_CREATED)
def register_user(
    data: RegisterRequest,
    request: Request,
    container: AppContainer = Depends(get_container),
) -> UserMeResponse:
    role_normalized = data.role.strip().capitalize()
    allowed_roles = {"Admin", "Engineer", "Operator", "Viewer"}
    if role_normalized not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {sorted(allowed_roles)}",
        )

    hashed = hash_password(data.password)

    with container.sqlite_session_factory() as session:
        existing = session.scalars(select(UserORM).where(UserORM.username == data.username)).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username is already registered",
            )

        new_user = UserORM(
            username=data.username,
            hashed_password=hashed,
            role=role_normalized,
        )
        session.add(new_user)
        session.commit()
        session.refresh(new_user)

        log_audit_event(
            session=session,
            user_id=new_user.id,
            username=new_user.username,
            action="AUTH_REGISTER",
            resource_type="user",
            resource_id=str(new_user.id),
            details={"role": role_normalized},
            ip_address=request.client.host if request.client else None,
        )

        return UserMeResponse(
            id=new_user.id,
            username=new_user.username,
            role=new_user.role,
        )


@router.post("/login", response_model=TokenResponse)
def login_user(
    data: LoginRequest,
    request: Request,
    container: AppContainer = Depends(get_container),
) -> TokenResponse:
    with container.sqlite_session_factory() as session:
        user = session.scalars(select(UserORM).where(UserORM.username == data.username)).first()
        if not user or not verify_password(data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
            )

        user.last_login_at = datetime.now(tz=UTC)
        session.commit()

        access_token = create_access_token(username=user.username, role=user.role)
        refresh_token = create_refresh_token(username=user.username, role=user.role)

        log_audit_event(
            session=session,
            user_id=user.id,
            username=user.username,
            action="AUTH_LOGIN",
            resource_type="session",
            ip_address=request.client.host if request.client else None,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            role=user.role,
            username=user.username,
        )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    data: RefreshTokenRequest,
    container: AppContainer = Depends(get_container),
) -> TokenResponse:
    try:
        payload = decode_access_token(data.refresh_token)
        if payload.get("type") != "refresh":
            raise ValueError("Token is not a refresh token")
        username = payload["sub"]
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid refresh token: {str(exc)}",
        ) from exc

    with container.sqlite_session_factory() as session:
        user = session.scalars(select(UserORM).where(UserORM.username == username)).first()
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive",
            )

        new_access = create_access_token(username=user.username, role=user.role)
        new_refresh = create_refresh_token(username=user.username, role=user.role)

        return TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            role=user.role,
            username=user.username,
        )


@router.post("/logout")
def logout_user(
    data: LogoutRequest,
    request: Request,
    container: AppContainer = Depends(get_container),
):
    with container.sqlite_session_factory() as session:
        existing = session.scalars(select(RevokedTokenORM).where(RevokedTokenORM.token == data.token)).first()
        if not existing:
            revoked = RevokedTokenORM(token=data.token)
            session.add(revoked)
            session.commit()

        return {"message": "Logged out successfully"}


@router.post("/change-password")
def change_password(
    data: ChangePasswordRequest,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
):
    with container.sqlite_session_factory() as session:
        user = session.scalars(select(UserORM).where(UserORM.id == current_user.id)).first()
        if not user or not verify_password(data.old_password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incorrect current password",
            )

        user.hashed_password = hash_password(data.new_password)
        session.commit()

        log_audit_event(
            session=session,
            user_id=user.id,
            username=user.username,
            action="AUTH_CHANGE_PASSWORD",
            resource_type="user",
            resource_id=str(user.id),
        )

        return {"message": "Password changed successfully"}


@router.post("/reset-password-request")
def reset_password_request(
    data: ResetPasswordRequest,
    container: AppContainer = Depends(get_container),
):
    with container.sqlite_session_factory() as session:
        user = session.scalars(select(UserORM).where(UserORM.username == data.username)).first()
        if not user:
            return {"message": "If the account exists, a password reset token was generated."}

        token_str = secrets.token_hex(24)
        reset_entry = PasswordResetTokenORM(
            user_id=user.id,
            reset_token=token_str,
            expires_at=datetime.now(tz=UTC) + timedelta(hours=1),
        )
        session.add(reset_entry)
        session.commit()

        log_audit_event(
            session=session,
            user_id=user.id,
            username=user.username,
            action="AUTH_RESET_REQUEST",
            resource_type="user",
        )

        return {
            "message": "If the account exists, a password reset token was generated.",
            "reset_token": token_str,
        }


@router.post("/reset-password-confirm")
def reset_password_confirm(
    data: ResetPasswordConfirm,
    container: AppContainer = Depends(get_container),
):
    with container.sqlite_session_factory() as session:
        entry = session.scalars(
            select(PasswordResetTokenORM).where(
                PasswordResetTokenORM.reset_token == data.reset_token,
                PasswordResetTokenORM.used == False,
            )
        ).first()

        if not entry:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired reset token",
            )

        user = session.scalars(select(UserORM).where(UserORM.id == entry.user_id)).first()
        if not user:
            raise HTTPException(status_code=400, detail="User not found")

        user.hashed_password = hash_password(data.new_password)
        entry.used = True
        session.commit()

        log_audit_event(
            session=session,
            user_id=user.id,
            username=user.username,
            action="AUTH_RESET_CONFIRM",
            resource_type="user",
        )

        return {"message": "Password reset completed successfully"}


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: UserORM = Depends(get_current_user)) -> UserMeResponse:
    return UserMeResponse(
        id=current_user.id,
        username=current_user.username,
        role=current_user.role,
    )
