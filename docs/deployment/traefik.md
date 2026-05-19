# Traefik deployment guide

This guide covers production deployment with Traefik reverse proxy,
Let's Encrypt TLS, and best practices for the IFAS stack.

## Prerequisites

- Docker and docker-compose are installed on the production machine.
- A domain name pointing to the production server (e.g. `ifas.example.com`).
- Ports 80 and 443 are open and accessible.
- Traefik is already running in Docker with:
  - Docker provider enabled
  - Network `frontend` created: `docker network create frontend`
  - Let's Encrypt configured (HTTP challenge or DNS challenge)
- The `frontend` network is shared between Traefik and IFAS stack.
- Git with SSH access to the private repository.

## Directory structure

```bash
/opt/ifas/
├── docker-compose.yml                # base (from repo)
├── docker-compose.prod.yml           # prod override (from docs/deployment/docker-compose.prod.example.yml)
├── .env                              # secrets (not in repo)
├── config/
│   └── settings.yaml                 # app config (from repo)
├── docker-compose.yml
├── hf_cache/                         # HuggingFace model cache (bind mount, read-only)
├── onnx_cache/                       # ONNX reranker presets (bind mount, read-only)
├── debug/                            # LLM debug output (bind mount, write)
└── docker-compose.prod.yml           # prod-specific config
```

## Quick start

1. Copy the prod compose example and adjust for your domain:

```bash
cp docs/deployment/docker-compose.prod.example.yml docker-compose.prod.yml
# Edit docker-compose.prod.yml: replace ifas.example.com with your domain
```

2. Create `.env` file with required secrets:

```bash
cat > .env << 'EOF'
OPENAI_API_KEY=sk-...             # OpenRouter API key
POSTGRES_PASSWORD=<secure-password>
TELEGRAM_BOT_TOKEN=<bot-token>     # optional, skip if bot not needed
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<secure-password>
APP_HOST=0.0.0.0
APP_PORT=8000
DOMAIN=ifas.example.com            # used in docker-compose.prod.yml
# LLM_ENABLED=true                  # uncomment to enable LLM
# RERANKER_ENABLED=true             # uncomment to enable reranker (requires onnx_cache/)
EOF
```

3. (Optional) Pre-export ONNX reranker model:

If you have a dev machine with enough RAM, export the model there first:

```bash
# On dev machine:
make export-onnx

# Copy to prod:
tar czf onnx_cache.tar.gz -C onnx_cache/ .
scp onnx_cache.tar.gz user@prod-server:/opt/ifas/
ssh user@prod-server "cd /opt/ifas && tar xzf onnx_cache.tar.gz -C onnx_cache/"
```

4. Deploy:

```bash
git pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## ONNX reranker in production

The ONNX reranker model (`DiTy/cross-encoder-russian-msmarco`) is loaded
from a **bind mount** at `/app/models/dity-onnx/` — **not** exported at build time.

### How it works

1. On a dev machine with enough RAM, run `make export-onnx`
   - This exports the PyTorch model to ONNX with INT8 quantization
   - Output goes to `./onnx_cache/` (relative to project root)
   - Uses `hf_cache/` as HuggingFace cache to avoid re-downloading

2. Copy `onnx_cache/` to the production server
   - Can be tar/ssh or git-annex or any file transfer method

3. On production, bind mount the directory:

```yaml
services:
  app:
    volumes:
      - ./onnx_cache:/app/models/dity-onnx:ro
```

### Transfer workflow

```bash
# On dev: export ONNX model (one-time, ~5-10 min)
make export-onnx

# Tar the result
tar czf onnx_cache.tar.gz -C onnx_cache/ .

# Copy to prod
scp onnx_cache.tar.gz user@prod-server:~/ifas/

# On prod: extract
cd ~/ifas && tar xzf onnx_cache.tar.gz -C onnx_cache/

# Ensure correct ownership
chown -R UID:GID onnx_cache/

# Deploy
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Important

- The `onnx_cache/` bind mount is `:ro` (read-only) on prod to prevent any writes.
- Version of `onnxruntime`, `optimum`, and `sentence-transformers` on prod must
  match dev — otherwise the ONNX binary may be incompatible.
- If no `onnx_cache/` is mounted, the reranker falls back to lazy export from
  HuggingFace Hub (not recommended — first request will be slow and memory-heavy).
- To update the ONNX model (e.g. after upgrading dependencies), re-run
  `make export-onnx` on dev, re-copy to prod, and restart the container.

## Traefik configuration

### Network setup

The IFAS stack attaches to an external Traefik network called `frontend`.
Create it once:

```bash
docker network create frontend
```

### Router rules

The `docker-compose.prod.yml` defines two routers:

| Service | Route | Entrypoint |
|---------|-------|------------|
| `app` | `Host(domain) && (PathPrefix(/api) \|\| PathPrefix(/admin) \|\| PathPrefix(/health) \|\| PathPrefix(/metrics))` | websecure |
| `frontend` | `Host(domain)` | websecure |

Both have HTTP→HTTPS redirect routers on `web` entrypoint.

### Rate limiting

The example config includes a Traefik rate limiter middleware:
```yaml
traefik.http.middlewares.api-ratelimit.ratelimit.average=30
traefik.http.middlewares.api-ratelimit.ratelimit.burst=50
```

Adjust as needed or remove entirely.

## Production checklist

- [ ] `POSTGRES_PASSWORD` set to a strong random value
- [ ] `ADMIN_PASSWORD` set to a strong random value
- [ ] `OPENAI_API_KEY` is a valid OpenRouter key
- [ ] `DOMAIN` matches the actual domain
- [ ] Ports 80/443 are open in firewall
- [ ] Traefik network `frontend` exists
- [ ] No `.env` file is committed to git
- [ ] `docker-compose.prod.yml` is in `.gitignore`
- [ ] `debug/` volume removed or restricted in production
- [ ] ONNX reranker pre-exported if `RERANKER_ENABLED=true`
