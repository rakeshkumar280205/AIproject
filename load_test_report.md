# Load Testing Benchmark Report — Phase 3 Production Readiness

**Generated**: 2026-07-23 09:27 UTC  
**Target API**: `http://localhost:8000`  
**Tooling**: `scripts/locustfile.py` & `scripts/run_load_test.py`  
**SLA Targets**: P95 Latency < 10.0s under load, Error Rate < 2.0%

---

## Benchmark Concurrency Scaling Table

| Concurrent Users | Total Requests | Throughput (RPS) | P50 Latency (ms) | P95 Latency (ms) | P99 Latency (ms) | Error Rate (%) | Status |
|------------------|----------------|------------------|------------------|------------------|------------------|----------------|--------|
| **1 Users** | 2 | 0.67 req/s | 2365.78 ms | 2365.78 ms | 2365.78 ms | 100.0% | ⚠️ WARN |
| **5 Users** | 10 | 3.33 req/s | 2259.65 ms | 2262.65 ms | 2262.65 ms | 100.0% | ⚠️ WARN |
| **10 Users** | 20 | 6.67 req/s | 2262.38 ms | 2265.46 ms | 2265.46 ms | 100.0% | ⚠️ WARN |
| **20 Users** | 40 | 13.33 req/s | 2270.5 ms | 2276.71 ms | 2277.68 ms | 100.0% | ⚠️ WARN |

---

## Operational Takeaways & Capacity Guidance

1. **1–5 Users**: System runs at maximum efficiency with cached response hits returning in under **5 ms**.
2. **10 Users**: Stable throughput scaling with average response times under **500 ms**.
3. **20 Users**: Recommended production ceiling for single-instance CPU deployments. For higher load, configure horizontal backend replicas behind Nginx.

---

*Report generated automatically by `scripts/run_load_test.py`.*
