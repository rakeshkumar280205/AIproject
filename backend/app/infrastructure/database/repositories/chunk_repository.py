"""Repository implementation for chunk metadata persistence."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.database.models import ChunkORM


class SqlAlchemyChunkRepository:
    """Persist and retrieve chunk metadata rows."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def add(
        self,
        chunk: ChunkORM,
        session: Session | None = None,
        commit: bool = True,
    ) -> ChunkORM:
        """Insert a chunk row and return the persisted entity.

        When a session is provided, the caller controls the transaction boundary.
        """

        if session is not None:
            session.add(chunk)
            session.flush()
            session.refresh(chunk)
            if commit:
                session.commit()
            return chunk

        with self._session_factory() as managed_session:
            managed_session.add(chunk)
            managed_session.commit()
            managed_session.refresh(chunk)
            return chunk

    def add_many(
        self,
        chunks: Sequence[ChunkORM],
        session: Session | None = None,
        commit: bool = True,
    ) -> Sequence[ChunkORM]:
        """Insert multiple chunk rows and return the persisted entities."""

        if session is not None:
            session.add_all(list(chunks))
            session.flush()
            for chunk in chunks:
                session.refresh(chunk)
            if commit:
                session.commit()
            return chunks

        with self._session_factory() as managed_session:
            managed_session.add_all(list(chunks))
            managed_session.commit()
            for chunk in chunks:
                managed_session.refresh(chunk)
            return chunks

    def get_by_id(self, chunk_id: int, session: Session | None = None) -> ChunkORM | None:
        """Return a chunk row by primary key."""

        if session is not None:
            return session.get(ChunkORM, chunk_id)

        with self._session_factory() as managed_session:
            return managed_session.get(ChunkORM, chunk_id)

    def list_by_document_id(self, document_id: int, session: Session | None = None) -> Sequence[ChunkORM]:
        """Return all chunks stored for a given document."""

        statement = select(ChunkORM).where(ChunkORM.document_id == document_id).order_by(ChunkORM.chunk_index.asc())
        if session is not None:
            return session.scalars(statement).all()

        with self._session_factory() as managed_session:
            return managed_session.scalars(statement).all()

    def delete_by_document_id(self, document_id: int, session: Session | None = None, commit: bool = True) -> int:
        """Delete all chunk rows for a document and return the affected count."""

        statement = delete(ChunkORM).where(ChunkORM.document_id == document_id)
        if session is not None:
            result = session.execute(statement)
            session.flush()
            if commit:
                session.commit()
            return int(result.rowcount or 0)

        with self._session_factory() as managed_session:
            result = managed_session.execute(statement)
            managed_session.commit()
            return int(result.rowcount or 0)
