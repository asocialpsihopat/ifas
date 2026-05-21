# Руководство разработчика IFAS

## Структура проекта

```
ifas/
├── app/                    # Основной код приложения
│   ├── api/                # FastAPI эндпоинты
│   │   ├── admin.py        # Админ-панель (Jinja2, legacy — не используется)
│   │   ├── admin_api.py    # Админ-панель (JSON API, 18 эндпоинтов)
│   │   └── metrics.py      # Prometheus метрики
│   ├── bot/                # Telegram бот (aiogram)
│   │   ├── handlers.py     # Обработчики команд
│   │   ├── main.py         # Запуск бота
│   │   ├── context.py      # Контекст сессии
│   │   └── templates.py    # Шаблоны сообщений
│   ├── core/               # Конфигурация и логирование
│   │   ├── config.py       # Settings (env + YAML)
│   │   ├── correlation.py  # Correlation ID (contextvars + middleware)
│   │   ├── metrics.py      # Prometheus метрики
│   │   └── logging.py      # structlog конфигурация (включая _filter_sensitive_data)
│   ├── db/                 # Слой данных
│   │   ├── database.py     # Engine, session, worker_session
│   │   ├── models.py       # SQLAlchemy модели
│   │   ├── dto.py          # Типизированные DTO
│   │   ├── exceptions.py   # Кастомные исключения
│   │   └── repositories/   # Репозитории
│   │       ├── repositories.py     # Основные репозитории
│   │       ├── topic_repository.py # Темы
│   │       └── batch_stats_repository.py # Статистика батчей
│   ├── events/             # Domain Events
│   │   ├── __init__.py     # EventEmitter, ChunkCreated, QuestionCreated
│   │   └── handlers.py     # Обработчики → Celery задачи
│   ├── llm/                # LLM провайдеры
│   │   ├── base.py         # Абстрактный LLMProvider, схемы
│   │   ├── token_counter.py # Подсчёт токенов (tiktoken)
│   │   └── deepseek/       # DeepSeek через OpenRouter
│   │       ├── provider.py         # Основной класс
│   │       ├── chat_executor.py    # Выполнение вызовов, извлечение reasoning_text
│   │       ├── response_parser.py  # Парсинг ответов
│   │       ├── schemas.py          # Pydantic схемы
│   │       ├── stats_persister.py  # Сохранение статистики
│   │       ├── debug_manager.py    # Debug-файлы
│   │       ├── embedding_handler.py # Эмбеддинги
│   │       ├── reasoning.py        # Reasoning обработка
│   │       └── llm_caller.py       # Низкоуровневый API вызов
│   ├── services/           # Бизнес-логика
│   │   ├── chunking.py     # ChunkingService, EmbeddingService
│   │   ├── batch_batcher.py # FFD-алгоритм
│   │   ├── batch_accumulator.py # Redis-буфер
│   │   ├── rag.py          # RAG движок
│   │   ├── prompt_builder.py # Построение промптов
│   │   ├── factory.py      # Фабрика сервисов
│   │   └── interfaces.py   # Абстрактные интерфейсы
│   ├── utils/              # Production-утилиты
│   │   ├── colors.py       # Цвета чанков
│   │   ├── retry.py        # Механизм повторов
│   │   └── error_messages.py # Сообщения об ошибках
│   └── workers/            # Celery
│       ├── celery.py       # Конфигурация Celery
│       └── tasks.py        # Все задачи
├── config/
│   └── settings.yaml       # YAML конфигурация
├── frontend/               # React SPA (админка, публичные страницы)
├── templates/              # Jinja2 шаблоны админки (legacy — не используются)
├── tools/                  # Утилиты разработки
├── tests/                  # Тесты (pytest)
├── alembic_migrations/     # Миграции БД
└── alembic.ini             # Конфигурация Alembic
```

## Ключевые модули

### `api/` — FastAPI эндпоинты
- **`admin_api.py`** — REST API для админ-панели (JSON, JWT-аутентификация)
  - `POST /api/admin/login` — получение JWT-токена
  - `GET /api/admin/feedbacks` — список отзывов (пагинация, сортировка)
  - `GET /api/admin/feedbacks/{id}` — детальный просмотр отзыва + чанки
  - `POST /api/admin/feedbacks/{id}/delete` — удаление отзыва
  - `POST /api/admin/feedbacks/{id}/rechunk` — переразбиение чанков
  - `POST /api/admin/feedbacks/{id}/retry-stage2` — повтор Stage 2
  - `POST /api/admin/chunks/{id}/regenerate-embedding` — перегенерация эмбеддинга
  - `GET /api/admin/batches` — список батчей
  - `GET /api/admin/batches/{id}` — детали батча + отзывы + чанки
  - `GET /api/admin/stats` — агрегированная статистика
  - `GET /api/admin/topics` — список тем (с фильтром по типу)
  - `GET /api/admin/topics/{name}` — чанки по теме
  - `GET /api/admin/questions` — список вопросов
  - `POST /api/admin/questions` — создание вопроса
  - `GET /api/admin/questions/{id}` — детали вопроса + похожие чанки
  - `POST /api/admin/upload` — загрузка CSV
  - `GET /api/admin/metrics` — live-метрики Prometheus
  - `GET /api/admin/ping` — проверка аутентификации
  - **Аутентификация**: JWT (HS256, 24ч, `app/core/auth.py`)
  - **Фронтенд**: React SPA (`frontend/src/pages/admin/`)
- `admin.py` — **legacy** (Jinja2 шаблоны, HTTP Basic Auth — не используется)
- `metrics.py` — Prometheus метрики (задачи Celery, время выполнения)

### `bot/` — Telegram бот (aiogram)
- Команды: `/topics`, `/topic_*`, `/sources`, `/feedback_<id>`, `/topic <name>`
- RAG-диалог: поиск похожих чанков, генерация ответа через LLM

### `core/` — Конфигурация
- `config.py`:
  - `Settings` — переменные окружения (Pydantic BaseSettings)
  - `AppSettings` — YAML конфигурация
  - `get_settings()`, `get_app_settings()` — кэшированные экземпляры

### `db/` — Слой данных
- **Модели** (`models.py`):
  - `SourceFeedback` — архив CSV
  - `Feedback` — нормализованные отзывы
  - `FeedbackAnswer` — ответы на вопросы
  - `Chunk` — чанки с эмбеддингами (pgvector)
  - `ChunkRelation` — связи чанков
  - `Question` — кэшированные вопросы
  - `FeedbackChunkingStats` — статистика LLM
- **DTO** (`dto.py`):
  - `FeedbackInput` — входные данные для LLM
  - `AnswerTexts` — тексты 5 ответов
  - `BatchStatsDTO`, `BatchSummaryDTO` — статистика
- **Репозитории** (`repositories/`):
  - `FeedbackRepository` — CRUD для отзывов, пагинация, статистика
  - `ChunkRepository` — CRUD для чанков, векторный поиск
  - `FeedbackAnswerRepository` — CRUD для ответов
  - `QuestionRepository` — CRUD для вопросов
  - `TopicRepository` — агрегация тем (unnest, медианный сентимент)
  - `BatchStatsRepository` — статистика батчей
- **Database** (`database.py`):
  - `get_engine()`, `get_session_maker()` — для FastAPI
  - `get_db()` — генератор для Depends()
  - `worker_session()` — контекстный менеджер для Celery
  - `ensure_pgvector()` — проверка расширения pgvector

### `events/` — Domain Events
- `ChunkCreated`, `QuestionCreated` — события
- `EventEmitter` — регистрация и отправка
- `handlers.py` — подписка на события, запуск Celery-задач

### `llm/` — LLM провайдеры
- `base.py` — абстрактный `LLMProvider`, схемы function calling
- `deepseek/` — реализация через OpenRouter
  - `provider.py` — `DeepSeekProvider` (основной класс)
  - `chat_executor.py` — выполнение LLM вызовов
  - `response_parser.py` — парсинг JSON ответов
  - `embedding_handler.py` — генерация эмбеддингов (Qwen3-Embedding-8B, dim=1024)
  - `stats_persister.py` — сохранение статистики в БД
  - `chat_executor.py` — выполнение LLM вызовов, извлечение `reasoning_text` (независимо от debug режима)
  - `reasoning.py` — обработка reasoning текста
  - `llm_caller.py` — низкоуровневый HTTP вызов OpenRouter API

### `services/` — Бизнес-логика
- `chunking.py`:
  - `ChunkingService` — многоэтапная обработка (stage1, stage2)
  - `EmbeddingService` — генерация эмбеддингов с instruction prefixes
- `batch_batcher.py` — FFD-алгоритм для CSV
- `batch_accumulator.py` — Redis-буфер для потоковой обработки
- `rag.py` — RAG движок (поиск + генерация ответа)
- `prompt_builder.py` — построение промптов из шаблонов

### `utils/` — Production-утилиты
- `colors.py` — цвета чанков (фиксированные + градиент по сентименту)
- `retry.py` — механизм повторов с экспоненциальной задержкой
- `error_messages.py` — пользовательские сообщения об ошибках

### `workers/` — Celery
- `celery.py` — конфигурация приложения Celery
- `tasks.py` — все задачи:
  - `process_csv_upload` — парсинг CSV, FFD-батчинг
  - `process_feedback_chunking` — обработка одного отзыва
  - `process_feedbacks_batch` — обработка батча (stage1/stage2)
  - `generate_embeddings_batch` — эмбеддинги чанков
  - `generate_question_embeddings_batch` — эмбеддинги вопросов
  - `flush_batch_buffers` — flush Redis-буферов (Celery Beat)

## Запуск и разработка

### Локальный запуск
```bash
# Запуск через docker-compose (dev окружение)
make dev-up
# или вручную:
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d

# Применение миграций
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec app alembic upgrade head

# Просмотр логов
make dev-logs
# или:
docker compose -f docker-compose.yml -f docker-compose.dev.yml logs -f

# Пересборка
make dev-build
# Примечание: первый make dev-build скачает модель DiTy/cross-encoder-russian-msmarco
# (~1.5 ГБ) и экспортирует в ONNX (opset=18). Это занимает 2-5 минут.
# Результат кэшируется в Docker layer — последующие сборки быстрые.

# Сборка без ONNX-экспорта (например, для быстрой проверки)
docker compose -f docker-compose.yml -f docker-compose.dev.yml build --build-arg EXPORT_ONNX=false app

# Остановка
make dev-down
```

### Тестирование
```bash
# Все тесты
pytest

# С покрытием
pytest --cov=app --cov-report=html

# Только unit-тесты (без внешних API)
pytest -m "not external"

# Конкретный тест
pytest tests/test_chunking.py -v
```

### Статический анализ
```bash
# Линтинг
ruff check .

# Форматирование
ruff format .

# Проверка типов
mypy app/

# Pre-commit
pre-commit run --all-files
```

## Многоэтапная обработка

### Stage 1 — Базовое чанкирование
- Модель: `deepseek/deepseek-v4-flash` (reasoning: true, temp: 0.3)
- Результат: чанки, sentiment, is_detailed, topics
- Обновление: `processing_stage = "stage1"`

### Stage 2 — Детальный анализ
- Модель: `deepseek/deepseek-v4-flash` (reasoning: true, temp: 0.5)
- Результат: headlines, detailed_topics, feedback summary
- Обновление: `processing_stage = "completed"`, `is_processed = True`
- Запускается автоматически после Stage 1

## Конфигурация

Все настройки в `config/settings.yaml`:
- `llm.stage1`, `llm.stage2` — модели и параметры LLM
- `llm.embedding` — модель эмбеддингов
- `embedding` — instruction prefixes
- `batch_processing` — параметры батчинга
- `colors.chunks` — цвета чанков
- `emojis`, `chunk_type_names` — emoji и названия типов

Переменные окружения (`.env`):
- `OPENROUTER_API_KEY` — API ключ
- `POSTGRES_*`, `REDIS_*` — подключения
- `LLM_ENABLED` — вкл/выкл LLM
- `LLM_DEBUG` — сохранение debug-файлов
