# syntax=docker/dockerfile:1.7
# ─────────────────────────────────────────────────────────────────────────────
# Stage 1 — builder: compile the React/Vite app
# ─────────────────────────────────────────────────────────────────────────────
FROM node:22-alpine AS builder

WORKDIR /app

# Copy package manifests first (layer cache for npm install)
COPY package.json package-lock.json* ./

# Clean install — uses lockfile, no network after this layer
RUN npm ci --prefer-offline

# Copy full source
COPY . .

# Production build: tsc + vite
RUN npm run build

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2 — runtime: nginx serves the static dist/ output
# ─────────────────────────────────────────────────────────────────────────────
FROM nginx:1.27-alpine AS runtime

LABEL org.opencontainers.image.title="Enterprise Knowledge Assistant – Frontend"
LABEL org.opencontainers.image.description="React 19 + Vite SPA served via Nginx"
LABEL org.opencontainers.image.version="0.1.0"

# Remove default nginx site
RUN rm -rf /usr/share/nginx/html/* /etc/nginx/conf.d/default.conf

# Copy compiled static assets from builder
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy nginx site config (injected by docker-compose or baked in here)
# This config handles SPA routing (fallback to index.html) and proxies /api
COPY nginx-spa.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

# Health check: nginx responds to /
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -qO- http://localhost/ >/dev/null 2>&1 || exit 1

CMD ["nginx", "-g", "daemon off;"]
