"""Repository implementation for document metadata persistence."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.database.models import DocumentORM


class SqlAlchemyDocumentRepository:
    """Persist and retrieve document metadata rows."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def add(
        self,
        document: DocumentORM,
        session: Session | None = None,
        commit: bool = True,
    ) -> DocumentORM:
        """Insert a document row and return the persisted entity.

        When a session is provided, the caller controls the transaction boundary.
        """

        if session is not None:
            session.add(document)
            session.flush()
            session.refresh(document)
            if commit:
                session.commit()
            return document

        with self._session_factory() as managed_session:
            managed_session.add(document)
            managed_session.commit()
            managed_session.refresh(document)
            return document

    def get_by_id(self, document_id: int, session: Session | None = None) -> DocumentORM | None:
        """Return a document row by primary key."""

        if session is not None:
            return session.get(DocumentORM, document_id)

        with self._session_factory() as managed_session:
            return managed_session.get(DocumentORM, document_id)

    def get_by_sha256(self, sha256: str, session: Session | None = None) -> DocumentORM | None:
        """Return a document row by its content hash."""

        statement = select(DocumentORM).where(DocumentORM.sha256 == sha256)
        if session is not None:
            return session.scalars(statement).first()

        with self._session_factory() as managed_session:
            return managed_session.scalars(statement).first()

    def list_all(self, session: Session | None = None) -> Sequence[DocumentORM]:
        """Return all stored document rows ordered by newest indexed first."""

        statement = select(DocumentORM).order_by(DocumentORM.indexed_at.desc(), DocumentORM.id.desc())
        if session is not None:
            return session.scalars(statement).all()

        with self._session_factory() as managed_session:
            return managed_session.scalars(statement).all()

    def update_status(
        self,
        document_id: int,
        status: str,
        session: Session | None = None,
        commit: bool = True,
    ) -> DocumentORM | None:
        """Update a document status without changing ingestion behavior."""

        if session is not None:
            document = session.get(DocumentORM, document_id)
            if document is None:
                return None
            document.status = status
            session.flush()
            session.refresh(document)
            if commit:
                session.commit()
            return document

        with self._session_factory() as managed_session:
            document = managed_session.get(DocumentORM, document_id)
            if document is None:
                return None
            document.status = status
            managed_session.commit()
            managed_session.refresh(document)
            return document

    def update_chunk_count(
        self,
        document_id: int,
        chunk_count: int,
        session: Session | None = None,
        commit: bool = True,
    ) -> DocumentORM | None:
        """Update the stored chunk count for a document."""

        if session is not None:
            document = session.get(DocumentORM, document_id)
            if document is None:
                return None
            document.chunk_count = chunk_count
            session.flush()
            session.refresh(document)
            if commit:
                session.commit()
            return document

        with self._session_factory() as managed_session:
            document = managed_session.get(DocumentORM, document_id)
            if document is None:
                return None
            document.chunk_count = chunk_count
            managed_session.commit()
            managed_session.refresh(document)
            return document

    def delete_by_id(self, document_id: int, session: Session | None = None, commit: bool = True) -> bool:
        """Delete a document row and return whether a row was removed."""

        if session is not None:
            document = session.get(DocumentORM, document_id)
            if document is None:
                return False
            session.delete(document)
            session.flush()
            if commit:
                session.commit()
            return True

        with self._session_factory() as managed_session:
            document = managed_session.get(DocumentORM, document_id)
            if document is None:
                return False
            managed_session.delete(document)
            managed_session.commit()
            return True
