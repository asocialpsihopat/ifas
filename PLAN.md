# План реализации Insomnia Feedback Analysis System

## Этап 1: Структура проекта и конфигурация
- Структура директорий
- `pyproject.toml` с зависимостями
- `.env.example`, `config/settings.yaml`, `config/prompts.yaml`
- `Dockerfile` и `docker-compose.yml`
- Базовая конфигурация Alembic

## Этап 2: Модели БД и миграции
- SQLAlchemy модели: `raw_feedbacks`, `chunks`
- Alembic миграции с pgvector
- Репозитории
- **Тесты**: Unit-тесты моделей, тесты миграций

## Этап 3: LLM провайдер и сервисы
- Абстрактный LLM провайдер
- Реализация для DeepSeek
- Сервис эмбеддингов
- Сервис чанкинга
- **Тесты**: Unit-тесты провайдера (mocked), тесты парсинга ответов

## Этап 4: Celery задачи
- Задача обработки CSV
- Задача генерации чанков
- Задача генерации эмбеддингов
- **Тесты**: Unit-тесты задач (mocked), интеграционные тесты с Redis

## Этап 5: Telegram бот
- Обработчики команд
- RAG-движок
- Контекст разговора
- **Тесты**: Unit-тесты обработчиков, mock LLM/API

## Этап 6: Web-админка
- Эндпоинты загрузки CSV
- Просмотр и удаление отзывов
- HTTP Basic Auth
- **Тесты**: API тесты (pytest httpx), интеграционные

## Этап 7: Метрики, логирование, CI/CD
- Prometheus `/metrics`
- Structlog + python-json-logger
- Forgejo Actions workflow
- Sphinx документация
- **Тесты**: Тесты метрик, smoke-тесты

## Требования к тестам
- Фреймворк: pytest + pytest-asyncio
- LLM вызовы → мокать
- БД → SQLite в памяти для unit-тестов
- Redis → fakeredis для интеграционных
- `@pytest.mark.external` — для реальных LLM вызовов (исключить из CI)
- Целевое покрытие: 95%
