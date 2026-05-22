# Многоэтапная обработка (Multi-Stage Processing)

## Обзор

Система обрабатывает отзывы в два этапа для повышения качества анализа.

### Stage 1 — Базовое чанкирование
- **Модель**: `deepseek/deepseek-v4-flash`
- **Reasoning**: включён (`reasoning_enabled: true`, `reasoning_effort: medium`)
- **Температура**: 0.3
- **Что генерирует**:
  - Чанки (chunk_type, text, sentiment, topics до 3)
  - `answers_basics` — sentiment и is_detailed для каждого ответа
  - Создание эмбеддингов для чанков (через `EmbeddingService`)
  - Обновление `processing_stage = "stage1"`

### Stage 2 — Детальный анализ
- **Модель**: `deepseek/deepseek-v4-flash` (та же)
- **Reasoning**: включён (`reasoning_enabled: true`, `reasoning_effort: medium`)
- **Температура**: 0.5
- **Что генерирует**:
  - `answers_details` — headline и detailed_topics для развёрнутых ответов
  - `feedback_summary` — headline, overall_sentiment, is_detailed, main_topics, writing_style
  - Обновление `processing_stage = "completed"`, `is_processed = True`

## Конфигурация

В `config/settings.yaml`:
```yaml
llm:
  stage1:
    enabled: true
    model: "deepseek/deepseek-v4-flash"
    reasoning_enabled: true
    reasoning_effort: "medium"
    temperature: 0.3
    max_completion_tokens: 32000

  stage2:
    enabled: true
    model: "deepseek/deepseek-v4-flash"
    reasoning_enabled: true
    reasoning_effort: "medium"
    temperature: 0.5
    max_completion_tokens: 128000
```

## Поле `processing_stage`

В таблице `feedbacks`:
- `null` — отзыв ещё не обрабатывался
- `"stage1"` — выполнен Stage 1
- `"stage2"` — выполнен Stage 2 (промежуточное)
- `"completed"` — обработка завершена

## Автоматический запуск Stage 2

После успешного Stage 1 задача `process_feedbacks_batch` автоматически планирует Stage 2:
```python
if stage == "stage1" and app_settings.stage2_enabled:
    valid_ids = result.get("valid_ids", feedback_ids)
    process_feedbacks_batch.apply_async(
        args=[valid_ids],  # только успешно обработанные
        kwargs={"stage": "stage2"},
        link_error=_handle_stage_error.s(stage="stage2"),
    )
```

Используются `valid_ids` (только успешно обработанные отзывы), а не исходный полный список `feedback_ids`.

## Эндпоинт повтора Stage 2

```
POST /admin/feedbacks/{id}/retry-stage2
```

Требует `processing_stage == "stage1"`. Запускает Stage 2 без повтора Stage 1.

## Debug-файлы

При `LLM_DEBUG=true`:
```
debug/
├── stage1/
│   ├── prompt_*.json
│   ├── response_*.json
│   ├── reasoning_*.json
│   └── full_*.json
├── stage2/
│   └── ...
└── stats_*.json
```

### Идемпотентность

Каждый этап имеет guards для предотвращения дублирования при ретрае:

| Этап | Guard | Файл |
|---|---|---|
| Stage 1 handler | `chunk_repo.get_by_feedback_id()` — если есть чанки, пропустить | `tasks.py:167-176` |
| Stage 2 handler | `feedback.processing_stage == "completed"` — пропустить | `tasks.py:236-243` |
| Batch Stage 1 | `get_by_feedback_id()` для каждого feedback в батче | `tasks.py:895-908` |
| Embeddings | `chunk.embedding is None` — пропустить готовые | `tasks.py:376` |

### Recovery
- `retry_missing_embeddings` (Celery Beat, 1ч): находит чанки с `embedding IS NULL`

## Модули
- `app/llm/deepseek/` — провайдер DeepSeek через OpenRouter
  - `provider.py` — основной класс провайдера
  - `chat_executor.py` — выполнение LLM вызовов
  - `response_parser.py` — парсинг ответов
  - `schemas.py` — Pydantic схемы
  - `stats_persister.py` — сохранение статистики
  - `debug_manager.py` — управление debug-файлами
  - `embedding_handler.py` — генерация эмбеддингов
  - `reasoning.py` — обработка reasoning
  - `llm_caller.py` — низкоуровневый вызов LLM API
- `app/services/chunking.py` — `ChunkingService` (бизнес-логика многоэтапной обработки)
- `app/workers/tasks.py` — Celery задачи
