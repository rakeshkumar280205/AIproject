"""Script to bulk ingest PDF documents from the dataset directory into the knowledge base."""

import sys
from pathlib import Path

# Add backend directory to python search path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from sqlalchemy import select
from app.application.container import build_container
from app.infrastructure.database.models import Base, DocumentORM


def main() -> None:
    # Initialize the dependency injection container
    container = build_container()
    logger = container.logger
    logger.info("Initializing dataset ingestion process...")

    # Ensure SQLite database tables are created
    Base.metadata.create_all(bind=container.sqlite_engine)

    dataset_dir = container.settings.dataset_directory
    logger.info(f"Scanning dataset directory: {dataset_dir}")

    # Gather PDF paths (skipping subdirectory contents like uploads)
    pdf_paths = [p for p in dataset_dir.glob("*.pdf")]
    
    if not pdf_paths:
        logger.warning(f"No PDF files found in the dataset directory: {dataset_dir}")
        return

    logger.info(f"Found {len(pdf_paths)} PDF(s) to check.")

    session_factory = container.sqlite_session_factory
    
    for pdf_path in pdf_paths:
        logger.info(f"Processing '{pdf_path.name}'...")
        
        # Compute file hash to check for duplicate/existing entries
        try:
            sha256_hash = container.ingestion_service._sha256(pdf_path)
        except Exception as e:
            logger.error(f"Failed to read file or calculate hash for {pdf_path.name}: {e}")
            continue

        with session_factory() as session:
            # Query SQLite for an existing document record matching this hash
            stmt = select(DocumentORM).where(DocumentORM.sha256 == sha256_hash)
            existing = session.execute(stmt).scalar_one_or_none()

            if existing and existing.status == "indexed":
                logger.info(f"'{pdf_path.name}' is already fully indexed (Database ID: {existing.id}). Skipping.")
                continue
            
            if existing:
                logger.warning(f"'{pdf_path.name}' has incomplete status '{existing.status}'. Cleaning up and re-ingesting...")
                session.delete(existing)
                session.commit()

        # Ingest the PDF
        try:
            record = container.ingestion_service.ingest_pdf(pdf_path)
            chunk_count = record.metadata.get("chunk_count", "0")
            logger.info(f"Successfully indexed '{pdf_path.name}' (Database ID: {record.document_id}, Chunks: {chunk_count})")
        except Exception as e:
            logger.error(f"Error during ingestion of '{pdf_path.name}': {e}")

    logger.info("Dataset ingestion process complete.")


if __name__ == "__main__":
    main()
