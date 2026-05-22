# Celery

## Конфигурация
- **Брокер**: Redis
- **Бэкенд результатов**: Redis
- **Конкурентность**: настраивается в `config/settings.yaml` (`celery.worker_concurrency`)
- **Prefetch multiplier**: настраивается в `config/settings.yaml` (`celery.worker_prefetch_multiplier`)

## Задачи

### Основные задачи
| Задача | Описание |
|---|---|
| `process_csv_upload` | Парсинг CSV, создание записей, FFD-батчинг |
| `process_feedback_chunking` | Обработка одного отзыва (многоэтапная) |
| `process_feedbacks_batch` | Обработка батча отзывов (stage1 или stage2) |
| `generate_embeddings_batch` | Генерация эмбеддингов для чанков |
| `generate_question_embeddings_batch` | Генерация эмбеддингов для вопросов |
| `flush_batch_buffers` | Периодический flush Redis-буферов (Celery Beat) |

## Доступ к БД в задачах

### ⚠️ КРИТИЧНО: использовать `worker_session`

Celery использует `fork()` для создания worker-процессов. После fork соединения с БД из родительского процесса становятся невалидными.

**Правильно:**
```python
from app.db.database import worker_session

async def my_async_logic():
    async with worker_session() as session:
        repo = FeedbackRepository(session)
        feedback = await repo.get_by_id(123)
        await session.commit()
```

`worker_session` создаёт изолированный engine + session_maker, гарантирует `engine.dispose()` при выходе.

**Неправильно:**
```python
# ЗАПРЕЩЕНО: устаревший паттерн
from app.db.database import create_session_maker_for_worker  # НЕ СУЩЕСТВУЕТ
```

### Проблема fork()
Решена через `worker_session` (функция `_create_worker_engine_and_session()` внутри):
- Создаёт новый engine с отдельным connection pool
- Гарантирует `engine.dispose()` в `finally` блоке
- Все задачи должны использовать `async with worker_session() as session:`

## Correlation ID в Celery

- `app/core/correlation.py` предоставляет ContextVar для сквозной трассировки
- **before_task_publish**: пробрасывает `X-Correlation-ID` из контекста вызывающего кода в заголовки Celery задачи
- **task_prerun**: восстанавливает correlation_id из заголовков в contextvars worker-а
- Все логи в Celery задачах автоматически содержат `correlation_id` через `structlog.contextvars.merge_contextvars`

## Domain Events (async, flush→emit→commit)

### События
- `ChunkCreated` — создан новый чанк
- `QuestionCreated` — создан новый вопрос

### Обработчики (`app/events/handlers.py`)
- `handle_chunk_created` (async) → `generate_embeddings_batch.delay([chunk_id])` + `await bm25_index.add_chunk()`
- `handle_question_created` → `generate_question_embeddings_batch.delay([question_id])`

### Регистрация
Вызывается при старте приложения: `setup_event_handlers()`

### Поток (flush→emit→commit)
1. Репозиторий создаёт чанк/вопрос: `flush()` + `refresh()` (ID доступны)
2. Вызывающий код делает **`await emit(ChunkCreated(...))`** — async, ДО `commit()`
3. Обработчик (async) ставит Celery-задачу и обновляет BM25Index
4. `await session.commit()` — только после успешного emit
5. Celery-задача генерирует эмбеддинг асинхронно

### Почему emit до commit
Если emit после commit и приложение падает после commit, событие теряется навсегда.
flush→emit→commit гарантирует: либо всё (чанк + событие), либо ничего.

### Recovery
- `retry_missing_embeddings` (Celery Beat, раз в час): находит чанки с `embedding IS NULL` и запускает `generate_embeddings_batch.delay()`
- Закрывает теоретический gap потери событий

## Потоковая обработка (async Redis-буфер)

### Добавление отзыва в буфер
```python
from app.workers.tasks import add_feedback_to_buffer_async
should_flush, flushed_ids = await add_feedback_to_buffer_async(feedback_id, answers)
```

### Flush по таймауту
Celery Beat задача `flush_batch_buffers` использует `asyncio.run(_flush_batch_buffers_async())`. Буферы используют `redis.asyncio.Redis`.

### Redis-буфер — async
`BatchAccumulator` полностью переписан на `redis.asyncio.Redis`. Все методы асинхронны:
- `await accumulator.add_feedback(...)`
- `await accumulator.get_timed_out_buffers()`
- `await accumulator.flush_timed_out_buffers()`
