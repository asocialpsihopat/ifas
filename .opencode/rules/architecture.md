# Архитектура IFAS

## Модульная структура `app/`

```
app/
├── api/              # FastAPI эндпоинты (admin_api.py, admin.py [legacy], metrics.py)
├── bot/              # Telegram бот на aiogram (handlers.py, main.py, templates.py)
├── core/             # Конфигурация, логирование, трассировка (config.py, logging.py, correlation.py)
├── db/               # Слой данных (models, repositories, DTO, database.py)
├── events/           # Domain Events (ChunkCreated, QuestionCreated, EventEmitter)
├── llm/              # LLM провайдеры (deepseek/, base.py, token_counter.py)
├── services/         # Бизнес-логика (chunking.py, embeddings.py, batch_batcher.py, batch_accumulator.py, rag.py)
├── utils/            # Production-утилиты (colors.py, retry.py, error_messages.py)
└── workers/          # Celery задачи и конфигурация (tasks.py, celery.py)
```

## Ключевые паттерны

### Repository Pattern
Все операции с БД через репозитории в `app/db/repositories/`:
- `repositories.py` — основные (FeedbackRepository, ChunkRepository, FeedbackAnswerRepository, SourceFeedbackRepository, QuestionRepository, ChunkRelationRepository)
- `topic_repository.py` — работа с темами (SQL-агрегация через `unnest()`)
- `batch_stats_repository.py` — статистика батчей

### DTO Pattern
Типизированные объекты в `app/db/dto.py`:
- `FeedbackInput` — входные данные отзыва для LLM-обработки
- `AnswerTexts` — тексты 5 ответов (personal, praise, problem, solution, proposal)
- `BatchStatsDTO`, `BatchSummaryDTO` — статистика обработки

### Domain Events (async)
Модуль `app/events/`:
- События: `ChunkCreated`, `QuestionCreated`
- `EventEmitter` — регистрация и асинхронная отправка событий
- `await emit()` — async, хендлеры выполняются через `asyncio.gather()`
- `handlers.py` — async `handle_chunk_created` (ранее sync, исправлено Week 6): запуск Celery-задач для эмбеддингов + обновление BM25Index через `asyncio.Lock`
- **flush→emit→commit**: события испускаются ДО `commit()`, исключая потерю при крэше (исправлено Week 7)

### Correlation ID (сквозная трассировка)
- Модуль `app/core/correlation.py`
- FastAPI middleware: генерирует X-Correlation-ID на каждый запрос
- Celery signal handlers: пробрасывают correlation_id через заголовки задач
- structlog.contextvars.merge_contextvars — автоматически во все логи

### Обработка ошибок API
- `DatabaseNotFoundError` → HTTP 404
- `LLMError` → HTTP 502
- `RequestValidationError` → HTTP 422 с деталями
- Глобальные `@app.exception_handler()` в `app/core/main.py`

### JWT Аутентификация админки
- Модуль `app/core/auth.py` — создание и верификация JWT-токенов
- Алгоритм: HS256, HMAC-ключ из `admin_password` + соль `"ifas-jwt-salt"`
- Токен живёт 24 часа, payload: `{sub: "admin", role: "admin", iat, exp}`
- FastAPI-зависимость `verify_admin_token()` — `HTTPBearer`, возвращает 401 при ошибке
- Логин: `POST /api/admin/login` — сравнение пароля через `secrets.compare_digest()`

### JSON Admin API (`app/api/admin_api.py`)
- 18 эндпоинтов под префиксом `/api/admin`, все защищены JWT
- Pydantic-схемы: `LoginRequest/Response`, `PaginationInfo`, `FeedbackListItem`, `BatchListItem`, `StatsSummaryItem`, `TopicListItem`, `QuestionListItem`, `MetricsSnapshot`
- Операции: CRUD отзывов, батчей, тем, вопросов; загрузка CSV; live-метрики
- Legacy `app/api/admin.py` (Jinja2) зарегистрирован, но не используется (React SPA вместо Jinja2)

### CORS
- Настроен через `CORSMiddleware` в `create_app()`
- Разрешены все origin'ы — для dev. В production сузить через `settings.yaml:cors.allow_origins`

### Rate Limiting
- `slowapi` на `/api/admin/login`: 5 запросов в минуту
- Redis-backed rate limit store

### Async Redis
- `BatchAccumulator` использует `redis.asyncio.Redis`, не блокирует event loop
- Все методы BatchAccumulator — async

### Многоэтапная обработка
- **Stage 1**: базовое чанкирование (chunks, sentiment, is_detailed, topics)
- **Stage 2**: детальный анализ (headlines, detailed_topics, feedback summary)
- Stage 2 запускается автоматически после Stage 1 через Celery chain
- Поле `processing_stage` в таблице `feedbacks`: `null → stage1 → stage2 → completed`
- Идемпотентность: guards на каждом этапе проверяют существование данных перед созданием

## Базы данных
- PostgreSQL 17 + pgvector
- Векторный индекс: **HNSW** с параметрами `m=32`, `ef_construction=128` (миграция 022)
- `ef_search=200` применяется через `SET LOCAL hnsw.ef_search` перед каждым векторным поиском
- Миграции через Alembic (`alembic upgrade head`)
- Функция `init_db()` удалена, остаётся только `ensure_pgvector()`

## LLM провайдер
- Единый провайдер через OpenRouter: `https://openrouter.ai/api/v1`
- Обе стадии используют `deepseek/deepseek-v4-flash` с reasoning
- Эмбеддинги: `qwen/qwen3-embedding-8B`, размерность 1024
- Подробности: см. `.opencode/rules/rag-specific.md`

## Конфигурация (Pydantic)
- Все 17 секций `config/settings.yaml` валидируются через Pydantic BaseModel
- Базовый класс `SettingsSection(BaseModel)` с backward-compat (`.get()`, `__getitem__`, `__contains__`, `__iter__`, `items()`)
- AppSettings — plain class с generic `_model_or_empty[T]()` для вывода типа
- Промпты загружаются отдельно из `config/prompts.yaml`

## Celery
- Брокер: Redis
- Все задачи используют контекстный менеджер `worker_session` из `app/db/database.py`
- **НЕ использовать** `create_session_maker_for_worker()` — устаревший паттерн
- Recovery task: `retry_missing_embeddings` (Celery Beat, раз в час) — находит чанки с `embedding IS NULL`
- Подробности: см. `.opencode/rules/celery.md`

## Ссылки
- `ARCHITECTURE_DECISIONS.md` — записи архитектурных решений (AD)
- `.opencode/rules/` — детальные правила по темам
