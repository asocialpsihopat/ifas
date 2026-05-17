# Domain Events

## Обзор

Паттерн Domain Events используется для асинхронной обработки после создания сущностей (чанки, вопросы).

## Компоненты

### События (`app/events/__init__.py`)
- `ChunkCreated` — событие создания чанка
  - Поля: `chunk_id`, `text`, `feedback_id`, `chunk_type`, `timestamp`
- `QuestionCreated` — событие создания вопроса
  - Поля: `question_id`, `text`, `timestamp`

### EventEmitter (async)
- `subscribe(event_type, handler)` — подписка обработчика
- `await emit(event_obj)` — асинхронная отправка события всем подписчикам
- Глобальный экземпляр: `get_event_emitter()`
- Упрощённый интерфейс: `await emit(event)`
- `emit()` — async, хендлеры await'ятся через `asyncio.gather`

### Обработчики (`app/events/handlers.py`)
- `setup_event_handlers()` — регистрация обработчиков (вызывается при старте)
- `handle_chunk_created(event)` → `generate_embeddings_batch.delay([chunk_id])`
- `handle_question_created(event)` → `generate_question_embeddings_batch.delay([question_id])`

## Поток

```
Репозиторий создаёт чанк (flush)
    ↓
session.commit() — транзакция зафиксирована
    ↓
await emit(ChunkCreated(...)) — асинхронно
    ↓
EventEmitter рассылает событие подписчикам (await asyncio.gather)
    ↓
handle_chunk_created получает событие
    ↓
generate_embeddings_batch.delay([chunk_id]) — Celery задача
    ↓
worker_session() → EmbeddingService → обновление embedding в БД
```

## Важные детали

- `emit()` — **async**, вызывается с `await`
- Обработчики могут быть sync или async — EventEmitter сам определяет через `asyncio.iscoroutine()`
- Обработчики запускают Celery-задачи асинхронно (`.delay()`)
- Celery-задача сама проверяет `LLM_ENABLED` и пропускает генерацию если выключено
- Ошибки в обработчиках логируются, но не блокируют основной поток
- События испускаются **после** `session.commit()` (не после flush), чтобы Celery worker видел данные в БД

## Интеграция с репозиториями

В `ChunkRepository.create_batch()` после создания чанков (вызывающий код делает commit перед emit):
```python
from app.events import ChunkCreated, emit

for chunk in chunks_created:
    await emit(ChunkCreated(
        chunk_id=chunk.id,
        text=chunk.text,
        feedback_id=chunk.feedback_id,
        chunk_type=chunk.chunk_type,
        timestamp=chunk.created_at,
    ))
```
