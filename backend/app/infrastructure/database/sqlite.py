"""SQLite engine and session factory helpers."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.config import Settings


def create_sqlite_engine(settings: Settings) -> Engine:
    """Create a SQLite engine for local persistence."""

    connect_args = {"check_same_thread": False}
    kwargs = {}
    if ":memory:" in str(settings.sqlite_url):
        from sqlalchemy.pool import StaticPool
        kwargs["poolclass"] = StaticPool

    return create_engine(
        settings.sqlite_url,
        connect_args=connect_args,
        future=True,
        **kwargs,
    )


def create_sqlite_session_factory(settings: Settings, engine: Engine | None = None) -> sessionmaker[Session]:
    """Create a SQLAlchemy session factory bound to the SQLite engine."""

    eng = engine or create_sqlite_engine(settings)
    return sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
