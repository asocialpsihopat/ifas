"""
Конфигурация Celery для асинхронной обработки задач.

Содержит настройки Celery worker для обработки фоновых задач:
- Обработка CSV файлов
- Генерация чанков
- Создание эмбеддингов

"""

from celery import Celery

from app.core.config import get_app_settings, get_settings

# Получаем настройки
settings = get_settings()
app_settings = get_app_settings()

# Создаем приложение Celery
celery_app = Celery(
    "ifas",
    broker=settings.celery_broker_url or settings.redis_url,
    backend=settings.celery_result_backend or settings.redis_url,
    include=["app.workers.tasks"],
)

# Конфигурируем Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # Максимальное время выполнения задачи (1 час)
    task_soft_time_limit=3000,  # Мягкий лимит (50 минут)
    worker_prefetch_multiplier=app_settings.celery_worker_prefetch_multiplier,
    worker_concurrency=app_settings.celery_worker_concurrency,
    beat_schedule={
        "flush-stage1-buffers": {
            "task": "app.workers.tasks.flush_batch_buffers",
            "schedule": 15.0,  # Каждые 15 секунд
        },
    },
)

# Конфигурируем Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # Максимальное время выполнения задачи (1 час)
    task_soft_time_limit=3000,  # Мягкий лимит (50 минут)
    worker_prefetch_multiplier=app_settings.celery_worker_prefetch_multiplier,
    worker_concurrency=app_settings.celery_worker_concurrency,
    beat_schedule={
        "flush-stage1-buffers": {
            "task": "app.workers.tasks.flush_batch_buffers",
            "schedule": 15.0,  # Каждые 15 секунд
        },
    },
)
