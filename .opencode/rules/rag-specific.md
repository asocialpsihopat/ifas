# RAG-специфичные правила

## Многоэтапная обработка

### Stage 1 — Базовое чанкирование
- **Модель**: `deepseek/deepseek-v3.2`
- **Reasoning**: включён (`reasoning_enabled: true`, `reasoning_effort: medium`)
- **Температура**: 0.3
- **Результат**:
  - Чанки (chunk_type, text, sentiment)
  - Темы чанков нормализуются через `TopicRepository.get_or_create()` и сохраняются в `chunk_topics` (связь с `topics.id`)
  - `answers_basics` — sentiment и is_detailed для каждого ответа
  - Обновление `processing_stage = "stage1"`
- **Function Calling**: `TOOL_STAGE1_CHUNKING` в `app/llm/base.py`

### Stage 2 — Детальный анализ
- **Модель**: `deepseek/deepseek-v3.2` (та же, что и Stage 1)
- **Reasoning**: включён (`reasoning_enabled: true`, `reasoning_effort: medium`)
- **Температура**: 0.5
- **Результат**:
  - `answers_details` — headline и detailed_topics для развёрнутых ответов
  - `feedback_summary` — headline, overall_sentiment, is_detailed, main_topics, writing_style
  - Обновление `processing_stage = "completed"`, `is_processed = True`
- **Function Calling**: `TOOL_STAGE2_ANALYSIS` в `app/llm/base.py`

### Автоматический запуск Stage 2
После успешного Stage 1 задача `process_feedbacks_batch` автоматически планирует Stage 2 через `apply_async()` с `link_error` для обработки ошибок.

## Embedding

### Модель
- **Модель**: `qwen/qwen3-embedding-8B` (или совместимая)
- **Размерность**: **1024**
- **Базовый URL**: `https://openrouter.ai/api/v1`

### Instruction Prefixes
Настраиваются в `config/settings.yaml` (секция `embedding`):
```yaml
embedding:
  use_instruction_prefix: true
  chunk_instructions:
    praise: "This is a positive feedback..."
    problem: "This describes a problem..."
    solution: "This suggests a solution..."
    proposal: "This proposes a new idea..."
    vibe: "This reflects the overall atmosphere..."
  question_instruction: "Instruct: Find relevant festival feedback..."
```

Instruction prefix добавляется к тексту чанка перед генерацией эмбеддинга для повышения релевантности поиска.

## Динамический батчинг

### FFD-алгоритм (CSV загрузка)
- Отзывы сортируются по убыванию токенов
- Жадное размещение в первый подходящий батч
- «Киты» (отзыв > max_tokens) — отдельный батч
- Параметры: `max_batch_tokens: 8000`, `reserve_tokens_for_response: 6000`

### Redis-буфер (потоковая обработка)
- Новые отзывы (не через CSV) добавляются в Redis-буфер
- Flush при достижении лимита токенов или по таймауту (`batch_timeout_seconds: 30`)
- Celery Beat задача `flush_batch_buffers` проверяет буферы каждые 15 сек

### Подсчёт токенов
- Метод: `tiktoken` (точный)
- Модуль: `app/llm/token_counter.py`

## Гибридный поиск
- Векторный поиск через pgvector (`Chunk.embedding.cosine_distance()`)
- Фильтрация по `sentiment` и `chunk_type`
- Топ-K результатов с similarity score (`search_by_embedding_with_scores`)
- BM25 поиск через `BM25Index` (лемматизированный текст)
- RRF (Reciprocal Rank Fusion) для объединения результатов
- Параметр `rrf_k` настраивается в `config/settings.yaml` (по умолчанию 60)

## Реранкер

### Архитектура
- Паттерн «Стратегия»: абстрактный класс `BaseReranker` в `app/services/reranker/base.py`
- Конкретная реализация: `Qwen3Reranker` в `app/services/reranker/qwen3_reranker.py`
- Используется `sentence-transformers>=3.0.0` с `CrossEncoder`

### Модель
- **Модель**: `Qwen/Qwen3-Reranker-0.6B` (локальная, ~1.2GB)
- **Устройство**: CPU по умолчанию (настраивается `device: "cpu"` или `"cuda"`)
- **Max length**: 8192 токена

### Интеграция
- Реранкинг выполняется в `SearchService.search()` после RRF и перед фильтрами
- Инициализация в `lifespan()` (тяжёлый объект, живёт весь срок жизни приложения)
- Передаётся в `SearchService` через `app.state.reranker`

### Конфигурация
```yaml
reranker:
  enabled: false  # по умолчанию выключен
  model_name: "Qwen/Qwen3-Reranker-0.6B"
  max_length: 8192
  device: "cpu"
```

### Graceful Degradation
- При ошибке реранкера (исключение) поиск продолжается без переранжирования
- Ошибка логируется, пользователь получает результаты RRF

### Тесты
- Unit-тесты с мок-реранкером: `tests/unit/test_search_service.py`
- Тесты с реальной моделью (медленные): `tests/unit/test_qwen3_reranker.py`
- Маркер `@pytest.mark.slow` для тестов с реальной моделью
- В CI тесты с реальной моделью отключены: `pytest -m "not slow"`
