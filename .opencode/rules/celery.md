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

## Domain Events

### События
- `ChunkCreated` — создан новый чанк
- `QuestionCreated` — создан новый вопрос

### Обработчики (`app/events/handlers.py`)
- `handle_chunk_created` → `generate_embeddings_batch.delay([chunk_id])`
- `handle_question_created` → `generate_question_embeddings_batch.delay([question_id])`

### Регистрация
Вызывается при старте приложения: `setup_event_handlers()`

### Поток
1. Репозиторий создаёт чанк/вопрос
2. Репозиторий вызывает `emit(ChunkCreated(...))` или `emit(QuestionCreated(...))`
3. Обработчик получает событие и ставит Celery-задачу в очередь
4. Celery-задача генерирует эмбеддинг асинхронно

## Потоковая обработка (Redis-буфер)

### Добавление отзыва в буфер
```python
from app.workers.tasks import add_feedback_to_buffer
should_flush, flushed_ids = add_feedback_to_buffer(feedback_id, answers)
```

### Flush по таймауту
Celery Beat задача `flush_batch_buffers` проверяет буферы каждые 15 секунд и flush при превышении `batch_timeout_seconds`.
