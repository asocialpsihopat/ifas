# Руководство разработчика

## Содержание

1. [Структура проекта](#структура-проекта)
2. [Компоненты системы](#компоненты-системы)
3. [Многоэтапная обработка](#многоэтапная-обработка-отзывов)
4. [Data Flow](#data-flow)
5. [Запуск и разработка](#запуск-и-разработка)
6. [Тестирование](#тестирование)
7. [Статический анализ](#статический-анализ)
8. [Конфигурация](#конфигурация)
9. [Мониторинг](#мониторинг)

---

## Структура проекта

```
ifas/
├── app/                    # Основной код приложения
│   ├── api/               # REST API (FastAPI)
│   │   ├── admin.py       # Admin панель
│   │   └── metrics.py     # Prometheus метрики
│   ├── bot/               # Telegram бот (aiogram 3.x)
│   │   ├── handlers.py   # Обработчики команд
│   │   ├── context.py    # Управление состоянием
│   │   └── main.py       # Точка входа
│   ├── core/              # Ядро приложения
│   │   ├── config.py      # Конфигурация
│   │   ├── logging.py    # structlog логирование
│   │   └── main.py       # Создание FastAPI app
│   ├── db/                # Работа с БД
│   │   ├── database.py   # Подключение к БД (lazy init)
│   │   ├── exceptions.py # Кастомные исключения БД
│   │   ├── models.py     # SQLAlchemy модели
│   │   └── repositories.py # Репозитории
│   ├── events/            # Domain events
│   │   ├── __init__.py  # EventEmitter
│   │   └── handlers.py  # Подписки на события
│   ├── llm/               # LLM провайдеры
│   │   ├── base.py       # Базовый класс + схемы
│   │   ├── deepseek.py   # DeepSeek реализация
│   │   └── exceptions.py # Кастомные исключения LLM
│   ├── services/          # Бизнес-логика
│   │   ├── chunking.py  # Многоэтапная обработка
│   │   ├── embeddings.py # Форматирование эмбеддингов
│   │   └── rag.py       # RAG сервис
│   ├── utils/            # Утилиты
│   │   ├── colors.py    # Цвета для чанков
│   │   ├── llm.py       # Декораторы (skip_llm_call)
│   │   └── retry.py     # async_retry декоратор
│   └── workers/          # Celery задачи
│       ├── celery.py   # Конфигурация Celery
│       └── tasks.py    # Задачи
├── config/               # YAML конфигурации
│   ├── settings.yaml     # Настройки (включая stage)
│   ├── prompts.yaml     # Промпты LLM (stage1/stage2)
│   └── error_messages.yaml
├── tests/                # Тесты (300+ unit)
├── templates/             # Jinja2 шаблоны
├── alembic_migrations/   # Миграции БД
├── Dockerfile             # Multi-stage Docker образ
├── docker-compose.yml    # Docker Compose
└── pyproject.toml        # Зависимости
```

---

## Компоненты системы

### 1. REST API (`app/api/`)

#### admin.py
- **Назначение**: Admin панель для загрузки CSV и управления отзывами
- **Эндпоинты**:
  - `GET /admin/feedbacks` — список отзывов (пагинация, фильтр по году)
  - `GET /admin/feedbacks/{id}` — детали отзыва
  - `DELETE /admin/feedbacks/{id}/delete` — удаление отзыва
  - `POST /admin/feedbacks/{id}/rechunk` — переразбить чанки
  - `POST /admin/feedbacks/{id}/retry-stage2` — повторить этап 2
  - `POST /admin/chunks/{id}/regenerate-embedding` — перегенерировать эмбеддинг
  - `POST /admin/upload` — загрузка CSV
  - `GET /admin/topics` — статистика по темам
  - `GET /admin/questions` — вопросы пользователей
  - `POST /admin/questions` — создать вопрос

### 2. Telegram бот (`app/bot/`)

#### handlers.py
- **Команды**:
  - `/start`, `/help` — справка
  - `/sources` — источники последнего ответа
  - `/feedback_<id>` — полный отзыв
  - `/topics`, `/topic_praise`, `/topic_problems` и т.д.
  - `/topic <название>` — детали темы

### 3. База данных (`app/db/`)

#### Таблицы (models.py)
- `source_feedbacks` — исходные отзывы из CSV
- `feedbacks` — нормализованные данные + `processing_stage`
- `feedback_answers` — ответы на вопросы с метаданными
- `chunks` — чанки с эмбеддингами
- `chunk_relations` — связи между чанками
- `feedback_chunking_stats` — статистика LLM запросов (с полем `stage`)
- `questions` — вопросы пользователей

#### DTO (dto.py)
- `BatchStatsDTO` — статистика одного батча (id, batch_count, total_chunks, tokens, duration, cost, created_at, stage)
- `BatchSummaryDTO` — агрегированная статистика по всем батчам

#### Репозитории (app/db/repositories/)
- `FeedbackRepository` — CRUD отзывов, список отзывов с пагинацией
- `FeedbackAnswerRepository` — ответы на вопросы
- `ChunkRepository` — чанки + векторный поиск
- `ChunkRelationRepository` — связи чанков
- `FeedbackChunkingStatsRepository` — создание записей статистики
- `QuestionRepository` — вопросы + семантический поиск
- `TopicRepository` — работа с темами (get_topics_summary, get_topics_by_chunk_type, get_topic_details)
- `BatchStatsRepository` — получение списка батчей и агрегированной статистики

### 4. LLM провайдеры (`app/llm/`)

#### deepseek.py
- **DeepSeekProvider**: Реализация для OpenRouter API
- Методы:
  - `chat()` — простой чат
  - `embed()` / `embed_batch()` — эмбеддинги
  - `analyze_feedbacks()` — анализ отзывов с поддержкой этапов

#### Схемы function calling (base.py)
- `TOOL_STAGE1_CHUNKING` — Stage 1 (chunks, sentiment, is_detailed)
- `TOOL_STAGE2_ANALYSIS` — Stage 2 (headlines, detailed_topics, summary)

### 5. Бизнес-логика (`app/services/`)

#### chunking.py
- **ChunkingService**:
  - `process_feedbacks_multistage()` — многоэтапная обработка
  - `build_batch_prompt()` — построение промпта без выполнения LLM
  - `execute_prompt()` — выполнение предварительно построенного промпта
  - `extract_chunks_from_results()` — извлечение чанков
  - `extract_answers_details_from_results()` — метаданные ответов
  - `extract_summaries_from_results()` — извлечение сводок

#### prompt_builder.py
- **LlmPrompt** (dataclass): готовый промпт для LLM
  - `messages`: список сообщений
  - `tool_schema`: JSON схема для function calling
  - `metadata`: feedback_ids, stage, feedback_count
- **PromptBuilder**:
  - `build_batch_prompt()` — построение промпта для batch обработки

#### embeddings.py
- `format_chunk_for_embedding()` — форматирование с instruction prefix
- `format_question_for_embedding()` — форматирование вопросов

#### rag.py
- **RagService**:
  - Векторный поиск (top-K чанков)
  - Формирование промпта с контекстом
  - Отправка в LLM
  - Сохранение ID чанков для `/sources`

### 6. Celery задачи (`app/workers/`)

#### tasks.py
- `process_csv_upload` — загрузка CSV, создание записей
- `process_feedback_chunking_async` — многоэтапная обработка
- `generate_embeddings_async` — генерация эмбеддингов
- `generate_embeddings_question_async` — эмбеддинги вопросов

---

## Многоэтапная обработка отзывов

### Архитектура

```
┌─────────────────────────────────────────────────────────────────┐
│                    process_feedback_chunking_async              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────────┐
                    │  Stage 1 (если        │
                    │  stage1_enabled)     │
                    └──────────┬────────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │ LLM (deepseek-chat)  │
                    │ - chunks             │
                    │ - sentiment          │
                    │ - is_detailed        │
                    └──────────┬────────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                     │ Сохранение чанков    │
                     │ в БД + embeddings    │
                     │ processing_stage=   │
                     │ "stage1"             │
                     └──────────┬────────────┘
                                │
                                ▼
                     ┌─────────────────────┐
                     │  Stage 2 (если       │
                     │  stage2_enabled)     │
                     └──────────┬────────────┘
                                │
                                ▼
                     ┌─────────────────────┐
                     │ LLM (deepseek-r1)    │
                     │ - headlines          │
                     │ - detailed_topics     │
                     │ - feedback_summary   │
                     └──────────┬────────────┘
                                │
                                ▼
                     ┌─────────────────────┐
                     │ Обновление ответов  │
                     │ и summary           │
                     │ processing_stage=   │
                     │ "completed"          │
                     └─────────────────────┘
```

### PromptBuilder - разделение логики

```
┌─────────────────────┐     ┌─────────────────────┐     ┌─────────────────────┐
│ ChunkingService     │     │ PromptBuilder       │     │ DeepSeekProvider    │
│ .build_batch_prompt│────▶│ LlmPrompt           │────▶│ .execute_prompt()   │
│ .execute_prompt()  │     │                     │     │                     │
└─────────────────────┘     └─────────────────────┘     └─────────────────────┘
         │                                                          │
         │  1. Строит промпт                                      │
         │  2. Передаёт на выполнение                              │
         │  3. Парсит результаты                                   │
         └──────────────────────────────────────────────────────────┘
```

**Преимущества:**
- Построение промптов можно тестировать без мока LLM
- Ручные workflows получают промпт и обрабатывают его внешне
- Централизованная логика для утилит

### Конфигурация этапов

В `config/settings.yaml`:
```yaml
processing:
  # Флаги включения этапов
  stage1_enabled: true
  stage2_enabled: true
  
  # Модели
  stage1_model: "deepseek/deepseek-chat"
  stage2_model: "deepseek/deepseek-r1-0528"
  
  # Температура
  stage1_temperature: 0.3
  stage2_temperature: 0.5
  
  # Лимиты токенов
  stage1_max_tokens: 16384
  stage2_max_tokens: 16384
```

### Debug файлы

При `LLM_DEBUG=true` сохраняются в:
```
debug/
├── stage1/
│   ├── prompt_0001_*.json
│   ├── response_0001_*.json
│   ├── reasoning_0001_*.json
│   └── full_0001_*.json
├── stage2/
│   └── ...
└── stats_*.json
```

### Retry механизм

Если Stage 2 не выполнился:
```bash
# Повторить только Stage 2
curl -X POST http://localhost:8000/admin/feedbacks/123/retry-stage2
```

Проверяет `processing_stage == "stage1"` перед запуском.

---

## Data Flow

### Загрузка CSV и обработка отзывов

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Admin загружает │────▶│  FastAPI endpoint│────▶│ Celery задача   │
│  CSV файл        │     │  /admin/upload   │     │ process_csv_upload│
└─────────────────┘     └──────────────────┘     └────────┬────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │  Создание       │
                                                 │  SourceFeedback │
                                                 │  + Feedback     │
                                                 └────────┬────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │  Celery task:   │
                                                 │  process_feedback│
                                                 │  _chunking_async│
                                                 └────────┬────────┘
                                                          │
                          ┌──────────────────────────────┼──────────────────────────────┐
                          ▼                              ▼                              ▼
                 ┌─────────────────┐          ┌─────────────────┐          ┌─────────────────┐
                 │ Stage 1:       │          │ Embeddings:     │          │ Stage 2:        │
                 │ LLM (chat)      │          │ EmbeddingService│          │ LLM (r1)        │
                 └────────┬────────┘          └────────┬────────┘          └────────┬────────┘
                          │                             │                              │
                          ▼                             ▼                              ▼
                 ┌─────────────────┐          ┌─────────────────┐          ┌─────────────────┐
                 │ Chunks +        │          │ Vector search   │          │ Headlines +     │
                 │ is_detailed     │          │ ready            │          │ summary         │
                 └────────┬────────┘          └─────────────────┘          └────────┬────────┘
                          │                                                              │
                          ▼                                                              ▼
                 ┌─────────────────────────────────────────────────────────────────────────────┐
                 │                    Сохранение в БД + Event: ChunkCreated                │
                 │              (async embedding generation via Domain Events)              │
                 └─────────────────────────────────────────────────────────────────────────────┘
```

### Вопрос к боту (RAG)

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Пользователь   │────▶│  Telegram бот    │────▶│ EmbeddingService│
│  задает вопрос  │     │                  │     │ embed(question) │
└─────────────────┘     └────────┬─────────┘     └────────┬────────┘
                                  │                        │
                                  │                        ▼
                                  │               ┌─────────────────┐
                                  │               │ Векторный поиск │
                                  │               │ (pgvector HNSW) │
                                  │               └────────┬────────┘
                                  │                        │
                                  ▼                        ▼
                         ┌─────────────────────────────────────────────────┐
                         │  Формирование промпта:                        │
                         │  - conversation_history (последние 5)        │
                         │  - retrieved_chunks (top-K)                   │
                         │  - инструкция для LLM                         │
                         └──────────────────────┬──────────────────────────┘
                                                │
                                                ▼
                                        ┌─────────────────┐
                                        │ LLM: chat()     │
                                        │ (deepseek-chat) │
                                        └────────┬────────┘
                                                 │
                                                 ▼
                                        ┌─────────────────┐
                                        │ Ответ           │
                                        │ пользователю    │
                                        └─────────────────┘
```

---

## Запуск и разработка

### Установка зависимостей

```bash
pip install -e ".[dev]"
```

### Команды для работы с БД

```bash
# Применить миграции
alembic upgrade head

# Создать новую миграцию
alembic revision --autogenerate -m "description"

# Откатить миграцию
alembic downgrade -1

# В Docker
docker compose exec app alembic upgrade head
```

### Запуск приложения

```bash
# API + Web
uvicorn app.core.main:app --reload --host 0.0.0.0 --port 8000

# Celery worker
celery -A app.workers.celery worker --loglevel=info --concurrency=4

# Telegram бот
python -m app.bot.main
```

### Запуск тестов

```bash
# Все тесты
pytest

# С покрытием
pytest --cov=app --cov-report=term-missing
```

### Linting

```bash
# Ruff
ruff check .
ruff format .

# MyPy
mypy app/
```

---

## Тестирование

### Принципы

1. **Тестировать логику, а не реализацию**
2. **Проверять граничные случаи** (None, пустые списки)
3. **Изолировать тесты** — использовать моки
4. **Проверять состояние** — если функция меняет объект, проверять изменения

### Mutation-Resistant тесты

- Проверять конкретные значения, не просто "что-то вернулось"
- Тестировать исключения явно
- Избегать копирования логики функции в тесте

---

## Статический анализ

### Текущая конфигурация

- **Ruff**: Расширенные правила (T20, PTH, PL, S, RUF, UP, F, I, N)
- **MyPy**: Базовая проверка (минимальная конфигурация)
- **Pre-commit**: Настроен

---

## Конфигурация

### Переменные окружения

```bash
# База данных
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/ifas

# LLM (via OpenRouter)
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://openrouter.ai/v1
OPENAI_MODEL=deepseek/deepseek-chat

# Embeddings
OPENAI_EMBEDDING_MODEL=qwen/qwen3-embedding-8B
OPENAI_EMBEDDING_DIM=1024

# Контроль LLM
LLM_ENABLED=true
LLM_DEBUG=false

# Telegram
TELEGRAM_BOT_TOKEN=...

# Redis
REDIS_URL=redis://localhost:6379/0
```

### Конфигурация CSV

В `config/settings.yaml`:
- `batch_size` — размер батча при загрузке CSV
- `questions` — маппинг типов вопросов

### Конфигурация этапов

В `config/settings.yaml` → `processing`:
- `stage1_enabled` / `stage2_enabled` — флаги
- `stage1_model` / `stage2_model` — модели
- `stage1_temperature` / `stage2_temperature` — температуры

---

## Утилиты разработки (`tools/`)

Утилиты предназначены для ручной обработки отзывов через LLM (для разработки и отладки).

### Структура

```
tools/
├── prompts/              # Генерация промптов
│   └── generate_chunk_prompt.py   # Генерация промптов для LLM
├── import/               # Импорт результатов
│   └── import_chunks.py           # Импорт чанков из ответа LLM
├── embeddings/           # Управление эмбеддингами
├── analysis/             # Анализ данных
└── common.py, repositories.py  # Общие модули
```

### generate_chunk_prompt.py

Генерирует промпты для ручной обработки отзывов через LLM.

**Параметры:**
- `--first-id` / `--last-id` — диапазон ID отзывов
- `--ids` — конкретные ID через запятую
- `--stage` — этап обработки (`stage1` или `stage2`)
- `--force` — игнорировать ошибку о существующих чанках
- `-o` — путь для сохранения в файл
- `--raw` — режим для ручного копирования

**Поведение:**
1. Проверяет существующие чанки в БД
2. Выдаёт ошибку если чанки уже есть (без `--force`)
3. Строит промпт через `ChunkingService.build_batch_prompt()`
4. Обновляет `processing_stage` → stage1/stage2
5. Выводит JSONL или raw текст

**Примеры:**
```bash
# Генерация промптов для stage1
python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 --stage stage1 -o prompts.jsonl

# Принудительная генерация (перезапись)
python -m tools.prompts.generate_chunk_prompt --ids 1 --stage stage1 --force
```

### import_chunks.py

Импортирует результаты LLM обработки обратно в БД.

**Параметры:**
- `json_file` — путь к JSON файлу с ответом LLM
- `--stage` — формат импорта (`stage1` или `stage2`)
- `--feedback-ids` — конкретные ID для импорта
- `--dry-run` — показать данные без записи
- `--generate-embeddings` — генерировать эмбеддинги после импорта

**Поведение:**
1. Парсит JSON в зависимости от `--stage`
2. Валидирует feedback_ids если указаны
3. Импортирует данные в БД
4. Обновляет `processing_stage` → completed

**Формат JSON (stage1):**
```json
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "chunks": [...],
      "answers_basics": {...}
    }
  ]
}
```

**Формат JSON (stage2):**
```json
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "answers_details": {...},
      "feedback_summary": {...}
    }
  ]
}
```

**Примеры:**
```bash
# Импорт результатов stage1
python -m tools.import.import_chunks response.json --stage stage1

# Dry-run для stage2
python -m tools.import.import_chunks response.json --stage stage2 --dry-run
```

### Важные замечания

- Утилиты используют `ChunkingService` из основной кодовой базы
- Не дублируют бизнес-логику
- Могут быть удалены при деплое (production workflow использует Celery)
- `processing_stage` обновляется для синхронизации с production workflow

---

## Мониторинг

### Prometheus метрики

```
/metrics — эндпоинт для Prometheus
```

- `ifas_llm_requests_total` — счётчик LLM запросов (по типу)
- `ifas_llm_request_duration_seconds` — длительность LLM запросов
- `ifas_llm_tokens_*` — токены (prompt, completion, reasoning)
- `ifas_llm_cost_total` — стоимость LLM
- `ifas_celery_task_total` — счётчик задач (success/fail)
- `ifas_celery_task_duration_seconds` — длительность задач
- `ifas_database_query_duration_seconds` — длительность запросов БД

### Health check

```bash
GET /health
```

Возвращает 200 если БД доступна, 503 если недоступна.

---

## Ссылки

- [ARCHITECTURE_DECISIONS.md](./ARCHITECTURE_DECISIONS.md) — Журнал архитектурных решений
- [FUTURE_PLANS.md](./FUTURE_PLANS.md) — Планы на будущее
- [REQUIREMENTS.md](./REQUIREMENTS.md) — Требования к системе
- [ARCHITECTURE.md](./ARCHITECTURE.md) — C4 модель системы