"""SQLite engine and session factory helpers."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.config import Settings


def create_sqlite_engine(settings: Settings) -> Engine:
    """Create a SQLite engine for local persistence."""

    return create_engine(
        settings.sqlite_url,
        connect_args={"check_same_thread": False},
        future=True,
    )


def create_sqlite_session_factory(settings: Settings) -> sessionmaker[Session]:
    """Create a SQLAlchemy session factory bound to the SQLite engine."""

    engine = create_sqlite_engine(settings)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
