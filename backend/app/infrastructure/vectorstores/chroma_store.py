"""ChromaDB-backed implementation of the vector store abstraction."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import chromadb

from app.domain.models.vector_store import VectorMatch, VectorRecord
from app.infrastructure.config import Settings
from app.infrastructure.vectorstores.vector_store import VectorStore


class ChromaVectorStore(VectorStore):
    """Persist and query embeddings, text, and metadata with ChromaDB."""

    def __init__(self, client: chromadb.PersistentClient, collection_name: str = "documents") -> None:
        self._client = client
        # Default collection kept for backwards compatibility / initialization check
        self._default_collection_name = collection_name
        self._default_collection = client.get_or_create_collection(
            name=collection_name, metadata={"hnsw:space": "cosine"}
        )

    def _get_collection(self, collection: str) -> chromadb.Collection:
        """Resolve a collection dynamically, normalizing to ChromaDB requirements."""
        if collection == "Engineering" and self._default_collection_name != "documents":
            return self._default_collection
        normalized_name = f"documents_{collection.lower().strip()}"
        return self._client.get_or_create_collection(name=normalized_name, metadata={"hnsw:space": "cosine"})

    def add(self, records: Sequence[VectorRecord], collection: str = "Engineering") -> Sequence[str]:
        ids = [record.id for record in records]
        embeddings = [record.embedding for record in records]
        documents = [record.text for record in records]
        metadatas = [self._normalize_metadata(record.metadata) for record in records]
        target_collection = self._get_collection(collection)
        target_collection.add(ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas)
        return ids

    def search(
        self,
        query_embedding: Sequence[float],
        top_k: int,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> Sequence[VectorMatch]:
        query_kwargs: dict[str, object] = {
            "query_embeddings": [list(query_embedding)],
            "n_results": top_k,
            "include": ["distances", "documents", "metadatas"],
        }
        if metadata_filter:
            query_kwargs["where"] = self._normalize_metadata(metadata_filter)

        target_collection = self._get_collection(collection)
        result = target_collection.query(**query_kwargs)
        ids = result.get("ids", [[]])[0]
        distances = result.get("distances", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]

        matches: list[VectorMatch] = []
        for index, record_id in enumerate(ids):
            distance = float(distances[index]) if index < len(distances) and distances[index] is not None else 0.0
            score = self._distance_to_score(distance)
            text = str(documents[index]) if index < len(documents) and documents[index] is not None else ""
            metadata = self._stringify_metadata(metadatas[index] if index < len(metadatas) else None)
            matches.append(VectorMatch(id=str(record_id), score=score, text=text, metadata=metadata))
        return tuple(matches)

    def update(self, records: Sequence[VectorRecord], collection: str = "Engineering") -> None:
        ids = [record.id for record in records]
        embeddings = [record.embedding for record in records]
        documents = [record.text for record in records]
        metadatas = [self._normalize_metadata(record.metadata) for record in records]
        target_collection = self._get_collection(collection)
        target_collection.update(ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas)

    def delete(
        self,
        ids: Sequence[str] | None = None,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> int:
        delete_kwargs: dict[str, object] = {}
        if ids:
            delete_kwargs["ids"] = list(ids)
        if metadata_filter:
            delete_kwargs["where"] = self._normalize_metadata(metadata_filter)

        if not delete_kwargs:
            return 0

        target_collection = self._get_collection(collection)
        existing = target_collection.get(**delete_kwargs)
        deleted_count = len(existing.get("ids", [])) if isinstance(existing, dict) else 0
        target_collection.delete(**delete_kwargs)
        return deleted_count

    def get_all(
        self,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> Sequence[VectorMatch]:
        get_kwargs: dict[str, object] = {
            "include": ["documents", "metadatas"],
        }
        if metadata_filter:
            get_kwargs["where"] = self._normalize_metadata(metadata_filter)

        target_collection = self._get_collection(collection)
        result = target_collection.get(**get_kwargs)
        ids = result.get("ids", [])
        documents = result.get("documents", [])
        metadatas = result.get("metadatas", [])

        matches: list[VectorMatch] = []
        for index, record_id in enumerate(ids):
            text = str(documents[index]) if index < len(documents) and documents[index] is not None else ""
            metadata = self._stringify_metadata(metadatas[index] if index < len(metadatas) else None)
            matches.append(VectorMatch(id=str(record_id), score=0.0, text=text, metadata=metadata))
        return tuple(matches)

    @staticmethod
    def create(settings: Settings) -> "ChromaVectorStore":
        """Create a Chroma-backed store from application settings."""
        settings.chroma_persist_directory.mkdir(parents=True, exist_ok=True)
        chroma_settings = chromadb.config.Settings(anonymized_telemetry=False)
        client = chromadb.PersistentClient(path=str(settings.chroma_persist_directory), settings=chroma_settings)
        return ChromaVectorStore(client=client)

    @staticmethod
    def _normalize_metadata(metadata: dict[str, str]) -> dict[str, Any]:
        return {key: value for key, value in metadata.items() if value is not None}

    @staticmethod
    def _stringify_metadata(metadata: dict[str, Any] | None) -> dict[str, str]:
        if not metadata:
            return {}
        return {str(key): str(value) for key, value in metadata.items() if value is not None}

    @staticmethod
    def _distance_to_score(distance: float) -> float:
        dist = float(distance)
        if dist <= 2.0:
            similarity = 1.0 - dist
        else:
            similarity = 1.0 / (1.0 + dist)
        return max(0.0, min(1.0, round(similarity, 4)))


def create_chroma_vector_store(settings: Settings) -> ChromaVectorStore:
    """Factory used by dependency injection."""
    return ChromaVectorStore.create(settings)
