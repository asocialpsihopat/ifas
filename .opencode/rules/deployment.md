# Развёртывание

## Docker

### Базовый образ
- Debian 13 (trixie) slim
- Python 3.13 (системный, Debian package)
- Пакеты устанавливаются в `dist-packages` (не `site-packages`)
- Все Dockerfile используют `dumb-init` как PID 1 для корректной обработки сигналов

### Multi-stage Dockerfile
1. **Stage builder**: установка зависимостей, копирование кода
2. **Stage production**: минимальный образ с `dist-packages`, без кэша pip

### Важные особенности Debian 13
- Использовать `python3` вместо `python`
- Копировать оба пути пакетов:
  - `/usr/local/lib/python3.13/dist-packages`
  - `/usr/lib/python3/dist-packages`
- **НЕ использовать** editable install (`-e .`) — ломает multi-stage сборку

## docker-compose (multi-file)

Проект использует раздельные compose-файлы для dev и prod окружений:

- `docker-compose.yml` — общие сервисы (без dev/prod-специфики)
- `docker-compose.dev.yml` — dev-специфика (порты, debug, frontend с прокси)
- `docker-compose.prod.yml` — **НЕ в git**. Production-специфика (Traefik labels, без портов)
- `docs/deployment/docker-compose.prod.example.yml` — пример для open source пользователей

### Сервисы (общие)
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
- В dev: `POSTGRES_HOST=db-test` (изолированная тестовая БД)
- В prod: `POSTGRES_HOST=db` (основная БД)
- В prod: Traefik (внешняя сеть `frontend`) — app и frontend на ней

### Nginx (frontend)
- `frontend/nginx.conf` — дефолтный dev-конфиг (с прокси `/api/` → app)
- `frontend/nginx.dev.conf` — то же, что nginx.conf (для явного переопределения)
- `frontend/nginx.prod.conf` — production-конфиг (только статика, без прокси). В production Traefik проксирует `/api/` напрямую на app

### Makefile таргеты
```bash
make dev-up          # docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
make dev-down        # остановка dev
make dev-logs        # логи dev
make dev-build       # пересборка dev (включает ONNX-экспорт, 2-5 мин при первом запуске)
make prod-up         # docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
make prod-down       # остановка prod
make prod-logs       # логи prod
make prod-build      # пересборка prod (без ONNX-экспорта)
```

### ONNX-экспорт реранкера

Модель `DiTy/cross-encoder-russian-msmarco` предварительно экспортируется в ONNX
при сборке Docker-образа **только на dev**. Управляется build arg `EXPORT_ONNX`:

- **Dev**: `docker-compose.dev.yml` передаёт `EXPORT_ONNX=true` → `tools/export_onnx.py`
  запускается в `Dockerfile.app`. Результат — `/app/models/dity-onnx/` внутри образа.
- **Prod**: build arg не задан → default `false` → шаг пропускается.
  ONNX-файлы предоставляются через bind mount `./hf_cache:/home/appuser/.cache/huggingface:ro`.
  Подробнее в `docs/deployment/traefik.md`.

Сборка без ONNX (например, для отладки):
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml build --build-arg EXPORT_ONNX=false app
```

## Переменные окружения

### Обязательные
| Переменная | Описание |
|---|---|
| `OPENAI_API_KEY` | API ключ для OpenRouter (LLM + эмбеддинги) |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL |
| `TELEGRAM_BOT_TOKEN` | Токен Telegram бота |
| `ADMIN_USERNAME` | Имя администратора (HTTP Basic Auth) |
| `ADMIN_PASSWORD` | Пароль администратора |

### Опциональные
| Переменная | По умолчанию | Описание |
|---|---|---|
| `POSTGRES_HOST` | `db` | Хост PostgreSQL |
| `POSTGRES_USER` | `ifas` | Пользователь PostgreSQL |
| `POSTGRES_DB` | `ifas` | Имя базы данных |
| `LLM_ENABLED` | `false` | Включить LLM-обработку |
| `LLM_DEBUG` | `false` | Сохранять debug-файлы (prompts, responses) |
| `DEBUG` | `false` | Режим отладки |
| `LOG_LEVEL` | `INFO` | Уровень логирования |

## Миграции Alembic

### Команды
```bash
# Применить все миграции (через docker)
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec app alembic upgrade head

# Создать новую миграцию
alembic revision --autogenerate -m "описание"

# Откатить последнюю миграцию
alembic downgrade -1

# Проверить текущее состояние
alembic current
```

### Порядок при первом запуске (dev)
1. `make dev-up` — запустить все сервисы
2. `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec app alembic upgrade head` — применить миграции

## Healthcheck
- Эндпоинт: `GET /health`
- Проверяет: подключение к БД + Redis
- Возвращает: `{"status": "healthy", "database": "connected", "redis": "connected"}` (200) или 503

## CORS
- Настроен через `app.add_middleware(CORSMiddleware, ...)` в `app/core/main.py`
- Разрешены все origin'ы (`*`) — для разработки. В production сузить через переменные окружения
