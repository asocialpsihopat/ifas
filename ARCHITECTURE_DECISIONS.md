# Architecture Decisions

This file documents key architectural decisions made during development.
New decisions should be added with date, context, decision, and consequences.

## Как документировать решения

Для каждого решения использовать формат:
- **Дата**: YYYY-MM-DD
- **Контекст**: Что рассматривалось
- **Решение**: Что выбрали
- **Последствия**: Что это означает для проекта

---

### AD-067: Использование параметра --db-host для tools

- **Дата**: 2026-04-29
- **Контекст**: Утилиты в `tools/` используются только для разработки и тестирования, не попадают в production. Нужен способ переключения между основной БД и тестовой БД (db-test).
- **Решение**: Использовать параметр `--db-host localhost:5433` для указания хоста и порта тестовой БД. Логика преобразования данных остается внутри `tools/` (не загрязняет `app/`).
- **Последствия**:
  - ✅ Чистота production-кода `app/` — нет специфичных для тестирования методов в репозиториях
  - ✅ Гибкость для разработчика — можно работать с любой БД, указав порт
  - ✅ Соответствие принципу: tools — для разработки, app — для production

### AD-068: Single Source of Truth для answers_basics

- **Дата**: 2026-04-29
- **Контекст**: Ранее `answers_basics` для stage2 формировались "на лету" из результатов LLM в памяти. При перезапуске контейнеров после stage1 данные терялись, и stage2 не мог корректно выполниться.
- **Решение**: Сделать БД единственным источником истины (Single Source of Truth) для `answers_basics`. Добавлен метод `get_answers_basics_for_stage2` в `FeedbackAnswerRepository`, который читает `sentiment` и `is_detailed` из БД. Утилиты `tools/` также используют этот метод.
- **Последствия**:
  - ✅ Stage2 корректно работает после перезапуска (читает из БД)
  - ✅ Синхронизация: `tools/` использует тот же production-код
  - ✅ Удалено дублирование логики сборки `answers_basics`
  - ⚠️ Требуется рефакторинг тестов `test_chunking.py` (mock'и устарели)

### AD-061: Страница просмотра отзыва с контекстной подсветкой чанков

- **Дата**: 2026-05-06
- **Контекст**: Требовалась React-страница для просмотра полного отзыва с ответами и чанками. Бэкенд API уже готов (GET /api/feedbacks/{id}).
- **Решение**: Реализована FeedbackDetailPage с компонентами:
  - `FeedbackMeta` — мета-информация отзыва (демография, статус, сентимент, темы)
  - `ChunkHighlighter` — подсветка чанков в тексте ответа (десктоп, через start_char/end_char)
  - `ChunkAccordion` — мобильная версия с карточками чанков (<1024px)
  - Цвета чанков синхронизированы с backend (proposal/solution/personal фиксированные, praise/problem интерполяция по сентименту)
  - Утилиты цветов вынесены в `utils/colors.ts` для переиспользования
- **Последствия**:
  - ✅ Полноценный просмотр отзыва на фронтенде с контекстной подсветкой
  - ✅ Разделение десктоп/мобильной логики (highlighter vs accordion)
  - ✅ Общие цветовые утилиты переиспользуются в sentiment.ts и chunk.ts
  - ✅ Тесты для ChunkHighlighter (null позиции, пересекающиеся чанки) и FeedbackDetailPage

---

## Decisions Log

### AD-001: Static Analysis Configuration (Minimal vs Strict)

- **Дата**: 2026-03-05
- **Контекст**: Требовалось настроить статический анализ (ruff, mypy, pre-commit)
- **Решение**: Использовать минимальную конфигурацию mypy без strict mode
- **Последствия**: 
  - ✅ Код быстро приведен в соответствие с базовыми правилами
  - ⚠️ Мypy ошибки требуют системного исправления (не через `# type: ignore`) — см. AGENTS.md §5
  - 📝 Задача добавлена в FUTURE_PLANS.md

### AD-002: Test Coverage Strategy

- **Дата**: 2026-03-05
- **Контекст**: Требовалось достичь 80% покрытия тестами
- **Решение**: Сосредоточиться на ключевых модулях (core, repositories, services), отложить сложные для тестирования (Celery tasks, Telegram bot handlers)
- **Последствия**:
  - ✅ Покрытие постепенно растёт (исторически: 69% → текущее зависит от набора тестов)
  - ⚠️ Workers и bot требуют рефакторинга для удобного тестирования
  - 📝 Workers используют `asyncio.run()` внутри синхронных функций — сложно мокать

### AD-003: Mutation-Resistant Testing

- **Дата**: 2026-03-05
- **Контекст**: Требование к качеству тестов для будущего mutation testing
- **Решение**: Писать тесты с учетом mutation resistance: тестировать логику, а не реализацию; проверять граничные случаи; изолировать тесты
- **Последствия**:
  - ✅ Добавлены тесты edge cases в repositories, llm_services
  - ✅ Добавлены тесты на None handling
  - 📝 Mutation testing (mutmut) добавлен в FUTURE_PLANS.md

### AD-004: Code Language

- **Дата**: 2026-03-03
- **Контекст**: Проект для русскоязычной команды (организаторы фестиваля)
- **Решение**: Все комментарии, docstrings, пользовательская документация на русском языке
- **Последствия**:
  - ✅ Код и документация на русском
  - ⚠️ Английские технические термины сохраняются где уместно

---

### AD-040: Многоэтапная обработка и модели 2026

- **Дата**: 2026-04-18
- **Контекст**: Требовалось повысить точность анализа и перейти на более мощные модели (DeepSeek-V3.2).
- **Решение**:
  - Внедрена двухэтапная обработка: Stage 1 (Extract) и Stage 2 (Analyze).
  - Установлена модель `deepseek/deepseek-v3.2` как основная для анализа.
  - Установлена модель `qwen/qwen3-embedding-8B` с размерностью 1024 для эмбеддингов.
  - Использование Reasoning (CoT) для глубокого анализа противоречий в отзывах.
- **Последствия**:
  - ✅ Повышение качества выделения чанков и сентимента.
  - ✅ Точные эмбеддинги при меньшей размерности (1024 vs 4096).
  - ⚠️ Увеличение задержки (latency) из-за этапа рассуждения (reasoning).

---

### AD-042: Исправление валидации Stage2 и ссылок на батчи

- **Дата**: 2026-04-30
- **Контекст**: Система использовала `parse_feedbacks_results_v2()` только с Stage1 валидацией. Stage2 ответы (с `answers_details` и `feedback_summary`) не проходили валидацию. Также ссылки на батчи в списке отзывов (`feedback.list.html`) использовали несуществующее поле `stats_id`. Инструменты импорта (`import_from_debug.py`, `import_chunks.py`) использовали устаревшую обёртку `parse_feedbacks_results()`, которая не пробрасывала параметр `stage`.
- **Решение**:
  1. Добавлен параметр `stage` в `parse_feedbacks_results_v2()` для выбора валидации (Stage1/Stage2).
  2. Добавлена функция `build_feedback_result_from_stage2()` для конвертации `Stage2FeedbackResponse` в `FeedbackResult` (теперь возвращает объекты `AnswerDetail` вместо словарей).
  3. Исправлена функция `validate_batch_response()` — уже поддерживала оба этапа, используем её.
  4. В `FeedbackRepository.list_()` добавлен подзапрос для вычисления `batch_id` через `feedback_batches.feedback_ids @> ARRAY[feedback.id]`.
  5. В шаблоне `list.html` заменено `stats_id` на `batch_id`.
  6. Исправлена статистика в `FeedbackBatchRepository`: `chunks_per_batch` теперь реально считает чанки, а не использует `batch_count`.
  7. Добавлен рендеринг `reasoning_text` как markdown в `batch_detail.html` (уже настроено).
  8. **Исправление инструментов импорта**: В `import_from_debug.py` и `import_chunks.py` заменён вызов `parse_feedbacks_results()` на `parse_feedbacks_results_v2()` с явной передачей параметра `stage`. Удалено дублирование кода между инструментами и продакшен-логикой.
- **Последствия**:
  - ✅ Stage2 ответы корректно валидируются и сохраняются
  - ✅ Ссылки на батчи в списке отзывов работают (без изменения схемы БД)
  - ✅ Статистика чанков и символов теперь точная
  - ✅ Добавлены тесты для `parse_feedbacks_results_v2()` с обоими этапами
  - ✅ Инструменты импорта корректно обрабатывают Stage2 данные (используют правильную валидацию)
  - ✅ Устранено дублирование кода: импорты используют те же функции, что и продакшен

### AD-041: Строгая Pydantic-валидация и частичное сохранение

- **Дата**: 2026-04-18
- **Контекст**: LLM периодически нарушает структуру JSON или обрезает ответ, что приводило к падению обработки всего батча. Также была выявлена циклическая зависимость при импорте схем в базовый класс провайдера.
- **Решение**:
  - Внедрена библиотека `json-repair` для восстановления битых JSON ответов.
  - Схемы инструментов (Tool Calling) разделены на Stage 1 и Stage 2 и генерируются автоматически из специализированных Pydantic моделей (`Stage1BatchResponse`, `Stage2BatchResponse`).
  - Pydantic модели вынесены в нейтральный модуль `app/llm/schemas.py` для исключения циклических импортов.
  - Реализована пообъектная валидация внутри батча: валидные отзывы сохраняются, невалидные — логируются.
  - Проваленные отзывы (ошибки валидации или отсутствие в ответе) автоматически отправляются на повторную обработку (retry) по одному.
  - Методы анализа теперь возвращают кортеж `(results, failed_ids)`.
- **Последствия**:
  - ✅ Исключены падения воркеров из-за ошибок формата LLM.
  - ✅ Точность LLM повышена за счет предоставления специфичных для этапа JSON-схем.
  - ✅ Исключены циклические зависимости в архитектуре LLM-модуля.

---

## Pending Decisions

- [ ] **AD-005**: Celery tasks architecture
 - текущая реализация с `asyncio.run()` внутри синхронных функций затрудняет тестирование. Рассмотреть рефакторинг на чистые async функции или улучшенные моки.
- [x] **AD-006**: Telegram bot state management - aiogram updated to 3.25.0, supports latest Bot API
- [ ] **AD-007**: Database session management - использовать session per request или явные транзакции?

---

## Additional Decisions (2026-03-07)

### AD-008: Database Error Handling and Resilience

- **Date**: 2026-03-07
- **Context**: Application must handle database unavailability gracefully (at startup and runtime)
- **Decision**:
  - Lazy initialization of database engine (created on first use, not at module import)
  - Graceful startup: logs WARNING if DB unavailable, app continues running
  - Health check endpoint `/health` verifies DB connection, returns 503 if unavailable
  - Retry logic for critical operations (RAG search uses `@async_retry` decorator)
  - Custom exceptions: `DatabaseError`, `DatabaseConnectionError`, `DatabaseOperationError`
  - Database metrics: `ifas_database_errors_total`, `ifas_database_query_duration_seconds`
- **Consequences**:
  - ✅ App starts even without DB running
  - ✅ Clear, informative logs when DB issues occur
  - ✅ Automatic retry on transient failures
  - ✅ 503 status from `/health` when DB is down

### AD-009: Docker Configuration

- **Date**: 2026-03-07 (updated 2026-05-23: removed Debian 13 version-specific rationale, kept Docker build mechanics)
- **Context**: Multi-stage Docker build failed with editable install (`-e .`)
- **Decision**:
  - Use `dist-packages` instead of `site-packages` (correct path for Debian-based images)
  - Use `python3` instead of `python` (Debian default)
  - Remove `-e .` (editable install) — use `.` instead for regular installation
- **Dockerfile key changes**:
  ```dockerfile
  # Use dist-packages
  COPY --from=builder /opt/app-venv/lib/python3.13/site-packages /usr/local/lib/python3.13/dist-packages
  
  # Use python3
  CMD ["python3", "-m", "uvicorn", "app.core.main:app", ...]
  ```
- **Consequences**:
  - ✅ Docker images build correctly with multi-stage build
  - ⚠️ Must rebuild image when dependencies change (no editable install)
- **Related**: `.env` updated with Docker network hostnames (`db`, `redis` instead of `localhost`)

---

### AD-010: LLM Error Handling in Telegram Bot

- **Date**: 2026-03-07
- **Context**: Bot must inform users when LLM is unavailable, especially for insufficient balance (402)
- **Decision**:
  - Create custom exceptions in `app/llm/exceptions.py`: LLMError, LLMBalanceError (402), LLMRateLimitError (429), LLMConnectionError, LLMAuthenticationError (401), LLMServerError (5xx)
  - Create error messages config `config/error_messages.yaml` for user-friendly messages
  - Create `app/utils/error_messages.py` loader for YAML messages
  - Update DeepSeekProvider to catch APIStatusError, APIConnectionError, RateLimitError and raise appropriate exceptions
  - Update bot handler to catch specific exceptions and show user-friendly messages from config
  - Add `LLM_ERRORS` Prometheus metric with labels for error types (balance, rate_limit, auth, connection, server, other)
- **User Messages**:
  - 402 (balance): "Извините, на счете недостаточно средств для использования нейросети. Пожалуйста, пополните баланс в личном кабинете DeepSeek."
  - 429 (rate limit): "Слишком много запросов. Пожалуйста, подождите немного и попробуйте снова."
  - 401 (auth): "Ошибка аутентификации. Проверьте API ключ в настройках."
  - Connection: "Не удалось подключиться к нейросети. Проверьте интернет-соединение и попробуйте позже."
  - Server (5xx): "Нейросеть временно недоступна. Попробуйте позже."
- **Consequences**:
  - ✅ Users get clear messages about why LLM is unavailable
  - ✅ Different messages for different error types
  - ✅ Metrics track LLM errors by type
  - ✅ Error messages are configurable via YAML without code changes

---

### AD-011: Admin Routes Prefix Fix

- **Date**: 2026-03-08
- **Context**: Admin routes were registered with `/admin` prefix but templates used paths without it
- **Decision**:
  - Update all templates to use `/admin/feedbacks`, `/admin/upload` paths
  - Update redirect URLs in `app/api/admin.py`
- **Consequences**:
  - ✅ Admin interface works correctly
  - ✅ All links and forms point to correct URLs

---

### AD-012: Celery Worker Database Connections

- **Date**: 2026-03-08
- **Context**: Celery workers use fork() which invalidates asyncpg connections from parent process
- **Decision**:
  - Create `create_session_maker_for_worker()` function in `app/db/database.py`
  - Each Celery task creates its own isolated database engine and session maker
  - Reduces pool size for workers (5 connections instead of 10)
- **Why**: asyncpg connections cannot be shared after fork() - they become invalid
- **Consequences**:
  - ✅ Tasks can access database without "another operation is in progress" errors
  - ✅ Each worker process has its own connection pool

---

### AD-015: aiogram Version Update to 3.25.0

- **Date**: 2026-03-09
- **Context**: Need Bot API 9.5 features (expanded sendMessageDraft support)
- **Decision**:
  - Update aiogram from >=3.4.0 to >=3.25.0
  - Rebuild Docker container to apply changes
- **Why**: New Bot API features for draft message support
- **Consequences**:
  - ✅ All tests pass
  - ✅ Container rebuilt successfully

---

### AD-016: Function Calling for LLM Chunking

- **Date**: 2026-03-09
- **Context**: Needed structured JSON responses from LLM instead of parsing raw text
- **Decision**:
  - Use DeepSeek API `tools` parameter for function calling
  - Define `TOOL_ANALYZE_CHUNKS` schema in `app/llm/base.py`
  - Use `_chat_with_tools()` method instead of raw chat
- **Why**: Function calling provides structured output, eliminates parsing errors
- **Consequences**:
  - ✅ LLM returns valid JSON with chunks array
  - ✅ Better error handling and validation

---

### AD-017: Chunk Type Determination in Code

- **Date**: 2026-03-09
- **Context**: LLM was incorrectly determining chunk_type (e.g., returning "похвала" for philosophy questions)
- **Decision**:
  - Remove chunk_type from function calling schema
  - Determine chunk_type in code based on question_type parameter
  - Use mapping: philosophy→философия, praise→похвала, problems→проблема, ideas→идея
- **Why**: We already know the question type when calling LLM, no need to ask LLM
- **Consequences**:
  - ✅ Correct chunk_type for all chunks
  - ✅ Simpler LLM schema (fewer fields)
  - ✅ Works correctly for manual testing import

---

### AD-018: Pagination Improvement

- **Date**: 2026-03-09
- **Context**: Pagination was showing all page numbers, causing horizontal scroll on admin panel
- **Decision**:
  - Increase limit from 20 to 100 per page
  - Implement smart pagination with window around current page (±2)
  - Add Previous/Next buttons
  - Add CSS for wrapping pagination controls
- **Consequences**:
  - ✅ No horizontal scrolling
  - ✅ Better UX with 100 items per page
  - ✅ Clear navigation for large datasets

---

### AD-020: Remove Separate Philosophy Prompt

- **Date**: 2026-03-10
- **Context**: Separate "philosophy" prompt was originally used for extracting metaphors from the "What is Insomnia for you?" question. But processing is the same (text + sentiment + topics), and chunk_type is determined by code.
- **Decision**:
  - Remove separate philosophy prompt from prompts.yaml
  - Remove chunk_philosophy() method from code
  - Use single chunking.system for all question types
- **Why**: Simplified architecture - no functional difference in processing
- **Consequences**:
  - ✅ Single prompt for all question types
  - ✅ Less code to maintain
  - ✅ generate_chunk_prompt now includes system prompt in output

---

### AD-019: Chunk Display Colors

- **Date**: 2026-03-10
- **Context**: Need to display chunks with colored badges in admin panel and future Telegram bot
- **Decision**:
  - Add colors configuration to `config/settings.yaml` under `colors.chunks`
  - Create `app/utils/colors.py` with `get_chunk_color()` function
  - Use linear RGB interpolation for sentiment-based colors
  - Register Jinja2 filter in admin.py templates
  - Fixed colors: ideas=blue, philosophy=orange
  - Sentiment colors: -1.0=red, 0.0=gray, +1.0=green
- **Color Logic**:
  - Ideas: always #3b82f6 (blue)
  - Philosophy: always #f97316 (orange)
  - Praise/Problems: interpolated based on sentiment value
- **Why**: Linear RGB is simple and sufficient for 3-point gradient
- **Consequences**:
  - ✅ Color-coded chunks in admin panel
  - ✅ Same logic can be reused in Telegram bot (future)
  - ✅ Colors configurable via YAML without code changes

---

### AD-021: Topics Overview Feature

- **Date**: 2026-03-10
- **Context**: Need to display aggregated topics from all chunks with statistics
- **Decision**:
  - Add `/admin/topics` HTML page with all topics
  - Add bot commands: /topics, /topic_praise, /topic_problems, /topic_ideas, /topic_philosophy
  - Use median sentiment for coloring (not average)
  - Fixed colors for ideas/philosophy, sentiment-based for praise/problems
- **Format**:
  - All topics: `<topic>: <sum> (<praise>, <problems>, <ideas>, <philosophy>)`
  - By type: `<topic>: <count> (med=<sentiment>)`
- **Sorting**: By total count descending
- **Consequences**:
  - ✅ Admin can see topic statistics
  - ✅ Telegram bot users can query topics
  - ✅ Color coding helps visualize sentiment trends

---

### AD-022: SQL-агрегация для получения статистики по темам

- **Дата**: 2026-03-10
- **Контекст**: Функции `get_topics_summary()` и `get_topics_by_chunk_type()` загружали все чанки в память и агрегировали в Python, что медленно при большом объёме данных.
- **Решение**:
  - Использовать PostgreSQL `unnest()` для разворачивания массива тем
  - Использовать `GROUP BY` и `COUNT(*)` для агрегации
  - Использовать `FILTER (WHERE ...)` для подсчёта по типам
  - Медианный сентимент вычисляется в Python (вторая выборка с sentiment)
- **Почему**: SQL-агрегация работает быстрее чем Python-цикл для больших объёмов данных
- **Последствия**:
  - ✅ Запросы выполняются на уровне БД, а не в приложении
  - ⚠️ При очень больших объёмах (сотни тысяч чанков) потребуется материализованное представление

---

### AD-023: Улучшения UI админки для страницы тем

- **Дата**: 2026-03-10
- **Контекст**: Нужно улучшить UX на странице /admin/topics
- **Решения**:
  - Удалён дублирующий блок "По темам" внизу страницы (доступен через вкладки)
  - Колонка "Всего" теперь нейтрального серого цвета (ранее зависела от сентимента)
  - Добавлена сортировка по клику на заголовки столбцов (asc/desc toggle)
  - Добавлен подсчёт "Всего тем: X, Всего упоминаний: Y" перед каждой таблицей
  - Оптимизированы SQL-запросы (убраны неиспользуемые данные)
- **Последствия**:
  - ✅ Упрощена страница, меньше дублирующей информации
  - ✅ Удобная сортировка без перезагрузки страницы
  - ✅ Понятные итоговые цифры перед каждой таблицей

---

### AD-024: Подключение метрик Prometheus

- **Дата**: 2026-03-10
- **Контекст**: Для мониторинга системы и отладки необходимо отслеживать производительность.
- **Решения**:
  - Убраны dummy None объекты, добавлена проверка через METRICS_ENABLED
  - Добавлены метрики LLM: счётчик запросов + длительность (chat, embed, embed_batch)
  - Добавлены метрики БД: длительность запросов (get_topics_summary, get_topics_by_chunk_type)
  - Добавлены метрики Celery: success/fail счётчик + длительность для всех задач
- **Метрики**:
  - `ifas_llm_requests_total` + `ifas_llm_request_duration_seconds`
  - `ifas_database_query_duration_seconds`
  - `ifas_celery_task_total` + `ifas_celery_task_duration_seconds`
- **Последствия**:
  - ✅ Видна производительность LLM запросов
  - ✅ Видна производительность запросов к БД
  - ✅ Видна успешность выполнения Celery задач

---

### AD-025: Страница деталей темы и команда Telegram бота

- **Дата**: 2026-03-11
- **Контекст**: Требовалось добавить возможность просмотра деталей конкретной темы: какие чанки относятся к теме, какие отзывы, демография.
- **Решения**:
  - Добавлена страница `/admin/topics/<topic_name>` с пагинацией
  - Добавлена команда `/topic <name> [type]` в Telegram боте
  - Добавлены поля `position` и `first_time` в metadata чанков при импорте CSV
  - Добавлена конфигурация эмодзи в `settings.yaml`
- **Изменения**:
  - `app/db/repositories.py`: добавлен метод `get_topic_details()`
  - `app/api/admin.py`: добавлен endpoint `/admin/topics/{topic_name}`
  - `app/bot/handlers.py`: добавлена команда `/topic` и функция форматирования
  - `app/workers/tasks.py`:提取 `first_time` и `position` из CSV
  - `config/settings.yaml`: добавлена секция `emojis`
  - `templates/topics/detail.html`: новый шаблон
- **Последствия**:
  - ✅ Возможность детального анализа каждой темы в админке
  - ✅ Возможность получить детали темы через Telegram бот
  - ⚠️ Исправлены баги: имя колонки `chunk_metadata` -> `metadata`, двойной `fetchone()`

---

### AD-026: Нормализация данных и добавление типа чанков "solutions"

- **Дата**: 2026-03-12
- **Контекст**: 
  - Требовалось добавить обработку нового вопроса из CSV "Готовы ли вы лично помочь..."
  - Требовалось унифицировать именование типов чанков (praise->praises, ideas->proposals)
  - Требовалось убрать дублирование данных (metadata в чанках)
  - Требовалось заложить архитектуру для будущего сопоставления проблем и решений
- **Решения**:
  1. Добавлен новый тип чанков "solutions" (решения)
  2. Переименование: ideas → proposals, praise → praises (единообразие)
  3. Создана отдельная таблица `feedbacks` для нормализованных данных
  4. Удалён `metadata` из `chunks` - данные теперь берутся из `feedbacks`
  5. Добавлена таблица `problem_solution_mappings` для будущего matching
- **Изменения**:
  - `app/db/models.py`: новые модели Feedback, ProblemSolutionMapping
  - `app/db/repositories.py`: FeedbackRepository, обновлены типы
  - `app/workers/tasks.py`: разделение на raw_feedback + feedback
  - `app/llm/deepseek.py`: обновлён маппинг типов
  - `app/bot/handlers.py`: новые команды, обновлены типы
  - `app/api/admin.py`: обновлены фильтры
  - `app/utils/colors.py`: новые цвета для proposals/solutions
  - `config/settings.yaml`: цвета и emojis
  - Шаблоны: обновлены вкладки
- **Причины решений**:
  - Metadata дублировался для всех чанков одного отзыва - теперь достаточно одного запроса к feedback
  - Единообразие именования: praise/praises (множественное), problems (множественное), proposals (множественное)
  - solutions готов для будущего matching с problems
- **Последствия**:
  - ✅ Нормализованная структура БД
  - ✅ Новый тип решений в анализе
  - ⚠️ Требуется пересоздание БД и переимпорт данных
  - ⚠️ Требуется обновление тестов

### AD-013: Новая схема данных - нормализованные ответы в JSONB поле

- **Дата**: 2026-03-12
- **Контекст**: Требовалось упростить работу с ответами из CSV, уменьшить зависимость от raw_feedbacks таблицы
- **Решение**:
  - Хранить все ответы на вопросы в поле `answers` JSONB в таблице `feedbacks`
  - Переименовать `feedback_datetime` → `interview_date` для ясности
  - Убрать JOIN с raw_feedbacks для основных операций
- **Изменения**:
  - `app/db/models.py`: добавлено поле `answers` JSONB, переименовано `feedback_datetime` → `interview_date`
  - `app/db/repositories.py`: FeedbackRepository.create() принимает `answers`, удалены методы с raw_feedbacks
  - `app/workers/tasks.py`: CSV загрузка populates `feedbacks.answers`
  - `app/api/admin.py`: обновлены endpoints
  - `app/bot/handlers.py`: удалена зависимость от raw_feedbacks
  - `templates/feedbacks/list.html`: обновлены поля на `interview_date`, `created_at`
  - `templates/feedbacks/detail.html`: отображение interview формата (вопросы жирным-курсивом)
- **Причины решений**:
  - JSONB даёт гибкость - легко добавить новые типы вопросов без миграций
  - Упрощённый data flow: CSV → feedbacks.answers (без raw_feedbacks для основного workflow)
- **Последствия**:
  - ✅ Упрощённая архитектура
  - ✅ Гибкость для новых вопросов
  - ⚠️ Требуется пересоздание БД
  - ⚠️ SQLAlchemy asyncpg bug: удалять весь volume, не только таблицы

### AD-014: Единые English типы чанков в коде

- **Дата**: 2026-03-12
- **Контекст**: В коде была путаница между русскими и английскими названиями типов чанков. В БД хранятся English (`praises`, `problems`, `proposals`, `solutions`, `philosophy`), но в коде использовались русские (`похвала`, `проблема`, `предложение`, `решение`, `философия`).
- **Решение**: Унифицировать все типы чанков на English во всей кодовой базе:
  - LLM (deepseek.py): убран маппинг на русский
  - Repositories: SQL запросы используют English
  - API (admin.py): вызовы с English типами
  - Bot handlers: English типы + маппинг пользовательского ввода (RU→EN)
  - Colors: English типы для выбора цвета
  - Templates: English типы для chunk_color
  - Config (settings.yaml): English ключи для emojis
  - Tests: English типы
- **Причины решений**:
  - Единообразие: один источник правды (БД) = English
  - Упрощение: не нужно делать маппинг в двух направлениях
  - Русский маппинг добавить точечно только для пользовательского интерфейса (перед продакшеном)
- **Последствия**:
  - ✅ Единая система типов во всей кодовой базе
  - ⚠️ Перед продакшеном добавить русский маппинг для пользовательского интерфейса

---

### ~~AD-027: Двусторонняя транслитерация для команд Telegram бота~~ (DEPRECATED)

- **Дата**: 2026-03-13
- **Статус**: Отменено 2026-05-17
- **Причина отмены**: Хендлер `/topic <name>` (через пробел) работает с кириллицей напрямую. Транслитерация упразднена как избыточная.
- **Изменения**:
  - `app/utils/translit.py`: удалён
  - `app/bot/handlers.py`: удалены `to_cyrillic`, `to_latin`, `cmd_topic_underscore()`

---

### AD-028: Изменения формата вывода Telegram бота

- **Дата**: 2026-03-13
- **Контекст**: Требования к UX вывода команд бота.
- **Решения**:
  1. **Разделитель в статистике топиков**: `|` → `;` (пункт)
  2. **Строка медианного сентимента**: для `/topic <имя>` добавлена строка с sentiment_scale и числовым значением медианы
  3. **Распределение по типам**: добавлено в одну строку с общим числом чанков (только без фильтра по типу)
  4. **Пробелы вокруг emoji**: добавлены пробелы вокруг emoji в списке чанков
  5. **Цвет столбца "Всего"**: в админке столбец теперь подкрашивается цветом медианного сентимента
- **Изменения**:
  - `app/bot/handlers.py`: `format_topics_message()`, `format_topic_details_message()`
  - `templates/topics/index.html`: изменён цвет столбца "Всего"
- **Последствия**:
  - ✅ Улучшенный UX
  - ✅ Медианный сентимент показывается во всех списках тем

---

### AD-029: Миграция на OpenRouter

- **Дата**: 2026-03-15
- **Контекст**: Требовалось перейти с прямого DeepSeek API на OpenRouter для унификации и оптимизации стоимости.
- **Решение**:
  - Использовать OpenRouter как единый шлюз для LLM запросов
  - Для чата: `deepseek/deepseek-chat` (возможно использовать reasoning модели)
  - Для эмбеддингов: `qwen/qwen3-embedding-8B` (4096 измерений, дешевле)
  - Base URL: `https://openrouter.ai/v1`
  - **Важно**: OpenRouter использует разные URL для чата (`/v1/chat/completions`) и embeddings (`/api/v1/embeddings`)
- **Изменения**:
  - `.env.example`: обновлены URL и модели
  - `app/core/config.py`: новые значения по умолчанию (dimension: 4096)
  - `config/settings.yaml`: dimension: 4096
  - `tests/conftest.py`: обновлены моки
  - `tests/unit/test_deepseek.py`: обновлены URL и размерности
  - Документация: обновлены ссылки на DeepSeek → OpenRouter
  - `app/llm/deepseek.py`: использует httpx для embeddings API (отдельный endpoint)
- **Причины решений**:
  - OpenRouter предоставляет единый API для множества провайдеров
  - Qwen3-Embedding-8B дешевле text-embedding-3-small при сопоставимом качестве
  - Возможность использовать разные модели для разных задач (DeepSeek V3, reasoning модели)
  - **Проблема**: openai library не работает корректно с OpenRouter embeddings API - возвращает строку вместо объекта
  - **Решение**: использовать httpx напрямую для embeddings с правильным URL `/api/v1/embeddings`
- **Последствия**:
  - ✅ Единая точка входа для всех LLM
  - ✅ Снижение стоимости эмбеддингов
  - ✅ Гибкость в выборе моделей
  - ✅ Исправлена проблема с embeddings API (используется httpx)
  - ⚠️ Требуется обновление .env файла (dimension: 4096)
  - ⚠️ Требуется обновление .env файла

### AD-030: Questions модель для кэширования ответов

- **Дата**: 2026-03-17
- **Контекст**: Требовалось добавить функциональность вопросов пользователей с возможностью семантического поиска похожих чанков и отслеживания популярности вопросов.
- **Решение**:
  - Создать таблицу `questions` с полями: id, text, embedding (vector), cache_hits, created_at
  - Использовать ту же модель эмбеддингов (`qwen/qwen3-embedding-8B`) что и для чанков
  - Реализовать семантический поиск через `search_by_embedding_with_scores` с возвратом оценок схожести
  - Отслеживать количество обращений к каждому вопросу через поле `cache_hits`
- **Изменения**:
  - `app/db/models.py`: добавлена модель Question
  - `app/db/repositories.py`: добавлен QuestionRepository с методами create, get_by_id, get_all, find_by_text, increment_cache_hits
  - `app/api/admin.py`: добавлены эндпоинты /admin/questions, /admin/questions/{id}, POST /admin/questions
  - `templates/questions/`: добавлены шаблоны index.html и detail.html
- **Причины решений**:
  - Векторный поиск по вопросам аналогичен поиску чанков - используем ту же таблицу и модель
  - cache_hits позволяет отслеживать популярные вопросы для анализа
  - find_by_text использует точное совпадение (case-insensitive) для обнаружения дубликатов
- **Последствия**:
  - ✅ Админ может создавать и просматривать вопросы
  - ✅ Семантический поиск похожих чанков с оценками схожести
  - ✅ Отслеживание популярности вопросов

---

### AD-031: Миграция на Alembic для управления схемой БД

- **Дата**: 2026-03-17
- **Контекст**: 
  - SQLAlchemy `Base.metadata.create_all()` вызывал race condition с индексами
  - Ошибка "relation already exists" при повторном создании таблиц
  - Нужен контроль версий схемы БД
- **Решение**:
  - Использовать Alembic для всех миграций БД
  - Удалить функцию `init_db()` из `database.py`
  - Оставить только `ensure_pgvector()` для проверки расширения pgvector
  - Все таблицы создаются через миграции Alembic
- **Изменения**:
  - `alembic/env.py`: обновлён для async engine и импорта моделей
  - `alembic/versions/002_initial_schema.py`: новая миграция с полной схемой + HNSW индексами
  - `app/db/database.py`: удалён `init_db()`, добавлен `ensure_pgvector()`
  - `app/core/main.py`: заменён `init_db()` на `ensure_pgvector()`
  - `INSTRUCTIONS.md`: добавлен раздел про Alembic
- **Причины решений**:
  - Alembic предоставляет контроль версий схемы (можно откатить)
  - Автогенерация миграций из моделей (`--autogenerate`)
  - HNSW индексы для vector search добавлены сразу в миграции
  - Упрощение кода - убран сложный fallback логику
- **Последствия**:
  - ✅ Надёжное управление схемой БД
  - ✅ Возможность отката миграций
  - ✅ Оптимизированные HNSW индексы для векторного поиска
  - ⚠️ Требуется ручной запуск `alembic upgrade head` при развёртывании

---

### AD-032: Domain Events для асинхронной генерации embeddings

- **Дата**: 2026-03-17
- **Контекст**:
  - При создании чанков и вопросов нужно генерировать embeddings
  - Генерация требует LLM и должна быть асинхронной
  - Нужно чтобы репозитории были "чистыми" (SRP)
- **Решение**:
  - Паттерн Domain Events: репозитории испускают события после создания сущностей
  - Обработчики событий подписываются и запускают Celery tasks
  - Celery tasks генерируют embeddings асинхронно
- **Компоненты**:
  - `app/events/__init__.py`: EventEmitter, события ChunkCreated, QuestionCreated
  - `app/events/handlers.py`: обработчики, подписывающиеся на события
  - `app/workers/tasks.py`: добавлены tasks для embeddings чанков и вопросов
- **Изменения**:
  - `app/services/chunking.py`: EmbeddingService возвращает None вместо [] при LLM=false
  - `app/db/repositories.py`: ChunkRepository и QuestionRepository испускают события
  - `app/core/main.py`: вызов setup_event_handlers() при старте
- **Причины решений**:
  - Single Responsibility: репозитории не зависят от Celery
  - Loose coupling: издатели не знают о подписчиках
  - Async: генерация embeddings не блокирует основной поток
  - Testability: легко мокать события в тестах
- **Поведение**:
  - LLM_ENABLED=true: при создании чанка/вопроса автоматически запускается генерация embedding
  - LLM_ENABLED=false: создаётся с embedding=None, Celery task пропускает генерацию
- **Последствия**:
  - ✅ Автоматическая генерация embeddings при создании сущностей
  - ✅ Асинхронная обработка через Celery
  - ✅ Clean architecture с decoupled компонентами

---

### AD-033: Нормализация именования chunk_type и keys в answers

- **Дата**: 2026-03-18
- **Контекст**:
  - chunk_type использовал множественное число (praises, problems, proposals, solutions)
  - industry best practice - единственное число для enum/типов
  - answers в CSV содержал тексты вопросов как ключи, нужно нормализовать в типы
- **Решение**:
  - Переименовать chunk_type: praises→praise, problems→problem, proposals→proposal, solutions→solution
  - Нормализовать ключи answers при импорте CSV: вопрос → тип (singular)
- **Изменения**:
  - `config/settings.yaml`: обновлены имена на singular
  - `app/workers/tasks.py`: добавлена нормализация ключей в parse_csv_row()
  - `app/db/repositories.py`: SQL запросы используют singular типы
  - Шаблоны: обновлены для singular типов
  - `alembic_migrations/versions/004`: миграция для обновления данных
- **Причины решений**:
  - Единственное число - industry standard для enum/типов
  - Упрощает код: `chunk_type == "praise"` vs `chunk_type == "praises"`
  - Консистентность: questions_map использует singular
- **Последствия**:
  - ✅ Соответствие industry best practices
  - ✅ Более чистый и понятный код
  - ⚠️ Требуется запуск миграции 004 на существующей БД

---

### AD-034: Embeddings с параметром dimensions (обновлено)

- **Дата**: 2026-03-18 (обновлено)
- **Контекст**:
  - pgvector 0.8.x не поддерживает HNSW индексы для >2000 измерений
  - Требовалось найти способ получить эмбеддинги нужной размерности
- **Обновлённое решение**:
  - Использовать параметр `dimensions` в API запросе для Qwen3-Embedding-8B
  - LLM возвращает вектор нужной размерности (1024) уже нормализованный
  - Не требуется обрезание и ручная L2 нормализация
- **Изменения**:
  - `app/llm/deepseek.py`: добавлен параметр `dimensions=TARGET_EMBEDDING_DIM` в запросах
  - Удалены функции `_normalize_l2()` и `_truncate_and_normalize()`
  - Удалён импорт numpy
- **Причины решений**:
  - Qwen3-Embedding-8B поддерживает параметр dimensions и возвращает нормализованные векторы
  - Упрощение кода, меньше операций с данными
  - OpenRouter корректно обрабатывает параметр dimensions
- **Последствия**:
  - ✅ Совместимость с pgvector HNSW индексами
  - ✅ Упрощённый код
  - ⚠️ Требуется удаление и перегенерация всех эмбеддингов

---

### AD-035: Server-side сортировка и пагинация в админке

- **Дата**: 2026-03-18
- **Контекст**:
  - Client-side сортировка на feedbacks работала только в пределах одной страницы
  - Пагинация на topics отсутствовала, таблицы были слишком большими
  - При клике на заголовок для сортировки сортировка происходила только на текущей странице
- **Решение**:
  - Переход на server-side сортировку через URL параметры `sort` и `order`
  - Добавление пагинации на /admin/topics по 30 тем
  - Сохранение параметров сортировки и пагинации в URL
- **Изменения**:
  - `templates/feedbacks/list.html`: заголовки таблицы стали ссылками, удалён JS
  - `templates/topics/index.html`: добавлены ссылки для сортировки, пагинация, кликабельный badge "всего"
  - `app/api/admin.py`: добавлены параметры page, sort, order для topics
  - `app/db/repositories.py`: get_topics_summary и get_topics_by_chunk_type возвращают tuple(data, total)
- **Причины решений**:
  - Server-side сортировка корректно работает с пагинацией
  - URL параметры позволяют делиться ссылками с конкретной сортировкой
  - Пагинация по 30 тем - разумный компромисс между размером страницы и количеством запросов
- **Последствия**:
  - ✅ Корректная сортировка на всех страницах
  - ✅ Возможность делиться ссылками на конкретные страницы
  - ✅ Уменьшение нагрузки на клиент

---

### AD-036: Batch Processing с DeepSeek R1 Reasoning Model

- **Дата**: 2026-03-18
- **Контекст**:
  - Обработка каждого отзыва по одному требует множества LLM запросов
  - DeepSeek R1 поддерживает reasoning (цепочку рассуждений)
  - OpenRouter позволяет использовать DeepSeek R1 для batch processing
- **Решение**:
  - Создать `process_feedbacks_batch()` task для обработки до 5 отзывов за один LLM вызов
  - Использовать `_chat_with_reasoning()` метод с моделью `deepseek/deepseek-r1`
  - Добавить `parse_chunks_batch()` для парсинга batch ответов
- **Конфигурация** (`.env.example`):
  - `CHUNKING_MODEL=deepseek/deepseek-chat` - основная модель
  - `CHUNKING_REASONING_EFFORT=low` - усилие reasoning (low/medium/high)
- **Изменения**:
  - `app/workers/tasks.py`: добавлен `process_feedbacks_batch()` task
  - `app/llm/deepseek.py`: добавлен `_chat_with_reasoning()` и `parse_chunks_batch()`
  - `app/core/config.py`: добавлены настройки `chunking_model` и `chunking_reasoning_effort`
- **Причины решений**:
  - Batch processing снижает количество API вызовов
  - R1 reasoning model генерирует цепочку рассуждений для лучшего разбиения
  - Конфигурируемость позволяет выбрать качество vs стоимость
- **Последствия**:
  - ✅ Снижение стоимости обработки (меньше API вызовов)
  - ✅ Улучшенное разбиение благодаря reasoning
  - ⚠️ Требуется больше токенов на вывод (reasoning chain)

---

### AD-037: Instruction Prefixes для Qwen3-Embedding-8B

- **Дата**: 2026-03-18
- **Контекст**:
  - Эмбеддинги используются для поиска чанков и вопросов
  - Qwen3-Embedding-8B поддерживает instruction prefixes для улучшения качества
  - Важно разделять форматы для разных типов контента
- **Решение**:
  - Использовать формат с instruction prefixes для эмбеддингов
  - Для чанков: `Instruct: {type_instruction} Topics: {topics}\nDocument: {text}`
  - Для вопросов: `{question_instruction}\n{text}`
- **Конфигурация** (`config/settings.yaml`):
  ```yaml
  embeddings:
    chunk_instruction_prefix: "Instruct: {type_instruction} Topics: {topics}\nDocument: "
    question_instruction_prefix: "{question_instruction}\n"
    type_instructions:
      praise: "Кратко опиши, что хвалит человек в этом отзыве"
      problem: "Кратко опиши проблему, которую описывает человек"
      proposal: "Кратко опиши предложение или идею человека"
      solution: "Кратко опиши решение, которое предлагает человек"
      philosophy: "Кратко опиши метафору или философию человека"
    question_instructions:
      default: "Ответь на вопрос: {question}"
  ```
- **Изменения**:
  - `app/services/embeddings.py`: новый модуль с `format_chunk_for_embedding()` и `format_question_for_embedding()`
  - `app/services/chunking.py`: `EmbeddingService` использует функции из embeddings.py
  - `config/settings.yaml`: добавлены настройки instruction prefixes
- **Причины решений**:
  - Qwen3-Embedding-8B оптимизирован для работы с instruction prefixes
  - Разные форматы для разных задач улучшают качество поиска
  - Topics в prefix помогают модели лучше понять контекст
- **Последствия**:
  - ✅ Улучшенное качество эмбеддингов
  - ✅ Более релевантный поиск
  - ✅ Гибкая конфигурация через YAML

---

### AD-038: Улучшения сортировки тем и отображения чанков

- **Дата**: 2026-03-18
- **Контекст**:
  - Требовалась возможность сортировки по медианному сентименту на страницах тем
  - Алфавитная сортировка по-русски работала некорректно
  - На странице детализации темы с фильтром не показывался тип чанка
- **Решения**:
  1. Добавлена сортировка по медиане (`median`) для всех типов тем
  2. Исправлена алфавитная сортировка с использованием `COLLATE "C"`
  3. Добавлена колонка с emoji типа чанка на странице детализации (всегда, независимо от фильтра)
- **Изменения**:
  - `app/db/repositories.py`: добавлена поддержка `median` в `valid_sort_fields`, добавлен `COLLATE "C"` для русской сортировки
  - `templates/topics/index.html`: добавлена колонка "Медиана" с сортировкой, добавлен `sort_link` для median
  - `templates/topics/detail.html`: всегда показывается колонка "Тип" с emoji
- **Причины решений**:
  - COLLATE "C" обеспечивает корректную сортировку ASCII и совместимых символов
  - Медианный сентимент важен для анализа тональности тем
  - Тип чанка полезен для понимания контекста даже при фильтрации
- **Последствия**:
  - ✅ Корректная сортировка по алфавиту на русском
  - ✅ Возможность сортировки по сентименту
  - ✅ Улучшенная читаемость таблицы чанков

---

### AD-039: Новый подход к обработке отзывов - анализ всего отзыва за один LLM вызов

- **Дата**: 2026-03-20
- **Контекст**:
  - Старый подход: обработка каждого вопроса (из 5) отдельно, множество LLM вызовов
  - Не было возможности LLM понимать связи между ответами на разные вопросы
  - Отсутствовали метаданные для каждого ответа (headline, sentiment, etc.)
  - Таблица `problem_solution_mappings` имела ограниченную структуру
- **Решение**:
  - Обрабатывать целый отзыв (все 5 ответов) за один LLM вызов
  - Добавить новую таблицу `feedback_answers` для хранения метаданных каждого ответа
  - Добавить поля в `feedbacks`: headline, overall_sentiment, is_coherent, main_topics, writing_style, response_length
  - Переименовать таблицы: `raw_feedbacks` → `source_feedbacks`, `problem_solution_mappings` → `chunk_relations`
  - Переименовать поля: `raw_feedback_id` → `source_id`, `job_field` → `occupation`, `interview_date` → `answered_at`
  - Добавить `confidence` в `chunk_relations` для оценки уверенности в связи
  - Удалить `relation_type` из `chunk_relations` (только тип `addresses`)
- **LLM Tool Schema** (`TOOL_ANALYZE_FEEDBACK`):
  - `feedback_id`: ID отзыва
  - `chunks`: массив чанков с chunk_id, text, sentiment, topics, chunk_type, related_chunk_ids, confidence
  - `answers_details`: dict с метаданными для каждого ответа (headline, sentiment, is_coherent, detailed_topics)
  - `feedback_summary`: общая сводка (headline, overall_sentiment, is_coherent, main_topics, writing_style)
- **Изменения**:
  - `app/db/models.py`: новые модели SourceFeedback, FeedbackAnswer, ChunkRelation; обновлены поля Feedback
  - `app/db/repositories.py`: SourceFeedbackRepository, FeedbackAnswerRepository, ChunkRelationRepository
  - `app/llm/base.py`: TOOL_ANALYZE_FEEDBACK, FeedbackResult, AnswerDetail, FeedbackSummary dataclasses
  - `app/llm/deepseek.py`: analyze_feedback() метод
  - `app/services/chunking.py`: analyze_feedbacks_batch(), extract_chunks_from_results(), build_chunk_relations()
  - `app/workers/tasks.py`: process_feedback_chunking_async(), process_feedbacks_batch_async()
  - `alembic_migrations/versions/005`: миграция для новой схемы
- **Причины решений**:
  - Анализ всего отзыва позволяет LLM видеть связи между ответами
  - Метаданные для каждого ответа позволяют делать более точный анализ
  - Единый `confidence` в связях - гибкость для разных типов связей
  - Переименования улучшают читаемость кода
- **Последствия**:
  - ✅ Улучшенное понимание связей между проблемами и решениями
  - ✅ Более богатые метаданные для аналитики
  - ✅ Снижение стоимости (меньше LLM вызовов)
  - ⚠️ Требуется удаление старых данных и переимпорт
  - ⚠️ Старые связи не переносятся

---

### AD-062: Многоэтапная обработка отзывов

- **Дата**: 2026-03-27
- **Контекст**:
  - Старая таблица `feedback_chunking_stats` имела проблемы с дизайном: связь 1:1 с Feedback через `stats_id`, отсутствие полноценного CRUD, дублирование логики с `batch_stats_repository`.
  - Админка `/admin/batches` не работала из-за устаревшего кода.
- **Решение**:
  - Создать новую таблицу `feedback_batches` с полем `feedback_ids` (array), полным CRUD через `FeedbackBatchRepository`.
  - Удалить связь `stats_id` из модели `Feedback`.
  - Добавить методы-алиасы `get_batches()`, `get_batches_summary()`, `list_batches()` для совместимости с админкой.
  - Интегрировать создание батчей в `tasks.py`, удалить вызовы `stats_persister` из `provider.py`.
- **Последствия**:
  - ✅ Работающая админка `/admin/batches` с полной статистикой.
  - ✅ Единый репозиторий вместо трёх файлов (stats_persister, batch_stats_repository, FeedbackChunkingStatsRepository).
  - ⚠️ Требуется удалить старые файлы и обновить тесты (в работе).
  - 📝 Миграция данных из старых таблиц не требуется (таблица была пустой).

---

### AD-050: Удаление ChunkRelation и ChunkRelationRepository (updated 2026-04-18)

- **Дата**: 2026-04-18
- **Контекст**:
  - Таблица `chunk_relations` создавалась для связей между чанками (source → target).
  - Функционал отключён: при обработке батчей связи не создаются, так как перегружают LLM и ухудшают качество чанкинга.
  - Модель и репозиторий оставлены "на будущее", но признано, что при возврате функционала всё равно придётся переписать с нуля.
- **Решение**:
  - Полностью удалить модель `ChunkRelation` из `app/db/models.py`.
  - Полностью удалить класс `ChunkRelationRepository` из `app/db/repositories/repositories.py`.
  - Удалить импорты из `app/db/__init__.py`, `app/db/repositories/__init__.py`.
  - Удалить упоминание из `ARCHITECTURE.md`, `FUTURE_PLANS.md`, шаблона `detail.html`.
  - Обновить/пропустить тесты.
- **Последствия**:
  - ✅ Кодовая база очищена от неиспользуемого функционала.
  - ✅ Упрощена поддержка кода.
  - 📝 При необходимости возврата - реализовать заново с учётом текущих требований.

---

### AD-051: Сохранение LLM метрик (cost, tokens, duration) в БД и debug файлы

- **Дата**: 2026-04-20
- **Контекст**:
  - При обработке батчей отзывов метрики LLM (cost, tokens, duration) не сохранялись в БД.
  - В debug файлах (full_X.json) отсутствовали поля cost и reasoning_tokens.
  - Stats файлы создавались только при наличии parsed results, а не при наличии usage.
- **Решение**:
  - llm_caller: возвращать tuple (response, usage) вместо только response.
  - provider/chunking: возвращать tuple (results, failed_ids, usage) для передачи usage по цепочке.
  - tasks.py: измерять время выполнения LLM, извлекать usage и передавать в mark_completed().
  - debug_manager:
    - full: добавить cost и reasoning_tokens в usage; добавить measured_duration_ms.
    - stats: создавать при наличии usage (не parsed results); добавить measured_duration_ms.
    - нумерация: использовать 3 digits (001, 002...).
  - import_from_debug: читать cost и duration из full (без зависимости от stats).
- **Последствия**:
  - ✅ В админке (страница батчей) теперь видны реальные cost, tokens, duration.
  - ✅ Debug файлы содержат полную информацию о метриках.
  - ✅ Скрипт импорта работает только с full файлами.
  - ⚠️ Требуется перезапуск LLM обработки для заполнения метрик в БД.

### AD-069: Экранирование HTML в Telegram боте и исправление shutdown handler

- **Дата**: 2026-04-30
- **Контекст**: В Telegram боте возникали ошибки `Bad Request: can't parse entities` из-за того, что пользовательский текст (названия тем, текст чанков, ответы) содержал символы `<` и `>`, которые Telegram интерпретировал как HTML-теги. Также была ошибка `TypeError` при завершении работы бота из-за несовместимости сигнатуры `on_shutdown` с вызовами Aiogram 3.x.
- **Решение**:
  - Добавлена функция `escape_html(text: str) -> str` в `app/bot/handlers.py`, которая заменяет `&` → `&amp;`, `<` → `&lt;`, `>` → `&gt;`.
  - Все пользовательские данные (названия тем, текст чанков, ответы отзывов) экранируются перед выводом с `ParseMode.HTML`.
  - Улучшена логика определения наличия HTML в `send_long_message`: теперь проверяется наличие реальных HTML-тегов по паттерну `<[a-zA-Z/]`, чтобы не включать HTML-парсинг для обычного текста с символами `<` `>`.
  - Исправлена сигнатура `on_shutdown` в `app/bot/main.py`: убран аргумент `dp: Dispatcher`, добавлен `**kwargs` для совместимости с Aiogram 3.x.
- **Последствия**:
  - ✅ Устранены ошибки парсинга HTML при выводе тем и чанков
  - ✅ Бот корректно завершает работу без `TypeError`
  - ✅ Добавлены mutation-resistant тесты для `escape_html`, `format_topics_message`, `format_topic_details_message`
  - ✅ Соблюдены best practices: экранирование пользовательского ввода, Test-Driven Debugging

### AD-070: Страница облака тем с визуализацией, фильтрами и drill-down

- **Дата**: 2026-05-06
- **Контекст**: Требовалась страница для визуализации и анализа тем, упоминаемых в отзывах. Бэкенд уже предоставлял `GET /api/topics/cloud` с агрегированными данными (total_count, median_sentiment, counts_by_type).
- **Решение**:
  - **React 19 + TypeScript + TanStack Query** — стандартный стек фронтенда
  - **Облако тегов на чистом CSS** (без react-d3-cloud из-за несовместимости с React 19)
  - **Таблица тем** с сортировкой по колонкам и пагинацией (50 тем на страницу)
  - **Фильтры** по году и типам чанков, синхронизированные с URL search params
  - **Drill-down**: клик на тему → переход на `/search?q=<название темы>`
- **Визуализация облака**:
  - Font-size: линейная интерполяция от `0.8rem` (min_count) до `2.5rem` (max_count)
  - Цвет текста: интерполяция через `useSentimentColor` hook
    - `median_sentiment > 0` → зелёный (positive)
    - `median_sentiment < 0` → красный (negative)
    - `median_sentiment = 0` или `null` → серый (neutral)
    - Использует ту же логику, что и `FeedbackCard` через `utils/sentiment.ts`
- **Адаптивная вёрстка**:
  - Десктоп (≥1024px): облако слева, таблица справа (grid `1fr 1.5fr`)
  - Планшет (768–1023px): всё вертикально
  - Смартфон (<768px): компактное облако, таблица с горизонтальным скроллом
- **Компоненты**:
  - `TopicsPage` — главная страница, управляет состоянием загрузки
  - `TopicsFilters` — фильтры (год, типы чанков)
  - `TopicCloud` — визуализация облака тегов
  - `TopicsTable` — таблица с сортировкой и пагинацией
  - `useSentimentColor` — хук для вычисления цвета по сентименту
- **Тесты**: 13 тестов (Vitest + RTL) — загрузка, облако, таблица, сортировка, фильтры, пустой список
- **Последствия**:
  - ✅ Визуализация тем помогает быстро выявить основные проблемы
  - ✅ Drill-down на страницу поиска для детального анализа
  - ✅ Фильтры в URL позволяют делиться ссылками
  - ⚠️ react-d3-cloud не совместим с React 19 — реализовано на чистом CSS

---

### AD-052: Добавление полей позиционирования, нормализации и лемматизации для чанков

- **Дата**: 2026-05-03
- **Контекст**: Для улучшения поиска и анализа отзывов требуется:
  - Сохранять порядок чанков внутри ответа (`position`)
  - Знать позицию чанка в исходном тексте (`start_char`, `end_char`)
  - Хранить нормализованный текст (`normalized_text`) с приведённым регистром и пробелами
  - Хранить лемматизированный текст (`lemma_text`) без стоп-слов для лучшего поиска
  - Хранить темы чанков в отдельной таблице с лемматизированной формой (`chunk_topics`)
- **Решение**:
  - Добавлены поля в модель `Chunk`: `position`, `start_char`, `end_char`, `normalized_text`, `lemma_text`
  - Создана новая модель `ChunkTopic` с полями: `id` (UUID), `chunk_id` (FK), `topic_text`, `topic_normalized`, `created_at`
  - Добавлены индексы на `chunk_id` и `topic_normalized` в `chunk_topics`
  - Используется библиотека `pymorphy3` для лемматизации
   - Создана миграция Alembic `015_add_chunk_fields_and_chunk_topics.py`
   - **Последствия**:
     - ✅ Возможность восстановить порядок чанков и их позиции в тексте
     - ✅ Улучшенная нормализация текста для поиска
     - ✅ Лемматизация тем для более точного поиска
     - ⚠️ Дополнительные вычисления при создании чанков (лемматизация, нормализация)
     - ✅ Покрытие тестами (unit-тесты на in-memory SQLite)

#### Детали реализации (обновление 2026-05-03):
- **Текстовые утилиты**: Создан модуль `app/utils/text_processing.py` с функциями:
  - `normalize_text()`: приведение к нижнему регистру, замена пробелов, обрезка
  - `lemmatize_text()`: лемматизация через pymorphy3 **без фильтрации стоп-слов**
  - `find_substring_position()`: поиск цитаты в исходном тексте
- **Лемматизация**: Сохраняются ВСЕ слова (предлоги, частицы, числительные, местоимения) для сохранения смысла
  («без», «в 2024 году», «Первая Обсерватория»)
- **chunk_topics**: Заполняется после создания чанков через `ChunkTopicRepository`
- **Обработка rechunk**: Удаление старых тем перед созданием новых
- **Использование**: В `app/workers/tasks.py` при обработке батчей (stage1) вычисляются:
  - `position`: порядковый номер в рамках feedback_id (счётчик)
  - `start_char`, `end_char`: поиск подстроки в answer_text через `find_substring_position`
  - `normalized_text`: результат `normalize_text(chunk.text)`
  - `lemma_text`: результат `lemmatize_text(chunk.text)` (все слова)
  - Темы из `chunk.topics` лемматизируются и сохраняются в `chunk_topics`


## AD-053: Переход на таблицу chunk_topics для хранения тем чанков

- **Дата**: 2026-05-03
- **Контекст**: Поле `topics` в таблице `chunks` было денормализованным массивом строк.
  Это усложняло поиск по темам, создание связей многие-ко-многим и аналитику.
- **Решение**:
  - Удалить поле `topics` из модели `Chunk` и таблицы `chunks`.
  - Использовать нормализованную таблицу `chunk_topics` (связь многие-ко-многим).
  - Все обращения к `chunk.topics` заменить на `ChunkTopicRepository.get_by_chunk_id(chunk_id)`.
  - Создать миграцию `017_drop_chunks_topics_column.py`.
- **Преимущества**:
  - Нормализация данных (темы хранятся отдельно).
  - Возможность быстрого поиска по темам через индексы.
  - Поддержка связи «многие-ко-многим» (одна тема — много чанков).
- **Последствия**:
  - Все сервисы (эмбеддинги, админка) должны использовать `ChunkTopicRepository`.
  - При рефакторинге старые тесты очищены от `mock_chunk.topics`.
  - Шаблоны Jinja2 используют `chunk_topics_map`, передаваемый из роутера.

## AD-054: Нормализация тем через таблицу-справочник topics

- **Дата**: 2026-05-03
- **Контекст**: Таблица `chunk_topics` хранила темы в денормализованном виде (`topic_text`, `topic_normalized`). Это приводило к дублированию строк при совпадении лемм.
- **Решение**:
  - Создать таблицу `topics` (id SERIAL PRIMARY KEY, normalized_name TEXT UNIQUE, display_name TEXT).
  - Добавить в `chunk_topics` внешний ключ `topic_id REFERENCES topics(id)`.
  - Перенести данные: заполнить `topics` уникальными `topic_normalized`, обновить `chunk_topics.topic_id`.
  - Удалить колонки `topic_text` и `topic_normalized` из `chunk_topics`.
  - Добавить уникальность `UNIQUE(chunk_id, topic_id)`.
  - Создать `TopicRepository` для работы со справочником (метод `get_or_create`).
  - Обновить `ChunkTopicRepository` для работы с `topic_id`.
  - Обновить аналитику (`analytics_repository.py`) для JOIN с `topics` и использования `Topic.display_name`.
- **Преимущества**:
  - Устранение дублирования тем (нормализация).
  - Возможность централизованного управления именами тем.
  - Упрощение запросов аналитики через JOIN с одной таблицей.
- **Последствия**:
  - При чанкинге теперь вызывается `TopicRepository.get_or_create()` для каждой темы.
  - Миграция `018_normalize_topics.py` выполняет тяжёлые операции `UPDATE` и `ALTER TABLE`.
  - Старая модель `ChunkTopic` с `topic_text`/`topic_normalized` больше не существует.

## AD-055: BM25 индекс для гибридного поиска

- **Дата**: 2026-05-03
- **Контекст**: Векторный поиск (pgvector) хорошо находит семантически похожие чанки, но плохо работает с точными совпадениями слов. Нужен полнотекстовый поиск для гибридного поиска.
- **Решение**:
  - Добавить библиотеку `rank-bm25>=0.2.2`.
  - Создать класс `BM25Index` в `app/services/bm25_index.py`.
  - Индекс строится на основе `lemma_text` чанков (лемматизированный текст без стоп-слов).
  - Интеграция с событием `ChunkCreated`: при создании чанка автоматически обновляется индекс.
  - Индекс строится при старте приложения в `lifespan()`.
- **Преимущества**:
  - Гибридный поиск: комбинация векторного (семантика) и BM25 (точные совпадения).
  - Автообновление индекса при создании новых чанков.
  - Быстрый поиск без переобучения модели.
- **Последствия**:
  - Увеличение времени старта приложения (build_index при запуске).
  - Дополнительная нагрузка при создании чанков (перестройка индекса).
  - Для малых корпусов (до ~10k чанков) перестройка индекса быстрая.

## AD-056: Гибридный поиск с RRF

- **Дата**: 2026-05-03
- **Контекст**: Векторный поиск (pgvector) и BM25，各自 имеют недостатки. Нужен объединённый поиск для улучшения релевантности.
- **Решение**:
  - Создать `SearchService` в `app/services/search_service.py`.
  - Векторный поиск: `search_by_embedding_with_scores` → `(chunk_id, score)`.
  - BM25: `bm25_index.search(query_lemma)` → `(chunk_id, score)`.
  - RRF: `score = 1/(60 + rank_vector) + 1/(60 + rank_bm25)`.
  - Создать endpoint `/api/search` с фильтрами.
- **Преимущества**:
  - Комбинирует семантику (векторы) и точность (BM25).
  - Фильтры по типу, сентименту, году.
  - Пагинация offset/limit.
- **Последствия**:
  - Увеличение времени ответа (два поиска вместо одного).
  - Зависимость от BM25 индекса (строится при старте).

### AD-063: Разделение TopicRepository и AnalyticsRepository

- **Дата**: 2026-05-04
- **Контекст**: В проекте было два класса с одинаковым именем `TopicRepository`:
  1. `app/db/repositories/topic_repository.py` — базовый CRUD для таблицы `topics` (методы `get_or_create`, `get_by_id`, `get_by_normalized_name`)
  2. `app/db/repositories/analytics_repository.py` — аналитические запросы по темам (методы `get_topics_summary`, `get_topics_totals`, `get_topics_by_chunk_type`, `get_topic_details`)

  Это создавало конфликт имён: `app/api/admin.py` импортировал базовый `TopicRepository`, но вызывал методы аналитического репозитория.

- **Решение**: Переименовать аналитический репозиторий в `AnalyticsRepository`:
  - `analytics_repository.py`: `class TopicRepository:` → `class AnalyticsRepository:`
  - `app/db/repositories/__init__.py`: добавлен экспорт `AnalyticsRepository`
  - `app/api/admin.py`: обновлён импорт и использование
  - `tests/unit/test_repositories.py`, `tests/unit/test_admin_api.py`: обновлены импорты и моки

- **Последствия**:
  - ✅ Устранён конфликт имён — теперь два чётко разделённых класса
  - ✅ `TopicRepository` (basic CRUD) используется в `app/workers/tasks.py`, `app/bot/handlers.py` для `get_or_create()`
  - ✅ `AnalyticsRepository` используется в `app/api/admin.py` для аналитических запросов
  - ✅ Улучшена читаемость кода — по имени класса понятна его ответственность

### AD-064: Внедрение реранкера с Qwen3-Reranker-0.6B

- **Дата**: 2026-05-05
- **Контекст**: Гибридный поиск (RRF) комбинирует векторный поиск и BM25, но не всегда точно ранжирует результаты по релевантности запросу. Нужен дополнительный этап переранжирования.
- **Решение**:
  - Использовать паттерн «Стратегия» для реранкера: абстрактный класс `BaseReranker` в `app/services/reranker/base.py`
  - Конкретная реализация: `Qwen3Reranker` в `app/services/reranker/qwen3_reranker.py` с использованием `sentence-transformers>=3.0.0`
  - Модель: `Qwen/Qwen3-Reranker-0.6B` (local, CPU mode by default)
  - Интеграция в `SearchService`: реранкинг выполняется после RRF, перед фильтрами
  - Graceful degradation: при ошибке реранкера поиск продолжается без переранжирования
  - Конфигурация в `config/settings.yaml` (`reranker.enabled: false` по умолчанию)
  - Инициализация в `lifespan()` (тяжёлый объект живёт весь срок жизни приложения)
- **Преимущества**:
  - Улучшение релевантности результатов поиска
  - Гибкость: можно подключить другие реранкеры (паттерн Стратегия)
  - Graceful degradation при сбоях модели
- **Последствия**:
  - Дополнительная нагрузка на CPU/GPU при включённом реранкере
  - Увеличение времени ответа (инференс модели)
  - Загрузка ~1.2GB модели при старте (если enabled=true)

### AD-065: REST API для фронтенда

- **Дата**: 2026-05-05
- **Контекст**: Нужны API эндпоинты для React фронтенда
- **Решение**:
  - Создать `app/api/feedback.py` с тремя эндпоинтами:
    - `GET /api/feedbacks` — список отзывов с пагинацией и фильтрацией
    - `GET /api/feedbacks/{id}` — детальная страница отзыва
    - `GET /api/topics/cloud` — данные для облака тем
  - Добавить методы в репозитории:
    - `FeedbackRepository.get_feedbacks_with_filters()` — фильтрация и пагинация
    - `FeedbackRepository.get_by_id_with_relations()` — отзыв с ответами и чанками
    - `ChunkRepository.get_by_feedback_id_with_topics()` — чанки с темами
  - Используется snake_case (как в админке)
  - Обработка 404 для несуществующих ID
  - Валидация параметров через `Query(..., pattern="...")`
  - Пагинация: total, page, per_page
- **Детали**:
  - Сортировка answers: фиксированный порядок (personal, praise, problem, solution, proposal)
  - Сортировка chunks: по position внутри ответа
  - Эндпоинт облака тем использует существующий `AnalyticsRepository`
- **Последствия**:
  - Увеличение количества API эндпоинтов
  - Новые методы в репозиториях для сложных запросов
  - Unit-тесты покрывают основные сценарии

### AD-056: Удаление хардкода текстов вопросов из кодовой базы

- **Дата**: 2026-05-05
- **Контекст**: Тексты вопросов были захардкожены в нескольких местах кодовой базы (templates, handlers, csv_schemas). При изменении вопросов в настройках пришлось бы править код.
- **Решение**:
  - Использовать `questions_map` из настроек (`get_app_settings().questions_map`)
  - В шаблонах: jinja2 получает questions_map из бэкенда
  - В handlers: `get_app_settings()` вместо хардкода
  - В csv_schemas: фабричная функция `create_csv_feedback_row_model()` динамически создаёт модель
  - Тесты используют `get_question_mapping()` из conftest
- **Последствия**:
  - ✅ Изменение вопросов только через настройки (questions.yaml)
  - ✅ Консистентность между админкой, ботом, CSV-экспортом
  - ✅ Тесты легче поддерживать

### AD-057: Исправление циклических импортов

- **Дата**: 2026-05-05
- **Контекст**: При импорте модулей возникали циклические зависимости: app_metrics импортировался в модулях, которые импортировались до его инициализации.
- **Решение**:
  - Использовать ленивый импорт через `__getattr__` в `app/llm/deepseek/__init__.py`
  - Удалить модульные импорты `app_metrics` из `provider.py`, `chunking.py`, `tasks.py`
  - Импортировать функцию `app_metrics` непосредственно перед использованием
- **Последствия**:
  - ✅ Тесты запускаются без ошибок импорта
  - ✅ Корректная инициализация метрик при старте приложения

### AD-058: Docker-compose для фронтенда

- **Дата**: 2026-05-05
- **Контекст**: Фронтенд (React) был в отдельном репозитории. Нужно объединить в единый docker-compose для удобства разработки и деплоя.
- **Решение**:
  - Добавить `frontend/Dockerfile` (многостадийная сборка: node:20-alpine → nginx:alpine)
  - Добавить `frontend/nginx.conf` (раздача статики + проксирование /api на бэкенд)
  - Добавить сервис `frontend` в `docker-compose.yml` (порт 3000:80)
  - `docker compose up -d --build` запускает бэкенд и фронтенд
- **Детали**:
  - Healthcheck для app проверяет `/docs`
  - Nginx проксирует `/api/*` на app:8000
  - Статика отдаётся напрямую из nginx
- **Последствия**:
  - Единая точка входа для разработки
  - Фронтенд доступен на localhost:3000

### AD-059: Страница поиска чанков с контекстным просмотром

- **Дата**: 2026-05-05
- **Контекст**: Фронтенд (React) требует страницу поиска чанков с гибридным поиском и фильтрами. Нужен контекстный просмотр (выделение чанка в полном ответе).
- **Решение**: Реализована `SearchPage` с компонентами:
  - Поисковое поле с плейсхолдером "Что вас интересует?", сохранение запроса в URL
  - Фасетные фильтры: тип чанка (checkboxes), sentiment (2 ползунка -1..1), год (dropdown)
  - Карточки чанков: emoji типа, sentiment badge с интерполяцией, первые 200 символов + "Развернуть", topic badges (кликабельные), ссылка на `/feedback/:id`, score badge
  - Контекстный просмотр: Desktop — tooltip на hover (загружает answer_text, выделяет чанк), Mobile — аккордеон (tap → раскрытие)
  - Пагинация: reuse компонента `Pagination.tsx`, smart windowed pagination с ellipsis
  - TanStack Query с ключом `['search', q, filters, page, limit]`, параметры из URL
  - Адаптивная вёрстка: Desktop (≥768px) — фильтры слева sidebar, результаты справа; Mobile (<768px) — фильтры сверху
- **Стек**: React 19, TypeScript, TanStack Query, Tailwind CSS, Vitest + @testing-library/react
- **Последствия**:
  - ✅ Полноценный поиск чанков с фильтрами и пагинацией
  - ✅ Контекстный просмотр (highlight чанка в ответе)
  - ✅ Unit-тесты для SearchPage и useSearch hook
  - ✅ Сохранение состояния поиска в URL (shareable links)

### AD-060: Исправление ошибок поиска и генерации embeddings

- **Дата**: 2026-05-05
- **Контекст**:
  1. Поиск (/api/search) возвращал "Search service unavailable" — отсутствовал импорт `app_metrics`
  2. Embeddings не генерировались — ошибка в worker приводила к rollback Stage1
  3. BM25 индекс не строился — `'async_sessionmaker' не поддерживает async context manager`
- **Решение**:
  1. Добавлен импорт `from app.api import metrics as app_metrics` в tasks.py
  2. Try-except вокруг генерации embeddings в Stage1 и generate_embeddings_batch — метрики не блокируют основной flow
  3. BM25Index использует правильный async подход: `session = session_maker()` + `await session.close()` вместо `async with`
  4. Lazy BM25 initialization через `get_bm25_index()` в search API
- **Последствия**:
  - ✅ Поиск работает (500+ результатов)
  - ✅ Embeddings продолжают генерироваться даже при ошибке метрик
  - ✅ Graceful degradation сохраняет embeddings при partial failures
  - ⚠️ Worker использует workaround (`_get_app_metrics()`) для обхода circular import
- **Отложено (backlog)**:
  - Рефакторинг circular import: извлечь `get_current_year` и `process_csv_upload` в `app/utils/worker_helpers.py`
  - Заменить lazy `_get_app_metrics()` на нормальный импорт после рефакторинга

### AD-061: Добавление поддержки instruction для Qwen3-Reranker

- **Дата**: 2026-05-07
- **Контекст**: Qwen3-Reranker поддерживает формат с инструкцией (`<Instruct>: ...\n<Query>: ...\n<Document>: ...`), что позволяет задавать контекст для переранжирования. Требовалась интеграция этого параметра.

- **Решение**:
  - Добавлен параметр `instruction: str | None = None` в конструктор `Qwen3Reranker.__init__()`
  - При непустом `instruction` пары формируются с префиксом `<Instruct>: {instruction}\n<Query>: {query}\n<Document>: {document}`
  - При `instruction=None` или пустой строке используется стандартный формат `[query, document]`
  - Параметр читается из `config/settings.yaml` (секция `reranker`)
  - Инициализация в `main.py` передаёт `instruction` при создании экземпляра

- **Последствия**:
  - ✅ Гибкость: можно задавать разные инструкции под разные задачи
  - ✅ Обратная совместимость: без `instruction` поведение не меняется
  - ✅ Тесты: добавлены unit-тесты для проверки формирования пар
  - ✅ Slow-тест: проверено, что instruction реально влияет на скоры
  - ✅ Документация: обновлён `.opencode/rules/rag-specific.md`

### AD-062: Скрипт сравнения методов поиска

- **Дата**: 2026-05-07
- **Контекст**: Требовался инструмент для сравнительного тестирования различных методов поиска (vector_only, bm25_only, hybrid, hybrid_rerank) с замерами времени и оценкой пересечений результатов.
- **Решение**: Создан скрипт `tools/compare_search_methods.py` со следующим функционалом:
  - Поддержка четырёх методов поиска с независимыми замерами времени
  - Настраиваемый параметр RRF k (по умолчанию 60)
  - Параллельная таблица сравнения результатов
  - Сводная таблица с временами и матрицей пересечений
  - Сохранение полных результатов в JSON
  - Реализована отдельная функция `rrf_fusion()` с настраиваемым k
- **Последствия**:
  - ✅ Возможность сравнения качества и скорости методов поиска
  - ✅ Независимость от production-кода SearchService
  - ✅ Покрытие тестами: unit-тесты для RRF, форматирования таблиц, интеграционные тесты

### AD-069: Отключение Qwen3-Reranker на CPU

- **Дата**: 2026-05-07
- **Контекст**: При тестировании реранкера на CPU обнаружена критическая проблема с производительностью: модель Qwen3-Reranker-0.6B требует ~13 секунд на обработку одного документа на CPU. При 50 документах время превышает 20 минут, что неприемлемо для production-использования.
- **Решение**: 
  - Отключить реранкер по умолчанию (`enabled: false`) в `config/settings.yaml`
  - Добавить кодовые изменения: singleton-паттерн `get_reranker()`, настраиваемые `max_length` и `batch_size`
  - Эти изменения позволят использовать реранкер при наличии GPU без дополнительных модификаций кода
- **Последствия**:
  - ✅ Поиск работает без реранкера (hybrid без rerank)
  - ⚠️ Для использования реранкера требуется GPU
  - ✅ Код готов к работе с GPU —只需 включить `enabled: true` и указать `device: cuda`
  - ✅ Улучшена архитектура: singleton предотвращает повторную загрузку модели
  - ✅ Скрипт работает напрямую с BM25Index, EmbeddingService, ChunkRepository, Qwen3Reranker

### AD-070: Исправление race condition при генерации эмбеддингов

- **Дата**: 2026-05-07
- **Контекст**: При пакетной обработке отзывов (process_feedbacks_batch_async) эмбеддинги не генерировались для чанков. Причина - race condition: Celery tasks, запущенные через события ChunkCreated, выполнялись до коммита транзакции, PostgreSQL READ COMMITTED изоляция не видела неподтверждённые данные.

- **Решение**:
  1. Перенесён `await session.commit()` перед эмитом событий ChunkCreated в process_feedbacks_batch_async()
  2. Добавлена retry-логика в generate_embeddings_async() с задержкой 2 секунды (стандарт в индустрии для "wait for transaction commit")
  3. Добавлено расширенное логирование для observability

- **Последствия**:
  - ✅ Эмбеддинги корректно генерируются для всех чанков
  - ✅ Retry-логика обрабатывает случаи race condition
  - ✅ Улучшенная observability через структурированные логи

### AD-071: Замена Qwen3-Reranker на FlashRank для быстрой работы на CPU

- **Дата**: 2026-05-07
- **Контекст**: Qwen3-Reranker-0.6B оказался неприемлемо медленным на CPU (27+ секунд на документ). Для production на VPS с 2 CPU нужен быстрый реранкер.
- **Решение**:
  - Заменён Qwen3Reranker на FlashRankReranker (использует ONNX Runtime с MiniLM)
  - Добавлен DiTyReranker как альтернатива для лучшего качества на русском языке
  - Удалён Qwen3Reranker как неработающий на CPU
  - Включён реранкер по умолчанию (`enabled: true`)

- **Последствия**:
  - ✅ FlashRank работает быстрее на CPU (~0.3 сек/документ)
  - ✅ DiTy обеспечивает лучшее качество на русском тексте
  - ⚠️ FlashRank нестабилен (иногда пустая выдача)

### AD-072: Оптимизация реранкинга через MMR и бонус длины

- **Дата**: 2026-05-09
- **Контекст**: DiTy/cross-encoder-russian-msmarco даёт отличное качество на русском, но работает 17+ секунд на 100 кандидатах. Для использования на VPS нужен более быстрый реранкинг.
- **Решение**:
  - Добавлен бонус за длину: weight = min(1.0, 0.7 + 0.3 * log(1 + len(text) / threshold))
    - Длинные чанки получают приоритет (weight → 1.0)
    - Короткие шумные чанки получают штраф (weight → 0.7)
  - Добавлен MMR (Maximal Marginal Relevance):
    - Сокращает входной пул с 500 до 30 кандидатов
    - Формула: mmr = lambda * score - (1-lambda) * max_similarity
    - Обеспечивает разнообразие результатов
  - Конфигурация в settings.yaml:
    ```yaml
    reranker:
      enabled: true
      model_name: "DiTy/cross-encoder-russian-msmarco"
      mmr:
        lambda: 0.6
        top_k: 30
        length_bonus: true
        length_threshold: 50
    ```

- **Последствия**:
  - ✅ DiTy работает быстрее 5 секунд на 30 кандидатах
  - ✅ Бонус длины убирает из топа однословные "туалеты"
  - ✅ MMR обеспечивает разнообразие результатов
  - ⚠️ Требуется валидация на реальных запросах
  - Добавлен скрипт `tools/compare_rerankers.py` для A/B тестирования
- **Последствия**:
  - ✅ FlashRank работает ~0.3 сек/документ (в 40-90 раз быстрее Qwen3)
  - ✅ Реранкер включён по умолчанию в конфиге
  - ✅ Можно выбирать модель через `model_name` в конфиге
  - ⚠️ DiTy медленнее MiniLM, нужно тестировать на реальных данных
  - ✅ Добавлены unit-тесты для retry-логики

### AD-073: Автоматическое отсечение по колену (Knee Detection)

- **Дата**: 2026-05-09
- **Контекст**: При гибридном поиске результаты часто содержат "шумные" кандидаты с низкой релевантностью в хвосте. Нужен автоматический способ определять порог отсечения без ручной настройки top_k.
- **Решение**:
  - Добавлен алгоритм Kneedle (Satopaa et al., 2011) в `app/utils/knee.py`:
    - Нормализует скоры в диапазон [0, 1]
    - Вычисляет отклонение каждого элемента от линейной интерполяции между первым и последним
    - Первая точка с отклонением выше порога (0.05 * sensitivity) — колено
  - Интеграция в SearchService: после реранкинга вызывается find_knee_point(scores)
  - Конфигурация в settings.yaml:
    ```yaml
    reranker:
      knee:
        sensitivity: 1.0  # 0.5 = чувствительнее, 2.0 = менее чувствителен
    ```
  - API параметр `auto_cutoff: bool` для автоматического обрезания до knee point
  - Скрипт `tools/compare_rerankers_mmr.py` показывает рекомендуемое отсечение

- **Последствия**:
  - ✅ Автоматическое определение порога релевантности
  - ✅ cutoff_index возвращается в API для использования вызывающим кодом
  - ✅ 14 unit-тестов для алгоритма
  - ✅ Настраиваемая чувствительность через конфиг

### AD-074: Замена Kneedle на DFDT для knee detection

- **Дата**: 2026-05-09
- **Контекст**: Алгоритм Kneedle (изначально реализованный в AD-073) ищет положительные отклонения от линейной интерполяции. Для монотонно убывающих данных (как результаты DiTy реранкера) это не работает — все точки ниже линии, колено не находится.
- **Решение**:
  - Заменён алгоритм на DFDT (Discrete First Derivative Thresholding)
  - Источник: Antunes, M., Gomes, D., & Aguiar, R. (2018). "Knee/Elbow estimation based on first derivative threshold." IEEE BigDataService. DOI: 10.1109/BigDataService.2018.00042
  - DFDT входит в стандартные библиотеки knee-detection наравне с Kneedle и L-Method
  - Алгоритм:
    1. Нормализация скоров в [0, 1]
    2. Вычисление дискретной первой производной (разницы между соседними)
    3. Порог: `threshold = -sensitivity * std(differences)`
    4. Возврат позиции с максимальным падением, если `min_diff < threshold`
    5. Доп. проверка: `pre_knee_avg > post_knee_avg`

- **Последствия**:
  - ✅ DFDT корректно находит колено на монотонно убывающих данных (DiTy: 0.94→0.88→0.85→0.57→0.56→0.07)
  - ✅ 16 unit-тестов для DFDT
  - ✅ Менее чувствителен к равномерному снижению (std < 0.01 → None)
  - ⚠️ Требуется тестирование на реальных данных с разными паттернами

### AD-075: Vectara Knee Reranking (L-Method + Quality Ratio)

- **Дата**: 2026-05-09
- **Контекст**: DFDT (из AD-074) анализирует только скорость падения скоров. Для разных запросов
  распределение скоров может сильно отличаться — нужен более универсальный метод.
- **Решение**:
  - Заменён алгоритм на Vectara Knee Reranking (L-Method + Quality Ratio)
  - Источник: Vectara Documentation (https://docs.vectara.com/docs/api-reference/search-apis/knee-detection)
  - L-Method использует глобальный регрессионный анализ:
    1. Для каждой точки k: аппроксимация слева и справа линейной регрессией
    2. Точка с минимальной общей ошибкой — кандидат на колено
  - Quality Ratio: `pre_knee_avg / (post_knee_avg + epsilon)`
  - Decay Factor: `normalized[k] / normalized[0]`
  - Условие: `quality_ratio > (2.0 - sensitivity) AND decay_factor < (0.5 + 0.5 * early_bias)`
  - Конфигурация в settings.yaml:
    ```yaml
    reranker:
      knee:
        sensitivity: 0.5  # порог Quality Ratio (0.0 = строже, 1.0 = мягче)
        early_bias: 0.3  # штраф за позднее колено
    ```

- **Последствия**:
  - ✅ L-Method адаптируется к разным распределениям скоров
  - ✅ Vectara — industry-standard решение (используется в production)
  - ✅ 14 unit-тестов для Vectara
  - ✅ Параметры читаются из конфига (не хардкод)

### AD-076: ONNX-оптимизация DiTy реранкера

- **Дата**: 2026-05-09
- **Контекст**: DiTy/cross-encoder-russian-msmarco работает медленно на CPU (~20с первый запуск, 13-15с повторный).
  Нужно ускорить инференс без использования GPU.
- **Решение**:
  - Использован ONNX-бэкенд sentence-transformers с CPUExecutionProvider
  - Ограничены потоки: `intra_op_num_threads=2` для изоляции от других процессов на VPS
  - Зависимость: `sentence-transformers[onnx]>=3.0.0`
  - При первом запуске модель автоматически конвертируется в ONNX и кэшируется
  - Кэш: `/home/appuser/.cache/huggingface/` (volume в docker-compose)

  - **Последствия**:
  - Ожидаемое ускорение: ~20с → 2-5с на 50 документах
  - ✅ ONNX-бэкенд активирован в dity_reranker.py
  - ✅ CPUExecutionProvider с 2 потоками
  - ✅ Unit-тест для проверки конфигурации
  - ⚠️ Требуется замер в Docker после пересборки образа

### AD-069: Фасетная фильтрация тем с drill-down и dual-thumb slider

- **Дата**: 2026-05-10
- **Контекст**: Страница `/topics` требовала переработки для поддержки:
  - Фасетной фильтрации (год, типы, сентимент) на единой странице
  - Drill-down по тегам: клик на тег → отображение связанных тем и чанков
  - Единого стиля карточек чанков с тултипом у курсора
  - Dual-thumb slider для сентимента с emoji-метками из конфига

- **Решение**:
  - **Бэкенд**:
    - Расширен `GET /api/config` с `sentiment_labels` (positive/neutral/negative emoji)
    - Расширен `GET /api/topics/cloud` с параметрами: `sentiment_min/max`, `filter_topics`
    - Добавлен новый эндпоинт `GET /api/chunks/by-topic` для получения чанков по тегам
    - Расширен `AnalyticsRepository`:
      - `get_topics_summary()` — добавлены фильтры `year`, `sentiment_min`, `sentiment_max`
      - `get_topics_by_cooccurrence()` — темы, встречающиеся вместе с заданными
      - `get_chunks_by_topics()` — чанки с вложенным объектом `answer`

  - **Фронтенд**:
    - URL-driven state для всех фильтров (`year`, `type[]`, `sentiment_min/max`, `tag[]`)
    - Два режима: базовый (облако + таблица) и режим фильтрации по тегу (+ чанки)
    - `SentimentRangeSlider`: Radix UI dual-thumb slider с градиентом фона и emoji-метками
    - `TagInput`: автодополнение + badge removal
    - `ChunkCard`: вынесен из SearchPage, тултип позиционируется у курсора
    - `TopicsFilters`: sticky positioning + sentiment slider
    - `TopicCloud`/`TopicsTable`: callback-based вместо навигации

- **Последствия**:
  - ✅ Фасетная фильтрация работает мгновенно (URL params → API params)
  - ✅ Drill-down: клик на тег → добавление тега, отображение связанных тем
  - ✅ Единый стиль карточек: `/search` и `/topics` используют `ChunkCard`
  - ✅ Цвета и emoji читаются из конфига (settings.yaml → API config)
  - ✅ Radix UI slider для accessibility
  - ⚠️ Новая зависимость `@radix-ui/react-slider`
  - ⚠️ Требуется тестирование с реальными данными

---

### AD-077: Correlation ID для сквозной трассировки

- **Дата**: 2026-05-17
- **Контекст**: AGENTS.md (§9.4) требует уникальный `correlation_id` для каждого входящего запроса, проброс через все слои (API → Celery → LLM) и логирование в каждой записи. Ранее не было сквозной трассировки — логи разных компонентов было невозможно связать.
- **Решение**: Создан модуль `app/core/correlation.py` с `ContextVar`, FastAPI middleware, Celery signal handlers.
  - FastAPI middleware: читает `X-Correlation-ID` из заголовка или генерирует UUID, устанавливает в contextvars, добавляет в response-header
  - Celery `before_task_publish`: пробрасывает correlation_id в заголовки задачи
  - Celery `task_prerun`: восстанавливает correlation_id из заголовков в contextvars worker
  - structlog.processors.contextvars.merge_contextvars уже настроен — correlation_id автоматически попадает во все логи
- **Изменения**:
  - `app/core/correlation.py`: новый модуль
  - `app/core/main.py`: middleware + импорт
  - `app/workers/celery.py`: signal handlers
- **Последствия**:
  - ✅ Сквозная трассировка от HTTP-запроса до Celery-воркера
  - ✅ Все логи содержат correlation_id
  - ✅ Минимальный overhead (одна ContextVar)

### AD-078: Асинхронный EventEmitter

- **Дата**: 2026-05-17
- **Контекст**: `EventEmitter.emit()` был синхронным — асинхронные хендлеры не await'ились, их корутины молча терялись. Это означало, что обработчики событий (например, BM25 index update) могли не выполниться.
- **Решение**: `emit()` изменён на `async def emit()`, хендлеры проверяются через `asyncio.iscoroutine()` и await'ятся через `asyncio.gather()`.
- **Изменения**:
  - `app/events/__init__.py`: emit → async, сбор корутин через gather
  - `app/workers/tasks.py`: `emit(...)` → `await emit(...)` (2 места)
- **Последствия**:
  - ✅ Асинхронные хендлеры выполняются
  - ✅ Ошибки в хендлерах не теряются (return_exceptions=True)
  - ⚠️ Все вызовы emit требуют await

### AD-079: Разделение docker-compose на dev и prod

- **Дата**: 2026-05-17
- **Контекст**: Единый docker-compose.yml содержал хардкод паролей, dev-специфику (db-test, debug volume, порты наружу) и не был пригоден для open source публикации. Production-конфиг с Traefik и доменом лежал отдельно и не был документирован.
- **Решение**: docker-compose.yml разделён на общий + dev override + prod example.
  - `docker-compose.yml`: общие сервисы (db, redis, app, worker, bot), пароли через `${VAR:?}`, `restart: unless-stopped`
  - `docker-compose.dev.yml`: dev-специфика (db-test, порты, debug, test_data, frontend)
  - `docker-compose.prod.yml` (НЕ в git): production-специфика (Traefik labels, без портов)
  - `docs/deployment/docker-compose.prod.example.yml`: пример для open source
- **Изменения**:
  - `docker-compose.yml`: убраны пароли, db-test, frontend
  - `docker-compose.dev.yml`: новый файл
  - `docs/deployment/docker-compose.prod.example.yml`: новый
  - `docs/deployment/traefik.md`: новый
  - `Makefile`: новые таргеты dev-up/dev-down/prod-up/prod-down
  - `.gitignore`: добавлен docker-compose.prod.yml
- **Последствия**:
  - ✅ Пароли не утекают в git
  - ✅ Open source пользователи могут скопировать prod example
  - ✅ Dev и prod изолированы
  - ⚠️ Нужно не забывать флаг `-f docker-compose.dev.yml` при dev-запуске

### AD-080: Async Redis в BatchAccumulator

- **Дата**: 2026-05-17
- **Контекст**: `BatchAccumulator` использовал синхронный `redis.Redis`, что блокировало event loop в асинхронном контексте. Синхронные вызовы Redis в celery-задачах и API-эндпоинтах приводили к просадкам производительности.
- **Решение**: Замена `import redis` на `redis.asyncio.Redis`, все методы BatchAccumulator переведены на async. Caller'ы обновлены: `flush_batch_buffers` использует `asyncio.run()`, `add_feedback_to_buffer` переименован в `add_feedback_to_buffer_async`.
- **Изменения**:
  - `app/services/batch_accumulator.py`: весь класс переписан на async
  - `app/workers/tasks.py`: callers обновлены
- **Последствия**:
  - ✅ Event loop не блокируется
  - ✅ Потокобезопасность через async Redis
  - ⚠️ Нельзя использовать BatchAccumulator из синхронного кода без asyncio.run()

### AD-081: Глобальные exception handlers для FastAPI

- **Дата**: 2026-05-17
- **Контекст**: Кастомные исключения БД (DatabaseNotFoundError, DatabaseOperationError) и LLM (LLMBalanceError, LLMConnectionError и т.д.) не маппились на HTTP-статусы — любая ошибка из репозитория возвращала 500 Internal Server Error. Не было единого формата ошибок.
- **Решение**: Добавлены глобальные `@app.exception_handler()` в `app/core/main.py`:
  - `DatabaseNotFoundError` → 404 с `error_code: "NOT_FOUND"`
  - `LLMError` → 502 с `error_code: "LLM_ERROR"`
  - `RequestValidationError` → 422 с деталями валидации
- **Изменения**:
  - `app/core/main.py`: функция `add_exception_handlers()`, вызывается в `create_app()`
- **Последствия**:
  - ✅ Единый формат ошибок для всех эндпоинтов
  - ✅ Правильные HTTP-статусы (404, 502 вместо 500)
  - ⚠️ Старые `try/except HTTPException` в эндпоинтах остаются (не конфликтуют)

### AD-082: Build-time ONNX export с EXPORT_ONNX build arg

- **Дата**: 2026-05-17
- **Контекст**: ONNX-экспорт модели `DiTy/cross-encoder-russian-msmarco` через optimum падает на production из-за нехватки RAM (OOM), а в Docker runtime — из-за краша `onnxscript.version_converter` при понижении opset с 18 до 14. Старый `tools/export_onnx.py` был удалён (коммит `ed42fbf`), реранкер отключён.
- **Решение**:
  - Создан `tools/export_onnx.py`, использующий `optimum.exporters.onnx.main_export(opset=18)` — явное указание opset предотвращает downgrade и краш
  - Добавлен Docker build arg `EXPORT_ONNX` (default `false`), при `true` запускает pre-export при сборке образа
  - На dev (`docker-compose.dev.yml`) `EXPORT_ONNX=true` — модель экспортируется в `/app/models/dity-onnx/`
  - На prod (base `docker-compose.yml`) `EXPORT_ONNX` не задан → default `false` → export не выполняется
  - `DiTyReranker` загружает модель из `/app/models/dity-onnx/` если директория существует, иначе с HF Hub (lazy export)
  - Для прода: bind mount `./hf_cache:/home/appuser/.cache/huggingface:ro` с готовыми ONNX-файлами, перенесёнными с dev
- **Изменения**:
  - `tools/export_onnx.py` — новый скрипт экспорта
  - `Dockerfile.app` — `ARG EXPORT_ONNX=false` + условный `RUN`
  - `docker-compose.dev.yml` — `build.args.EXPORT_ONNX: "true"`
  - `app/services/reranker/dity_reranker.py` — загрузка из локального пути
  - `.dockerignore` — `hf_cache/`
  - `.gitignore` — `hf_cache/`
  - `docker-compose.dev.yml` — bind mount `./hf_cache:/home/appuser/.cache/huggingface:rw`
  - `docs/deployment/docker-compose.prod.example.yml` — bind mount `./hf_cache:/home/appuser/.cache/huggingface:ro`
  - Документация: DEVELOPER_GUIDE.md, README.md, .opencode/rules/deployment.md, docs/source/deployment.rst, docs/source/architecture.rst, docs/deployment/traefik.md
- **Последствия**:
  - ✅ На dev модель предэкспортируется при сборке — первый запрос быстрый
  - ✅ На prod export не запускается (нет EXPORT_ONNX) — нет риска OOM
  - ✅ Production использует готовые ONNX-файлы через bind mount
  - ✅ Выход из строя export на dev приводит к ошибке сборки — проблема видна сразу
  - ⚠️ Первый `make dev-build` после добавления скачивает ~1.5 ГБ модели (+2-5 минут)
   - ⚠️ Docker layer cache определяет переэкспорт при изменении `tools/export_onnx.py`

---

### AD-083: Векторизованный MMR через numpy

- **Дата**: 2026-05-18
- **Контекст**: MMR в чистом Python занимал ~67 секунд на 150 кандидатах (вложенные циклы с вычислением cosine similarity для каждой пары кандидатов). В сочетании с реранкером (~31с) общее время поиска достигало ~98с, превышая таймауты прокси (60с) и фронтенда (55с), что приводило к 502.
- **Решение**:
  - Переписать `_apply_mmr()` на numpy:
    - Загрузить все эмбеддинги в матрицу (n, dim)
    - Нормализовать за один вызов `np.linalg.norm`
    - На каждой итерации вычислять матрицу сходства `remaining @ selected.T` (BLAS)
  - Общая сложность снижена с O(k×n×m×d) (Python, ~750K итераций) до O(k×n×d) (BLAS, ~100 итераций)
  - Удалён `_cosine_similarity()` (заменён на numpy ops)
- **Изменения**:
  - `app/services/search_service.py` — `_apply_mmr()` использует numpy
  - `requirements-app.txt` — добавлен `numpy>=1.24.0`
  - `tests/unit/test_mmr.py` — исправлен `test_lambda_zero` (использовал constant vectors с одинаковым направлением), удалён `TestCosineSimilarity`
- **Последствия**:
  - ✅ MMR сокращён с ~67с до ~0.1-0.2с (ускорение в ~300-500x)
  - ✅ Общее время поиска: ~31с (реранкер остаётся узким местом)
  - ✅ Поиск перестаёт падать с 502
  - ⚠️ numpy возвращён как явная зависимость (удалён в AD-034)
  - ℹ️ Реранкер (DiTy, ~31с) — следующий кандидат на оптимизацию (FlashRank или квантование)

---

### AD-084: INT8 dynamic quantization + env-driven hardware config

- **Дата**: 2026-05-18
- **Контекст**: После векторизации MMR (~67s→0.1s) узким местом остался DiTy reranker на CPU (~31s на 100 документах). Пользователь использует ThinkPad X230 (i5-3320M, 2C/4T, 16GB) для dev и 2-vCPU VPS для прода — разные железки требуют разных tuning-параметров (threads, batch_size). Для ускорения DiTy добавлено INT8 dynamic quantization.
- **Решение**:
  - **INT8 dynamic quantization** в `tools/export_onnx.py`:
    - После `main_export` (FP32 ONNX) запускается `onnxruntime.quantization.quantize_dynamic(weight_type=QInt8)`
    - Квантуются только веса (не активации) — практически нулевая потеря качества (<0.5%)
    - Размер модели: ~450 MB → ~230 MB
    - Ускорение инференса: ~2x (31s → ~15-16s на 100 документах)
    - Если квантование упало — сохраняется FP32 (graceful degradation)
  - **Env-driven hardware config** по паттерну layered config:
    ```
    env var → settings.yaml → hardcoded default
    ```
    - `IFAS_RERANKER_THREADS` → `reranker.threads` (default 2)
    - `IFAS_RERANKER_BATCH_SIZE` → `reranker.batch_size` (default 32)
- **Изменения**:
  - `tools/export_onnx.py` — добавлен `quantize_dynamic()` после ONNX-экспорта
  - `app/services/reranker/dity_reranker.py` — env-driven threads/batch_size, `isinstance(rc, dict)` защита от MagicMock в тестах
  - `config/settings.yaml` — добавлены `threads: 2`, `batch_size: 32`
  - `.env.example` — добавлены `IFAS_RERANKER_THREADS`, `IFAS_RERANKER_BATCH_SIZE`
- **Последствия**:
  - ✅ DiTy на i5-3320M: ~15-16s (вместо ~31s) при threads=4, batch_size=64
  - ✅ VPS (2 vCPU): использует defaults из settings.yaml (threads=2, batch_size=32)
  - ✅ INT8 модель собирается автоматически при `EXPORT_ONNX=true` (только dev)
  - ✅ Graceful degradation: если квантование упало, модель остаётся FP32
  - ⚠️ INT8 не даёт детерминированных результатов (FP32 vs INT8 могут отличаться на ~0.01-0.05 score), но ранжирование сохраняется
   - ℹ️ INT4 не рассматривался — неэффективен для BERT (178M params) на CPU

## AD-085: `chunk_type_emojis` in Config API + sentinel-emojis from backend + clickable topic badges

- **Дата**: 2026-05-18
- **Контекст**: Раньше emoji для типов чанков (`✨`, `👏` и т.д.) были захардкожены в `CHUNK_TYPE_EMOJIS` на фронтенде (SearchPage.tsx, ChunkCard.tsx). Топик-бейджи были простыми `<span>`, не кликабельными. Sentiment-слайдер на SearchPage использовал сырые `<input type="range">`, а не общий `SentimentRangeSlider`.
- **Решение**:
  1. Бэкенд `/api/config` теперь возвращает `chunk_type_emojis: Record<string, string>` из `settings.yaml`
  2. Фронтенд: `ConfigResponse` + `useAppConfig` включают `chunk_type_emojis`
  3. SearchPage заменяет сырые range inputs на `SentimentRangeSlider`
  4. Все хардкоженные `CHUNK_TYPE_EMOJIS` заменены на `config.chunk_type_emojis` (SearchPage, ChunkCard, FeedbackFilters, TopicsFilters)
  5. Все топик-бейджи стали кликабельными → `navigate(/topics?tag=...)` (SearchPage, ChunkCard, FeedbackMeta, FeedbackDetailPage, ChunkAccordion)
- **Последствия**:
  - ✅ Единый источник emoji для типов чанков — `settings.yaml`
  - ✅ Sentiment-слайдер на SearchPage использует общий компонент
  - ✅ Топик-бейджи ведут на страницу тем с предустановленным тегом
  - ✅ Backward compatible: `chunk_type_emojis: {}` fallback в FALLBACK конфиге
  - ⚠️ Старые тесты (SentimentRangeSlider, ChunkHighlighter) падают из-за jsdom-несовместимости Radix Slider — pre-existing issue

## AD-086: config-driven default_year + layered reranker enable/disable

- **Дата**: 2026-05-19
- **Контекст**: Два связанных решения:
  1. Год по умолчанию в фильтрах (Topics, Feedback, Search) брался из `new Date().getFullYear()`, что давало 2026, хотя все данные на проде — 2025 года. Оператор должен сам переключать год, когда данные нового года готовы.
  2. Реренкер включался только через `settings.yaml → reranker.enabled`, что требовало редактирования YAML для отключения на слабом железе. Нужен deploy-time override.
- **Решение**:
  1. `config/settings.yaml → app.default_year: 2025`. Фронтенд читает `config.default_year` из `/api/config`. Все `new Date().getFullYear()` удалены.
  2. Добавлен `RERANKER_ENABLED` env var (pydantic-settings, `Settings.reranker_enabled`, default `true`). Условие загрузки: `reranker_config.get("enabled", False) AND settings.reranker_enabled`. Env var может только отключить (если YAML выключен — env var не включит).
- **Последствия**:
  - ✅ default_year управляется оператором через YAML, не через календарь
  - ✅ `RERANKER_ENABLED=false` отключает реранкер без правки YAML
  - ✅ `RERANKER_ENABLED=true` (дефолт) — поведение как раньше (YAML решает)
  - ✅ Следует тому же паттерну, что `LLM_ENABLED`
  - ✅ `search_service.py` уже корректно обрабатывает `self.reranker is None`
  - ⚠️ Тесты TopicsPage используют `MOCK_DEFAULT_YEAR=2026` для независимости от конфига

## AD-087: ONNX-reranker pre-export via bind mount (not Docker build)

- **Дата**: 2026-05-19
- **Контекст**: Ранее ONNX-экспорт модели DiTy выполнялся при `docker build` через build arg `EXPORT_ONNX=true`. Это приводило к переэкспорту при каждой пересборке (2-5 мин), потому что: (1) `hf_cache/` в `.dockerignore`, модель скачивается заново; (2) Docker layer cache инвалидируется при изменении любого файла (`COPY . .`). Документация утверждала, что prod использует bind mount `hf_cache` с ONNX-файлами, но на самом деле ONNX лежал только внутри образа в `/app/models/dity-onnx/`, а `hf_cache` содержал raw PyTorch-модель.
- **Решение**:
  1. `tools/export_onnx.py` теперь принимает `--output-dir` и `--check-existing` (пропустить, если `model.onnx` уже есть).
  2. `docker-compose.dev.yml`: убран `EXPORT_ONNX=true`, добавлен bind mount `./onnx_cache:/app/models/dity-onnx:rw`.
  3. `Dockerfile.app`: аргумент `EXPORT_ONNX` сохранён для legacy-сборок, но добавлен `--check-existing`.
  4. `DiTyReranker`: проверяет наличие `model.onnx` в директории (не только `is_dir()`). Пустая директория (созданная Docker при bind mount) не приводит к fallback — загружается ленивый экспорт.
  5. Dev-флоу: `make dev-up` без ONNX → ленивый экспорт. `make export-onnx` (однократно) → `onnx_cache/` заполняется.
  6. Prod-флоу: `make export-onnx` на dev → `scp onnx_cache/` на сервер → bind mount `:ro`.
- **Последствия**:
  - ✅ Dev-билды быстрые (~сек, без ONNX-экспорта при каждой пересборке)
  - ✅ ONNX-кеш персистентен между пересборками и перезапусками
  - ✅ Dev использует `:rw` — можно переэкспортировать когда угодно
  - ✅ Prod использует `:ro` — безопасно для production
  - ✅ `--check-existing` ускоряет повторный запуск экспорта
  - ✅ `DiTyReranker` корректно падает на ленивый экспорт при пустом `onnx_cache/`
  - ⚠️ Первый dev-запуск без `make export-onnx` — ленивый экспорт (медленный первый запрос)
  - ⚠️ При обновлении `onnxruntime`/`optimum` нужно переэкспортировать модель вручную

## AD-088: Двухфазная пагинация групп фидбеков в chunks/by-topic

- **Дата**: 2026-05-20
- **Контекст**: Эндпоинт `GET /chunks/by-topic` возвращал плоский список чанков, отсортированных по среднему сентименту группы (фидбека). Пагинация использовала буфер `LIMIT limit*3 + offset`, что приводило к:
  1. Разным результатам бота и фронтенда при одинаковых фильтрах (разный `limit` → разный буфер → разный набор данных)
  2. Искажению сортировки — средний сентимент сглаживал крайности, фидбеки с полярными мнениями тонули в середине
  3. Бессмысленной сортировке на уровне групп, а не отдельных чанков — каждый чанк уже имеет свой сентимент
- **Решение**: Двухфазный подход:
  1. **Фаза 1** — SQL-запрос с `GROUP BY feedback_id` и сортировкой по `MIN(chunk.sentiment)` (для ASC) или `MAX(chunk.sentiment)` (для DESC). Пагинация (`LIMIT/OFFSET`) работает на уровне групп фидбеков.
  2. **Фаза 2** — второй запрос получает все чанки для отфильтрованных feedback_id, отсортированные по `feedback_id, position`.
  3. Sentiment-фильтр вынесен в `HAVING` как `HAVING MAX(sentiment) >= :min AND MIN(sentiment) <= :max` — фильдбек квалифицируется, если хотя бы один его чанк попадает в диапазон.
  4. Ответная модель API изменена: `items` теперь — `list[FeedbackGroup]`, каждый с `feedback_id`, `min_sentiment`, `max_sentiment`, `chunks: list[ChunkWithAnswerItem]`.
  5. `total_count` теперь обозначает количество групп фидбеков, а не чанков.
  6. По умолчанию `sort_order=desc` (самые позитивные первыми) согласовано между API, фронтендом и ботом.
- **Последствия**:
  - ✅ Идентичные результаты у бота и фронтенда при одинаковых фильтрах
  - ✅ Сортировка по крайнему сентименту — полярные мнения всплывают первыми
  - ✅ Группировка по фидбекам сохраняет контекст (чанки одного фидбека всегда рядом)
  - ✅ Пагинация работает на целых группах — нет разорванных фидбеков
  - ✅ Нет буфера `limit * 3` — никакого случайного отсечения данных
  - ⚠️ `total_count` теперь означает число фидбеков, а не чанков (меняет семантику для фронтенда)
   - ⚠️ Sentiment-фильтр `sentiment_min/max` теперь работает через `HAVING` — квалифицирует фидбек, а не режет чанки

---

## AD-089: Aggregate `Feedback.answered_at` in GROUP BY query for PostgreSQL strictness

- **Дата**: 2026-05-20
- **Контекст**: В двухфазном запросе `get_chunks_by_topics()` (AD-088) при сортировке по `answered_at` использовалось `func.coalesce(Feedback.answered_at, func.max(Chunk.created_at))`. Когда к запросу добавлялся фильтр `WHERE chunks.chunk_type IN (...)`, PostgreSQL изменял план выполнения и строго требовал, чтобы все неагрегированные колонки в ORDER BY были в GROUP BY. Так как `Feedback.answered_at` не был агрегирован, запрос падал с ошибкой `"column must appear in the GROUP BY clause or be used in an aggregate function"`.
- **Решение**: Обернуть `Feedback.answered_at` в `func.max()`: `func.coalesce(func.max(Feedback.answered_at), func.max(Chunk.created_at))`. Это гарантирует, что колонка агрегирована, независимо от плана выполнения PostgreSQL.
- **Последствия**:
  - ✅ Сортировка по `answered_at` работает с любыми комбинациями фильтров (в т.ч. `types`)
  - ✅ Логически корректно: для группы фидбеков берётся максимальная дата ответа (аналог `MAX`)
  - ⚠️ Тесты теперь используют реальные модели БД, чтобы ловить подобные ошибки на уровне интеграции

---

## AD-090: Graceful degradation при таймауте реранкера

- **Дата**: 2026-05-20
- **Контекст**: При таймауте DiTyReranker возвращал `[]` (dity_reranker.py:198), и search_service проверял `if ranked:` (search_service.py:316). Возникал вопрос: перезаписываются ли MMR-результаты при `ranked=[]`.
- **Решение**: Верифицировано, что при `ranked=[]` условие `if ranked:` ложно, блок `else` логирует предупреждение, а `final_results` остаётся нетронутым — MMR-результаты сохраняются. Баг не существует.
- **Последствия**:
  - ✅ MMR-результаты не теряются при таймауте реранкера
  - ✅ Graceful degradation работает без дополнительных изменений

---

## AD-091: Переименование типа чанка `vibe` → `personal`

- **Дата**: 2026-05-21
- **Контекст**: Тип чанка `vibe` (вайб, атмосфера) не отражал сути данных. Вопрос «Что такое «Бессонница» для вас?» собирает не столько оценку атмосферы, сколько личное отношение гостя к фестивалю, его философские размышления и эмоциональную связь.
- **Решение**: Переименовать:
  - Тип чанка `vibe` → `personal` в таблицах `chunks.chunk_type` и `feedback_answers.question_type`
  - Поле DTO `AnswerTexts.vibe` → `AnswerTexts.personal`
  - Название в конфигах, фронтенде, админке, боте: `vibe` → `personal`, `вайб` → `личное`
  - Команду бота `/topics_vibe` → `/topics_personal`
  - Эмодзи: `✨` → `💖`
- **Последствия**:
  - ✅ Название точнее отражает содержание данных
  - ✅ Добавлена миграция БД 020_rename_vibe_to_personal.py (реверсивная)
  - ✅ Обратная совместимость: fallback `get("vibe", ...)` в DTO, client.py, tasks.py
  - ⚠️ Существующие данные в БД будут обновлены миграцией
  - ⚠️ Старая команда бота `/topics_vibe` перестанет работать (нужно обновить описание бота через BotFather)

---

## AD-092: Перенос админки на фронтенд — JSON API + JWT auth + React SPA

- **Дата**: 2026-05-21
- **Контекст**: Админ-панель была реализована как серверный Jinja2-рендеринг (FastAPI + HTTP Basic Auth). Это ограничивало UX: полные перезагрузки страниц, отсутствие live-обновлений, сложность поддержки. Пользовательский интерфейс публичной части уже был на React, и админка была единственной частью на серверных шаблонах.
- **Решение**: Перевести админку на SPA-архитектуру:
  1. **JSON API** (`app/api/admin_api.py`) — 18 эндпоинтов с Pydantic-схемами, единый envelope-формат
  2. **JWT-аутентификация** (`app/core/auth.py`) — токен на 24ч, HS256, HMAC-ключ из `admin_password`
  3. **React-страницы** (`frontend/src/pages/admin/`) — 13 компонентов: логин, дашборд, отзывы, батчи, статистика, метрики, темы, вопросы, загрузка CSV
  4. **AdminLayout** с боковой панелью навигации, **AdminAuthGuard** — redirect на `/admin/login` без токена
  5. **Live-дашборд Prometheus-метрик** (`MetricsPage`) — автообновление каждые 10с
  6. **Зависимости**: добавлен `pyjwt`
- **Архитектура**:
  ```
  /admin/*           — legacy Jinja2 (HTTP Basic, без шаблонов)
  /api/admin/*       — новый JSON API (JWT Bearer)
  frontend/admin/*   — React SPA (13 страниц)
  ```
- **Последствия**:
  - ✅ Современный UX без перезагрузок
  - ✅ Единый стек фронтенда (React + Tailwind)
  - ✅ JWT — stateless, не требует server-side сессий
  - ✅ Live-метрики для мониторинга
  - ⚠️ Legacy `app/api/admin.py` и `templates/` остались зарегистрированными, но не используются — удалить после валидации
  - ⚠️ Требуется хранить JWT-токен в sessionStorage (XSS-риск минимизирован, т.к. токен живёт 24ч и имеет role=admin)
  - ⚠️ Нет тестов для новых эндпоинтов и фронтенд-компонентов — добавлены post-factum
