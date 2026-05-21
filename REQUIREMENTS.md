# Insomnia Feedback Analysis System – Requirements

## Project Overview
We organize an annual open-air animation festival "Insomnia" (Бессонница). After each festival, we collect thousands of feedback responses from guests (and later from volunteers and organizers). We need an AI-powered system to analyze this feedback.

The system will:
- Ingest CSV files with feedback (multiple years, varying schemas but semantically similar).
- Automatically split long answers into semantic chunks with sentiment and topic tagging using an LLM.
- Store chunks with embeddings in PostgreSQL + pgvector.
- Provide a Telegram bot for organizers to ask natural language questions about the feedback.
- Answer analytical questions (e.g., "top 10 problems with roads", "what do guests praise most?", "unusual ideas", "how has perception of food changed over years?").
- Provide references to original feedback chunks/sources.
- Include a simple web admin panel to upload CSV, view raw feedback and generated chunks, delete spam feedback, and manage data.
- Be deployable on a small VPS (2 vCPU, 4 GB RAM) using Docker.
- Be designed for future extensions: linking feedback to festival services, detecting blind spots, volunteer feedback, etc.

## Users
- ~100 festival organizers (equal rights, no authentication needed in Telegram bot).
- Admin panel requires JWT token authentication (password from env → token).

## Interfaces
### Telegram Bot (main interface)
- No authentication.
- Commands:
  - `/help` – show help.
  - `/sources` – show references (e.g., `/feedback_123`, `/feedback_456`) for the last answer.
  - `/feedback_<id>` – fetch and display full raw feedback by ID.
- Responds to natural language questions using RAG.
- Maintains conversation context (last 5 messages) to allow follow-up questions.
- If insufficient data, responds with "I don't have enough data to answer that."

### Web Admin Panel
- Built with React SPA (`frontend/`) + FastAPI JSON API (`/api/admin/*`).
- JWT authentication (password from env → HS256 token, 24h expiry).
- Features:
  - Dashboard with 7 navigation cards.
  - List feedbacks (paginated, sortable by ID).
  - View feedback details: raw data + chunks with sentiment, topics, reasoning.
  - Delete a feedback (cascade delete its chunks).
  - Retry Stage 1/Stage 2 processing.
  - Regenerate chunk embeddings.
  - Upload CSV (with year selection). Upload triggers background processing.
  - Batch history with LLM token/cost statistics.
  - Aggregated statistics (tokens, cost, duration by stage).
  - Topic management (list, filter by type, detail view).
  - Question management (list, create, view similar chunks).
  - Live Prometheus metrics dashboard (auto-refresh every 10s).

## Functional Requirements
### Data Ingestion
- Parse CSV files with columns:
  - Year (derived from filename or user input)
  - Age, job_field, position (text fields, may contain emojis)
  - Open-ended answers (multiple fields: "what was great", "what was bad", "ideas for next year", "what is Insomnia for you")
- Save raw data in `raw_feedbacks` table (JSONB for answers).
- Trigger asynchronous processing pipeline (Celery task) to generate chunks and embeddings.

### Chunking & Analysis
- For each open-ended answer, call LLM with a prompt that returns a JSON array of chunks.
- Each chunk must have:
  - `text` (string)
  - `sentiment` (one of: "positive", "neutral", "negative") – 3-scale for MVP, but architecture should allow future 5-scale.
  - `topics` (array of free‑form strings, max 3)
  - `type` (one of: "problem", "praise", "idea", "philosophy", "general")
- For the philosophy question ("what is Insomnia for you"), use a separate prompt to extract key metaphors and values; store as a chunk with type `philosophy`.
- Generate embeddings for each chunk using the LLM provider's embeddings API.
- Store chunks in `chunks` table with metadata (age, job_field, year, original_question, etc.).

### RAG Query
- User sends a question.
- Generate embedding for the question.
- Perform vector search in `chunks` using pgvector (HNSW index) to find top‑K (e.g., 20) most relevant chunks.
- Build a prompt with:
  - Conversation history (last 5 messages)
  - Retrieved chunks (as context)
  - Instruction to answer based only on provided chunks.
- Send to LLM and return answer.
- Store used chunk IDs for the `/sources` command.

### Commands
- `/help` – display help text.
- `/sources` – return a list of links like `/feedback_123` for chunks used in the last answer.
- `/feedback_<id>` – fetch full raw feedback by ID and display it (all original fields).

## Non‑Functional Requirements
- **Code quality**: Python 3.13+, FastAPI (async), aiogram 3.x, SQLAlchemy 2.0+, asyncpg, pgvector.
- **Testing**: Unit tests, integration tests with mocked APIs. Tests requiring actual LLM calls are manual. Target coverage 95%.
- **Mutation testing readiness**: Although mutation tests are not run automatically in the MVP, all tests must be written with mutation resistance principles in mind (testing logic, edge cases, state changes, isolation). This ensures high test quality and readiness for future mutation testing integration.
- **Documentation**:
  - Code comments in Russian.
  - Sphinx-generated documentation (Russian).
  - C4 model diagrams in `ARCHITECTURE.md` (PlantUML or Mermaid).
  - Manual deployment instructions in `README.md`.
- **Metrics** (Prometheus):
  - Counters: processed feedbacks, created chunks, LLM requests by type, RAG requests, errors.
  - Histograms: LLM request duration, RAG request duration.
- **Logging**: Structured JSON logging to stdout.
- **Configuration**: `.env` for secrets, YAML files for prompts and settings.
- **Containerization**: Docker, docker-compose.
- **CI/CD**: Forgejo Actions (compatible with GitHub Actions) – run tests on push, manual deploy.
- **Static Analysis**: Ruff linter with extended rules (minimal config), MyPy with basic typing, pre-commit hooks for automated checks, Forgejo Actions CI workflow. Stricter rules (MyPy strict mode) deferred to future.
- **Future‑proofing**:
  - Abstract LLM provider (easy switch between DeepSeek, Russian providers, etc.).
  - Embedding dimension configurable.
  - Sentiment scale extendable (store as float or integer).
  - Metadata in JSONB to allow new fields without schema changes.
  - Support for different CSV schemas in the future.

## Data Model (MVP)
### Table `raw_feedbacks`
- `id` (serial, PK)
- `year` (int)
- `age` (text)
- `job_field` (text) – normalized (by LLM during import)
- `position` (text)
- `answers` (jsonb) – all original answers keyed by question
- `created_at` (timestamptz)

### Table `chunks`
- `id` (serial, PK)
- `raw_feedback_id` (FK to raw_feedbacks)
- `text` (text)
- `embedding` (vector) – dimension configurable (e.g., 1536 for DeepSeek)
- `sentiment` (text) – 'positive'/'neutral'/'negative' (MVP)
- `topics` (text[]) – array of free tags
- `chunk_type` (text) – 'problem'/'praise'/'idea'/'philosophy'/'general'
- `metadata` (jsonb) – age, job_field, year, original_question, etc.
- `created_at` (timestamptz)

Indexes: GIN on metadata, GIN on topics, vector index (HNSW) on embedding.

## Year Handling
- At CSV upload, admin must specify the year. If not provided, derive from current date:
  - If current month ≤ June → use previous year
  - Else → use current year
  (Festival happens in summer.)
