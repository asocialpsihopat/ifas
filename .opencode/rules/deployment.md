# Развёртывание

## Docker

### Базовый образ
- Debian 13 (trixie) slim
- Python 3.13 (системный, Debian package)
- Пакеты устанавливаются в `dist-packages` (не `site-packages`)

### Multi-stage Dockerfile
1. **Stage builder**: установка зависимостей, копирование кода
2. **Stage production**: минимальный образ с `dist-packages`, без кэша pip

### Важные особенности Debian 13
- Использовать `python3` вместо `python`
- Копировать оба пути пакетов:
  - `/usr/local/lib/python3.13/dist-packages`
  - `/usr/lib/python3/dist-packages`
- **НЕ использовать** editable install (`-e .`) — ломает multi-stage сборку

## docker-compose.yml

### Сервисы
```yaml
services:
  app:        # FastAPI + Jinja2 админка
  db:         # PostgreSQL 17 + pgvector
  redis:      # Redis (брокер Celery, кэш, буферы)
  worker:     # Celery worker
  bot:        # Telegram бот (aiogram)
```

### Сеть
- Сервисы общаются через Docker network по именам (`db`, `redis`)
- DATABASE_URL: `postgresql+asyncpg://user:pass@db:5432/ifas`
- CELERY_BROKER_URL: `redis://redis:6379/0`

## Переменные окружения

### Обязательные
| Переменная | Описание |
|---|---|
| `OPENROUTER_API_KEY` | API ключ для OpenRouter (LLM + эмбеддинги) |
| `DATABASE_URL` | URL PostgreSQL (asyncpg) |
| `REDIS_HOST` | Хост Redis |
| `REDIS_PORT` | Порт Redis |
| `POSTGRES_HOST` | Хост PostgreSQL |
| `POSTGRES_USER` | Пользователь PostgreSQL |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL |
| `POSTGRES_DB` | Имя базы данных |
| `CELERY_BROKER_URL` | URL брокера Celery (Redis) |
| `TELEGRAM_BOT_TOKEN` | Токен Telegram бота |
| `ADMIN_USERNAME` | Имя администратора (HTTP Basic Auth) |
| `ADMIN_PASSWORD` | Пароль администратора |

### Опциональные
| Переменная | По умолчанию | Описание |
|---|---|---|
| `LLM_ENABLED` | `false` | Включить LLM-обработку |
| `LLM_DEBUG` | `false` | Сохранять debug-файлы (prompts, responses) |
| `DEBUG` | `false` | Режим отладки |
| `LOG_LEVEL` | `INFO` | Уровень логирования |

## Миграции Alembic

### Команды
```bash
# Применить все миграции
alembic upgrade head

# Создать новую миграцию
alembic revision --autogenerate -m "описание"

# Откатить последнюю миграцию
alembic downgrade -1

# Проверить текущее состояние
alembic current
```

### В Docker
```bash
docker compose exec app alembic upgrade head
```

### Порядок при первом запуске
1. `docker compose up -d db` — запустить PostgreSQL
2. Дождаться готовности БД
3. `docker compose exec app alembic upgrade head` — применить миграции
4. `docker compose up -d` — запустить остальные сервисы

## Healthcheck
- Эндпоинт: `GET /health`
- Проверяет: подключение к БД (`check_db_connection()`)
- Возвращает: `{"status": "ok"}` или `{"status": "error"}`
