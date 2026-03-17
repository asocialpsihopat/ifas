# Insomnia Feedback Analysis System (IFAS)

Система анализа отзывов с фестиваля анимации "Бессонница".

## Возможности

- Загрузка CSV файлов с отзывами
- Автоматическое разбиение ответов на смысловые чанки (LLM)
- Анализ тональности и тематик
- Векторный поиск с помощью pgvector
- Telegram бот для вопросов организаторов
- Web-админка для управления данными и вопросами
- Кэширование вопросов с семантическим поиском похожих чанков
- Prometheus метрики

## Быстрый старт

### Требования

- Python 3.13+
- PostgreSQL 15+ с расширением pgvector
- Redis
- Telegram бот токен
- OpenRouter API ключ

### Установка

1. Клонировать репозиторий:
```bash
git clone <repo-url>
cd ifas
```

2. Создать `.env` файл:
```bash
cp .env.example .env
# Отредактировать .env с вашими настройками
```

3. Запустить с Docker Compose:
```bash
docker-compose up -d
```

### Ручная установка

1. Установить зависимости:
```bash
pip install -e ".[dev]"
```

2. Настроить базу данных:
```bash
# Создать базу данных с pgvector
psql -U postgres -c "CREATE DATABASE ifas;"
psql -U postgres -d ifas -c "CREATE EXTENSION vector;"
```

3. Запустить миграции:
```bash
alembic upgrade head
```

4. Запустить приложение:
```bash
# Запуск FastAPI
uvicorn app.core.main:app --host 0.0.0.0 --port 8000

# Запуск Celery worker (в отдельном терминале)
celery -A app.workers.celery worker --loglevel=info

# Запуск Telegram бота (в отдельном терминале)
python -m app.bot.main
```

## Использование

### Telegram бот

- `/help` — показать справку
- `/sources` — показать источники последнего ответа
- `/feedback_<id>` — показать полный отзыв по ID
- `/topics` — показать все темы с разбивкой по типам
- `/topic_praise` — темы из похвалы с сентиментом
- `/topic_problems` — темы из проблем с сентиментом
- `/topic_proposals` — темы из предложений
- `/topic_solutions` — темы из решений
- `/topic_philosophy` — темы из философии
- `/topic <название> [тип]` — детали конкретной темы
- Просто задайте вопрос о отзывах

### Web-админка

- Откройте `http://localhost:8000/admin`
- Войдите с учетными данными из `.env`
- Загрузите CSV файл с отзывами
- Просматривайте и удаляйте отзывы
- Перейдите на страницу `/admin/topics` для просмотра статистики по темам
- Перейдите на страницу `/admin/questions` для управления вопросами пользователей

## Структура проекта

```
ifas/
├── app/
│   ├── api/          # API эндпоинты
│   ├── bot/          # Telegram бот
│   ├── core/         # Конфигурация
│   ├── db/           # Модели БД и репозитории
│   ├── llm/          # LLM провайдеры
│   ├── services/     # Бизнес-логика
│   └── workers/      # Celery задачи
├── config/           # YAML конфигурации
├── tests/           # Тесты
├── templates/        # Jinja2 шаблоны
└── docs/            # Документация
```

## Разработка

### Запуск тестов

```bash
pytest tests/ -v --cov=app
```

### Linting

```bash
ruff check app/ tests/
```

## Лицензия

MIT
