###############################################################################
# Telegram бот
###############################################################################

Telegram бот предоставляет организаторам фестиваля быстрый доступ к аналитике
отзывов через удобный интерфейс мессенджера.

Архитектура
============

Бот — тонкий REST API клиент. Он не имеет прямого доступа к БД, Redis или LLM.
Все данные получает через HTTP-запросы к REST API ``/api/v1/``.

::

    handlers.py ──→ BotAPIClient (httpx, 3 retries) ──→ REST API /api/v1/
    main.py ──→ init_client() ──→ Settings.IFAS_API_BASE_URL

Команды
=======

======= =========================== ================
Команда Описание                    Хендлер
======= =========================== ================
/start  Приветствие                 ``cmd_start``
/help   Справка                     ``cmd_help``
/feedback_<id> Отзыв по ID (ссылка)``cmd_feedback_underscore``
/feedback <id> Отзыв по ID (вручную) ``cmd_feedback_space``
/topics Все темы с разбивкой        ``cmd_topics``
/topics_praise Темы в похвале       ``cmd_topic_praises``
/topics_problem Темы в проблемах    ``cmd_topic_problems``
/topics_proposal Темы в предложениях ``cmd_topic_proposals``
/topics_solution Темы в решениях    ``cmd_topic_solutions``
/topics_personal Темы в личном          ``cmd_topics_personal``
/topic <name> [type] Детали темы    ``cmd_topic``
/search <query> Поиск по чанкам     ``cmd_search``
======= =========================== ================

Клиент API
===========

``BotAPIClient`` (``app/bot/client.py``) — HTTP-клиент с retry-логикой:

* **3 попытки** на таймаут/502/503 с логированием
* Кастомные исключения ``BotAPIError`` с ``status_code`` и ``message``
* Методы: ``get_feedback``, ``get_topics_summary``, ``get_chunks_by_topic``, ``search``

Пример использования:

.. code-block:: python

    from app.bot.client import get_client, BotAPIError

    client = get_client()
    try:
        data = await client.get_feedback(123)
    except BotAPIError as e:
        if e.status_code == 404:
            await message.answer("Отзыв не найден.")

Метрики Prometheus
==================

Бот экспортирует следующие метрики:

* ``bot_commands_total{command="..."}`` — счётчик выполненных команд
* ``bot_api_errors_total{endpoint="...", error_type="..."}`` — ошибки API
* ``bot_api_duration_seconds{endpoint="..."}`` — гистограмма длительности запросов

Развёртывание
=============

Бот запускается отдельным Docker-контейнером:

.. code-block:: bash

    docker compose up -d bot

Необходимые переменные окружения:

* ``TELEGRAM_BOT_TOKEN`` — токен бота от @BotFather
* ``IFAS_API_BASE_URL`` — URL REST API (например, ``http://app:8000/api/v1``)

Бот не требует доступа к PostgreSQL, Redis или LLM-провайдеру.
