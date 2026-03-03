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

Список отзывов с пагинацией.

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

**Ответ:**

.. code-block:: html

    <html>...</html>

``GET /feedbacks/{feedback_id}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Просмотр деталей отзыва.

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

.. code-block:: html

    <html>...</html>

``POST /feedbacks/{feedback_id}/delete``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Удаление отзыва.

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

**Ответ:** Redirect на страницу списка

``GET /upload``
~~~~~~~~~~~~~~~

Страница загрузки CSV.

**Ответ:**

.. code-block:: html

    <html>...</html>

``POST /upload``
~~~~~~~~~~~~~~~

Загрузка CSV файла.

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

**Ответ:** Redirect на страницу списка

API отзывов
===========

Базовый URL: ``http://localhost:8000/api/feedbacks``

``GET /api/feedbacks``
~~~~~~~~~~~~~~~~~~~~~~

Получение списка отзывов (JSON API).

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
   * - limit
     - int
     - Количество (по умолчанию: 50)
   * - offset
     - int
     - Смещение (по умолчанию: 0)

**Ответ:**

.. code-block:: json

    {
      "items": [
        {
          "id": 1,
          "year": 2025,
          "age": "18-24",
          "job_field": "IT",
          "position": "Руководитель",
          "created_at": "2025-01-01T00:00:00Z"
        }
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
      "job_field": "IT",
      "position": "Руководитель",
      "answers": {
        "Вопрос": "Ответ"
      },
      "created_at": "2025-01-01T00:00:00Z"
    }

Метрики
=======

Базовый URL: ``http://localhost:8000``

``GET /metrics``
~~~~~~~~~~~~~~~

Экспорт метрик Prometheus.

**Ответ:**

::

    # HELP ifas_feedbacks_processed_total Total number of processed feedbacks
    # TYPE ifas_feedbacks_processed_total counter
    ifas_feedbacks_processed_total 100
    ...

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

Telegram бот
============

Команды бота описаны в разделе :doc:`../user_manual`.

Примеры использования API
=======================

Загрузка CSV через curl
----------------------

.. code-block:: bash

    curl -X POST http://localhost:8000/admin/upload \
      -u admin:password \
      -F "file=@feedbacks.csv" \
      -F "year=2025"

Получение списка отзывов
------------------------

.. code-block:: bash

    curl http://localhost:8000/api/feedbacks?year=2025&limit=10

Проверка метрик
---------------

.. code-block:: bash

    curl http://localhost:8000/metrics
