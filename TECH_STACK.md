# Technology Stack

## Backend
- **Language**: Python 3.13
- **Web framework**: FastAPI (latest from PyPI)
- **Telegram bot**: aiogram 3.x (latest from PyPI)
- **Database ORM**: SQLAlchemy 2.0+ (latest from PyPI)
- **Database migrations**: Alembic (latest from PyPI)
- **Vector extension**: pgvector (latest from PyPI)
- **Background tasks**: Celery (latest from PyPI) with Redis broker (latest from PyPI)

## LLM Integration
- **LLM client**: openai SDK (latest from PyPI)
- **Abstract LLM provider** to support switching between DeepSeek, Yandex GPT, GigaChat, etc. (via OpenRouter)
- Embedding dimension: configurable (Qwen3-Embedding-8B: 1024)

## Frontend
- **Public pages**: React 19 + TypeScript, Tailwind CSS, TanStack Query
- **Admin panel**: React SPA (`frontend/src/pages/admin/`) — 13 страниц
  - JSON API backend (`/api/admin/*`) с JWT-аутентификацией
  - Login, Dashboard, Feedbacks, Batches, Stats, Metrics, Topics, Questions, Upload CSV
- **AdminLayout**: React Router v7 + Route Guards (AdminAuthGuard)
- **Styling**: Tailwind CSS v4 (zero runtime, utility-first) — как публичная часть, так и админка

## Monitoring & Observability
- **Metrics**: prometheus-client (latest from PyPI)
- **Logging**: structlog (latest from PyPI) + python-json-logger (latest from PyPI)
- **Health checks**: FastAPI built‑in

## Containerization & Deployment
- **Docker**: Multi‑stage Dockerfile for production (base image `debian:13-slim`)
- **Docker Compose**: For local development and production deployment

## Testing
- **Framework**: pytest, pytest-asyncio, pytest-cov (latest from PyPI)
- **Mocking**: responses, aioresponses (latest from PyPI)
- **Coverage target**: 80%
- **Mutation testing**: `mutmut` (planned for future integration)

## CI/CD
- **Version control**: Forgejo (or GitHub)
- **CI**: Forgejo Actions (compatible with GitHub Actions)
- **Workflow**: `.forgejo/workflows/tests.yml` – runs tests on push (excluding external LLM calls)

## Development Environment
- **OS**: Any Linux (Debian 13, Ubuntu, etc.)
- **Tools**: Make, docker-compose, pre-commit hooks (optional)
