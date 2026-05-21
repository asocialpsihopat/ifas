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
  app:        # FastAPI (JSON API + публичные эндпоинты)
  db:         # PostgreSQL 17 + pgvector
  redis:      # Redis (брокер Celery, кэш, буферы)
  worker:     # Celery worker
  bot:        # Telegram бот (aiogram)
```

### Dev-специфичные сервисы (docker-compose.dev.yml)
- `frontend` — React SPA (nginx, порт 3000). Строится из `frontend/Dockerfile`.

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
make dev-build       # пересборка dev (быстрая — ONNX из bind mount ./onnx_cache)
make prod-up         # docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
make prod-down       # остановка prod
make prod-logs       # логи prod
make prod-build      # пересборка prod (без ONNX-экспорта)
```

### ONNX-экспорт реранкера

Модель `DiTy/cross-encoder-russian-msmarco` предварительно экспортируется в ONNX
через **bind mount** (не во время сборки):

#### Dev (быстрая пересборка)
- `docker-compose.dev.yml` монтирует `./onnx_cache:/app/models/dity-onnx:rw`
- При первом запуске без `onnx_cache/` — `DiTyReranker` выполняет ленивый экспорт
- Для постоянного кеша: `make export-onnx` (однократно, ~5-10 мин)

#### Prod
- `docker-compose.prod.yml` монтирует `./onnx_cache:/app/models/dity-onnx:ro`
- ONNX-файлы готовятся на dev через `make export-onnx` и копируются на сервер
- Подробнее в `docs/deployment/traefik.md`

#### Legacy: сборка с EXPORT_ONNX=true
Если bind mount недоступен, можно собрать образ с ONNX внутри:
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml build --build-arg EXPORT_ONNX=true app
```

## Переменные окружения

### Обязательные
| Переменная | Описание |
|---|---|
| `OPENAI_API_KEY` | API ключ для OpenRouter (LLM + эмбеддинги) |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL |
| `TELEGRAM_BOT_TOKEN` | Токен Telegram бота |
| `ADMIN_USERNAME` | Имя администратора (legacy HTTP Basic Auth — не используется, только для обратной совместимости) |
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
