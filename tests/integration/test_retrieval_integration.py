"""Integration tests for ChromaVectorStore and Top-K retrieval."""

from __future__ import annotations

from pathlib import Path

import chromadb

from app.domain.models.vector_store import VectorRecord
from app.infrastructure.config import Settings
from app.infrastructure.vectorstores.chroma_store import ChromaVectorStore


def test_chroma_vector_store_add_search_top_k(tmp_path: Path):
    client = chromadb.Client(chromadb.config.Settings(anonymized_telemetry=False, is_persistent=False))
    store = ChromaVectorStore(client=client, collection_name="test_collection")

    # Add 3 records with distinct embeddings
    records = [
        VectorRecord(
            id="r1",
            embedding=[1.0, 0.0, 0.0, 0.0],
            text="First chunk about Python algorithms.",
            metadata={"document_id": "10", "filename": "python_algos.pdf", "page_number": "1", "chunk_index": "0"},
        ),
        VectorRecord(
            id="r2",
            embedding=[0.8, 0.2, 0.0, 0.0],
            text="Second chunk about Python data structures.",
            metadata={"document_id": "10", "filename": "python_algos.pdf", "page_number": "2", "chunk_index": "1"},
        ),
        VectorRecord(
            id="r3",
            embedding=[0.0, 0.0, 0.0, 1.0],
            text="Unrelated chunk about Java programming.",
            metadata={"document_id": "20", "filename": "java_guide.pdf", "page_number": "1", "chunk_index": "0"},
        ),
    ]

    added_ids = store.add(records)
    assert len(added_ids) == 3

    # Query with vector close to [1.0, 0.0, 0.0, 0.0]
    matches = store.search(query_embedding=[1.0, 0.0, 0.0, 0.0], top_k=2)
    assert len(matches) == 2

    # Top-K Ordering: r1 must be highest score
    assert matches[0].id == "r1"
    assert matches[0].score >= matches[1].score
    assert matches[0].metadata["filename"] == "python_algos.pdf"
    assert matches[0].metadata["page_number"] == "1"


def test_chroma_vector_store_metadata_filtering(tmp_path: Path):
    client = chromadb.Client(chromadb.config.Settings(anonymized_telemetry=False, is_persistent=False))
    store = ChromaVectorStore(client=client, collection_name="test_filter_collection")

    store.add([
        VectorRecord(
            id="doc1-chunk1",
            embedding=[0.5, 0.5, 0.0, 0.0],
            text="Doc 1 chunk",
            metadata={"document_id": "1", "filename": "doc1.pdf", "page_number": "1"},
        ),
        VectorRecord(
            id="doc2-chunk1",
            embedding=[0.5, 0.5, 0.0, 0.0],
            text="Doc 2 chunk",
            metadata={"document_id": "2", "filename": "doc2.pdf", "page_number": "1"},
        ),
    ])

    # Search with filter for doc2.pdf
    filtered_matches = store.search(
        query_embedding=[0.5, 0.5, 0.0, 0.0],
        top_k=5,
        metadata_filter={"filename": "doc2.pdf"},
    )
    assert len(filtered_matches) == 1
    assert filtered_matches[0].id == "doc2-chunk1"


def test_chroma_vector_store_delete(tmp_path: Path):
    client = chromadb.Client(chromadb.config.Settings(anonymized_telemetry=False, is_persistent=False))
    store = ChromaVectorStore(client=client, collection_name="test_delete_collection")

    store.add([
        VectorRecord(id="d1", embedding=[0.1]*4, text="t1", metadata={"document_id": "100"}),
        VectorRecord(id="d2", embedding=[0.2]*4, text="t2", metadata={"document_id": "100"}),
    ])

    deleted_count = store.delete(metadata_filter={"document_id": "100"})
    assert deleted_count == 2

    matches = store.search(query_embedding=[0.1]*4, top_k=5)
    assert len(matches) == 0


def test_distance_to_score_calculation():
    # distance <= 2.0 -> 1.0 - distance
    assert ChromaVectorStore._distance_to_score(0.2) == 0.8
    assert ChromaVectorStore._distance_to_score(0.0) == 1.0

    # distance > 2.0 -> 1.0 / (1.0 + distance)
    assert ChromaVectorStore._distance_to_score(3.0) == 0.25
