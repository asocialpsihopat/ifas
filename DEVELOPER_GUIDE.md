# Руководство разработчика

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
│   │   ├── database.py    # Подключение к БД
│   │   ├── models.py      # SQLAlchemy модели
│   │   └── repositories.py # Репозитории
│   ├── llm/               # LLM провайдеры
│   │   ├── base.py        # Базовый класс
│   │   └── deepseek.py    # DeepSeek реализация
│   ├── services/          # Бизнес-логика
│   │   ├── chunking.py    # Разбиение на чанки
│   │   └── rag.py         # RAG сервис
│   └── workers/           # Celery задачи
│       ├── celery.py      # Celery конфиг
│       └── tasks.py       # Задачи
├── tests/                 # Тесты
├── docs/                  # Документация Sphinx
├── alembic/               # Миграции БД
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
  - `POST /admin/upload` - загрузка CSV файла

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

# LLM (DeepSeek)
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.deepseek.com
OPENAI_MODEL=deepseek-chat
OPENAI_EMBEDDING_MODEL=deepseek-embedding
OPENAI_EMBEDDING_DIM=1536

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

## Ссылки

- [ARCHITECTURE_DECISIONS.md](./ARCHITECTURE_DECISIONS.md) - Журнал архитектурных решений
- [FUTURE_PLANS.md](./FUTURE_PLANS.md) - Планы на будущее
- [REQUIREMENTS.md](./REQUIREMENTS.md) - Требования к системе
