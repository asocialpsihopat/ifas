###############################################################################
# Конфигурация системы
###############################################################################

В этом разделе описаны все параметры конфигурации Insomnia Feedback Analysis System.

Переменные окружения
===================

Основные настройки
-----------------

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
     - Модель для чата
   * - ``OPENAI_EMBEDDING_MODEL``
     - ``text-embedding-3-small``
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
=====================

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
      max_overflow: 20    # Максимальное количество дополнительных соединений
      pool_timeout: 30    # Таймаут ожидания соединения
      pool_recycle: 3600  # Пересоздание соединений (секунды)
      echo: false         # Логирование SQL запросов

    vector:
      dimension: 1536      # Размерность эмбеддингов
      index_type: "hnsw"   # Тип индекса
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

    processing:
      chunk_batch_size: 20
      embedding_batch_size: 50
      celery_concurrency: 4

    metrics:
      enabled: true
      endpoint: "/metrics"

    logging:
      format: "json"      # json или text
      level: "INFO"       # DEBUG, INFO, WARNING, ERROR

config/prompts.yaml
-------------------

Промпты для LLM:

.. code-block:: yaml

    chunking:
      system: |
        Ты — эксперт по анализу обратной связи...
      user_template: |
        Ответ респондента на вопрос "{question}": ...

    philosophy:
      system: |
        Ты — эксперт по анализу философских метафор...
      user_template: |
        Ответ респондента на вопрос "Что такое «Бессонница» для вас?": ...

    rag:
      system: |
        Ты — ассистент для организаторов фестиваля...
      user_template: |
        Контекст: {context}
        История: {history}
        Вопрос: {question}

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
