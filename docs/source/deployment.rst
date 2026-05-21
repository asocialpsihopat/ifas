###############################################################################
# Развёртывание системы
###############################################################################

В этом разделе описаны способы развёртывания Insomnia Feedback Analysis System.

Требования
=========

Аппаратные требования
--------------------

Для MVP рекомендуется:

- **CPU:** 2 vCPU
- **RAM:** 4 GB
- **Disk:** 20 GB SSD

Программные требования
----------------------

- **OS:** Debian 13 (trixie) или Ubuntu 22.04+
- **Docker:** 24.0+
- **Docker Compose:** 2.0+
- **PostgreSQL:** 15+ с расширением pgvector
- **Redis:** 8.4+

Docker Compose развёртывание
===========================

Быстрый старт
--------------

1. Клонируйте репозиторий:

.. code-block:: bash

    git clone <repository-url>
    cd ifas

2. Создайте файл ``.env`` на основе примера:

.. code-block:: bash

    cp .env.example .env

3. Отредактируйте ``.env`` с вашими настройками:

.. code-block:: bash

    # Обязательные настройки
    OPENAI_API_KEY=your_api_key
    TELEGRAM_BOT_TOKEN=your_bot_token
    POSTGRES_PASSWORD=secure_password
    ADMIN_PASSWORD=admin_password

4. Запустите контейнеры:

.. code-block:: bash

    docker-compose up -d

5. Проверьте статус:

.. code-block:: bash

    docker-compose ps

Сервисы после запуска
---------------------

- **app** - FastAPI приложение: http://localhost:8000
- **worker** - Celery worker для асинхронных задач
- **bot** - Telegram бот (опционально)
- **db** - PostgreSQL: localhost:5432
- **db-test** - PostgreSQL для тестов: localhost:5433
- **redis** - Redis: localhost:6379

Примечание: админ-панель (React SPA) доступна через ``http://localhost:3000/admin``
(в dev-режиме через Nginx, который проксирует ``/api/admin/*`` на app).
JSON API админки доступен по ``http://localhost:8000/api/admin/*``.
Старая Jinja2-админка по ``/admin/*`` не используется.

Остановка системы
-----------------

.. code-block:: bash

    docker-compose down

Для удаления данных:

.. code-block:: bash

    docker-compose down -v

Ручная установка
===============

Установка зависимостей
---------------------

1. Установите Python 3.13:

.. code-block:: bash

    apt-get update
    apt-get install python3.13 python3.13-venv python3.13-dev

2. Создайте виртуальное окружение:

.. code-block:: bash

    python3.13 -m venv venv
    source venv/bin/activate

3. Установите зависимости:

.. code-block:: bash

    pip install -e ".[dev,docs]"

Настройка базы данных
---------------------

1. Установите PostgreSQL:

.. code-block:: bash

    apt-get install postgresql postgresql-contrib

2. Создайте базу данных и пользователя:

.. code-block:: bash

    sudo -u postgres psql
    
    CREATE DATABASE ifas;
    CREATE USER ifas WITH PASSWORD 'your_password';
    GRANT ALL PRIVILEGES ON DATABASE ifas TO ifas;

3. Включите расширение pgvector:

.. code-block:: bash

    psql -U ifas -d ifas -c "CREATE EXTENSION vector;"

4. Запустите миграции:

.. code-block:: bash

    alembic upgrade head

Настройка Redis
---------------

.. code-block:: bash

    apt-get install redis-server

Запуск приложения
-----------------

1. Запуск FastAPI:

.. code-block:: bash

    uvicorn app.core.main:app --host 0.0.0.0 --port 8000

2. Запуск Celery worker (в отдельном терминале):

.. code-block:: bash

    celery -A app.workers.celery worker --loglevel=info --concurrency=4

3. Запуск Telegram бота (в отдельном терминале):

.. code-block:: bash

    IFAS_API_BASE_URL=http://localhost:8000/api/v1 python -m app.bot.main

Примечание: бот больше не требует прямого доступа к БД или Redis.
Все данные получает через REST API (переменная ``IFAS_API_BASE_URL``).

Проверка работоспособности
==========================

1. Проверьте здоровье приложения:

.. code-block:: bash

    curl http://localhost:8000/health

Должно вернуться:

.. code-block:: json

    {"status": "healthy"}

2. Проверьте метрики:

.. code-block:: bash

    curl http://localhost:8000/metrics

Обновление системы
=================

1. Получите последние изменения:

.. code-block:: bash

    git pull

2. Пересоберите контейнеры:

.. code-block:: bash

    docker-compose build

3. Запустите миграции:

.. code-block:: bash

    docker-compose exec app alembic upgrade head

4. Перезапустите сервисы:

.. code-block:: bash

    docker-compose restart

ONNX экспорт реранкера
==========================

Модель ``DiTy/cross-encoder-russian-msmarco`` используется для реранкинга
результатов поиска. Для ускорения инференса она предварительно экспортируется
в ONNX формат.

**На dev:** экспорт выполняется при сборке Docker-образа через
``tools/export_onnx.py`` (build arg ``EXPORT_ONNX=true``).
Модель сохраняется в ``/app/models/dity-onnx/`` внутри образа.

**На prod:** build arg не задан, экспорт не выполняется.
ONNX-файлы предоставляются через bind mount
``./hf_cache:/home/appuser/.cache/huggingface:ro``.
Перенос выполняется вручную с dev-машины.

Подробнее: ``docs/deployment/traefik.md``.

Резервное копирование
====================

База данных
-----------

.. code-block:: bash

    pg_dump -U ifas ifas > backup_$(date +%Y%m%d).sql

Redis данные
------------

Redis содержит кэш и брокер Celery - обычно не требует резервного копирования.

Файлы конфигурации
------------------

Рекомендуется сохранить:

- ``.env`` - переменные окружения
- ``config/settings.yaml`` - настройки приложения
- ``config/prompts.yaml`` - промпты для LLM

Мониторинг
==========

Логи
----

Docker Compose:

.. code-block:: bash

    docker-compose logs -f app

Celery:

.. code-block:: bash

    docker-compose logs -f worker

Метрики Prometheus
-------------------

Метрики доступны по адресу: http://localhost:8000/metrics

Основные метрики:

- ``ifas_feedbacks_processed_total`` - всего обработано отзывов
- ``ifas_chunks_created_total`` - всего создано чанков
- ``ifas_topics_total`` - количество уникальных тем
- ``ifas_avg_chunks_per_feedback`` - среднее число чанков на отзыв
- ``ifas_rag_requests_total`` - всего RAG запросов
- ``ifas_llm_requests_total`` - всего запросов к LLM (с лейблами stage1/stage2)
- ``ifas_llm_cost_usd_total`` - общая стоимость LLM
- ``ifas_errors_total`` - всего ошибок
- ``ifas_database_errors_total`` - ошибок БД
- ``ifas_llm_request_duration_seconds`` - гистограмма длительности LLM запросов
- ``ifas_rag_request_duration_seconds`` - гистограмма длительности RAG запросов
- ``ifas_batch_buffer_size`` - размер Redis-буфера батчей
- ``ifas_celery_queue_length`` - длина очереди Celery

Масштабирование
===============

Для больших нагрузок:

1. Увеличьте количество Celery workers:
   
   .. code-block:: bash
   
       celery -A app.workers.celery worker --concurrency=8

2. Настройте количество соединений PostgreSQL в ``config/settings.yaml``:

   .. code-block:: yaml

       database:
         pool_size: 20
         max_overflow: 40

3. Используйте отдельный Redis для кэша и брокера
