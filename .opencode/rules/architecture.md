# Архитектура IFAS

## Модульная структура `app/`

```
app/
├── api/              # FastAPI эндпоинты (admin.py, metrics.py)
├── bot/              # Telegram бот на aiogram (handlers.py, main.py, templates.py)
├── core/             # Конфигурация и логирование (config.py, logging.py)
├── db/               # Слой данных (models, repositories, DTO, database.py)
├── events/           # Domain Events (ChunkCreated, QuestionCreated, EventEmitter)
├── llm/              # LLM провайдеры (deepseek/, base.py, token_counter.py)
├── services/         # Бизнес-логика (chunking.py, embeddings.py, batch_batcher.py, batch_accumulator.py, rag.py)
├── utils/            # Production-утилиты (colors.py, retry.py, translit.py, error_messages.py)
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
- `AnswerTexts` — тексты 5 ответов (vibe, praise, problem, solution, proposal)
- `BatchStatsDTO`, `BatchSummaryDTO` — статистика обработки

### Domain Events
Модуль `app/events/`:
- События: `ChunkCreated`, `QuestionCreated`
- `EventEmitter` — регистрация и отправка событий
- `handlers.py` — подписка на события, запуск Celery-задач для генерации эмбеддингов
- `emit()` — вызывается после создания чанка/вопроса в репозитории

### Многоэтапная обработка
- **Stage 1**: базовое чанкирование (chunks, sentiment, is_detailed, topics)
- **Stage 2**: детальный анализ (headlines, detailed_topics, feedback summary)
- Stage 2 запускается автоматически после Stage 1 через Celery chain
- Поле `processing_stage` в таблице `feedbacks`: `null → stage1 → stage2 → completed`

## Базы данных
- PostgreSQL 17 + pgvector
- Миграции через Alembic (`alembic upgrade head`)
- Функция `init_db()` удалена, остаётся только `ensure_pgvector()`

## LLM провайдер
- Единый провайдер через OpenRouter: `https://openrouter.ai/api/v1`
- Обе стадии используют `deepseek/deepseek-v3.2` с reasoning (`reasoning_enabled: true`, `reasoning_effort: medium`)
- Эмбеддинги: `qwen/qwen3-embedding-8B`, размерность 1024
- Подробности: см. `.opencode/rules/rag-specific.md`

## Celery
- Брокер: Redis
- Все задачи используют контекстный менеджер `worker_session` из `app/db/database.py`
- **НЕ использовать** `create_session_maker_for_worker()` — устаревший паттерн
- Подробности: см. `.opencode/rules/celery.md`

## Ссылки
- `ARCHITECTURE_DECISIONS.md` — записи архитектурных решений (AD)
- `.opencode/rules/` — детальные правила по темам
