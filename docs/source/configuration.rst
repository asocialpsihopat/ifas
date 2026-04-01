###############################################################################
# Конфигурация системы
###############################################################################

В этом разделе описаны все параметры конфигурации Insomnia Feedback Analysis System.

Переменные окружения
====================

Основные настройки
------------------

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Переменная
     - По умолчанию
     - Описание
   * - ``OPENAI_API_KEY``
     - *required*
     - API ключ DeepSeek или OpenAI
   * - ``OPENAI_BASE_URL``
     - ``https://api.deepseek.com/v1``
     - Базовый URL API
   * - ``OPENAI_MODEL``
     - ``deepseek-chat``
     - Модель для чата (используется Stage 1)
   * - ``OPENAI_EMBEDDING_MODEL``
     - ``Qwen/Qwen3-Embedding-8B``
     - Модель для эмбеддингов

PostgreSQL
-----------

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Переменная
     - По умолчанию
     - Описание
   * - ``POSTGRES_HOST``
     - ``localhost``
     - Хост PostgreSQL
   * - ``POSTGRES_PORT``
     - ``5432``
     - Порт PostgreSQL
   * - ``POSTGRES_USER``
     - ``ifas``
     - Имя пользователя
   * - ``POSTGRES_PASSWORD``
     - *required*
     - Пароль пользователя
   * - ``POSTGRES_DB``
     - ``ifas``
     - Имя базы данных

Redis
-----

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Переменная
     - По умолчанию
     - Описание
   * - ``REDIS_HOST``
     - ``localhost``
     - Хост Redis
   * - ``REDIS_PORT``
     - ``6379``
     - Порт Redis
   * - ``REDIS_DB``
     - ``0``
     - Номер базы данных

Telegram
--------

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Переменная
     - По умолчанию
     - Описание
   * - ``TELEGRAM_BOT_TOKEN``
     - *required*
     - Токен Telegram бота

Админ-панель
------------

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Переменная
     - По умолчанию
     - Описание
   * - ``ADMIN_USERNAME``
     - ``admin``
     - Имя пользователя для HTTP Basic Auth
   * - ``ADMIN_PASSWORD``
     - *required*
     - Пароль администратора

Приложение
----------

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Переменная
     - По умолчанию
     - Описание
   * - ``APP_HOST``
     - ``0.0.0.0``
     - Хост для запуска
   * - ``APP_PORT``
     - ``8000``
     - Порт для запуска
   * - ``DEBUG``
     - ``false``
     - Режим отладки
   * - ``LOG_LEVEL``
     - ``INFO``
     - Уровень логирования

Конфигурационные файлы
======================

config/settings.yaml
--------------------

Основные настройки приложения:

.. code-block:: yaml

    app:
      name: "Insomnia Feedback Analysis System"
      version: "0.1.0"
      debug: false
      host: "0.0.0.0"
      port: 8000

    database:
      pool_size: 10        # Размер пула соединений
      max_overflow: 20     # Максимальное количество дополнительных соединений
      pool_timeout: 30      # Таймаут ожидания соединения
      pool_recycle: 3600   # Пересоздание соединений (секунды)
      echo: false          # Логирование SQL запросов

    vector:
      dimension: 1024       # Размерность эмбеддингов (Qwen3-Embedding-8B)
      index_type: "hnsw"    # Тип индекса
      hnsw:
        m: 16              # Количество связей
        ef_construction: 64
        ef_search: 40

    rag:
      top_k: 10            # Количество чанков для RAG
      conversation_history_limit: 5
      insufficient_data_message: "Извините, у меня недостаточно данных..."

    csv:
      encoding: "utf-8"
      delimiter: ","
      batch_size: 20
      # Соответствие типа вопроса к тексту вопроса в CSV
      questions:
        vibe: "Что такое «Бессонница» для вас?"
        praise: "Что на «Бессоннице—2025» было сделано особенно круто?"
        problem: "Что на «Бессоннице—2025» вам категорически не понравилось?"
        solution: "Есть ли у вас понимание, как именно можно решить проблемы?"
        proposal: "Есть ли у вас новые идеи для фестиваля на следующий год?"

    processing:
      # Управление этапами обработки
      stage1_enabled: true     # Включить этап 1 (базовое разбиение)
      stage2_enabled: true     # Включить этап 2 (детальный анализ)
      
      # Модели для каждого этапа
      stage1_model: "deepseek/deepseek-chat"
      stage2_model: "deepseek/deepseek-r1-0528"
      
      # Параметры Stage 1
      stage1_temperature: 0.3
      stage1_reasoning_effort: "low"
      stage1_max_tokens: 16384
      stage1_max_completion_tokens: 8192
      
      # Параметры Stage 2
      stage2_temperature: 0.5
      stage2_reasoning_effort: "high"
      stage2_max_tokens: 16384
      stage2_max_completion_tokens: 8192
      
      # Пакетная обработка
      chunk_batch_size: 1
      embedding_batch_size: 32

    # Динамический батчинг для Stage1
    batch_processing:
      max_batch_tokens: 12000         # макс. токенов в батче
      reserve_tokens_for_response: 4000  # резерв для ответа LLM
      batch_timeout_seconds: 30        # таймаут flush буфера
      token_estimation_method: "tiktoken"  # tiktoken или chars

    metrics:
      enabled: true
      endpoint: "/metrics"

    logging:
      format: "json"      # json или text
      level: "INFO"       # DEBUG, INFO, WARNING, ERROR

    # Визуальные настройки для UI
    colors:
      chunks:
        proposal: "#3b82f6"   # синий
        solution: "#14b8a6"   # бирюзовый
        vibe: "#f97316"      # оранжевый
        sentiment:
          positive: "#22c55e"  # зелёный
          neutral: "#6b7280"  # серый
          negative: "#ef4444" # красный

    emojis:
      praise: "👏"
      problem: "😡"
      proposal: "💡"
      solution: "🛠️"
      vibe: "✨"

    # Настройки эмбеддингов
    embedding:
      use_instruction_prefix: true
      chunk_instructions:
        praise: "This is a positive feedback or compliment about the festival."
        problem: "This describes a problem, complaint, or issue."
        solution: "This suggests a solution or improvement idea."
        proposal: "This proposes a new idea for future festivals."
        vibe: "This reflects the overall atmosphere or feeling about the festival."

config/prompts.yaml
-------------------

Промпты для LLM используют многоэтапную архитектуру:

.. code-block:: yaml

    # Общая преамбула для всех промптов
    common:
      preamble: |
        Ты — эксперт по анализу обратной связи с фестивалей.
        Твоя задача — обработать ответы респондентов фестиваля "Бессонница".
        Отвечай на русском языке.

    # Этап 1: Базовое разбиение
    chunking_stage1:
      system: |
        Разбей ответы на смысловые чанки...
        Верни результат через функцию stage1_chunking.
      user_template: |
        Обработай отзывы. Верни данные через функцию stage1_chunking.
        {feedbacks}

    # Этап 2: Детальный анализ
    chunking_stage2:
      system: |
        На основе предварительного анализа выполни детальный анализ...
        Верни результат через функцию stage2_analysis.
      user_template: |
        Выполни детальный анализ отзывов. Верни данные через функцию stage2_analysis.
        {feedbacks}

    # RAG промпт для Telegram бота
    rag:
      system: |
        Ты — ассистент для организаторов фестиваля "Бессонница".
        Отвечай только на основе предоставленных фрагментов.
      user_template: |
        Контекст: {context}
        История: {history}
        Вопрос: {question}

Управление этапами обработки
=============================

Включение/отключение этапов:

.. code-block:: yaml

    processing:
      stage1_enabled: true   # Базовое разбиение на чанки
      stage2_enabled: true   # Детальный анализ

- ``stage1_enabled: false`` — пропустить этап 1, использовать старую логику
- ``stage2_enabled: false`` — пропустить этап 2, сохранять только базовые данные

Динамический батчинг
-------------------

Система использует динамический батчинг для оптимизации обработки отзывов:

- **FFD алгоритм**: для CSV загрузки группирует отзывы по токенам
- **Redis буфер**: для потоковой обработки накапливает отзывы

.. code-block:: yaml

    batch_processing:
      max_batch_tokens: 12000         # общий лимит батча
      reserve_tokens_for_response: 4000  # для ответа LLM
      batch_timeout_seconds: 30        # flush по таймауту
      token_estimation_method: "tiktoken"  # tiktoken или chars

Параметры:

- ``max_batch_tokens``: максимальное количество токенов в одном батче (включая overhead)
- ``reserve_tokens_for_response``: резерв для ответа LLM
- ``batch_timeout_seconds``: через сколько секунд отправлять буфер
- ``token_estimation_method``: ``tiktoken`` (точный) или ``chars`` (отладка)

Отладка:
- Логи этапов сохраняются в ``debug/stage1/`` и ``debug/stage2/``
- Каждый файл содержит prompt, response, reasoning (для R1 модели) и полные данные

Настройка LLM провайдера
=========================

DeepSeek (по умолчанию)
-----------------------

Наиболее экономичный вариант:

.. code-block:: bash

    OPENAI_API_KEY=sk-...
    OPENAI_BASE_URL=https://api.deepseek.com/v1
    OPENAI_MODEL=deepseek-chat

Yandex GPT
-----------

Для использования Yandex Cloud:

.. code-block:: bash

    OPENAI_API_KEY=<yandex-token>
    OPENAI_BASE_URL=https://llm.api.cloud.yandex.net/llm/v1alpha
    OPENAI_MODEL=yandexgpt

OpenAI
------

Для использования OpenAI:

.. code-block:: bash

    OPENAI_API_KEY=sk-...
    OPENAI_BASE_URL=https://api.openai.com/v1
    OPENAI_MODEL=gpt-4o-mini

Настройка индекса pgvector
==========================

Для небольшого количества чанков (<10,000):

.. code-block:: sql

    CREATE INDEX chunks_embedding_idx ON chunks 
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

Для большого количества:

.. code-block:: sql

    CREATE INDEX chunks_embedding_idx ON chunks 
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 32, ef_construction = 128);

Безопасность
============

1. Используйте сложные пароли
2. Не commitьте ``.env`` в репозиторий
3. Используйте HTTPS в production
4. Ограничьте доступ к админ-панели по IP
5. Регулярно обновляйте зависимости