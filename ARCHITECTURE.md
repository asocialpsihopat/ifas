# Архитектура системы IFAS (C4 Model)

## Контекстная диаграмма (Context)

```mermaid
graph LR
    Guest[Гость фестиваля] -->|Заполняет форму| Form[Форма обратной связи]
    Form -->|Экспорт CSV| CSV[CSV файл]
    CSV -->|Загрузка| Admin[Веб-админка]
    Organizer[Организатор] -->|Задаёт вопросы| Bot[Telegram бот]
    Organizer -->|Управляет данными| Admin
    Organizer -->|Загружает CSV| Admin
    Admin -->|IFAS система| System[Insomnia Feedback Analysis System]
    Bot -->|IFAS система| System
    System -->|LLM API| OpenRouter[OpenRouter API]
    OpenRouter -->|Модели| DeepSeek[deepseek/deepseek-v4-flash]
    OpenRouter -->|Эмбеддинги| Qwen[qwen/qwen3-embedding-8B]
```

## Контейнерная диаграмма (Container)

```mermaid
graph TB
    subgraph Клиенты
        Guest[Гость]
        Organizer[Организатор]
    end

    subgraph IFAS Система
        Bot[Telegram Bot\n(aiogram)]
        AdminAPI[JSON Admin API\n(FastAPI)]
        LegacyAdmin[Legacy Admin HTML\n(FastAPI + Jinja2)\n— не используется]
        Worker[Background Worker\n(Celery)]
        Frontend[Frontend\n(React + Nginx\nпорт 3000)]
    end

    subgraph Инфраструктура
        DB[(PostgreSQL 17\n+ pgvector)]
        Redis[(Redis\nброкер/кэш/буферы)]
    end

    Organizer -->|HTTP| Frontend
    Organizer -->|Telegram| Bot
    Guest -->|Форма| CSV[(CSV файл)]
    CSV -.->|Загрузка| Frontend

    Frontend -->|/api/*| AdminAPI
    Frontend -->|/api/admin/*| AdminAPI
    AdminAPI -->|HTTP API| Worker
    AdminAPI -->|SQL| DB
    AdminAPI -->|Кэш| Redis

    Bot -->|AI messages| AdminAPI
    Bot -->|SQL| DB

    Worker -->|SQL| DB
    Worker -->|Брокер| Redis
    Worker -->|LLM API| OpenRouter[OpenRouter]

    Frontend -.->|Healthcheck| Health[/health]
    Frontend -.->|Метрики| Metrics[/metrics]
```

## Компонентная диаграмма RAG потока

```mermaid
graph LR
    User[Пользователь] -->|Вопрос| Bot[Telegram Bot]
    Bot -->|Текст вопроса| RAG[RAG Engine\n(app/services/rag.py)]
    RAG -->|embed(question)| Embedding[Embedding Generator\n(app/llm/deepseek/embedding_handler.py)]
    Embedding -->|1024-dim вектор| Search[pgvector Search\n(ChunkRepository.search_by_embedding)]
    Search -->|Топ-K чанков| RAG
    RAG -->|Промпт + контекст| LLM[LLM Client\n(DeepSeekProvider)]
    LLM -->|OpenRouter API| OpenRouter[OpenRouter]
    OpenRouter -->|Ответ| LLM
    LLM -->|Ответ + источники| RAG
    RAG -->|Форматированный ответ| Bot
    Bot -->|Сообщение| User
```

## Диаграмма обработки CSV и чанкинга (Data Flow)

```mermaid
graph TB
    Organizer[Организатор] -->|Загрузка CSV| Upload[POST /api/admin/upload]
    Upload -->|Файл| ParseCSV[process_csv_upload\nCelery task]
    ParseCSV -->|Парсинг| SourceFB[Создание SourceFeedback\n(архив)]
    ParseCSV -->|Нормализация| FB[Создание Feedback\n+ FeedbackAnswer]
    ParseCSV -->|FFD-батчинг| Batches[Батчи отзывов\n(max_batch_tokens: 8000)]

    Batches -->|Очередь| Stage1[process_feedbacks_batch\nstage=stage1]
    Stage1 -->|LLM вызов| LLM1[deepseek/deepseek-v4-flash\nreasoning: true, temp: 0.3]
    LLM1 -->|Результат + reasoning_text| Chunks[Создание Chunk\n(sentiment, topics, embedding)]
    Chunks -->|await emit| Event1[ChunkCreated event\nasync EventEmitter]
    Event1 -->|async| EmbedGen[generate_embeddings_batch\nCelery task]
    Stage1 -->|Обновление| Stage1Done[processing_stage = 'stage1']
    
    Stage1Done -->|Авто-запуск| Stage2[process_feedbacks_batch\nstage=stage2]
    Stage2 -->|LLM вызов| LLM2[deepseek/deepseek-v4-flash\nreasoning: true, temp: 0.5]
    LLM2 -->|Результат + reasoning_text| UpdateFB[Обновление Feedback\n(headline, sentiment, topics)]
    UpdateFB -->|Обновление| UpdateAnswers[Обновление FeedbackAnswer\n(headline, detailed_topics)]
    UpdateAnswers -->|Завершение| Completed[processing_stage = 'completed'\nis_processed = True]
    
    %% reasoning_text flow (independent of debug mode)
    LLM1 -->|reasoning_text| Metrics1[LLMMetrics\n(reasoning_text)]
    LLM2 -->|reasoning_text| Metrics2[LLMMetrics\n(reasoning_text)]
    Metrics1 -->|save| DB[(feedback_batches\nreasoning_text)]
    Metrics2 -->|save| DB

    style LLM1 fill:#e1f5fe
    style LLM2 fill:#e1f5fe
    style Chunks fill:#fff3e0
    style Completed fill:#e8f5e9
```

## Модели базы данных

### Таблицы
| Таблица | Описание |
|---|---|
| `source_feedbacks` | Архив исходных CSV данных (только для восстановления) |
| `feedbacks` | Нормализованные данные отзывов (демография, метаданные, processing_stage) |
| `feedback_answers` | Ответы на вопросы с метаданными (question_type, answer_text, sentiment, is_detailed, headline, detailed_topics) |
| `chunks` | Смысловые чанки с эмбеддингами (pgvector, 1024-dim) |
| `questions` | Кэшированные вопросы пользователей с эмбеддингами |
| `feedback_batches` | Батчи отзывов с полной статистикой LLM (токены, стоимость, время, stage, status) |

### Ключевые поля `feedbacks`
- `processing_stage`: `null → stage1 → stage2 → completed`
- `is_processed`: признак полной обработки

## Развёртывание

- **Docker**: Debian 13 slim, Python 3.13 (dist-packages), multi-stage build, dumb-init
- **docker-compose**: разделён на `docker-compose.yml` (общее) + `docker-compose.dev.yml` (dev) + `docker-compose.prod.yml` (production)
- **Сервисы**: `app`, `db`, `redis`, `worker`, `bot`
  - Dev: дополнительно `db-test`, `frontend` (с nginx + прокси)
  - Prod: Traefik (внешний), frontend только статика через `nginx.prod.conf`
- **Frontend**: React (Vite) + Nginx (alpine)
  - Dev порт: 3000; nginx (`nginx.dev.conf`) проксирует `/api/*` и `/api/admin/*` → `app:8000`
  - Prod: Traefik; nginx (`nginx.prod.conf`) только раздаёт статику
- **Админка**: React SPA на фронтенде, JSON API `/api/admin/*` на бекенде
  - Аутентификация: JWT (пароль → токен, 24ч)
  - API эндпоинты: `app/api/admin_api.py` (18 эндпоинтов)
  - Legacy Jinja2 админка (`app/api/admin.py`) не используется
- **Миграции**: Alembic (`alembic upgrade head`)
- **Healthcheck**: `GET /health` (БД + Redis)
- **Readyness**: `GET /ready`
- **Метрики**: `GET /metrics` (Prometheus; бизнес-метрики: ifas_feedbacks_processed_total, ifas_chunks_created_total, ifas_topics_total, ifas_rag_queries_total, ifas_avg_chunks_per_feedback)

### Векторный поиск
- **Индекс**: HNSW (`m=32`, `ef_construction=128`, миграция 022)
- **ef_search**: `200` (настраивается в `settings.yaml:vector.hnsw.ef_search`), применяется через `SET LOCAL hnsw.ef_search` перед каждым поиском
- **Размерность эмбеддингов**: 1024 (Qwen3-Embedding-8B)

### Конфигурация (Pydantic)
Все секции `config/settings.yaml` валидируются через Pydantic (17 моделей). Базовый класс `SettingsSection(BaseModel)` с backward-compat `.get()`, `__getitem__`, `__contains__`, `__iter__`, `.items()`. AppSettings — plain class с generic-методом `_model_or_empty[T]()`.

### Идемпотентность и recovery
- **flush→emit→commit**: события `ChunkCreated` испускаются ДО `commit()`, исключая потерю событий при крэше
- **Retry**: при ошибке LLM невалидные отзывы отправляются на повтор по одному
- **Recovery task**: `retry_missing_embeddings` (Celery Beat, раз в час) находит чанки без эмбеддингов и запускает их генерацию

### Domain Events (async)
- `ChunkCreated`, `QuestionCreated` — события испускаются через `await EventEmitter.emit()`
- Обработчики: `handle_chunk_created` (async) → `generate_embeddings_batch.delay()`, обновление BM25Index
- `EventEmitter` поддерживает sync и async handler'ы
