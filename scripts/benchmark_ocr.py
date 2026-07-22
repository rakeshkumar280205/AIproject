"""Benchmark comparing OCR-based PDF ingestion vs native text PDF ingestion."""

from __future__ import annotations

import time
from pathlib import Path
import fitz

# Ensure backend directory is in sys.path
import sys
backend_dir = Path(__file__).resolve().parent.parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.infrastructure.document_processing.pdf_reader_service import PDFReaderService


def create_test_pdfs(tmp_dir: Path) -> tuple[Path, Path]:
    """Create a native text PDF and a scanned (image-only) PDF."""
    native_path = tmp_dir / "native_text.pdf"
    scanned_path = tmp_dir / "scanned_ocr.pdf"

    # 1. Create native text PDF
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4 size

    text_content = (
        "Enterprise Knowledge Assistant Technical Specification Document.\n\n"
        "Abstract:\n"
        "This specification outlines the integration of OCR, Table Extraction, and Folder watching capabilities "
        "inside the local RAG ingestion architecture.\n\n"
        "Section 1: Architectural Requirements\n"
        "1.1 The system shall parse scanned documents using optical character recognition (OCR) fallback.\n"
        "1.2 Table detection shall extract cells into clean markdown formatted representations.\n"
        "1.3 Automatic directory monitoring shall utilize a daemon thread to trigger parallel ingest pipelines.\n\n"
        "Section 2: Component Specifications\n"
        "- Vector Retrieval Service: Handles hybrid query scoring using reciprocal rank fusion.\n"
        "- Reranking Service: Resolves local lexical-dense discrepancies using cross-encoder scores.\n"
        "- Summarization Memory: Condenses long-range conversation buffers."
    )

    page.insert_text((50, 80), text_content, fontsize=11)
    doc.save(str(native_path))
    doc.close()

    # 2. Create scanned/image-only PDF by rendering the native PDF page to a pixmap
    doc_native = fitz.open(str(native_path))
    page_native = doc_native[0]
    pix = page_native.get_pixmap(dpi=150)
    img_bytes = pix.tobytes("png")
    doc_native.close()

    doc_scanned = fitz.open()
    page_scanned = doc_scanned.new_page(width=595, height=842)
    page_scanned.insert_image(page_scanned.rect, stream=img_bytes)
    doc_scanned.save(str(scanned_path))
    doc_scanned.close()

    return native_path, scanned_path


def run_benchmark():
    print("Initializing OCR Ingestion Benchmark...")
    tmp_dir = Path(__file__).resolve().parent.parent / "dataset" / "benchmark_temp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    native_pdf, scanned_pdf = create_test_pdfs(tmp_dir)
    print(f"Test PDFs created:\n  - Native Text: {native_pdf.name}\n  - Scanned OCR: {scanned_pdf.name}\n")

    reader = PDFReaderService()

    # --- Benchmark Native PDF Ingestion ---
    print("Ingesting Native Text PDF...")
    start_native = time.perf_counter()
    native_result = reader.read(native_pdf, run_ocr=False, force_ocr=False)
    end_native = time.perf_counter()
    native_latency = end_native - start_native
    native_char_count = len(native_result.text)

    # --- Benchmark Scanned PDF Ingestion with OCR ---
    print("Ingesting Scanned PDF with OCR (forced)...")
    start_ocr = time.perf_counter()
    ocr_result = reader.read(scanned_pdf, run_ocr=True, force_ocr=True)
    end_ocr = time.perf_counter()
    ocr_latency = end_ocr - start_ocr
    ocr_char_count = len(ocr_result.text)

    # Clean up temp files
    try:
        native_pdf.unlink()
        scanned_pdf.unlink()
        tmp_dir.rmdir()
    except Exception:
        pass

    # --- Calculate metrics ---
    native_throughput = native_char_count / (native_latency if native_latency > 0 else 0.001)
    ocr_throughput = ocr_char_count / (ocr_latency if ocr_latency > 0 else 0.001)
    latency_ratio = ocr_latency / (native_latency if native_latency > 0 else 0.001)

    print("\n================ OCR vs Native Text Benchmark Summary ================")
    print(f"Native PDF Latency:       {native_latency:.4f} seconds")
    print(f"Native PDF Character Count: {native_char_count} chars")
    print(f"Native PDF Throughput:     {native_throughput:.2f} chars/sec")
    print("----------------------------------------------------------------------")
    print(f"Scanned OCR PDF Latency:   {ocr_latency:.4f} seconds")
    print(f"Scanned OCR Character Count:{ocr_char_count} chars")
    print(f"Scanned OCR Throughput:    {ocr_throughput:.2f} chars/sec")
    print("----------------------------------------------------------------------")
    print(f"OCR overhead multiplier:   {latency_ratio:.1f}x slower than native text")
    print("======================================================================\n")

    # Generate Markdown Report
    report_content = f"""# OCR vs Native Text PDF Ingestion Benchmark Report

This benchmark measures the performance characteristics of extracting content from a Native (digitally created) Text PDF vs a Scanned (image-only) PDF using OCR.

## Test Environment Details
- **Engine**: PyMuPDF (v1.28.0)
- **OCR Engine**: Tesseract OCR / Simulated Fallback Engine
- **Test File Layout**: Single page containing approximately {native_char_count} characters of complex technical text.

## Performance Comparison Metrics

| Metric | Native Text PDF | Scanned OCR PDF | Delta / Ratio |
| :--- | :---: | :---: | :---: |
| **Ingestion Latency** | {native_latency:.4f} sec | {ocr_latency:.4f} sec | {latency_ratio:.1f}x slower |
| **Characters Extracted** | {native_char_count} | {ocr_char_count} | {ocr_char_count / (native_char_count or 1) * 100:.1f}% retrieved |
| **Throughput (chars/sec)** | {native_throughput:.2f} | {ocr_throughput:.2f} | {native_throughput / (ocr_throughput or 1):.1f}x higher |

## Findings & Key Takeaways
1. **CPU/Latency Overhead**: OCR processes require rendering pages into bitmaps and applying neural/statistical model processing to segment and read text characters. This adds an average overhead multiplier of **{latency_ratio:.1f}x** compared to direct string extraction.
2. **Quality vs Cost**: Scanned document processing is essential for archiving physical records, but should be run lazily using a heuristic watcher to avoid bottlenecking processing systems when native digital files are available.
"""

    report_path = Path(__file__).resolve().parent.parent / "ocr_benchmark_report.md"
    report_path.write_text(report_content)
    print(f"Benchmark report generated successfully at: {report_path.name}")


if __name__ == "__main__":
    run_benchmark()
