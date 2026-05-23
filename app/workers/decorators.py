"""Единые декораторы для Celery задач."""

import asyncio
import functools
import time

from app.workers.celery import celery_app


def _get_app_metrics():
    try:
        from app.core import metrics as _app_metrics

        return _app_metrics
    except ImportError:

        class NoOpMetrics:
            def increment_celery_task(self, *args, **kwargs):
                pass

            def observe_celery_task_duration(self, *args, **kwargs):
                pass

        return NoOpMetrics()


def celery_task(max_retries=3, countdown_base=120):
    """
    Единый декоратор для Celery задач с метриками и retry.

    Заменяет 5 копий одного и того же паттерна в tasks.py.
    """
    from app.core.logging import get_logger

    logger = get_logger(__name__)

    def decorator(async_func):
        @celery_app.task(bind=True, max_retries=max_retries)
        @functools.wraps(async_func)
        def wrapper(self, *args, **kwargs):
            task_name = async_func.__name__
            start_time = time.time()
            try:
                result = asyncio.run(async_func(*args, **kwargs))
                duration = time.time() - start_time
                metrics = _get_app_metrics()
                metrics.increment_celery_task(task_name, "success")
                metrics.observe_celery_task_duration(task_name, "success", duration)
                return result
            except Exception as exc:
                duration = time.time() - start_time
                metrics = _get_app_metrics()
                metrics.increment_celery_task(task_name, "fail")
                metrics.observe_celery_task_duration(task_name, "fail", duration)
                logger.error(
                    "celery_task_failed",
                    task_name=task_name,
                    error=str(exc),
                )
                self.retry(exc=exc, countdown=countdown_base * (2**self.request.retries))

        return wrapper

    return decorator
