# Руководство разработчика

## ⚠️ Правила безопасности (ОБЯЗАТЕЛЬНО К ИСПОЛНЕНИЮ)

**НИКОГДА не выполняй без явного подтверждения от пользователя:**

- Удаление баз данных или таблиц (docker volume rm, DROP TABLE, TRUNCATE)
- Удаление файлов вне кодовой базы
- Изменение или удаление пользовательских данных
- Запуск деструктивных команд (DROP, DELETE, TRUNCATE)

**Если пользователь говорит "данные можно удалить":**
- Уточни точно какие данные: конкретные колонки? таблицы? все данные?
- Никогда не предполагай что это разрешение распространяется на другие операции
- В случае сомнений — спрашивай подтверждение

---

## Содержание

1. [Структура проекта](#структура-проекта)
2. [Компоненты системы](#компоненты-системы)
3. [Data Flow](#data-flow)
4. [Запуск и разработка](#запуск-и-разработка)
5. [Тестирование](#тестирование)
6. [Статический анализ](#статический-анализ)
7. [Конфигурация](#конфигурация)

---

## Структура проекта

```
ifas/
├── app/                    # Основной код приложения
│   ├── api/               # REST API (FastAPI)
│   │   ├── admin.py       # Admin панель
│   │   ├── feedback.py    # Feedback API
│   │   └── metrics.py     # Prometheus метрики
│   ├── bot/               # Telegram бот
│   │   ├── handlers.py    # Обработчики команд
│   │   ├── context.py     # Контекст бота
│   │   └── main.py        # Точка входа
│   ├── core/              # Ядро приложения
│   │   ├── config.py      # Конфигурация
│   │   ├── logging.py     # Логирование
│   │   └── main.py        # Создание FastAPI app
│   ├── db/                # Работа с БД
│   │   ├── database.py    # Подключение к БД (lazy init)
│   │   ├── exceptions.py  # Кастомные исключения БД
│   │   ├── models.py      # SQLAlchemy модели
│   │   └── repositories.py # Репозитории с обработкой ошибок
│   ├── llm/               # LLM провайдеры
│   │   ├── base.py        # Базовый класс
│   │   ├── deepseek.py    # DeepSeek реализация
│   │   └── exceptions.py  # Кастомные исключения LLM
│   ├── services/          # Бизнес-логика
│   │   ├── chunking.py   # Разбиение на чанки
│   │   └── rag.py        # RAG сервис с retry логикой
│   ├── utils/            # Утилиты
│   │   ├── __init__.py
│   │   └── retry.py      # Декоратор async_retry для повторных попыток
│   └── workers/          # Celery задачи
│       ├── celery.py     # Celery конфиг
│       └── tasks.py      # Задачи
├── tests/                 # Тесты
├── docs/                  # Документация Sphinx
├── alembic/               # Миграции БД
├── Dockerfile             # Multi-stage Docker образ
├── docker-compose.yml     # Docker Compose конфигурация
└── pyproject.toml         # Зависимости и настройки
```

---

## Компоненты системы

### 1. REST API (`app/api/`)

#### admin.py
- **Назначение**: Admin панель для загрузки CSV и управления отзывами
- **Эндпоинты**:
  - `GET /admin/feedbacks` - список отзывов (пагинация, фильтр по году)
  - `GET /admin/feedbacks/{id}` - детали отзыва
  - `DELETE /admin/feedbacks/{id}/delete` - удаление отзыва (каскадное)
  - `POST /admin/feedbacks/{id}/rechunk` - переразбить чанки (удаляет старые, создаёт новые через LLM)
  - `POST /admin/chunks/{id}/regenerate-embedding` - перегенерировать эмбеддинг для чанка
  - `POST /admin/upload` - загрузка CSV файла
  - `GET /admin/questions` - список вопросов
  - `GET /admin/questions/{id}` - детали вопроса с похожими чанками
  - `POST /admin/questions` - создать вопрос

#### metrics.py
- **Назначение**: Prometheus метрики
- **Метрики**:
  - `processed_feedbacks` - счетчик обработанных отзывов
  - `created_chunks` - счетчик созданных чанков
  - `/metrics` - эндпоинт для Prometheus

### 2. Telegram бот (`app/bot/`)

#### handlers.py
- **Назначение**: Обработка команд и сообщений от пользователей
- **Команды**:
  - `/start`, `/help` - справка
  - `/sources` - показать источники последнего ответа
  - `/feedback_<id>` - показать исходный отзыв
- **Логика**:
  - RAG для ответов на вопросы
  - Контекст (последние 5 сообщений)
  - Сохранение ID чанков для команды `/sources`

#### context.py
- **Назначение**: Управление состоянием пользователя
- **Функции**:
  - `get_user_state` - получить состояние
  - `set_user_state` - установить состояние
  - `clear_user_state` - очистить состояние

### 3. База данных (`app/db/`)

#### models.py
- **Таблицы**:
  - `RawFeedback` - исходные отзывы
  - `Chunk` - разбитые на смысловые части отзывы с эмбеддингами
  - `Question` - вопросы пользователей с эмбеддингами и счётчиком обращений

#### repositories.py
- **RawFeedbackRepository**:
  - `create()` - создать отзыв
  - `get_by_id()` - получить по ID
  - `get_all()` - получить все (пагинация)
  - `delete()` - удалить

- **ChunkRepository**:
  - `create()` - создать чанк
  - `create_batch()` - создать несколько чанков
  - `get_by_id()` - получить по ID
  - `search_by_embedding()` - векторный поиск (pgvector)
  - `search_by_embedding_with_scores()` - векторный поиск с оценками схожести

- **QuestionRepository**:
  - `create()` - создать вопрос
  - `get_by_id()` - получить по ID
  - `get_all()` - получить все вопросы
  - `find_by_text()` - найти вопрос по тексту
  - `increment_cache_hits()` - увеличить счётчик обращений

### 4. LLM провайдеры (`app/llm/`)

#### base.py
- **Абстрактный класс LLMProvider**:
  - `chat(messages)` - отправить сообщения в чат
  - `embed(text)` - получить эмбеддинг текста
  - `embed_batch(texts)` - эмбеддинги для списка текстов

#### deepseek.py
- **DeepSeekProvider**: Реализация для API DeepSeek
- Поддерживает chat и embeddings
- Типы сообщений: system, user, assistant

### 5. Бизнес-логика (`app/services/`)

#### chunking.py
- **ChunkingService**:
  - `chunk_answer(answer, question)` - разбить ответ на чанки
  - `chunk_philosophy(answer)` - обработать вопрос "Что такое Бессонница"
- **EmbeddingService**:
  - `embed_text(text)` - эмбеддинг одного текста
  - `embed_texts(texts)` - эмбеддинги списка текстов
- **Возвращаемые типы**: `ChunkResult`, `EmbeddingResult`

#### rag.py
- **RagService**:
  - `answer_question(question, conversation_history)` - ответить на вопрос
  - **Алгоритм**:
    1. Эмбеддинг вопроса
    2. Векторный поиск (top-K чанков)
    3. Формирование промпта с контекстом
    4. Отправка в LLM
    5. Сохранение ID использованных чанков

### 6. Celery задачи (`app/workers/`)

#### tasks.py
- **process_csv_upload(file_content, year)**:
  - Читает CSV
  - Создает записи в `raw_feedbacks`
  - Ставит задачи `process_feedback_chunking` в очередь

- **process_feedback_chunking(feedback_id)**:
  - Получает отзыв из БД
  - Для каждого вопроса вызывает LLM
  - Генерирует эмбеддинги
  - Сохраняет чанки

- **generate_embeddings_batch(chunk_ids)**:
  - Перегенерирует эмбеддинги для списка чанков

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
                                                 │  RawFeedback    │
                                                 └────────┬────────┘
                                                          │
                                                          ▼
                                                 ┌─────────────────┐
                                                 │  Celery:        │
                                                 │  process_feedback│
                                                 │  _chunking      │
                                                 └────────┬────────┘
                                                          │
                         ┌────────────────────────────────┼────────────────────────────────┐
                         ▼                                ▼                                ▼
                ┌────────────────┐            ┌─────────────────┐            ┌─────────────────┐
                │ LLM:           │            │ LLM:            │            │ LLM:            │
                │ chunk_answer   │            │ chunk_answer    │            │ chunk_philosophy│
                └───────┬────────┘            └────────┬────────┘            └────────┬────────┘
                        │                             │                              │
                        ▼                             ▼                              ▼
                ┌────────────────┐            ┌─────────────────┐            ┌─────────────────┐
                │ Эмбеддинги     │            │ Эмбеддинги     │            │ Эмбеддинги     │
                │ (EmbeddingService)          │                │            │                │
                └─────────┬──────┘            └────────┬────────┘            └────────┬────────┘
                          │                           │                              │
                          ▼                           ▼                              ▼
                   ┌─────────────────────────────────────────────────────────────────────────┐
                   │                    Сохранение чанков в БД                               │
                   │                 (ChunkRepository.create_batch)                           │
                   └─────────────────────────────────────────────────────────────────────────┘
```

### Вопрос к боту (RAG)

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Пользователь   │────▶│  Telegram бот    │────▶│ EmbeddingService│
│  задает вопрос  │     │  /help, /sources │     │ embed(question) │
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
                        │  - conversation_history (последние 5 сообщений) │
                        │  - retrieved_chunks (контекст)                 │
                        │  - инструкция для LLM                         │
                        └──────────────────────┬──────────────────────────┘
                                               │
                                               ▼
                                       ┌─────────────────┐
                                       │ LLM: chat()    │
                                       │ (DeepSeek)     │
                                       └────────┬────────┘
                                                │
                                                ▼
                                       ┌─────────────────┐
                                       │ Сохранение      │
                                       │ chunk_ids для   │
                                       │ команды /sources│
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
# Очистить все данные (удалить чанки и отзывы)
docker compose exec db psql -U ifas -d ifas -c "DELETE FROM chunks; DELETE FROM raw_feedbacks;"

### Сброс базы данных (полная очистка)

#### Вариант 1: Удалить и пересоздать все таблицы

```bash
# 1. Удалить все таблицы (данные + схема)
docker compose exec db psql -U ifas -d ifas -c "
DO \$\$ DECLARE
    r RECORD;
BEGIN
    FOR r IN (SELECT tablename FROM pg_tables WHERE schemaname = 'public') LOOP
        EXECUTE 'DROP TABLE IF EXISTS ' || quote_ident(r.tablename) || ' CASCADE';
    END LOOP;
END \$\$;
"

# 2. Заново применить миграции Alembic
docker compose run --rm -e DATABASE_URL="postgresql+asyncpg://ifas:ifas_password@db:5432/ifas" app alembic upgrade head
```

#### Вариант 2: Удалить docker volume (полный сброс)

```bash
# 1. Остановить контейнеры
docker compose down

# 2. Удалить volume базы данных
docker volume rm ifas_postgres_data

# 3. Поднять контейнеры заново (volume создастся автоматически)
docker compose up -d

# 4. Применить миграции Alembic
docker compose run --rm -e DATABASE_URL="postgresql+asyncpg://ifas:ifas_password@db:5432/ifas" app alembic upgrade head
```

**Примечание:** Название volume может отличаться. Проверить можно командой:
```bash
docker volume ls | grep ifas
```

# Изменить тип колонки sentiment (float)
docker compose exec db psql -U ifas -d ifas -c "ALTER TABLE chunks ALTER COLUMN sentiment TYPE float8 USING sentiment::double precision;"

# Переименовать колонку created_at -> uploaded_at
docker compose exec db psql -U ifas -d ifas -c "ALTER TABLE raw_feedbacks RENAME COLUMN created_at TO uploaded_at;"

# Добавить колонку feedback_datetime
docker compose exec db psql -U ifas -d ifas -c "ALTER TABLE raw_feedbacks ADD COLUMN feedback_datetime TIMESTAMP WITH TIME ZONE;"

# Переименовать индекс
docker compose exec db psql -U ifas -d ifas -c "ALTER INDEX ix_raw_feedbacks_year_created RENAME TO ix_raw_feedbacks_year_uploaded;"

# Подключиться к БД в интерактивном режиме
docker compose exec db psql -U ifas -d ifas
```

### Запуск тестов

```bash
# Все тесты
pytest

# С покрытием
pytest --cov=app --cov-report=term-missing

# Конкретный файл
pytest tests/unit/test_repositories.py -v
```

### Запуск линтеров

```bash
# Ruff - проверка
ruff check .

# Ruff - форматирование
ruff format .

# MyPy - проверка типов
mypy app/
```

### Pre-commit hooks

```bash
# Установка
pre-commit install

# Запуск вручную
pre-commit run --all-files
```

### Запуск приложения

```bash
# Только API
uvicorn app.core.main:app --reload

# Telegram бот
python -m app.bot.main
```

---

## Тестирование

### Структура тестов

```
tests/
├── conftest.py           # Общие фикстуры
├── unit/                 # Модульные тесты
│   ├── test_repositories.py
│   ├── test_llm_services.py
│   ├── test_config.py
│   └── ...
└── integration/          # Интеграционные тесты (будут)
```

### Принципы написания тестов

1. **Тестировать логику, а не реализацию**
2. **Проверять граничные случаи** (None, пустые списки, граничные значения)
3. **Изолировать тесты** - использовать моки
4. **Проверять состояние** - если функция меняет состояние, проверять изменения

### Mutation-Resistant тесты

Тесты должны выживать при mutation testing (mutmut):
- Не просто проверять что "что-то вернулось"
- Проверять конкретные значения
- Тестировать исключения
- Избегать копирования логики функции в тесте

---

## Статический анализ

### Текущая конфигурация

- **Ruff**: Расширенные правила (T20, PTH, PL, S, RUF, UP, F, I, N)
- **MyPy**: Базовая проверка типов
- **Pre-commit**: Настроен

### Планы по улучшению

См. `FUTURE_PLANS.md` и `ARCHITECTURE_DECISIONS.md`:
- MyPy strict mode (`disallow_untyped_defs = true`)
- Интеграция mutation testing (mutmut)

---

## Конфигурация

### Переменные окружения

См. `.env.example`:

```bash
# База данных
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/ifas

# LLM (via OpenRouter)
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://openrouter.ai/v1
OPENAI_MODEL=deepseek/deepseek-chat
OPENAI_EMBEDDING_MODEL=qwen/qwen3-embedding-8B
OPENAI_EMBEDDING_DIM=1024
LLM_ENABLED=false  # При false - обращения к LLM не происходят (для тестирования)

# Telegram
TELEGRAM_BOT_TOKEN=...

# Redis
REDIS_URL=redis://localhost:6379/0

# Admin
ADMIN_USERNAME=admin
ADMIN_PASSWORD=secret
```

### Конфигурация CSV

В `config/settings.yaml`:
- `batch_size` - размер батча при загрузке CSV
- `chunk_batch_size` - размер батча при создании чанков

### Конфигурация промптов

В `config/prompts.yaml`:
- Промпты для LLM (разбиение на чанки, анализ тональности)

---

## Устойчивость к ошибкам БД

Система спроектирована для грациозной обработки проблем с базой данных.

### Lazy Initialization

Движок БД создается при первом обращении, а не при импорте модуля:

```python
# app/db/database.py
_db_manager = _DatabaseManager()

def get_engine() -> AsyncEngine:
    """Lazy creation of database engine."""
    if self._engine is None:
        logger.info("creating_database_engine")
        self._engine = self._create_engine()
    return self._engine
```

### Alembic Migrations

Для управления схемой БД используется Alembic. Миграции находятся в `alembic_migrations/`.

```bash
# Применить все миграции
alembic upgrade head

# Создать новую миграцию
alembic revision --autogenerate -m "description"

# Откатить последнюю
alembic downgrade -1

# В Docker
docker compose run --rm -e DATABASE_URL="postgresql+asyncpg://ifas:pass@db:5432/ifas" app alembic upgrade head
```

### Graceful Startup

### Graceful Startup

При старте приложения проверяется наличие расширения pgvector:

```python
async def ensure_pgvector() -> None:
    """Убеждается что расширение pgvector установлено."""
    from sqlalchemy import text

    engine = get_engine()
    try:
        async with engine.connect() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.commit()
        logger.info("pgvector_extension_ready")
    except Exception as e:
        logger.warning("pgvector_extension_skip", error=str(e))
```

При недоступности БД приложение продолжает работу, а эндпоинт `/health` возвращает 503.

```python
async def init_db() -> bool:
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        return True
    except Exception as e:
        logger.warning(
            "database_connection_skipped",
            reason="unavailable_at_startup",
            error=str(e),
            hint="Check DATABASE_URL and ensure PostgreSQL is running",
        )
        return False
```

### Retry Logic

Для критических операций используется декоратор `@async_retry`:

```python
# app/utils/retry.py
@async_retry(max_attempts=3, delay=1.0, backoff=2.0)
async def _search_chunks_with_retry(self, embedding, top_k):
    # ... RAG search with automatic retry on failure
```

### Custom Exceptions

Кастомные исключения в `app/db/exceptions.py`:

- `DatabaseError` — базовое исключение
- `DatabaseConnectionError` — ошибка подключения
- `DatabaseOperationError` — ошибка операции с оригинальной ошибкой

Кастомные исключения LLM в `app/llm/exceptions.py`:

- `LLMError` — базовое исключение
- `LLMBalanceError` — недостаточный баланс (HTTP 402)
- `LLMRateLimitError` — превышен лимит запросов (HTTP 429)
- `LLMAuthenticationError` — ошибка аутентификации (HTTP 401)
- `LLMServerError` — ошибка сервера (HTTP 5xx)
- `LLMConnectionError` — ошибка подключения

Сообщения об ошибках для пользователей хранятся в `config/error_messages.yaml`.

### Health Check

Эндпоинт `/health` проверяет подключение к БД:

```python
@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    db_connected = await check_db_connection()
    if db_connected:
        return {"status": "healthy", "database": "connected"}
    return JSONResponse(
        status_code=503,
        content={"status": "unhealthy", "database": "disconnected"},
    )
```

### Database Metrics

Метрики в Prometheus:

- `ifas_database_errors_total` — счетчик ошибок БД по операциям
- `ifas_database_query_duration_seconds` — гистограмма времени запросов

---

## Docker

### Особенности Debian 13

В Dockerfile используются специфичные для Debian 13 настройки:

```dockerfile
# Используем dist-packages вместо site-packages
COPY --from=builder /usr/local/lib/python3.13/dist-packages /usr/local/lib/python3.13/dist-packages

# Используем python3 вместо python
CMD ["python3", "-m", "uvicorn", "app.core.main:app", ...]
```

### Сборка

```bash
# Собрать образы
docker compose build

# Запустить
docker compose up -d

# Остановить и удалить
docker compose down --volumes --rmi local
```

### Переменные окружения

Для Docker Compose используются сетевые имена сервисов:

```bash
# PostgreSQL
POSTGRES_HOST=db
POSTGRES_PORT=5432
DATABASE_URL=postgresql+asyncpg://ifas:ifas_password@db:5432/ifas

# Redis
REDIS_HOST=redis
CELERY_BROKER_URL=redis://redis:6379/0
```

См. `.env` файл для полной конфигурации.

---

## Ссылки

- [ARCHITECTURE_DECISIONS.md](./ARCHITECTURE_DECISIONS.md) - Журнал архитектурных решений
- [FUTURE_PLANS.md](./FUTURE_PLANS.md) - Планы на будущее
- [REQUIREMENTS.md](./REQUIREMENTS.md) - Требования к системе
