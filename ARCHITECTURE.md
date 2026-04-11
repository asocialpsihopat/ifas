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
    OpenRouter -->|Модели| DeepSeek[deepseek/deepseek-v3.2]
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
        Admin[Web Admin\n(FastAPI + Jinja2)]
        Worker[Background Worker\n(Celery)]
    end

    subgraph Инфраструктура
        DB[(PostgreSQL 17\n+ pgvector)]
        Redis[(Redis\nброкер/кэш/буферы)]
    end

    Organizer -->|HTTP| Admin
    Organizer -->|Telegram| Bot
    Guest -->|Форма| CSV[(CSV файл)]
    CSV -.->|Загрузка| Admin

    Admin -->|HTTP API| Worker
    Admin -->|SQL| DB
    Admin -->|Кэш| Redis

    Bot -->|AI messages| Admin
    Bot -->|SQL| DB

    Worker -->|SQL| DB
    Worker -->|Брокер| Redis
    Worker -->|LLM API| OpenRouter[OpenRouter]

    Admin -.->|Healthcheck| Health[/health]
    Admin -.->|Метрики| Metrics[/metrics]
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
    Admin[Организатор] -->|Загрузка CSV| Upload[POST /admin/upload-csv]
    Upload -->|Файл| ParseCSV[process_csv_upload\nCelery task]
    ParseCSV -->|Парсинг| SourceFB[Создание SourceFeedback\n(архив)]
    ParseCSV -->|Нормализация| FB[Создание Feedback\n+ FeedbackAnswer]
    ParseCSV -->|FFD-батчинг| Batches[Батчи отзывов\n(max_batch_tokens: 8000)]

    Batches -->|Очередь| Stage1[process_feedbacks_batch\nstage=stage1]
    Stage1 -->|LLM вызов| LLM1[deepseek/deepseek-v3.2\nreasoning: true, temp: 0.3]
    LLM1 -->|Результат| Chunks[Создание Chunk\n(sentiment, topics, embedding)]
    Chunks -->|emit| Event1[ChunkCreated event]
    Event1 -->|async| EmbedGen[generate_embeddings_batch\nCelery task]
    Stage1 -->|Обновление| Stage1Done[processing_stage = 'stage1']

    Stage1Done -->|Авто-запуск| Stage2[process_feedbacks_batch\nstage=stage2]
    Stage2 -->|LLM вызов| LLM2[deepseek/deepseek-v3.2\nreasoning: true, temp: 0.5]
    LLM2 -->|Результат| UpdateFB[Обновление Feedback\n(headline, sentiment, topics)]
    UpdateFB -->|Обновление| UpdateAnswers[Обновление FeedbackAnswer\n(headline, detailed_topics)]
    UpdateAnswers -->|Завершение| Completed[processing_stage = 'completed'\nis_processed = True]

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
| `chunk_relations` | Связи между чанками (source → target, confidence) |
| `questions` | Кэшированные вопросы пользователей с эмбеддингами |
| `feedback_chunking_stats` | Статистика LLM вызовов (токены, стоимость, время, stage) |

### Ключевые поля `feedbacks`
- `processing_stage`: `null → stage1 → stage2 → completed`
- `is_processed`: признак полной обработки
- `stats_id`: ссылка на последний батч обработки

## Развёртывание

- **Docker**: Debian 13 slim, Python 3.13 (dist-packages), multi-stage build
- **Сервисы**: `app`, `db`, `redis`, `worker`, `bot`
- **Миграции**: Alembic (`alembic upgrade head`)
- **Healthcheck**: `GET /health`
- **Метрики**: `GET /metrics` (Prometheus)
