###############################################################################
# API Reference
###############################################################################

В этом разделе описаны все API эндпоинты Insomnia Feedback Analysis System.

JSON Admin API
==============

Базовый URL: ``/api/admin``

Аутентификация
--------------

Используется JWT Bearer Token. Токен получается через ``POST /api/admin/login``
с паролем из переменной окружения ``ADMIN_PASSWORD``. Токен живёт 24 часа.

**Получение токена:**

.. code-block:: bash

    curl -X POST http://localhost:8000/api/admin/login \
      -H "Content-Type: application/json" \
      -d '{"password": "your-password"}'

**Ответ:**

.. code-block:: json

    {
      "access_token": "eyJhbGciOiJIUzI1NiIs...",
      "token_type": "bearer",
      "role": "admin",
      "expires_in": 86400
    }

**Использование токена:**

.. code-block:: bash

    curl http://localhost:8000/api/admin/ping \
      -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIs..."

Эндпоинты
---------

``GET /api/admin/ping``
~~~~~~~~~~~~~~~~~~~~~~~

Проверка валидности JWT-токена.

**Ответ:**

.. code-block:: json

    {"status": "ok", "role": "admin"}

``POST /api/admin/login``
~~~~~~~~~~~~~~~~~~~~~~~~~

Аутентификация и получение JWT-токена. См. секцию "Аутентификация" выше.

``GET /api/admin/feedbacks``
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Список отзывов с пагинацией и сортировкой.

**Параметры запроса:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - year
     - int (опционально)
     - Фильтр по году
   * - page
     - int
     - Номер страницы (по умолчанию: 1)
   * - sort
     - str
     - Поле для сортировки (id, created_at, year)
   * - order
     - str
     - Направление сортировки (asc, desc)

**Ответ:**

.. code-block:: json

    {
      "items": [
        {
          "id": 1,
          "year": 2025,
          "age": "25-34",
          "occupation": "IT",
          "overall_sentiment": 0.75,
          "processing_stage": "completed",
          "chunks_count": 3,
          "batch_id": 1
        }
      ],
      "pagination": {
        "total": 250,
        "page": 1,
        "per_page": 100,
        "total_pages": 3
      }
    }

``GET /api/admin/feedbacks/{feedback_id}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Детальный просмотр отзыва с ответами, чанками и темами.

**Ответ:**

.. code-block:: json

    {
      "feedback": { "id": 1, ... },
      "answers": [ { "id": 1, "question_type": "personal", ... } ],
      "answers_by_type": { "personal": {...}, "praise": {...} },
      "chunks": [ { "id": 1, "chunk_type": "problem", "topics": ["еда"], ... } ],
      "questions_map": { "personal": "Что такое Бессонница для вас?" },
      "emojis": { "praise": "👍" },
      "chunk_type_names": { "praise": "Похвала" }
    }

``POST /api/admin/feedbacks/{feedback_id}/delete``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Удаление отзыва и связанных чанков (cascade).

**Ответ:** ``{"success": true, "message": "Отзыв удалён"}``

``POST /api/admin/feedbacks/{feedback_id}/rechunk``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Полное переразбиение отзыва. Удаляет существующие чанки и запускает
многоэтапную обработку заново через Celery.

**Требования:** LLM должен быть включён в конфигурации.

**Ответ:** ``{"success": true, "message": "Переразбиение запущено"}``

``POST /api/admin/feedbacks/{feedback_id}/retry-stage2``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Повторный запуск второго этапа обработки для отзыва.
Требуется, чтобы текущая стадия была ``stage1``.

**Требования:** LLM включён, Stage 2 включён, текущая стадия = stage1.

**Ответ:** ``{"success": true, "message": "Stage 2 запущен"}``

``POST /api/admin/chunks/{chunk_id}/regenerate-embedding``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Сброс эмбеддинга чанка и запуск перегенерации через Celery.

**Требования:** LLM включён.

**Ответ:** ``{"success": true, "message": "Перегенерация эмбеддинга запущена"}``

``GET /api/admin/batches``
~~~~~~~~~~~~~~~~~~~~~~~~~

Список батчей LLM-обработки с суммарной статистикой.

**Параметры:** year (int, опционально) — фильтр по году.

**Ответ:**

.. code-block:: json

    {
      "items": [
        {
          "id": 1,
          "stage": "stage1",
          "status": "completed",
          "batch_count": 5,
          "total_chunks": 15,
          "model": "deepseek/deepseek-v4-flash",
          "prompt_tokens": 1000,
          "completion_tokens": 500,
          "cost": 0.05,
          "duration_ms": 12000
        }
      ],
      "total": 1,
      "summary": { "batches_count": 1, "total_feedbacks": 50, ... }
    }

``GET /api/admin/batches/{batch_id}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Детали батча с отзывами и чанками.

**Ответ:** BatchDetailItem с вложенными feedbacks и feedback_chunks.

``GET /api/admin/stats``
~~~~~~~~~~~~~~~~~~~~~~~

Агрегированная статистика по батчам (all, stage1, stage2).

**Ответ:**

.. code-block:: json

    {
      "all": { "batches_count": 10, "total_feedbacks": 100, "total_chunks": 300, "tokens_stats": {...}, "cost_stats": {...} },
      "stage1": { ... },
      "stage2": { ... }
    }

``GET /api/admin/topics``
~~~~~~~~~~~~~~~~~~~~~~~~

Список тем с агрегированной статистикой. Поддерживает фильтрацию по типу чанка.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - type
     - str (опционально)
     - Фильтр по типу чанка (praise, problem, proposal, solution, personal)
   * - page
     - int
     - Номер страницы
   * - sort
     - str
     - Сортировка (count, topic, median_sentiment)
   * - order
     - str
     - Направление (asc, desc)

**Ответ:**

.. code-block:: json

    {
      "topics": [{"topic": "еда", "count": 15, "median_sentiment": -0.2, "praise": 3, "problem": 8, ...}],
      "filtered_topics": [...] или null,
      "pagination": { "total": 50, "page": 1, "per_page": 30, "total_pages": 2 },
      "totals": { "total": 100, "praise": 30, "problem": 25, ... },
      "current_type": null
    }

``GET /api/admin/topics/{topic_name}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Чанки, связанные с указанной темой.

**Параметры:** type, page (50 per page).

**Ответ:** Список чанков с типом, сентиментом, текстом.

``GET /api/admin/questions``
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Список кэшированных вопросов пользователей.

**Ответ:**

.. code-block:: json

    {
      "questions": [
        { "id": 1, "text": "Какие проблемы с едой?", "cache_hits": 5, "created_at": "2025-01-01T00:00:00Z" }
      ]
    }

``POST /api/admin/questions``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Создание нового вопроса. При дубликате возвращает существующий.

**Тело запроса:** ``{"text": "Текст вопроса"}``

**Ответ:**

.. code-block:: json

    { "success": true, "duplicate": false, "question_id": 10, "message": "Вопрос создан" }

``GET /api/admin/questions/{question_id}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Детали вопроса с похожими чанками (векторный поиск, top-50).

**Ответ:** Вопрос + список чанков со скорами similarity.

``POST /api/admin/upload``
~~~~~~~~~~~~~~~~~~~~~~~~~

Загрузка CSV-файла с отзывами.

**Параметры формы:** file (CSV, макс. 50 МБ), year (int).

**Формат CSV:** возрастная группа, сфера деятельности, должность, ответы на вопросы.

**Ответ:** ``{"success": true, "message": "CSV-файл принят к обработке", "year": 2025}``

``GET /api/admin/metrics``
~~~~~~~~~~~~~~~~~~~~~~~~~

Live-метрики Prometheus в JSON-формате для дашборда.

**Ответ:**

.. code-block:: json

    {
      "feedbacks_processed": 100,
      "chunks_created": 500,
      "topics_total": 50,
      "avg_chunks_per_feedback": 3.2,
      "llm_requests": 150,
      "llm_cost_total": 2.5,
      "errors_total": 5,
      "celery_queue_length": 0,
      "batch_buffer_size": 3
    }

Legacy Admin (Jinja2)
=====================

**Внимание:** Старая админ-панель на Jinja2-шаблонах (`/admin/*`) зарегистрирована,
но не используется. Все функции доступны через JSON Admin API + React SPA.

Базовый URL: ``http://localhost:8000/admin`` (устаревший)

Аутентификация: HTTP Basic Auth (переменные ``ADMIN_USERNAME``, ``ADMIN_PASSWORD``).

Метрики Prometheus
==================

``GET /metrics``
~~~~~~~~~~~~~~~~

Экспорт метрик Prometheus в текстовом формате.

**Основные метрики:**

- ``ifas_feedbacks_processed_total`` — всего обработано отзывов
- ``ifas_chunks_created_total`` — всего создано чанков
- ``ifas_topics_total`` — количество уникальных тем
- ``ifas_rag_requests_total`` — всего RAG запросов
- ``ifas_llm_requests_total`` — всего запросов к LLM (с лейблами stage1/stage2)
- ``ifas_llm_cost_usd_total`` — общая стоимость LLM в USD
- ``ifas_llm_tokens_total`` — всего использовано токенов
- ``ifas_errors_total`` — всего ошибок
- ``ifas_database_errors_total`` — ошибок БД
- ``ifas_llm_request_duration_seconds`` — гистограмма длительности LLM запросов
- ``ifas_rag_request_duration_seconds`` — гистограмма длительности RAG запросов
- ``ifas_batch_buffer_size`` — размер Redis-буфера батчей

Здоровье
========

``GET /health``
~~~~~~~~~~~~~~~

Проверка здоровья приложения (БД + Redis).

**Ответ:**

.. code-block:: json

    {
      "status": "healthy",
      "database": "connected",
      "redis": "connected"
    }

Примеры использования API
=========================

Загрузка CSV через curl (новый API):

.. code-block:: bash

    TOKEN=$(curl -s -X POST http://localhost:8000/api/admin/login \
      -H "Content-Type: application/json" \
      -d '{"password": "your-password"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
    curl -X POST http://localhost:8000/api/admin/upload \
      -H "Authorization: Bearer $TOKEN" \
      -F "file=@feedbacks.csv" \
      -F "year=2025"

Получение списка отзывов:

.. code-block:: bash

    curl http://localhost:8000/api/admin/feedbacks?page=1 \
      -H "Authorization: Bearer $TOKEN"

Проверка метрик:

.. code-block:: bash

    curl http://localhost:8000/metrics

Проверка здоровья:

.. code-block:: bash

    curl http://localhost:8000/health
