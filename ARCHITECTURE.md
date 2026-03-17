# System Architecture (C4 Model)

## Context Diagram
[Guest] --(fills)--> [Feedback Form] --(CSV)--> [Insomnia Analytics System]
[Organizer] --(asks questions via Telegram)--> [Insomnia Analytics System]
[Organizer] --(manages data via Web Admin)--> [Insomnia Analytics System]
[Insomnia Analytics System] --(uses)--> [LLM Provider API (OpenRouter: DeepSeek + Qwen)]

## Container Diagram
+-------------------+ +-------------------+ +-------------------+
| Telegram Bot | | Web Admin | | Background |
| (aiogram) |<----->| (FastAPI+Jinja2)|<----->| Worker (Celery) |
+-------------------+ +-------------------+ +-------------------+
^ ^ ^
| | |
v v v
+-----------------------------------------------------------------------+
| PostgreSQL + pgvector |
| (feedbacks with answers JSONB, chunks) |
+-----------------------------------------------------------------------+
^ ^ ^
| | |
+---------------------------+---------------------------+
|
v
+-------------------+
| Redis (broker) |
+-------------------+

## Component Diagram (RAG Flow)
[User] -> [Telegram Bot] -> [RAG Engine]
[RAG Engine] -> [Embedding Generator] -> [pgvector Search]
[RAG Engine] -> [LLM Client] -> [OpenRouter API (DeepSeek)]
[RAG Engine] -> [Response Formatter] -> [Bot] -> [User]

## Data Flow (CSV Import)
1. Admin uploads CSV via Web Admin.
2. FastAPI saves file and queues a Celery task.
3. Celery task:
   - Parses CSV, validates rows, inserts into `raw_feedbacks`.
   - For each open‑ended answer, calls LLM (chunking prompt) → gets chunks.
   - For each chunk, calls embeddings API → stores in `chunks`.
4. Prometheus metrics updated.

## Deployment Diagram
- Single VPS (2 vCPU, 4 GB RAM) running Docker containers:
  - `app`: FastAPI + Telegram bot
  - `db`: PostgreSQL 15+ with pgvector
  - `redis`: Redis (broker)
  - `worker`: Celery worker
- All containers communicate via Docker network.
- Prometheus metrics exposed on `/metrics` from `app` container.
