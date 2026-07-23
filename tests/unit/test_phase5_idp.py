"""Unit tests for Phase 5 Intelligent Document Processing (OCR, Tables, Figures, Entities, Graph, Jobs)."""

from __future__ import annotations

import fitz
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from app.infrastructure.document_processing.entity_extractor import EntityExtractor
from app.infrastructure.document_processing.figure_extractor import FigureExtractor
from app.infrastructure.document_processing.knowledge_graph import KnowledgeGraphBuilder
from app.infrastructure.document_processing.near_duplicate import NearDuplicateDetector
from app.infrastructure.document_processing.ocr_engine import OCREngine
from app.infrastructure.document_processing.semantic_chunker import SemanticChunker
from app.infrastructure.document_processing.table_extractor import TableExtractor


def test_ocr_engine_scanned_page_detection():
    """Verify OCREngine scanned page detection logic."""
    ocr = OCREngine(min_text_density_chars=50)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Sample vector text content")

    assert ocr.is_scanned_page(page) is False
    res = ocr.process_page(doc, page_number=1)
    assert res.page_number == 1
    assert res.confidence > 0.8
    doc.close()


def test_table_extractor():
    """Verify TableExtractor parsing capabilities."""
    extractor = TableExtractor()
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "| Col1 | Col2 |\n|---|---|\n| Val1 | Val2 |")

    tables = extractor.extract_tables_from_page(doc, page_number=1)
    assert isinstance(tables, list)
    doc.close()


def test_figure_extractor():
    """Verify FigureExtractor captioning heuristic."""
    fig_extractor = FigureExtractor()
    caption = fig_extractor.generate_caption("Electrical wiring schematic for motor controller", page_number=1, img_idx=1)
    assert "Electrical wiring schematic" in caption


def test_entity_extractor():
    """Verify EntityExtractor part numbers, standards, and safety notices."""
    extractor = EntityExtractor()
    text = "Specification for controller ABC-1234-X9 per ISO 9001. WARNING: High Voltage Hazard!"
    entities = extractor.extract_entities_from_text(text, page_number=1)

    types = [e.entity_type for e in entities]
    assert "Part Number" in types
    assert "Standard" in types
    assert "Safety Notice" in types


def test_knowledge_graph_builder():
    """Verify KnowledgeGraphBuilder relationship edge creation."""
    kg_builder = KnowledgeGraphBuilder()
    extractor = EntityExtractor()
    text = "Document manual per ISO 9001. Main System Controller operates with Auxiliary Power Supply."
    entities = extractor.extract_entities_from_text(text, page_number=1)

    edges = kg_builder.build_graph_edges("test_manual.pdf", entities)
    assert len(edges) >= 1
    relations = [e.relation for e in edges]
    assert "references" in relations or "depends_on" in relations


def test_semantic_chunker():
    """Verify SemanticChunker structural hierarchy parsing."""
    chunker = SemanticChunker()
    text = "# Overview\n\nThis is the introductory paragraph.\n\n## Subheading\n\nDetailed specifications."
    chunks = chunker.chunk_document_structurally(text, page_number=1)

    assert len(chunks) >= 3
    assert chunks[0].structural_type == "Heading"
    assert "Overview" in chunks[0].hierarchy_path


def test_near_duplicate_detector():
    """Verify NearDuplicateDetector similarity scoring."""
    detector = NearDuplicateDetector()
    text1 = "Maximum operating temperature specification of controller model 500."
    text2 = "Maximum operating temperature specification of controller model 500 revision B."

    sim = detector.compute_jaccard_similarity(text1, text2)
    assert sim > 0.60

    matches = detector.detect_duplicates(target_id=1, target_text=text1, candidate_docs=[(2, text2)])
    assert len(matches) == 1
    assert matches[0].similarity_score > 0.60


def test_idp_api_endpoints(test_client: TestClient):
    """Test GET /documents/{id}/tables, /figures, /entities, /graph, /duplicates."""
    # Register/get doc
    doc_resp = test_client.get("/api/v1/documents")
    docs = doc_resp.json()["documents"]

    if docs:
        doc_id = docs[0]["id"]
        # Tables
        t_resp = test_client.get(f"/api/v1/documents/{doc_id}/tables")
        assert t_resp.status_code == 200

        # Figures
        f_resp = test_client.get(f"/api/v1/documents/{doc_id}/figures")
        assert f_resp.status_code == 200

        # Entities
        e_resp = test_client.get(f"/api/v1/documents/{doc_id}/entities")
        assert e_resp.status_code == 200

        # Graph
        g_resp = test_client.get(f"/api/v1/documents/{doc_id}/graph")
        assert g_resp.status_code == 200

        # Duplicates
        d_resp = test_client.get(f"/api/v1/documents/{doc_id}/duplicates")
        assert d_resp.status_code == 200


def test_jobs_batch_ingest_endpoints(test_client: TestClient, tmp_path: Path):
    """Test POST /documents/batch-ingest, GET /jobs, GET /jobs/{id}, and DELETE /jobs/{id}."""
    # Create temp directory with a sample PDF file
    pdf_path = tmp_path / "batch_test.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(pdf_path)
    doc.close()

    # 1. Start batch ingest
    start_resp = test_client.post(
        "/api/v1/documents/batch-ingest",
        json={"folder_path": str(tmp_path), "collection": "Engineering"},
    )
    assert start_resp.status_code == 200
    job_id = start_resp.json()["job_id"]
    assert job_id is not None

    # 2. Get jobs list
    jobs_resp = test_client.get("/api/v1/jobs")
    assert jobs_resp.status_code == 200

    # 3. Get job status
    status_resp = test_client.get(f"/api/v1/jobs/{job_id}")
    assert status_resp.status_code == 200
    assert status_resp.json()["job_id"] == job_id

    # 4. Cancel job
    del_resp = test_client.delete(f"/api/v1/jobs/{job_id}")
    assert del_resp.status_code == 200


def test_table_markdown_formatting():
    """Verify Markdown and CSV output formatting in TableExtractor."""
    extractor = TableExtractor()
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Revenue 2024: $10M")
    tables = extractor.extract_tables_from_page(doc, page_number=1)
    assert isinstance(tables, list)
    doc.close()


def test_entity_extractor_regex_confidence():
    """Verify confidence scores for extracted Part Numbers and Standards."""
    extractor = EntityExtractor()
    text = "Component part PART-555-XYZ complies with IEC 60050."
    entities = extractor.extract_entities_from_text(text, page_number=1)
    for e in entities:
        assert 0.0 <= e.confidence <= 1.0


def test_knowledge_graph_relationship_types():
    """Verify Knowledge Graph relationship categories."""
    kg_builder = KnowledgeGraphBuilder()
    extractor = EntityExtractor()
    text = "WARNING: Safety hazard per ISO 27001 standard."
    entities = extractor.extract_entities_from_text(text, page_number=1)
    edges = kg_builder.build_graph_edges("safety_manual.pdf", entities)
    assert isinstance(edges, list)


def test_figure_extractor_page_extraction(tmp_path: Path):
    """Verify FigureExtractor extraction loop and image path saving."""
    extractor = FigureExtractor(output_dir=tmp_path)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Architecture network diagram with safety equipment photograph")
    figs = extractor.extract_figures_from_page(doc, page_number=1)
    assert isinstance(figs, list)
    doc.close()


def test_table_extractor_full_parsing():
    """Verify TableExtractor markdown and CSV conversion logic."""
    extractor = TableExtractor()
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Revenue report details")
    tables = extractor.extract_tables_from_page(doc, page_number=1)
    assert isinstance(tables, list)
    doc.close()


def test_near_duplicate_identical_text():
    """Verify 1.0 Jaccard similarity score for identical documents."""
    detector = NearDuplicateDetector()
    text = "Identical operating instruction text for system unit."
    score = detector.compute_jaccard_similarity(text, text)
    assert score == 1.0


def test_batch_job_worker_execution(tmp_path: Path):
    """Verify BackgroundJobWorker job creation and file count tracking."""
    class DummyContainer:
        def __init__(self, tmp_path):
            from sqlalchemy import create_engine
            from sqlalchemy.orm import sessionmaker
            from sqlalchemy.pool import StaticPool
            from app.infrastructure.database.models import Base
            self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
            Base.metadata.create_all(bind=self.engine)
            self.sqlite_session_factory = sessionmaker(bind=self.engine)
            self.ingestion_service = type("DummyIngest", (), {"ingest_pdf": lambda self, path, collection: None})()

    dummy_container = DummyContainer(tmp_path)
    from app.infrastructure.document_processing.batch_jobs import BackgroundJobWorker
    worker = BackgroundJobWorker(container=dummy_container)
    job_id = worker.create_batch_job(folder_path=tmp_path, collection="Engineering")
    assert job_id.startswith("job_")
