# Domain Events

## Обзор

Паттерн Domain Events используется для асинхронной обработки после создания сущностей (чанки, вопросы).

## Компоненты

### События (`app/events/__init__.py`)
- `ChunkCreated` — событие создания чанка
  - Поля: `chunk_id`, `text`, `feedback_id`, `chunk_type`, `timestamp`
- `QuestionCreated` — событие создания вопроса
  - Поля: `question_id`, `text`, `timestamp`

### EventEmitter
- `subscribe(event_type, handler)` — подписка обработчика
- `emit(event_obj)` — отправка события всем подписчикам
- Глобальный экземпляр: `get_event_emitter()`
- Упрощённый интерфейс: `emit(event)`

### Обработчики (`app/events/handlers.py`)
- `setup_event_handlers()` — регистрация обработчиков (вызывается при старте)
- `handle_chunk_created(event)` → `generate_embeddings_batch.delay([chunk_id])`
- `handle_question_created(event)` → `generate_question_embeddings_batch.delay([question_id])`

## Поток

```
Репозиторий создаёт чанк
    ↓
Репозиторий вызывает emit(ChunkCreated(...))
    ↓
EventEmitter рассылает событие подписчикам
    ↓
handle_chunk_created получает событие
    ↓
generate_embeddings_batch.delay([chunk_id]) — Celery задача
    ↓
worker_session() → EmbeddingService → обновление embedding в БД
```

## Важные детали

- Обработчики запускают Celery-задачи асинхронно (`.delay()`)
- Celery-задача сама проверяет `LLM_ENABLED` и пропускает генерацию если выключено
- Ошибки в обработчиках логируются, но не блокируют основной поток
- События испускаются **после** `session.flush()` (когда entity имеет ID)

## Интеграция с репозиториями

В `ChunkRepository.create_batch()` после создания чанков:
```python
from app.events import ChunkCreated, emit

for chunk in chunks_created:
    emit(ChunkCreated(
        chunk_id=chunk.id,
        text=chunk.text,
        feedback_id=chunk.feedback_id,
        chunk_type=chunk.chunk_type,
        timestamp=chunk.created_at,
    ))
```
