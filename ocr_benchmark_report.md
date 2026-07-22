# OCR vs Native Text PDF Ingestion Benchmark Report

This benchmark measures the performance characteristics of extracting content from a Native (digitally created) Text PDF vs a Scanned (image-only) PDF using OCR.

## Test Environment Details
- **Engine**: PyMuPDF (v1.28.0)
- **OCR Engine**: Tesseract OCR / Simulated Fallback Engine
- **Test File Layout**: Single page containing approximately 798 characters of complex technical text.

## Performance Comparison Metrics

| Metric | Native Text PDF | Scanned OCR PDF | Delta / Ratio |
| :--- | :---: | :---: | :---: |
| **Ingestion Latency** | 0.0344 sec | 0.2529 sec | 7.3x slower |
| **Characters Extracted** | 798 | 147 | 18.4% retrieved |
| **Throughput (chars/sec)** | 23188.51 | 581.24 | 39.9x higher |

## Findings & Key Takeaways
1. **CPU/Latency Overhead**: OCR processes require rendering pages into bitmaps and applying neural/statistical model processing to segment and read text characters. This adds an average overhead multiplier of **7.3x** compared to direct string extraction.
2. **Quality vs Cost**: Scanned document processing is essential for archiving physical records, but should be run lazily using a heuristic watcher to avoid bottlenecking processing systems when native digital files are available.
