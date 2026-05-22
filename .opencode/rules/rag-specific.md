# RAG-специфичные правила

## Многоэтапная обработка

### Stage 1 — Базовое чанкирование
- **Модель**: `deepseek/deepseek-v4-flash`
- **Reasoning**: включён (`reasoning_enabled: true`, `reasoning_effort: medium`)
- **Температура**: 0.3
- **Результат**:
  - Чанки (chunk_type, text, sentiment)
  - Темы чанков нормализуются через `TopicRepository.get_or_create()` и сохраняются в `chunk_topics` (связь с `topics.id`)
  - `answers_basics` — sentiment и is_detailed для каждого ответа
  - Обновление `processing_stage = "stage1"`
- **Function Calling**: `TOOL_STAGE1_CHUNKING` в `app/llm/base.py`

### Stage 2 — Детальный анализ
- **Модель**: `deepseek/deepseek-v4-flash` (та же, что и Stage 1)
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
    personal: "This reflects the guest's personal relationship, feelings, and what the festival means to them."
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
- Две реализации:
  - `FlashRankReranker` — быстрый на CPU (использует ONNX Runtime)
  - `DiTyReranker` — точнее на русском (sentence-transformers)
- Выбор модели происходит динамически в `lifespan()` по `model_name`

### Модели
| Модель | Скорость | Качество | Описание |
|--------|----------|----------|-----------|
| `Ms-MiniLM-L12-H384-v1` | ~0.3 сек/документ | Среднее | FlashRank (рекомендуется для CPU) |
| `DiTy/cross-encoder-russian-msmarco` | ~2-5 сек/документ | Выше на русском | ONNX-оптимизирован (2026-05-09) |
| ~~`Qwen/Qwen3-Reranker-0.6B`~~ | ~~27+ сек/документ~~ | ~~Высокое~~ | ~~Удалён (требует GPU)~~ |

### ONNX-оптимизация DiTy (2026-05-19)
- Бэкенд: `backend="onnx"` в CrossEncoder
- Provider: `CPUExecutionProvider` с `intra_op_num_threads=2`
- Зависимость: `sentence-transformers[onnx]`
- Кэш: `/home/appuser/.cache/huggingface/`
- ONNX-пресет: `./onnx_cache/` (bind mount) или `/app/models/dity-onnx/` внутри образа

### Интеграция
- Реранкинг выполняется в `SearchService.search()` после RRF и перед фильтрами
- Инициализация в `lifespan()` — модель загружается при старте приложения
- Передаётся в `SearchService` через `app.state.reranker`

### Конфигурация
```yaml
reranker:
  enabled: true  # FlashRank достаточно быстрый для CPU
  model_name: "Ms-MiniLM-L12-H384-v1"  # FlashRank (быстрый)
  # model_name: "DiTy/cross-encoder-russian-msmarco"  # точнее на русском
  max_length: 512
  device: "cpu"
```

### Graceful Degradation
- При ошибке реранкера (исключение) поиск продолжается без переранжирования
- Ошибка логируется, пользователь получает результаты RRF

### HNSW Index и ef_search

Векторный индекс — HNSW (Hierarchical Navigable Small World):

```yaml
vector:
  hnsw:
    m: 32              # Количество связей в графе
    ef_construction: 128  # Размер динамического списка при построении
    ef_search: 200     # Размер поискового списка (точность vs скорость)
```

- `ef_search` применяется через `SET LOCAL hnsw.ef_search = {value}` перед каждым векторным поиском (`ChunkRepository.search_by_embedding`, `search_by_embedding_with_scores`)
- Миграция 022: DROP + CREATE HNSW с `m=32, ef_construction=128`

### Векторный поиск (pgvector)
- Расстояние: косинусное (`cosine_distance` / `<=>` оператор)
- Индекс: HNSW (`vector_cosine_ops`)
- Фильтрация по `sentiment` и `chunk_type` через SQL WHERE
- Топ-K результатов с similarity score (0..1, где 1 = идентичны)

### Тесты
- Unit-тесты с мок-реранкером: `tests/unit/test_search_service.py`
- Тесты с реальной моделью (медленные): `tests/unit/test_qwen3_reranker.py`
- Маркер `@pytest.mark.slow` для тестов с реальной моделью
- В CI тесты с реальной моделью отключены: `pytest -m "not slow"`

## API эндпоинты для фронтенда

### GET /api/feedbacks — список отзывов
- **Query-параметры**: year (обязательно), type, age, occupation, position, first_time, willing_to_help, is_detailed, page, per_page, sort_by, sort_order
- **Фильтрация**: type фильтрует отзывы по наличию ответа нужного типа (praise, problem, solution, proposal)
- **Пагинация**: total, page, per_page
- **Сортировка**: по id, answered_at, overall_sentiment, chunks_count, response_length
- **Ответ**: список отзывов с answers (отсортированы: personal → praise → problem → solution → proposal)
- **Реализация**: `app/api/feedback.py`, метод `list_feedbacks()`

### GET /api/feedbacks/{id} — детальная страница
- **Ответ**: отзыв с answers и chunks
- **Answers**: сортировка по фиксированному порядку (personal, praise, problem, solution, proposal)
- **Chunks**: сортировка по position, topics через chunk_topics → topics.display_name
- **Обработка 404**: если feedback_id не найден
- **Реализация**: `app/api/feedback.py`, метод `get_feedback_detail()`

### GET /api/topics/cloud — облако тегов
- **Query-параметры**: year (опционально), type (опционально), min_count, limit
- **Ответ**: список тем с total_count, median_sentiment, counts_by_type
- **Цвет**: вычисляется фронтендом по median_sentiment
- **Реализация**: использует существующий `AnalyticsRepository.get_topics_summary()`
- **Реализация**: `app/api/feedback.py`, метод `get_topics_cloud()`

### Общие правила API
- Используется **snake_case** (как в админке)
- Обработка ошибок через глобальные exception handlers:
  - `DatabaseNotFoundError` → HTTP 404
  - `LLMError` → HTTP 502 (OpenRouter недоступен, баланс и т.д.)
  - `RequestValidationError` → HTTP 422 с деталями
- CORS настроен (все origin'ы — для dev; в production сузить)
- Валидация параметров через `Query(..., pattern="...")`
- Все запросы содержат `X-Correlation-ID` для сквозной трассировки
- Unit-тесты: `tests/unit/test_feedback_api.py`

## Реранкер

### Архитектура
- Паттерн «Стратегия»: `BaseReranker` → `FlashRankReranker`, `DiTyReranker`
- Интерфейс: `rerank(query: str, documents: list[str]) -> list[tuple[int, float]]`

### Реализации
- **FlashRank**: ONNX Runtime, работает на CPU (~0.3 сек/документ)
  - Модели: TinyBERT-L-2-v2 (4MB), MiniLM-L-12-v2 (34MB), MultiBERT-L-12 (150MB)
- **DiTy**: ONNX-оптимизированный sentence-transformers (~2-5 сек на 50 кандидатах)
  - Бэкенд: `backend="onnx"` + `CPUExecutionProvider(intra_op_num_threads=2)`
  - Модель: DiTy/cross-encoder-russian-msmarco

### INT8 Dynamic Quantization (2026-05-18)

Для ускорения DiTy на CPU добавлено INT8 dynamic quantization:
- `quantize_dynamic(weight_type=QInt8)` — квантуются только веса, <0.5% loss
- Размер: ~450 MB → ~230 MB
- Скорость: ~2x (31s → ~15-16s на 100 документах)
- Собирается автоматически при `EXPORT_ONNX=true` в Docker

### Железозависимые параметры (env-driven, 2026-05-18)

Параметры производительности реранкера читаются из env с fallback:
```
IFAS_RERANKER_THREADS → reranker.threads (default 2)
IFAS_RERANKER_BATCH_SIZE → reranker.batch_size (default 32)
```

Layered config: env var → config/settings.yaml → hardcoded default

### MMR и бонус длины (2026-05-09)
Для ускорения DiTy добавлены:

**Бонус за длину:**
```
weight = min(1.0, 0.7 + 0.3 * log(1 + len(text) / threshold))
```
- threshold: 50 (по умолчанию)
- Длинные чанки: weight → 1.0 (приоритет)
- Короткие чанки: weight → 0.7 (штраф)

**MMR (Maximal Marginal Relevance):**
```
mmr = lambda * score - (1 - lambda) * max_similarity_to_selected
```
- lambda: 0.6 (баланс релевантность/разнообразие)
- top_k: 30 (сокращение с 500 до 30 кандидатов)
- Скорость: MMR ~0.1-0.2с (numpy, векторизованная матрица сходства)
- Скорость: DiTy ~2-5 сек на 30 кандидатах (при ONNX pre-export)

### Конфигурация (config/settings.yaml)
```yaml
reranker:
  enabled: true
  model_name: "DiTy/cross-encoder-russian-msmarco"
  mmr:
    lambda: 0.6
    top_k: 30
    length_bonus: true
    length_threshold: 50
  knee:
    sensitivity: 1.0
```

### Knee Detection (2026-05-09, обновлено: Vectara)

Автоматическое определение порога релевантности (точка "колена"):

**Алгоритм Vectara Knee Reranking** (L-Method + Quality Ratio):
- Источник: Vectara Documentation (https://docs.vectara.com/docs/api-reference/search-apis/knee-detection)
- L-Method использует глобальный регрессионный анализ для поиска точки раздела
- Алгоритм:
  1. Для каждой точки k: аппроксимация слева и справа линейной регрессией
  2. Точка с минимальной общей ошибкой — кандидат на колено
  3. Quality Ratio: `pre_knee_avg / (post_knee_avg + epsilon)`
  4. Decay Factor: `normalized[k] / normalized[0]`
  5. Условие: `quality_ratio > (2.0 - sensitivity) AND decay_factor < (0.5 + 0.5 * early_bias)`

**Параметры** (config/settings.yaml):
```yaml
reranker:
  knee:
    sensitivity: 0.5  # порог Quality Ratio (0.0 = строже, 1.0 = мягче)
    early_bias: 0.3    # штраф за позднее колено (0.0 = без штрафа, 1.0 = максимальный)
```
- `sensitivity`: 0.5 по умолчанию (выше = строже фильтр Quality Ratio)
- `early_bias`: 0.3 по умолчанию (выше = склонность к раннему отсечению)

**API:**
- `GET /api/search?auto_cutoff=true` — автоматически обрезает до knee point
- Response включает `cutoff_index: int | null`

### Инструменты
- `tools/compare_rerankers_mmr.py` — сравнение методов
- Тесты: `tests/unit/test_mmr.py`, `tests/unit/test_rerankers.py`
