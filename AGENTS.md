# Instructions for OpenCode

You are tasked with generating a complete Python project for the Insomnia Feedback Analysis System.

## Input Files (context)

Review these files carefully — they contain all requirements:

- `REQUIREMENTS.md` – functional and non-functional requirements
- `ARCHITECTURE.md` – C4 architecture, data flow, component diagrams
- `TECH_STACK.md` – detailed technology stack with versions
- `MVP_SCOPE.md` – what must be included in the MVP
- `FUTURE_PLANS.md` – future extensions (for architectural awareness)
- `sample.csv` – a sample CSV file with real feedback (shortened version to illustrate the format and content)

## Project Generation Requirements

### 0. Safety Rules (CRITICAL)

**NEVER do the following without explicit confirmation from the user:**

- Delete database volumes or drop tables
- Delete any files outside the codebase (e.g., docker volumes, local files)
- Delete files in `.gitignore` directories: `debug/`, `backups/`, `test_data/`, and any others
- Delete any user files that are not part of the git repository
- Modify or delete user data
- Run destructive commands (DROP, DELETE, TRUNCATE) on databases
- Delete Docker images, volumes, or containers without permission

**If disk space is needed:**
- Tell the user
- Wait for explicit permission
- Do NOT delete anything yourself

**If the user says "data can be deleted" or similar:**
- Clarify exactly what data: specific columns? specific tables? all data?
- Never assume this permission extends to other operations
- When in doubt — ask for confirmation

**CRITICAL REMINDER:** User's files on their laptop belong to them, not to me. I do not know what files are important. Always ask before deleting anything.

#### Pre-Destructive Action Checklist

**MANDATORY** - Before ANY file deletion, bash rm command, or destructive database operation:

1. **Is this file in `.gitignore`?**
   - If yes → STOP. Ask user.
   - Check with: `cat .gitignore | grep <filename>`

2. **Is this file/directory outside `/home/samson/work/ifas`?**
   - If yes → STOP. Ask user.

3. **Is this a system directory (`/tmp`, `/var`, `/home` without `work/ifas`)?**
   - If yes → STOP. Ask user.

4. **Am I doing this to "free up disk space"?**
   - If yes → STOP. Ask user. Say: "Disk space is low. I need your permission to delete X."

5. **Did user explicitly ask me to delete this specific thing?**
   - If no → STOP. Ask user.

**If ANY answer triggers STOP → Ask user before proceeding.**

### 1. Code Quality & Style

**BASIC PRINCIPLE:** Write code as if it will be maintained by someone who is tired, distracted, and mildly annoyed.

- All code comments and docstrings must be in **Russian**.
- All user-facing documentation (README, ARCHITECTURE, etc.) must be in **Russian**.
- Follow **best practices as of Spring 2026**:
  - PEP 8 compliance.
  - Use type hints throughout.
  - Use async/await for I/O-bound operations (database, HTTP calls).
  - Apply dependency injection for testability.
  - Handle errors gracefully with appropriate logging.

**If I'm about to write code that:**
- Has known bugs (e.g., untested SQL queries) → Fix before moving on
- Contradicts project conventions → Follow project conventions
- Is a quick hack instead of proper solution → Write proper solution
  - Structure code into logical modules with clear responsibilities.
- **Documentation**:
  - Every module, class, and function must have a docstring explaining its purpose, parameters, return values, and any side effects.
  - Use a consistent docstring format (e.g., reStructuredText or Google style) that is compatible with Sphinx.
  - Provide inline comments for non‑obvious logic.

### 1.1 Architectural Decisions & Programming Patterns

**Always follow established patterns:**

- **Separation of Concerns**: Keep data access (repositories), business logic (services), and presentation (API/handlers) separate
- **Single Responsibility**: Each class/function does one thing well
- **Repository Pattern**: Use repositories for all database access, not raw queries in handlers
- **DTO Pattern**: Use typed DTOs instead of raw dicts for data transfer between layers
- **Dependency Injection**: Inject dependencies via constructor, not global state

**Database Queries (SQL):**
- Test SQL queries **before** using in production code
- Use SQLAlchemy ORM patterns that match the codebase style
- Avoid raw SQL unless absolutely necessary
- For complex queries, consider:
  - Using subqueries properly (test them)
  - Using window functions (ROW_NUMBER, etc.)
  - Using CTEs (Common Table Expressions)
- If query fails in production → Fix immediately, don't leave broken code

**When choosing between approaches:**
1. Prefer the approach that matches existing codebase patterns
2. If I don't know the best pattern → Ask user
3. Don't invent new patterns without justification

### 1.2 Error Fixing & Root Cause Analysis

**When fixing a bug, ALWAYS follow this process:**

1. **Find the root cause, not just the symptom.**
   - Ask: *"Why did this happen?"* BEFORE *"How do I fix it?"*
   - If an error is in a query → check the model, migrations, DB configuration.
   - If an error is in data → check the data source, validation, serialization.
   - If a test fails → check whether the test is correct, not just silence it.

2. **Fix the source, not the symptom.**
   - Never add workarounds at the point of failure.
   - Example: If `ARRAY(String)` generates wrong SQL type → fix the model definition, don't add a cast in every query.
   - Example: If a template expects a key that the repository doesn't return → fix the repository, don't add a default in the template.

3. **Never leave hardcoded placeholder values as "temporary fixes".**
   - If you can't implement the real logic right now → raise an exception with a clear message, don't return zeros/empty strings.
   - Hardcoded values hide bugs and make them harder to find later.

4. **If unsure → describe both options (systematic vs quick) with risks and ask.**
   - Systematic: fixes the root cause, may take longer, prevents future bugs.
   - Quick: fixes the symptom, fast, but the bug may resurface elsewhere.

5. **Tests must catch the class of bug you just fixed.**
   - If a 500 error happened because a column was missing from SELECT → add a test that verifies the column is present.
   - If a mock didn't catch the bug → improve the mock or add an integration test.

**Signs I should ask before implementing:**
- Unfamiliar library or pattern
- Complex SQL joins or subqueries
- Architectural changes (new files, new modules)
- Changes affecting multiple components

### 2. Technology Stack (with versions)

**System packages (from Debian 13/trixie repositories):**
- Python 3.13.x (default in Debian 13)
- PostgreSQL 17 with pgvector 0.8.0-1
- FastAPI 0.115.11-4
- python3-openai 1.69.0-1
- sphinx-celery 2.0.0 (for documentation)

**Python packages (from PyPI, latest stable as of Spring 2026):**
- aiogram >=3.25.0 (not in Debian repos) - Bot API 9.5 support
- prometheus-client >=0.20.0 (only Rust version in Debian, need Python package)
- structlog >=24.0.0 (not in Debian repos)
- python-json-logger >=2.0.0 (not in Debian repos)
- sqlalchemy >=2.0.30 (compatible with Debian 13)
- alembic >=1.13.0
- pytest, pytest-asyncio, pytest-cov, responses, aioresponses

**Redis:**
- Use official Redis repository for Debian 13 (Redis 8.4.x) as per Redis versioning best practices [citation:7]

### 3. Git Workflow
After each code generation iteration, you MUST:
1. Stage all changes (`git add .`)
2. Generate a descriptive commit message summarizing what was implemented in this iteration
3. Commit with message: `"OpenCode iteration: [brief description]"`

Example:
```bash
git commit -m "OpenCode iteration: added database models and alembic migrations"
```

This ensures traceability and allows rolling back if needed.

### 4. Docker & Deployment
- Provide multi-stage Dockerfile for production (based on Debian 13 slim)
- Provide docker-compose.yml with services: app, db (postgres+pgvector), redis, celery worker
- Use environment variables for configuration
- Include manual deployment instructions in README.md

### 5. Testing
- Unit tests for core logic
- Integration tests with in-memory SQLite database
- Mock tests for async operations (asyncio)
- Mock tests for LLM providers
- Tests requiring actual LLM calls must be marked as manual (`@pytest.mark.external`) and excluded from CI
- Target coverage: 80%

### 5.1 Mutation-Resistant Testing
To ensure high-quality tests that can survive mutation testing (e.g., with `mutmut`), follow these guidelines when writing tests:
- **Test logic, not just code paths**: Verify that returned values are correct according to business logic, not just that something is returned.
- **Cover edge cases**: Explicitly test boundaries (empty collections, zero, negative values, None, max/min).
- **Assert on state changes**: If a function modifies an object or external state, verify the state change.
- **Avoid mirroring implementation**: Do not replicate the function's internal logic in the test; use pre-calculated constants or known-good datasets.
- **Test exceptions**: Write explicit tests for expected exceptions using `pytest.raises`.
- **Isolate tests**: Unit tests must be independent; use mocks/fixtures to isolate from dependencies.
These practices will help ensure that tests are robust and will catch real bugs when mutation testing is introduced later.

### 6. Documentation

### 6.1 Domain Events Architecture

For async embedding generation after entity creation:

- **Events**: `app/events/__init__.py` - ChunkCreated, QuestionCreated
- **Handlers**: `app/events/handlers.py` - connects events to Celery tasks
- **Flow**:
  1. Repository creates chunk/question
  2. Repository emits event via `emit(ChunkCreated(...))` or `emit(QuestionCreated(...))`
  3. Handler receives event and calls `generate_embeddings_batch.delay([chunk_id])`
  4. Celery task generates embedding asynchronously

**Behavior**:
- LLM_ENABLED=true: Embedding generated automatically after entity creation
- LLM_ENABLED=false: Entity created with embedding=None, Celery task skips generation

### 7. Documentation
- Sphinx documentation with HTML output generation
- Documentation must include:
  - C4 model diagrams (PlantUML or Mermaid text format)
  - Architecture block diagrams
  - User manual in Russian
  - Deployment guide in Russian
  - Configuration guide in Russian
- Configuration examples: `.env.example`, `config/prompts.yaml`, `config/settings.yaml`

### 7. CI/CD
- Forgejo Actions workflow (`.forgejo/workflows/tests.yml`) to run tests on push
- No automatic deployment (manual only)

### 8. Logging Requirements
- Use structlog for structured logging throughout the application
- All services must include contextual information in logs
- Error handling must include appropriate log levels (DEBUG, INFO, WARNING, ERROR)
- Use contextvars for request-specific logging

### 9. Error Handling
- Graceful error handling with custom exception classes where appropriate
- All exceptions must include appropriate context in logs
- Use FastAPI exception handlers for API errors

### 10. Static Analysis
Static analysis uses **minimal configuration** now, with plans for stricter rules in the future:
- **Ruff**: Enabled with extended rules (T20, PTH, PL, S, RUF, UP, F, I, N). Run with `ruff check .` and `ruff format .`
- **MyPy**: Basic configuration enabled. Run with `mypy app/`
- **Pre-commit hooks**: Configured in `.pre-commit-config.yaml`. Install with `pre-commit install`
- **CI**: Forgejo Actions workflow at `.forgejo/workflows/static-analysis.yml`
- **Deferred**: MyPy strict mode (`disallow_untyped_defs = true`) requires ~25 fixes and is postponed until codebase is more mature

### 10.1 Feedback Date Handling

Each feedback record has two timestamps:
- **interview_date**: Date/time from CSV ("Отметка времени" column). Parsed with format `%m/%d/%Y %H:%M:%S` (e.g., "7/21/2025 12:34:31"), stored with Moscow timezone (Europe/Moscow).
- **created_at**: Date/time when the feedback was uploaded to the system (UTC).

These are displayed in the admin interface:
- List view: "Дата отзыва" (from CSV) and "Дата загрузки" (system upload)
- Detail view: Both dates shown

### 10.2 Pagination

Admin panel uses smart pagination:
- **100 items per page** (configurable in `app/api/admin.py`)
- Shows window around current page (±2 pages)
- Includes "Previous" / "Next" buttons
- CSS prevents horizontal scrolling on mobile

### 10.3 Chunk Display Colors

Admin panel displays chunks with colored badges based on chunk type and sentiment:
- **Ideas**: Always blue (#3b82f6)
- **Philosophy**: Always orange (#f97316)
- **Praise/Problems**: Color interpolated based on sentiment
  - -1.0 → red (#ef4444)
  -  0.0 → gray (#6b7280)
  - +1.0 → green (#22c55e)
  - Linear RGB interpolation between endpoints
- Colors are configured in `config/settings.yaml` under `colors.chunks`
- Function `get_chunk_color()` in `app/utils/colors.py` handles calculation
- Jinja2 filter `chunk_color` registered for templates
- Same logic will be used for Telegram bot display (future)

### 10.4 Future Static Analysis Enhancements
See `FUTURE_PLANS.md` for detailed roadmap on:
- Enabling MyPy strict mode
- Adding more Ruff rules
- Integrating mutation testing

### 11. Architecture Decisions
Record key architectural decisions in `ARCHITECTURE_DECISIONS.md`. New decisions should be documented when:
- Choosing between multiple implementation approaches
- Making trade-offs (e.g., simplicity vs. performance)
- Deferring work to future iterations

### 12. Database Migrations (Alembic)

#### Overview
- Use Alembic for database schema versioning and migrations
- Migration files located in `alembic/versions/`
- Run migrations manually after database setup or schema changes

#### Commands
```bash
# Apply all pending migrations
alembic upgrade head

# Create new migration (auto-generate from model changes)
alembic revision --autogenerate -m "description"

# Rollback last migration
alembic downgrade -1

# Check current migration status
alembic current
```

#### Docker
```bash
# Run migrations in container
docker compose exec app alembic upgrade head

# Create new migration in container
docker compose exec app alembic revision --autogenerate -m "description"
```

#### Important
- Always backup database before running migrations in production
- Test migrations locally first
- Migration scripts must be idempotent (safe to run multiple times)

### 14. Docker

#### Debian 13 Specifics
- Use `dist-packages` instead of `site-packages` (correct path for Debian 13 with `--break-system-packages`)
- Use `python3` instead of `python` command (Debian 13 default)
- Do NOT use editable install (`-e .`) in Dockerfile — it breaks multi-stage builds
- Copy both `/usr/local/lib/python3.13/dist-packages` AND `/usr/lib/python3/dist-packages` to capture system packages installed by pip in Debian

#### Building
```bash
docker compose build
```

#### Running
```bash
docker compose up -d
```

#### Environment
Update `.env` with Docker network hostnames:
```bash
POSTGRES_HOST=db
REDIS_HOST=redis
DATABASE_URL=postgresql+asyncpg://user:pass@db:5432/ifas
CELERY_BROKER_URL=redis://redis:6379/0
```

#### Database Setup
Before first run, apply Alembic migrations:
```bash
docker compose exec app alembic upgrade head
```

### 15. Celery Worker Database Connections

#### The Fork Problem
Celery workers use `fork()` to create worker processes. This causes issues with asyncpg:
- Database connections from parent process become invalid in child processes
- Error: "another operation is in progress" or "connection already closed"

#### Solution
Create isolated database connections for each worker task:

```python
# In app/db/database.py
def create_session_maker_for_worker() -> async_sessionmaker[AsyncSession]:
    """Create new session maker for Celery workers (isolated from parent)."""
    engine = create_async_engine(
        settings.database_url,
        pool_size=5,  # Smaller pool for workers
        max_overflow=10,
    )
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# In tasks.py
async def _process():
    session_maker = create_session_maker_for_worker()  # Fresh connection!
    async with session_maker() as session:
        # ... do work ...
        await session.commit()  # Always commit!
```

#### Common Mistakes to Avoid
1. **Don't use singleton session maker in Celery** - connections are invalid after fork()
2. **Always commit transactions** - SQLAlchemy auto-rolls back on session exit if not committed
3. **Add packaging dependency** - required by kombu (Celery Redis broker)

### 16. Manual Testing Utilities

For manual testing without real LLM API (e.g., OpenRouter balance exhausted):

#### Generate LLM Prompts from CSV
```bash
# Output prompts (JSON format, includes function schema)
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 -o prompts.jsonl

# Output only user prompts (for manual copy-paste)
python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 --raw > prompts.txt
```

Workflow:
1. Generate prompts: `python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 --raw > prompts.txt`
2. Copy prompts from `prompts.txt` and paste into LLM chat (via OpenRouter)
3. Save LLM response to file (e.g., `response.json`)
4. Import chunks: `python -m tools.import.import_chunks response.json`

#### Import Chunks from LLM Response
```bash
# Dry run (show what would be imported)
python -m tools.import.import_chunks response.json --dry-run

# Actually import to database
python -m tools.import.import_chunks response.json

# Import with embedding generation
python -m tools.import.import_chunks response.json --generate-embeddings
```

Expected LLM response format (nested feedbacks array):
```json
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "chunks": [
        {"chunk_type": "praise", "text": "...", "sentiment": 0.8, "topics": ["атмосфера"]},
        {"chunk_type": "problem", "text": "...", "sentiment": -0.6, "topics": ["очереди"]}
      ],
      "answers_basics": {
        "praise": {"sentiment": 0.8, "is_detailed": true},
        "problem": {"sentiment": -0.6, "is_detailed": false}
      }
    }
  ]
}
```

Where:
- **feedback_id**: ID of the feedback record in database
- **chunks**: array of chunk objects
  - **chunk_type**: praise, problem, proposal, solution, vibe
  - **text**: chunk text
  - **sentiment**: float from -1 (negative) to 1 (positive)
  - **topics**: array of strings in Russian (max 3)
- **answers_basics**: optional, updates FeedbackAnswer records
  - **sentiment**: sentiment value for the answer
  - **is_detailed**: boolean, maps to is_coherent field

## Output Format
Generate all project files in a structured manner. I will review and test locally, then we can iterate if needed.

---

## Topics Feature

### Admin Panel
- **URL**: `/admin/topics` — HTML page with all topics
- Shows topics sorted by popularity (descending) initially
- **Sorting**: Click on column headers to sort (ascending/descending toggle)
- **Format**: Each table shows topic counts and median sentiments
- **Neutral color** for "Total" column (all topics)
- Color of `<praise>` and `<problem>` is determined by their respective median sentiments
- Color of `<proposal>` and `<vibe>` uses fixed colors (blue and orange)
- Navigation tabs: All topics / Praise / Problem / Proposal / Solution / Vibe
- Each table shows: "Всего тем: X, Всего упоминаний: Y" header
- **Topic names are clickable** - clicking a topic navigates to its detail page
- Removed duplicate "По темам" section (already available via tabs)

### Topic Detail Page
- **URL**: `/admin/topics/<topic_name>` — detail page for a specific topic
- **URL**: `/admin/topics/<topic_name>?type=<chunk_type>` — filtered by chunk type
- **Shows**:
  - Total chunks count
  - Unique feedbacks count
  - Paginated list (50 per page)
- **Table columns** (sorted by absolute sentiment, descending):
  - Emoji type (if no type filter)
  - Text (link to feedback)
  - Age
  - Job field
  - Position
  - First time emoji (🆕 if first time)

### Telegram Bot Commands
- `/topics` — all topics with breakdown (no scale)
- `/topic_praise` — topics from praise with scale and median sentiment
- `/topic_problem` — topics from problems with scale and median sentiment
- `/topic_proposal` — topics from proposals (count only)
- `/topic_solution` — topics from solutions (count only)
- `/topic_vibe` — topics from vibes (count only)
- `/topic <name> [type]` — details of a specific topic (optional type filter)

### Scale Visualization
Telegram bot uses 7-character scale to visualize sentiment:
- 🔴────── negative (-1.0)
- ───⚪─── neutral (0.0)
- ─────🟢 positive (1.0)

Format: `<scale> <topic> <bold_sum> (breakdown)`

### Implementation
- Repository methods: `get_topics_summary()`, `get_topics_by_chunk_type()`
- Color functions: `calculate_median()`, `get_sentiment_color()`, `get_chunk_color()`
- All topics sorted by total count (descending)
- Uses SQL aggregation (`unnest()`, `GROUP BY`, `FILTER WHERE`) for performance
- Maximum 15 topics per message with "... ещё N тем" indicator

---

## 17. Многоэтапная обработка отзывов (Multi-Stage Processing)

### Обзор

Система обрабатывает отзывы в два этапа для повышения качества:

- **Stage 1** (базовое чанкирование): Использует `deepseek/deepseek-chat`
  - Разбиение ответов на чанки
  - Определение тональности (sentiment)
  - Определение развёрнутости (is_detailed)
  - Извлечение тем (до 3 на чанок)

- **Stage 2** (детальный анализ): Использует `deepseek/deepseek-r1-0528`
  - Заголовки для ответов с is_detailed=true
  - Подробно раскрытые темы (detailed_topics)
  - Сводка по всему отзыву (headline, main_topics, writing_style, overall_sentiment)

### Конфигурация

В `config/settings.yaml`:
```yaml
processing:
  stage1_enabled: true    # Включить Stage 1
  stage2_enabled: true    # Включить Stage 2
  stage1_model: "deepseek/deepseek-chat"
  stage2_model: "deepseek/deepseek-r1-0528"
  stage1_temperature: 0.3
  stage2_temperature: 0.5
```

### Промпты

В `config/prompts.yaml`:
```yaml
common:
  preamble: | # Общая преамбула для всех этапов

chunking_stage1:
  system: | # Инструкции для Stage 1
  user_template: | # Шаблон пользовательского сообщения

chunking_stage2:
  system: | # Инструкции для Stage 2
  user_template: |
```

### Function Calling схемы

В `app/llm/base.py`:
- `TOOL_STAGE1_CHUNKING` — возвращает chunks, answers_basics (sentiment, is_detailed)
- `TOOL_STAGE2_ANALYSIS` — возвращает answers_details (headline, detailed_topics), feedback_summary

### Tracking

Поле `processing_stage` в таблице `feedbacks`:
- `stage1` — Stage 1 выполнен
- `stage2` — Stage 2 выполнен
- `completed` — обработка завершена

### Retry

Эндпоинт для повтора Stage 2:
```
POST /admin/feedbacks/{id}/retry-stage2
```

Требует `processing_stage == "stage1"`.

### Debug файлы

При `LLM_DEBUG=true`:
```
debug/
├── stage1/
│   ├── prompt_*.json
│   ├── response_*.json
│   ├── reasoning_*.json
│   └── full_*.json
├── stage2/
│   └── ...
└── stats_*.json
```

---

## 19. Динамический батчинг для Stage1

### Обзор

Система использует динамический батчинг для оптимизации обработки отзывов через LLM:

- **CSV загрузка**: FFD (First-Fit Decreasing) алгоритм для группировки отзывов по токенам
- **Потоковая обработка**: Redis-буфер с flush по лимиту или таймауту

### Конфигурация

В `config/settings.yaml`:

```yaml
batch_processing:
  max_batch_tokens: 12000        # макс. токенов в батче
  reserve_tokens_for_response: 4000  # резерв для ответа LLM
  batch_timeout_seconds: 30       # таймаут flush буфера
  token_estimation_method: "tiktoken"  # tiktoken или chars
```

### Алгоритмы

#### FFD (CSV загрузка)

FFD (First-Fit Decreasing) группирует отзывы в батчи:

1. Сортируем отзывы по убыванию токенов
2. Жадно размещаем каждый в первый подходящий батч
3. "Кит" (отзыв > max_tokens) отправляется отдельным батчем

#### Redis буфер (потоковая обработка)

Для новых отзывов (не через CSV):

1. Оцениваем токены нового отзыва
2. Проверяем: total_tokens + new_tokens > limit?
   - Да: flush текущего буфера, создаём новый
   - Нет: добавляем в буфер
3. Celery Beat задача `flush_batch_buffers` каждые 15 сек
   - Проверяет `first_added` vs таймаут
   - Flush при превышении `batch_timeout_seconds`

### Модули

- `app/llm/token_counter.py`: подсчёт токенов (tiktoken)
- `app/services/batch_batcher.py`: FFD-алгоритм
- `app/services/batch_accumulator.py`: Redis-буфер
- `app/workers/tasks.py`: интеграция с Celery

### Пример использования

```python
# CSV загрузка - автоматически использует FFD
process_csv_upload.delay(csv_content, year=2025)

# Потоковая обработка
from app.workers.tasks import add_feedback_to_buffer
add_feedback_to_buffer(feedback_id, answers)
```

---

## 18. Разработка Tools

### Архитектурные требования

#### 18.1 Доступ к БД

- Использовать `tools/common.py` для работы с сессией БД
- НЕ создавать свой `create_async_engine` или `async_sessionmaker`
- Исключение: поддержка `--db-host` требует локального создания engine

```python
# Правильно:
from tools.common import get_session
from tools.repositories import ToolChunkRepository

# Неправильно:
from sqlalchemy.ext.asyncio import create_async_engine
engine = create_async_engine(...)
```

#### 18.2 Repository Pattern

- Все операции с данными через Repository классы
- `app/db/repositories.py` — для стандартных операций (production)
- `tools/repositories.py` — только для специфичных для tools

```python
# Правильно:
from app.db.repositories import ChunkRepository
from tools.repositories import ToolChunkRepository

# Использовать ToolChunkRepository для специфичных методов
```

#### 18.3 Services

- Использовать `app/services/chunking.py` (`ChunkingService`, `EmbeddingService`)
- НЕ дублировать бизнес-логику

```python
# Правильно:
from app.services.chunking import EmbeddingService, ChunkData

embedding_service = EmbeddingService()
chunks_data: list[ChunkData] = [
    {"text": chunk.text, "chunk_type": chunk.chunk_type, "topics": chunk.topics}
    for chunk in chunks
]
embeddings = await embedding_service.embed_texts(chunks_data)
```

#### 18.4 Конфигурация

- Все константы читать из `config/settings.yaml`
- Использовать `tools/config.py` для доступа

```python
# Правильно:
from tools.config import get_embedding_batch_size, get_vector_dimension

batch_size = get_embedding_batch_size()  # Из конфига
dimension = get_vector_dimension()        # Из конфига

# Неправильно:
batch_size = 100  # Хардкод
```

#### 18.5 Источник данных

- **НИКОГДА не использовать `SourceFeedback` как источник данных**
- `SourceFeedback` — только архивная таблица для восстановления исходных данных
- Основной источник данных: `FeedbackAnswer`, `Chunk`, `Feedback`

```python
# Правильно:
from tools.repositories import ToolFeedbackAnswerRepository

answer_repo = ToolFeedbackAnswerRepository(session)
answers = await answer_repo.get_all_texts_for_feedback(feedback_id)

# Неправильно:
from app.db.models import SourceFeedback
source = await session.get(SourceFeedback, source_id)
answers = source.answers  # НЕПРАВИЛЬНО!
```

### Структура tools/

```
tools/
├── __init__.py
├── README.md
├── common.py          # get_session(), async context managers
├── config.py          # get_*() функции для конфигурации
├── repositories.py     # Tool*Repository классы
├── embeddings/
│   ├── generate_embeddings.py
│   ├── clear_embeddings.py
│   ├── check_embeddings_normalized.py
│   └── test_batching.py
├── utils/
│   ├── compare_embeddings.py
│   └── replace_topics.py
├── import/
│   ├── import_chunks.py
│   ├── import_boolean_from_csv.py
│   └── fix_boolean_fields.py
├── analysis/
│   ├── analyze_feedback_stats.py
│   ├── analyze_topics.py
│   └── find_similar_topics.py
└── prompts/
    ├── generate_chunk_prompt.py
    └── chunking_manual.md
```

### Пример создания нового tool

```python
"""
Утилита для ...
"""

import argparse
import asyncio
import re

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk

from tools.common import get_session
from tools.config import get_embedding_batch_size
from tools.repositories import ToolChunkRepository


def create_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    settings = get_settings()
    url = settings.database_url

    if db_host:
        # Поддержка --db-host
        if ":" in db_host:
            host, port = db_host.rsplit(":", 1)
            url = re.sub(r"@[^:/]+(?::\d+)?/", f"@{host}:{port}/", url)
        else:
            url = re.sub(r"@([^:]+):", f"@{db_host}:", url)

    engine = create_async_engine(url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def main():
    parser = argparse.ArgumentParser(description="Описание")
    parser.add_argument("--db-host", type=str, default=None, help="Хост БД")
    args = parser.parse_args()

    session_maker = create_session_maker(args.db_host)

    async with session_maker() as session:
        chunk_repo = ToolChunkRepository(session)
        # ... логика ...

if __name__ == "__main__":
    asyncio.run(main())
```

### Удаление мёртвого кода

При рефакторинге tools удалять:
- Неиспользуемые импорты
- Дублирующие функции
- Устаревшие комментарии
- `build_feedback_prompt()` если не используется
- `get_function_schema()` если не используется
