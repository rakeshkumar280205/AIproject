# Deployment Guide

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [Docker Compose Deployment](#docker-compose-deployment)
4. [Service Architecture](#service-architecture)
5. [TLS / HTTPS Configuration](#tls--https-configuration)
6. [Volumes & Data Persistence](#volumes--data-persistence)
7. [Health Checks](#health-checks)
8. [Production Hardening](#production-hardening)
9. [Scaling Considerations](#scaling-considerations)
10. [Windows-Specific Notes](#windows-specific-notes)
11. [Linux Server Deployment](#linux-server-deployment)

---

## Prerequisites

| Dependency | Minimum Version | Purpose |
|-----------|----------------|---------|
| Docker Engine | 24.0 | Container runtime |
| Docker Compose | v2.0 | Multi-service orchestration |
| Free RAM | 8 GB | Ollama + 3B model inference |
| Free Disk | 20 GB | Models + ChromaDB + datasets |
| CPU | 4 cores | Inference throughput |
| GPU (optional) | NVIDIA CUDA 11+ | 10× faster generation |

---

## Environment Setup

### 1. Copy Environment File

```bash
cp .env.docker .env.local
```

### 2. Configure Required Values

Edit `.env.local` and set:

```env
# REQUIRED — change before production
SECRET_KEY=change-this-to-a-long-random-string-min-32-chars

# LLM Configuration
OLLAMA_LLM_MODEL=qwen2.5:3b
OLLAMA_EMBEDDING_MODEL=bge-m3:latest
OLLAMA_NUM_CTX=4096
OLLAMA_NUM_PREDICT=256
OLLAMA_TEMPERATURE=0.1

# Retrieval
TOP_K_RETRIEVAL=3
ENABLE_ADAPTIVE_RETRIEVAL=true

# Advanced AI features (disable to reduce latency)
ENABLE_QUERY_REWRITING=true
ENABLE_VERIFICATION=true
ENABLE_HALLUCINATION_DETECTION=true
ENABLE_FOLLOWUP_QUESTIONS=true
ENABLE_MULTI_DOC_SYNTHESIS=true

# Cache
ENABLE_CACHE=true
CACHE_TTL_SECONDS=300

# Allowed CORS origins (comma-separated)
ALLOWED_ORIGINS=https://yourdomain.com
```

### 3. Generate Secret Key

```bash
# Linux/macOS
openssl rand -hex 32

# Windows PowerShell
[System.Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
```

---

## Docker Compose Deployment

### Service Map

```
docker-compose.yml defines 5 services:
  nginx     → Reverse proxy + TLS (:80/:443)
  backend   → FastAPI application (:8000)
  frontend  → React SPA via Nginx (:80)
  ollama    → Local LLM inference (:11434)
  chromadb  → Vector store (:8001)
```

### Start All Services

```bash
# Build and start in background
docker compose --env-file .env.local up -d --build

# View logs (all services)
docker compose logs -f

# View specific service
docker compose logs -f backend
```

### Pull Ollama Models (first time)

```bash
# Pull language model (~2 GB)
docker compose exec ollama ollama pull qwen2.5:3b

# Pull embedding model (~1.2 GB)
docker compose exec ollama ollama pull bge-m3:latest

# Verify models loaded
docker compose exec ollama ollama list
```

### Create Admin Account

```bash
curl -sk -X POST https://localhost/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"YOUR_SECURE_PASSWORD","role":"Admin"}' \
  | python -m json.tool
```

### Verify All Services Are Running

```bash
# Check service status
docker compose ps

# Expected output:
# NAME         STATUS    PORTS
# nginx        running   0.0.0.0:80->80/tcp, 0.0.0.0:443->443/tcp
# backend      running   8000/tcp
# frontend     running   80/tcp
# ollama       running   11434/tcp
# chromadb     running   8001/tcp

# Health check
curl -sk https://localhost/api/v1/health
# {"status":"ok"}
```

### Stop All Services

```bash
# Stop without removing volumes
docker compose stop

# Stop and remove containers (keeps volumes/data)
docker compose down

# Stop and remove everything including data
docker compose down -v
```

---

## Service Architecture

### Port Mapping

| Service | Internal Port | External Port | Access |
|---------|-------------|--------------|--------|
| Nginx | 80, 443 | 80, 443 | Public |
| Backend | 8000 | — | Internal only |
| Frontend | 80 | — | Internal only |
| Ollama | 11434 | — | Internal only |
| ChromaDB | 8001 | — | Internal only |

### Network Topology

```
                    ┌──────────────────┐
External Traffic → │  Nginx :443      │
                    │  (eka_network)   │
                    └──────┬───────────┘
                           │
              ┌────────────┼──────────────┐
              ▼            ▼              ▼
        ┌─────────┐  ┌──────────┐  ┌──────────┐
        │ Backend │  │ Frontend │  │ Ollama   │
        │ :8000   │  │ :80      │  │ :11434   │
        └─────────┘  └──────────┘  └──────────┘
              │                          │
        ┌─────▼─────┐             ┌──────▼─────┐
        │ ChromaDB  │             │ SQLite vol │
        │ :8001     │             │ (backend)  │
        └───────────┘             └────────────┘
```

---

## TLS / HTTPS Configuration

### Self-Signed Certificate (Development)

```bash
# Linux/macOS/WSL2
chmod +x nginx/generate-certs.sh
./nginx/generate-certs.sh

# Creates: nginx/certs/server.crt  nginx/certs/server.key
```

### Production Certificate (Let's Encrypt)

```bash
# Install certbot
sudo apt install certbot

# Generate certificate
sudo certbot certonly --standalone -d yourdomain.com

# Copy to nginx/certs/
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem nginx/certs/server.crt
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem nginx/certs/server.key

# Set up auto-renewal
sudo crontab -e
# Add: 0 12 * * * certbot renew --quiet && docker compose restart nginx
```

### Nginx Security Headers (included)

The `nginx.conf` applies these security headers by default:

```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "no-referrer-when-downgrade" always;
add_header Content-Security-Policy "default-src 'self' https:;" always;
```

---

## Volumes & Data Persistence

```yaml
# Persistent volumes defined in docker-compose.yml
volumes:
  ollama_models:      # Downloaded LLM weights (~3.5 GB)
  chroma_data:        # ChromaDB vector embeddings
  sqlite_data:        # User accounts, chats, messages
  pdf_dataset:        # Uploaded PDF documents
  nginx_certs:        # TLS certificates
  backend_logs:       # Application logs
```

### Backup Procedure

```bash
# Backup all data volumes
docker run --rm \
  -v sqlite_data:/data \
  -v $(pwd)/backups:/backup \
  alpine tar czf /backup/sqlite_$(date +%Y%m%d).tar.gz /data

docker run --rm \
  -v chroma_data:/data \
  -v $(pwd)/backups:/backup \
  alpine tar czf /backup/chroma_$(date +%Y%m%d).tar.gz /data
```

---

## Health Checks

All services define Docker health checks:

| Service | Check Command | Interval | Retries |
|---------|-------------|---------|---------|
| backend | `GET /api/v1/health` | 30s | 5 |
| ollama | `GET /api/tags` | 30s | 10 |
| chromadb | `GET /api/v2/heartbeat` | 30s | 5 |
| nginx | `GET /api/v1/health` | 30s | 3 |

```bash
# Check health status
docker compose ps
# "healthy" indicates the health check passed

# Manual backend health check
docker exec eka-backend curl -sf http://localhost:8000/api/v1/health
```

---

## Monitoring & Observability Setup (Phase 3)

### 1. Prometheus Configuration

To scrape metrics from `http://backend:8000/metrics`, configure `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

rule_files:
  - "/etc/prometheus/prometheus_alerts.yml"

scrape_configs:
  - job_name: "eka-backend"
    metrics_path: "/metrics"
    static_configs:
      - targets: ["backend:8000"]
```

### 2. Alert Rules Setup

Mount `monitoring/prometheus_alerts.yml` into Prometheus container:

```bash
cp monitoring/prometheus_alerts.yml /etc/prometheus/prometheus_alerts.yml
```

Configured alerts include:
- `OllamaUnavailable`: Ollama service down or high LLM error rate
- `HighErrorRate`: > 2% HTTP 5XX response rate
- `HighLatencyP95`: P95 RAG latency > 10.0 seconds
- `CacheMissSpike`: Cache miss rate > 80%
- `RetrievalFailures`: Document retrieval errors > 0.05 req/sec
- `LowDiskSpace`: Disk storage volume free space < 10%

### 3. Grafana Dashboard Import

1. Log into Grafana at `http://localhost:3000` (default login `admin`/`admin`).
2. Navigate to **Dashboards → Import**.
3. Upload `monitoring/grafana_dashboard.json` or paste the JSON content.
4. Select the **Prometheus** data source and click **Import**.

Visualized panels include:
- Throughput (RPS)
- HTTP Latency (P50, P95, P99)
- Cache Hit Ratio (%)
- Retrieval Stage Latencies (Vector, BM25, RRF, Re-rank)
- LLM Generation Latency & Token Throughput
- Active Streaming Sessions
- System CPU & Memory Usage

### 4. Running Load Tests

```bash
# Run automated multi-concurrency load test (1, 5, 10, 20 users)
.venv\Scripts\python.exe scripts/run_load_test.py --api-url http://localhost:8000

# Run interactive Locust load test UI
locust -f scripts/locustfile.py --host http://localhost:8000
```

## Production Hardening

### 1. Change Default Credentials

```bash
# Register your admin account
curl -sk -X POST https://localhost/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"VERY_SECURE_PASSWORD","role":"Admin"}'
```

### 2. Restrict Metrics Endpoint

The Prometheus `/metrics` endpoint is already restricted to RFC 1918 IP ranges in `nginx.conf`:

```nginx
location /metrics {
    allow 10.0.0.0/8;
    allow 172.16.0.0/12;
    allow 192.168.0.0/16;
    deny all;
    proxy_pass http://backend;
}
```

### 3. Enable GPU Inference (NVIDIA)

```yaml
# In docker-compose.yml, add to ollama service:
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

```bash
# Verify GPU is detected
docker compose exec ollama ollama run qwen2.5:3b "hi"
# Should show much faster response times
```

### 4. Set Resource Limits

```yaml
# Add to each service in docker-compose.yml
deploy:
  resources:
    limits:
      cpus: '4.0'
      memory: 8G
```

### 5. Log Rotation

```yaml
# Add to each service
logging:
  driver: "json-file"
  options:
    max-size: "50m"
    max-file: "5"
```

---

## Scaling Considerations

### Horizontal Scaling (Multiple Backend Replicas)

```yaml
# docker-compose.yml
backend:
  deploy:
    replicas: 2
```

> **Note**: ChromaDB must be shared across replicas. Use the network-accessible ChromaDB configuration. SQLite must be replaced with PostgreSQL for true multi-replica deployments.

### GPU Sharing

For multiple concurrent users, consider:
- Larger model: `qwen2.5:7b` for better quality with GPU
- Reduce `OLLAMA_NUM_CTX` to 2048 for higher concurrency
- Enable request batching in Ollama (experimental)

---

## Windows-Specific Notes

```powershell
# Use PowerShell (not cmd.exe) for all Docker commands

# Start services
docker compose --env-file .env.docker up -d --build

# View logs
docker compose logs -f backend

# Generate certificates (requires Git Bash or WSL2)
wsl bash nginx/generate-certs.sh

# Volumes stored in WSL2 virtual disk
# \\wsl$\docker-desktop-data\data\docker\volumes\
```

### Windows GPU Support (NVIDIA CUDA)

1. Install [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)
2. Enable WSL2 GPU support
3. Add GPU resource to docker-compose.yml as shown above

---

## Linux Server Deployment

### Ubuntu 22.04 / 24.04

```bash
# Install Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
newgrp docker

# Install Docker Compose v2
sudo apt install docker-compose-plugin

# Clone project
git clone https://github.com/yourname/eka.git && cd eka

# Setup & deploy
cp .env.docker .env.local
# Edit .env.local with your SECRET_KEY
bash nginx/generate-certs.sh
docker compose --env-file .env.local up -d --build

# Pull models
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull bge-m3:latest
```

### Systemd Service (auto-start on reboot)

```ini
# /etc/systemd/system/eka.service
[Unit]
Description=Enterprise Knowledge Assistant
After=docker.service
Requires=docker.service

[Service]
Type=simple
Restart=on-failure
WorkingDirectory=/opt/eka
ExecStart=/usr/bin/docker compose --env-file .env.local up
ExecStop=/usr/bin/docker compose down

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable eka
sudo systemctl start eka
sudo systemctl status eka
```

---

## CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/ci.yml`) runs 7 jobs on every push:

```
┌─────────┐   ┌─────────┐   ┌──────────┐
│  lint   │   │  test   │   │ security │
│  ruff   │──►│ pytest  │──►│ bandit   │
│  black  │   │ vitest  │   │ trivy    │
└─────────┘   └────┬────┘   └──────────┘
                   │
            ┌──────▼──────┐
            │  coverage   │
            │  (Codecov)  │
            └──────┬──────┘
                   │
     ┌─────────────┼─────────────┐
     ▼             ▼             ▼
┌─────────┐  ┌─────────┐  ┌──────────┐
│ build   │  │ push    │  │ deploy   │
│ docker  │  │ ghcr.io │  │ (main)   │
└─────────┘  └─────────┘  └──────────┘
```

### Pipeline Triggers

| Trigger | Jobs Run |
|---------|---------|
| Push to any branch | lint, test, coverage, security |
| Push to `main` | All jobs + build + push + deploy |
| Pull Request | lint, test, coverage |
