# MVP Scope

The MVP must include the following features:

## Data Ingestion
- [x] CSV upload via web admin (with year selection).
- [x] Save raw feedbacks in database.
- [x] Trigger background processing (Celery) to generate chunks and embeddings.

## Chunking & Analysis
- [x] Call LLM (DeepSeek) to split open‑ended answers into semantic chunks.
- [x] Extract sentiment (3‑scale: positive/neutral/negative).
- [x] Extract free‑form topics (array of strings).
- [x] Determine chunk type (problem/praise/idea/philosophy/general).
- [x] Handle the philosophy question specially (extract metaphors/values).
- [x] Generate embeddings for each chunk.
- [x] Store chunks with metadata.

## Telegram Bot
- [x] Respond to /help command.
- [x] Respond to natural language questions using RAG.
- [x] Maintain conversation context (last 5 messages).
- [x] Provide /sources command to show references (links to full feedbacks).
- [x] Provide /feedback_<id> command to display full raw feedback.
- [x] If no relevant data, answer "I don't know".

## Admin Panel
- [x] List raw feedbacks with pagination and year filter.
- [x] View detail of a feedback (raw data + list of chunks).
- [x] Delete a feedback (cascade delete its chunks).
- [x] Upload CSV (with year input).
- [x] Simple HTTP basic authentication.

## Metrics & Logging
- [x] Prometheus metrics exported on /metrics.
- [x] JSON logging for all components.

## Documentation
- [x] Code comments in Russian.
- [x] Sphinx documentation (Russian).
- [x] C4 model diagrams in ARCHITECTURE.md.
- [x] Deployment instructions in README.md.
- [x] Configuration examples (.env.example, prompts.yaml).

## Testing
- [x] Unit tests covering core logic.
- [x] Integration tests with mocked APIs.
- [x] Manual tests for LLM‑dependent features (not in CI).

## Deployment
- [x] Dockerfile and docker-compose.yml for production.
- [x] Manual deployment instructions.

## Exclusions from MVP (Future)
- Automatic linking chunks to festival services.
- Blind spot detection.
- Volunteer feedback ingestion.
- 5‑scale sentiment.
- React‑based admin panel.
- Auto‑extraction of filters from user questions (year, age, etc.).
- Support for other messengers.