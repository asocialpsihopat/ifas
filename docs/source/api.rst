###############################################################################
# API Reference
###############################################################################

В этом разделе описаны все API эндпоинты Insomnia Feedback Analysis System.

Веб-админка
===========

Базовый URL: ``http://localhost:8000/admin``

Аутентификация
-------------

Используется HTTP Basic Auth. Учетные данные настраиваются через
переменные окружения ``ADMIN_USERNAME`` и ``ADMIN_PASSWORD``.

Эндпоинты
----------

``GET /``
~~~~~~~~~

Главная страница админ-панели.

**Ответ:**

.. code-block:: html

    <html>...</html>

``GET /feedbacks``
~~~~~~~~~~~~~~~~~~

Список отзывов с пагинацией и статистикой.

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

.. code-block:: html

    <html>...</html>

**Включает сводную статистику:**

- Всего отзывов
- Чанков создано
- Среднее количество чанков на отзыв
- Минимальное/максимальное время обработки

``GET /feedbacks/{feedback_id}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Просмотр деталей отзыва, включая стадию обработки.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - feedback_id
     - int
     - ID отзыва

**Ответ:**

- Данные отзыва (год, возраст, профессия, позиция, первичный/повторный)
- Ответы на вопросы по типам (personal, praise, problem, solution, proposal)
- Список чанков с типами, сентиментом, темами
- Стадия обработки (stage1, stage2, completed)

``POST /feedbacks/{feedback_id}/delete``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Удаление отзыва и связанных чанков.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - feedback_id
     - int
     - ID отзыва

**Ответ:** Redirect на страницу списка с сообщением

``POST /feedbacks/{feedback_id}/rechunk``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Полное переразбиение отзыва. Удаляет существующие чанки и запускает
многоэтапную обработку заново.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - feedback_id
     - int
     - ID отзыва

**Ответ:** Redirect на страницу деталей отзыва

**Требования:**
- LLM должен быть включён в конфигурации

``POST /feedbacks/{feedback_id}/retry-stage2``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Повторный запуск второго этапа обработки (детальный анализ) для отзыва.
Используется, когда этап 1 выполнен, но этап 2 не завершён.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - feedback_id
     - int
     - ID отзыва

**Ответ:** Redirect на страницу деталей отзыва

**Требования:**
- LLM должен быть включён
- Stage 2 должен быть включён в конфигурации
- Текущая стадия должна быть stage1 или completed (принудительный ре-run)

``POST /chunks/{chunk_id}/regenerate-embedding``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Перегенерация эмбеддинга для конкретного чанка.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - chunk_id
     - int
     - ID чанка

**Ответ:** Redirect на страницу отзыва с сообщением

``GET /upload``
~~~~~~~~~~~~~~~

Страница загрузки CSV.

**Ответ:**

.. code-block:: html

    <html>...</html>

``POST /upload``
~~~~~~~~~~~~~~~~

Загрузка CSV файла с отзывами.

**Параметры формы:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - file
     - file
     - CSV файл
   * - year
     - int
     - Год фестиваля

**Формат CSV:**
- Ожидаются колонки: возрастная группа, сфера деятельности, должность, ответы на вопросы
- Автоматически определяет, первый ли это визит респондента

**Ответ:** Redirect на страницу списка отзывов

``GET /topics``
~~~~~~~~~~~~~~~

Список всех тем (topics) с агрегированной статистикой.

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
     - Сортировка (total, topic_name, type)
   * - order
     - str
     - Направление (asc, desc)

**Ответ:**

- Таблица тем с количеством чанков и средним сентиментом
- Возможность фильтрации по типу

``GET /topics/{topic_name}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Детальная информация о конкретной теме.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - topic_name
     - str
     - Название темы (URL-encoded)
   * - type
     - str (опционально)
     - Фильтр по типу чанка
   * - page
     - int
     - Номер страницы

**Ответ:**

- Список связанных чанков с этой темой
- Фильтрация по типу чанка
- Пагинация

``GET /questions``
~~~~~~~~~~~~~~~~~

Список вопросов от пользователей Telegram бота.

**Ответ:**

- Таблица вопросов с датами и статистикой использования
- Количество найденных релевантных чанков

``POST /questions``
~~~~~~~~~~~~~~~~~~

Создание нового вопроса в базе.

**Параметры формы:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - text
     - str
     - Текст вопроса

**Ответ:** Redirect на страницу вопросов

**Поведение:**
- При наличии дубликата — показывает существующий вопрос
- Автоматически генерирует эмбеддинг для векторного поиска

``GET /questions/{question_id}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Детали вопроса и связанные чанки.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - question_id
     - int
     - ID вопроса
   * - type
     - str (опционально)
     - Фильтр по типу чанка

**Ответ:**

- Текст вопроса
- Список найденных релевантных чанков
- Увеличивает счётчик cache_hits

API отзывов
==========

**Внимание:** JSON API для отзывов (``/api/feedbacks``) в настоящее время не реализовано.
Роутер существует, но эндпоинты не определены. Для получения данных используйте
веб-админку ``/admin/feedbacks``.
      ],
      "total": 100,
      "limit": 50,
      "offset": 0
    }

``GET /api/feedbacks/{feedback_id}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Получение отзыва по ID.

**Параметры:**

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Параметр
     - Тип
     - Описание
   * - feedback_id
     - int
     - ID отзыва

**Ответ:**

.. code-block:: json

    {
      "id": 1,
      "year": 2025,
      "age": "18-24",
      "occupation": "IT",
      "position": "Руководитель",
      "first_time": true,
      "processing_stage": "completed",
      "answers": {
        "personal": "Ответ на вопрос про личное",
        "praise": "Ответ на вопрос про похвалу"
      },
      "chunks": [
        {
          "id": 1,
          "chunk_type": "praise",
          "text": "Текст чанка",
          "sentiment": 0.8,
          "topics": ["организация", "свет"]
        }
      ],
      "created_at": "2025-01-01T00:00:00Z"
    }

Метрики
=======

Базовый URL: ``http://localhost:8000``

``GET /metrics``
~~~~~~~~~~~~~~~~

Экспорт метрик Prometheus.

**Ответ:**

::

    # HELP ifas_feedbacks_processed_total Total number of processed feedbacks
    # TYPE ifas_feedbacks_processed_total counter
    ifas_feedbacks_processed_total 100
    
    # HELP ifas_chunks_created_total Total number of created chunks
    # TYPE ifas_chunks_created_total counter
    ifas_chunks_created_total 500
    
    # HELP ifas_rag_requests_total Total number of RAG requests
    # TYPE ifas_rag_requests_total counter
    ifas_rag_requests_total 50
    
    # HELP ifas_llm_requests_total Total number of LLM requests
    # TYPE ifas_llm_requests_total counter
    ifas_llm_requests_total 150
    
    # HELP ifas_errors_total Total number of errors
    # TYPE ifas_errors_total counter
    ifas_errors_total 5

**Основные метрики:**

- ``ifas_feedbacks_processed_total`` — всего обработано отзывов
- ``ifas_chunks_created_total`` — всего создано чанков
- ``ifas_rag_requests_total`` — всего RAG запросов
- ``ifas_llm_requests_total`` — всего запросов к LLM
- ``ifas_errors_total`` — всего ошибок
- ``ifas_llm_cost_usd_total`` — общая стоимость LLM в USD
- ``ifas_llm_tokens_total`` — всего использовано токенов

Здоровье
========

``GET /health``
~~~~~~~~~~~~~~~

Проверка здоровья приложения.

**Ответ:**

.. code-block:: json

    {
      "status": "healthy"
    }

Примеры использования API
=========================

Загрузка CSV через curl
-----------------------

.. code-block:: bash

    curl -X POST http://localhost:8000/admin/upload \
      -u admin:password \
      -F "file=@feedbacks.csv" \
      -F "year=2025"

Получение списка отзывов
------------------------

.. code-block:: bash

    curl http://localhost:8000/api/feedbacks?year=2025&limit=10

Получение деталей отзыва
------------------------

.. code-block:: bash

    curl http://localhost:8000/api/feedbacks/1

Проверка метрик
---------------

.. code-block:: bash

    curl http://localhost:8000/metrics

Проверка здоровья
----------------

.. code-block:: bash

    curl http://localhost:8000/health