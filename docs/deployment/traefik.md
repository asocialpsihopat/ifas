# Production deployment with Traefik

IFAS uses **Traefik** as a reverse proxy in production. This document explains
the recommended setup for deploying behind Traefik with HTTPS.

## Architecture

```
Internet
    │
    ▼
  Traefik (port 443, HTTPS)
    │
    ├── /api/*, /admin/*, /health, /metrics  ───►  app:8000
    │
    └── everything else                       ───►  frontend:80 (static)
```

- **app** — FastAPI backend (API, admin panel, metrics, healthcheck)
- **frontend** — Nginx serving React static files (no `/api/` proxy in prod)
- **worker** — Celery worker (internal only, no public ports)
- **bot** — Telegram bot (internal only, no public ports)
- **db** — PostgreSQL (internal only)
- **redis** — Redis (internal only)

## Prerequisites

1. **Traefik** running with:
   - Docker provider enabled
   - Let's Encrypt (or another ACME) certificate resolver
   - Entrypoints `web` (port 80) and `websecure` (port 443)
   - Docker network named `frontend`:
     ```bash
     docker network create frontend
     ```

2. **DNS** record pointing your domain to the server

3. **`.env`** file with required secrets (see `.env.example`)

## Quick start

```bash
# 1. Create production override
cp docs/deployment/docker-compose.prod.example.yml docker-compose.prod.yml

# 2. Edit docker-compose.prod.yml — set your domain
#    Replace ifas.example.com with your actual domain

# 3. Set up .env
cp .env.example .env
# Edit .env with your secrets

# 4. Start
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## Production compose reference

See `docker-compose.prod.example.yml` in this directory.

### Key differences from dev

| Aspect | Dev (`docker-compose.dev.yml`) | Production (`docker-compose.prod.yml`) |
|--------|-------------------------------|----------------------------------------|
| DB | `db-test` (isolated) | `db` (production data) |
| Ports | Exposed to host | None (Traefik only) |
| Reverse proxy | Nginx in frontend | Traefik |
| nginx config | `nginx.dev.conf` (with /api/ proxy) | `nginx.prod.conf` (static only) |
| User | Default | Specified (`UID/GID`) |

## Rate limiting

Add Traefik rate limiting middleware to your `docker-compose.prod.yml`:

```yaml
services:
  app:
    labels:
      - "traefik.http.middlewares.api-ratelimit.ratelimit.average=30"
      - "traefik.http.middlewares.api-ratelimit.ratelimit.burst=50"
      - "traefik.http.routers.app.middlewares=api-ratelimit@docker"
```

## Notes

- The `debug/` directory is mounted in production while the system is in staging.
  Before going fully live, remove `./debug:/app/debug:rw` from all services.
- `test_data/` is only needed for data import and can be omitted normally.
- Worker runs with a specific `UID:GID` for filesystem permissions.
  Adjust in `docker-compose.prod.yml`.

## ONNX reranker in production

The ONNX reranker model (`DiTy/cross-encoder-russian-msmarco`) is **not exported
at build time** in production (build arg `EXPORT_ONNX=false` by default).

Instead, the model is exported on a dev machine and the ONNX files are placed
into `hf_cache/`, which is bind-mounted into the `app` container:

```yaml
services:
  app:
    volumes:
      - ./hf_cache:/home/appuser/.cache/huggingface:ro
```

### Transfer workflow

```bash
# On dev: tar the ONNX export
tar czf onnx_export.tar.gz -C hf_cache/ .

# On prod: extract to the bind mount directory
scp onnx_export.tar.gz user@prod-server:~/ifas/
cd ~/ifas && tar xzf onnx_export.tar.gz -C hf_cache/

# Ensure correct ownership
chown -R UID:GID hf_cache/

# Deploy (EXPORT_ONNX not needed — model files are already present)
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Important

- The `hf_cache/` bind mount is `:ro` (read-only) on prod to prevent any writes.
- Version of `onnxruntime`, `optimum`, and `sentence-transformers` on prod must
  match dev — otherwise the ONNX binary may be incompatible.
- If no `hf_cache/` is mounted, the reranker falls back to lazy export from
  HuggingFace Hub (not recommended — first request will be slow and memory-heavy).
