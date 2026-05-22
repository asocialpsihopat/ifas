###############################################################################
# Конфигурация системы
###############################################################################

В этом разделе описаны параметры конфигурации Insomnia Feedback Analysis System (Spring 2026).

Переменные окружения (.env)
===========================

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Переменная
     - По умолчанию
     - Описание
   * - ``OPENAI_API_KEY``
     - *required*
     - API ключ для OpenRouter (LLM + эмбеддинги)
   * - ``LLM_ENABLED``
     - ``false``
     - Глобальный переключатель использования LLM
   * - ``POSTGRES_DB``
     - ``ifas``
     - Имя базы данных PostgreSQL
   * - ``POSTGRES_HOST``
     - ``db``
     - Хост PostgreSQL (в Docker: имя сервиса)
   * - ``POSTGRES_PASSWORD``
     - *required*
     - Пароль PostgreSQL
   * - ``POSTGRES_USER``
     - ``ifas``
     - Пользователь PostgreSQL
   * - ``REDIS_URL``
     - ``redis://redis:6379/0``
     - URL подключения к Redis (брокер и буфер)
   * - ``TELEGRAM_BOT_TOKEN``
     - *required*
     - Токен Telegram бота от @BotFather
   * - ``ADMIN_PASSWORD``
     - *required*
     - Пароль для JWT-аутентификации админки
   * - ``LLM_DEBUG``
     - ``false``
     - Сохранять debug-файлы (prompts, responses, reasoning)
   * - ``DEBUG``
     - ``false``
     - Режим отладки
   * - ``LOG_LEVEL``
     - ``INFO``
     - Уровень логирования

Настройки приложения (settings.yaml)
====================================

Все секции ``config/settings.yaml`` валидируются через **Pydantic** (17 моделей).
Базовый класс ``SettingsSection(BaseModel)`` обеспечивает backward-compat
(``.get()``, ``__getitem__``, ``__contains__``, ``__iter__``, ``.items()``).

Векторный поиск (vector)
------------------------

.. code-block:: yaml

    vector:
      index_type: "hnsw"
      hnsw:
        m: 32              # Количество связей в графе
        ef_construction: 128  # Размер динамического списка при построении
        ef_search: 200     # Точность при поиске (SET LOCAL перед каждым поиском)

Параметр ``ef_search`` применяется через ``SET LOCAL hnsw.ef_search`` перед
каждым векторным поиском (не требует перестроения индекса).

Параметры LLM (llm)
-------------------

Система использует **OpenRouter** как основной шлюз: ``https://openrouter.ai/api/v1``.

.. code-block:: yaml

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
      embedding:
        model: "qwen/qwen3-embedding-8B"
        dimension: 1024

*   **Stage 1**: базовое чанкирование (разбиение на чанки, сентимент, темы).
*   **Stage 2**: детальный анализ (заголовки, детальные темы, сводка).
*   **Эмбеддинги**: Размерность **1024** с инструкционными префиксами (настраиваются в ``config/settings.yaml:embedding``).

Динамический батчинг (batch_processing)
--------------------------------------

.. code-block:: yaml

    batch_processing:
      max_batch_tokens: 8000
      reserve_tokens_for_response: 6000
      batch_timeout_seconds: 30
      token_estimation_method: "tiktoken"

*   ``max_batch_tokens``: Лимит токенов на один API запрос (рекомендуется 8000-12000).
*   ``batch_timeout_seconds``: Максимальное время ожидания отзыва в буфере Redis.
*   ``reserve_tokens_for_response``: Резерв для генерации длинных JSON-ответов.

Celery
------

.. code-block:: yaml

    celery:
      worker_concurrency: 4
      worker_prefetch_multiplier: 1

Доступ к БД в Celery-задачах — через контекстный менеджер ``worker_session``
(создаёт изолированный engine, ``engine.dispose()`` при выходе).

Промпты (prompts.yaml)
======================

Файл ``config/prompts.yaml`` содержит все шаблоны промптов для LLM:

* ``system_prompt`` — системный промпт
* ``stage1.*`` — промпты для Stage 1
* ``stage2.*`` — промпты для Stage 2
* Загружается отдельно от settings.yaml через ``AppSettings.prompts``

Мониторинг
==========

Система экспортирует метрики в формате Prometheus на эндпоинт ``/metrics``.

**Основные метрики:**
*   ``ifas_feedbacks_processed_total`` — количество обработанных отзывов
*   ``ifas_chunks_created_total`` — количество созданных чанков
*   ``ifas_topics_total`` — количество уникальных тем
*   ``ifas_rag_queries_total`` — RAG-запросы
*   ``ifas_avg_chunks_per_feedback`` — среднее число чанков на отзыв
*   ``ifas_llm_requests_total`` — LLM запросы (с лейблами stage1/stage2/chat/embedding)
*   ``ifas_llm_request_duration_seconds`` — гистограмма длительности LLM запросов
*   ``ifas_llm_tokens_reasoning_total`` — reasoning токены
*   ``ifas_llm_cost_total`` — стоимость LLM запросов в USD
*   ``ifas_errors_total`` — общее количество ошибок
*   ``ifas_batch_buffer_size`` — размер Redis-буфера батчей
*   ``ifas_celery_queue_length`` — длина очереди Celery
