# System Architecture (C4 Model)

## Context Diagram

```
[Guest] --(fills)--> [Feedback Form] --(CSV)--> [Insomnia Analytics System]
[Organizer] --(asks questions via Telegram)--> [Insomnia Analytics System]
[Organizer] --(manages data via Web Admin)--> [Insomnia Analytics System]
[Insomnia Analytics System] --(uses)--> [LLM Provider API (OpenRouter: DeepSeek R1 + Qwen)]
```

## Container Diagram

```
+-------------------+     +-------------------+     +-------------------+
|   Telegram Bot    |     |     Web Admin     |     |    Background     |
|    (aiogram)     |<---->| (FastAPI+Jinja2) |<---->|  Worker (Celery)  |
+-------------------+     +-------------------+     +-------------------+
        ^                         ^                         ^
        |                         |                         |
        v                         v                         v
+-----------------------------------------------------------------------+
|              PostgreSQL + pgvector (1024-dim embeddings)                |
|           (feedbacks, chunks with JSONB answers)                       |
+-----------------------------------------------------------------------+
        ^                         ^                         ^
        |                         |                         |
        +-------------------------+-------------------------+
                                  |
                                  v
                         +-------------------+
                         |   Redis (broker)  |
                         +-------------------+
```

## Component Diagram (RAG Flow)

```
[User] -> [Telegram Bot] -> [RAG Engine]
                          |
                          v
[Embedding Generator] -> [pgvector Search]
                          |
                          v
[LLM Client] -> [OpenRouter API (DeepSeek)]
                          |
                          v
[Response Formatter] -> [Bot] -> [User]
```

## Data Flow (CSV Import & Processing)

```
1. Admin uploads CSV via Web Admin.
2. FastAPI saves file and queues a Celery task.
3. Celery task (process_csv_upload):
   - Parses CSV, validates rows, inserts into raw_feedbacks + feedbacks.
   - Groups feedbacks into batches (default: 5 per batch).
4. Batch processing task (process_feedbacks_batch):
   - Calls LLM (DeepSeek R1 with reasoning) to chunk multiple feedbacks at once.
   - Generates embeddings with instruction prefixes (Qwen3-Embedding-8B).
   - Stores chunks with 1024-dim L2-normalized embeddings.
5. Prometheus metrics updated.
```

## Batch Processing Architecture

```
CSV Import Flow:
+----------------+    +-------------------+    +---------------------+
| process_csv_   | -> | Create feedback   | -> | Queue batch tasks   |
| upload task    |    | records in DB     |    | (5 feedbacks each) |
+----------------+    +-------------------+    +---------------------+
                                                      |
                                                      v
                              +-----------------------------------+
                              | process_feedbacks_batch task       |
                              +-----------------------------------+
                              | 1. Fetch feedbacks from DB        |
                              | 2. Call LLM (R1 reasoning)       |
                              |    - Parse multiple answers      |
                              |    - Extract: text, sentiment,    |
                              |      topics, chunk_type          |
                              | 3. Generate embeddings          |
                              |    - Add instruction prefixes    |
                              |    - L2 normalize to 1024 dim  |
                              | 4. Store chunks in DB          |
                              +-----------------------------------+
```

## Embedding Optimization (Qwen3-Embedding-8B)

```
Instruction prefix format for chunks:
Instruct: {type_instruction} Topics: {topics_list}
Document: {chunk_text}

Instruction prefix format for questions:
{question_instruction}
{question_text}

Configuration (config/settings.yaml):
- use_instruction_prefix: true/false
- chunk_instructions: per-type english instructions
- question_instruction: for RAG queries
```

## Deployment Diagram

- Single VPS (2 vCPU, 4 GB RAM) running Docker containers:
  - `app`: FastAPI + Telegram bot
  - `db`: PostgreSQL 15+ with pgvector
  - `redis`: Redis (broker)
  - `worker`: Celery worker
- All containers communicate via Docker network.
- Prometheus metrics exposed on `/metrics` from `app` container.
