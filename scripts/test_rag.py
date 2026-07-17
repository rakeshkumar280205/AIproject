"""Script to test a RAG query using the ingested dataset and local Ollama services."""

import sys
from pathlib import Path

# Add backend directory to python search path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.application.container import build_container


def main() -> None:
    # Initialize the container
    container = build_container()
    logger = container.logger
    logger.info("Initializing RAG service test...")

    # We will ask a question about Symantec Endpoint Protection (based on our manuals)
    question = "What are the main steps for installing Symantec Endpoint Protection Manager (SEPM)?"
    
    logger.info(f"Running RAG query: '{question}'")
    
    try:
        # Query the RAG service
        response = container.rag_service.answer(
            question=question,
            metadata_filter=None,
            top_k=3
        )
        
        print("\n" + "="*80)
        print(f"QUESTION: {response.question}")
        print("="*80)
        print(f"ANSWER:\n{response.answer}")
        print("="*80)
        print("SOURCES METADATA:")
        for idx, source in enumerate(response.sources, 1):
            print(f"  {idx}. Source: {source.filename} | Page: {source.page_number} | Relevance: {source.relevance_score:.4f}")
        print("="*80)
        print(f"Model used: {response.model}")
        print(f"Confidence score: {response.confidence_score:.4f}")
        print(f"Response time: {response.response_time_seconds:.2f} seconds")
        print("="*80 + "\n")
        
    except Exception as e:
        logger.error(f"RAG query failed: {e}", exc_info=True)


if __name__ == "__main__":
    main()
