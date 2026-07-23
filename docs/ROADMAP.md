# Production Checklist & Future Roadmap

---

## Production Deployment Checklist

### Security

- [ ] `SECRET_KEY` set to a cryptographically random 32+ byte value
- [ ] Default admin password changed after first login
- [ ] TLS certificates in place (self-signed for dev, Let's Encrypt for prod)
- [ ] `/metrics` endpoint restricted to monitoring subnet only
- [ ] CORS `ALLOWED_ORIGINS` set to your actual domain (not `*`)
- [ ] HTTP redirects to HTTPS in nginx.conf enabled
- [ ] Nginx security headers active (`HSTS`, `X-Frame-Options`, `CSP`)
- [ ] Docker containers run as non-root user
- [ ] Ollama port `:11434` not exposed externally

### AI Model Configuration

- [ ] `qwen2.5:3b` model pulled and responding
- [ ] `bge-m3:latest` embedding model pulled and responding
- [ ] `OLLAMA_NUM_CTX` tuned for your RAM budget (default 4096)
- [ ] `OLLAMA_NUM_PREDICT` tuned for answer length (default 256)
- [ ] `OLLAMA_TEMPERATURE` set to 0.1 for consistency (or higher for creativity)
- [ ] GPU device configured if available (NVIDIA Docker runtime)

### Data Persistence

- [ ] Named Docker volumes configured for all stateful services
- [ ] ChromaDB volume backed up before production use
- [ ] SQLite volume backed up before production use
- [ ] PDF dataset volume mounted for document persistence
- [ ] Backup cron job scheduled (daily minimum)
- [ ] Disaster recovery tested (restore from backup)

### Monitoring

- [ ] Prometheus scrape target configured for `/metrics`
- [ ] Grafana dashboard imported (or planned)
- [ ] Alert rules configured for:
  - [ ] Ollama service down (OLLAMA_ERRORS_TOTAL spike)
  - [ ] High cache miss rate (>80%)
  - [ ] P95 latency >20s
  - [ ] 5XX error rate >2%
- [ ] Log aggregation configured (ELK / Grafana Loki)

### Performance

- [ ] Response caching enabled (`ENABLE_CACHE=true`)
- [ ] Cache TTL tuned for your usage pattern (300–600s)
- [ ] Adaptive retrieval enabled
- [ ] Query rewriting enabled (or disabled if latency-sensitive)
- [ ] CPU/GPU resource limits set in docker-compose.yml
- [ ] Load test performed with expected concurrent user count

### Testing

- [ ] All unit tests passing: `pytest tests/ -v`
- [ ] Integration tests passing against staging
- [ ] Test coverage ≥ 85%: `pytest --cov-fail-under=85`
- [ ] Manual E2E test of full chat flow
- [ ] Test PDF ingest and citation retrieval
- [ ] Test admin role restrictions (delete document)
- [ ] Test streaming endpoint in browser

### CI/CD

- [ ] GitHub Actions workflow passing on `main`
- [ ] Docker images built successfully in CI
- [ ] Coverage report uploaded to Codecov
- [ ] Secrets stored in GitHub Secrets (not in code)
- [ ] Deployment step configured for your target server

### Documentation

- [ ] `README.md` updated with your deployment URL
- [ ] API documentation accessible at `/api/docs`
- [ ] Team onboarding guide written
- [ ] Data retention policy documented

---

## Future Roadmap

### v0.2 — Observability & Multi-tenancy (Q3 2026)

#### Grafana Monitoring Dashboard

```
Priority: High | Effort: Medium
- Import pre-built EKA Grafana dashboard
- Panels: RAG latency, cache hit rate, error rate, throughput
- Alerts: Ollama down, high hallucination rate, P95 latency spike
```

#### Multi-tenancy

```
Priority: High | Effort: High
- Organization-level document isolation
- Per-org ChromaDB collections
- Org-scoped user management
- Admin API for org provisioning
```

#### Rate Limiting

```
Priority: Medium | Effort: Low
- Per-user rate limits (configurable)
- Per-role tier limits (Admin: unlimited, Operator: 100/day)
- Redis-backed for distributed rate limiting
```

#### Batch Ingestion API

```
Priority: Medium | Effort: Medium
- POST /ingest/batch — accept ZIP of PDFs
- Background processing with job status API
- Webhook notification on completion
```

---

### v0.3 — Document Intelligence (Q4 2026)

#### Vision Model Integration

```
Priority: High | Effort: High
- Extract and index diagrams, charts, schematics from PDFs
- Use LLaVA or similar vision-language model
- Multi-modal retrieval (text + image descriptions)
- Query: "Show me the wiring diagram for the MaxDNA controller"
```

#### Advanced Table Extraction

```
Priority: Medium | Effort: Medium
- Extract structured tables from PDFs using Camelot/pdfplumber
- Index table cells with row/column context
- Enable: "What are the specifications in Table 3?"
```

#### Automatic Folder Watcher

```
Priority: Medium | Effort: Low
- Already partially implemented
- Watch a directory for new PDFs
- Auto-ingest without manual API call
- Configurable via WATCH_DIRECTORY env var
```

#### Export Answers

```
Priority: Low | Effort: Low
- Export conversation as PDF report
- Export to DOCX (Word)
- Download source citations as ZIP
```

---

### v0.4 — Agent Mode (Q1 2027)

#### Tool-Use Agent

```
Priority: High | Effort: Very High
- ReAct-style agent with tool calling
- Tools: calculator, Python executor, web search, document search
- Use cases: "Calculate the load capacity from Table 4 and compare to requirement X"
```

#### Multi-hop Reasoning

```
Priority: High | Effort: High
- Chain multiple document lookups for complex questions
- "What is the failure mode for the component specified in section 3.2?"
- Requires document graph / entity extraction
```

#### Workflow Automation

```
Priority: Low | Effort: Very High
- Define answer workflows as YAML
- Trigger on ingestion, schedule, or webhook
- Example: "When a new document is indexed, extract key specs and notify Slack"
```

---

### v1.0 — Enterprise Scale (Q2 2027)

#### High Availability

```
- PostgreSQL replacing SQLite
- Multiple backend replicas behind nginx upstream
- Distributed ChromaDB / Qdrant cluster
- Redis for distributed cache and session storage
- Health check–aware load balancing
```

#### Multi-language Support

```
- Query in any language (bge-m3 already multilingual)
- Cross-language retrieval (English query → French document)
- Translation layer for mixed-language document libraries
```

#### Audit & Compliance

```
- Immutable audit log: who asked what, when, with what answer
- Answer lineage: trace answer back to exact source sentence
- PII detection before indexing
- Data retention policies with automated deletion
- Export audit log as CSV for compliance reporting
```

#### Fine-tuning Pipeline

```
- Collect human feedback (thumbs up/down per answer)
- Build fine-tuning dataset from high/low rated Q&A pairs
- Fine-tune qwen2.5 on domain documents with LoRA
- Estimated quality improvement: +20–35% correctness
```

#### Analytics Dashboard

```
- Question frequency analysis (most common queries)
- Answer quality trends over time
- Source coverage: which documents are most cited?
- User engagement: session length, return rate
- Confidence distribution by collection
```

---

## Architecture Evolution Path

```mermaid
timeline
    title EKA Architecture Evolution
    section v0.1 (Current)
        Single-node     : SQLite + ChromaDB
                        : Single Ollama instance
                        : FastAPI + React
    section v0.2
        Observability   : Grafana dashboard
                        : Multi-tenancy
                        : Rate limiting
    section v0.3
        Doc Intelligence: Vision models
                        : Table extraction
                        : Auto-watcher
    section v0.4
        Agent Mode      : Tool-use
                        : Multi-hop reasoning
                        : Workflow automation
    section v1.0
        Enterprise Scale: PostgreSQL
                        : Multi-replica
                        : Audit & Compliance
                        : Fine-tuning
```

---

## Contributing to the Roadmap

To suggest a feature:

1. Open a GitHub Issue with the `roadmap` label
2. Describe the use case, not just the feature
3. Include acceptance criteria
4. Estimate your priority (High/Medium/Low)

Feature voting happens through GitHub reactions (👍) on issues.
