"""
Конфигурация Celery для асинхронной обработки задач.

Содержит настройки Celery worker для обработки фоновых задач:
- Обработка CSV файлов
- Генерация чанков
- Создание эмбеддингов

"""

from celery import Celery
from celery.signals import before_task_publish, task_prerun

from app.core.config import get_app_settings, get_settings
from app.core.correlation import get_correlation_id, set_correlation_id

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
    task_time_limit=3600,
    task_soft_time_limit=3000,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=app_settings.celery_worker_prefetch_multiplier,
    worker_concurrency=app_settings.celery_worker_concurrency,
    beat_schedule={
        "flush-stage1-buffers": {
            "task": "app.workers.tasks.flush_batch_buffers",
            "schedule": 15.0,
        },
        "retry-missing-embeddings": {
            "task": "app.workers.tasks.retry_missing_embeddings",
            "schedule": 3600.0,
        },
    },
)


@before_task_publish.connect
def propagate_correlation_id(sender=None, headers=None, **kwargs):
    """Пробрасывает correlation_id из контекста вызывающего кода в заголовки Celery задачи."""
    if headers is None:
        return
    cid = get_correlation_id()
    if cid:
        headers["X-Correlation-ID"] = cid


@task_prerun.connect
def receive_correlation_id(sender=None, task=None, **kwargs):
    """Восстанавливает correlation_id из заголовков Celery задачи в контекст worker."""
    if task is None:
        return
    cid = task.request.headers.get("X-Correlation-ID", "")
    if cid:
        set_correlation_id(cid)
