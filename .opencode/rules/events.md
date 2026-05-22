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
Репозиторий создаёт чанк (flush + refresh)
    ↓
await emit(ChunkCreated(...)) — async, ДО commit! (flush→emit→commit)
    ↓
EventEmitter рассылает событие подписчикам (await asyncio.gather)
    ↓
handle_chunk_created (async обновляет BM25Index, ставит Celery задачу)
    ↓
session.commit() — транзакция зафиксирована
    ↓
Celery задача: generate_embeddings_batch.delay(...)
    ↓
worker_session() → EmbeddingService → обновление embedding в БД
```

## Важные детали

- `emit()` — **async**, вызывается с `await`
- **flush→emit→commit**: события испускаются ДО `commit()`. Если emit упадёт, транзакция не фиксируется. Это исключает потерю событий при крэше между commit и emit
- Обработчики могут быть sync или async — EventEmitter сам определяет через `asyncio.iscoroutine()`
- Обработчики запускают Celery-задачи асинхронно (`.delay()`) и обновляют BM25Index (async, с `asyncio.Lock`)
- Celery-задача сама проверяет `LLM_ENABLED` и пропускает генерацию если выключено
- Ошибки в обработчиках логируются, но не блокируют основной поток

## Интеграция с репозиториями

В `ChunkRepository.create_batch()` после создания чанков (вызывающий код делает emit ДО commit):
```python
from app.events import ChunkCreated, emit

# create_batch уже внутри делает flush + refresh, chunk.id доступен
chunks_created = await chunk_repo.create_batch(...)
for chunk in chunks_created:
    await emit(ChunkCreated(
        chunk_id=chunk.id,
        text=chunk.text,
        feedback_id=chunk.feedback_id,
        chunk_type=chunk.chunk_type,
        timestamp=chunk.created_at,
    ))
await session.commit()
```
