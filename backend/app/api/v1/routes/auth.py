"""Authentication endpoints for User registration, login, and profile info."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.dependencies import get_container
from app.application.container import AppContainer
from app.core.auth import create_access_token, hash_password, verify_password
from app.core.security import get_current_user
from app.infrastructure.database.models import UserORM

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    """Schema for registering a new user."""

    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)
    role: str = Field("Operator", description="User role permissions tier (Admin, Engineer, Operator)")


class LoginRequest(BaseModel):
    """Schema for login credentials."""

    username: str
    password: str


class TokenResponse(BaseModel):
    """Access token schema response."""

    access_token: str
    token_type: str = "bearer"
    role: str
    username: str


class UserMeResponse(BaseModel):
    """Current user profile details schema."""

    id: int
    username: str
    role: str


@router.post("/register", response_model=UserMeResponse, status_code=status.HTTP_201_CREATED)
def register_user(
    data: RegisterRequest,
    container: AppContainer = Depends(get_container),
) -> UserMeResponse:
    """Create a new user credentials row in database."""
    role_normalized = data.role.strip().capitalize()
    allowed_roles = {"Admin", "Engineer", "Operator"}
    if role_normalized not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {sorted(allowed_roles)}",
        )

    hashed = hash_password(data.password)

    with container.sqlite_session_factory() as session:
        # Check if username exists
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

        return UserMeResponse(
            id=new_user.id,
            username=new_user.username,
            role=new_user.role,
        )


@router.post("/login", response_model=TokenResponse)
def login_user(
    data: LoginRequest,
    container: AppContainer = Depends(get_container),
) -> TokenResponse:
    """Verify credentials and issue a signed JWT access token."""
    with container.sqlite_session_factory() as session:
        user = session.scalars(select(UserORM).where(UserORM.username == data.username)).first()
        if not user or not verify_password(data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
            )

        token = create_access_token(username=user.username, role=user.role)
        return TokenResponse(
            access_token=token,
            role=user.role,
            username=user.username,
        )


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: UserORM = Depends(get_current_user)) -> UserMeResponse:
    """Retrieve details of the active authenticated user session."""
    return UserMeResponse(
        id=current_user.id,
        username=current_user.username,
        role=current_user.role,
    )
