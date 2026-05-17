"""
Метрики Prometheus для мониторинга приложения.

Содержит определения метрик и эндпоинт для их экспорта.
Не зависит от FastAPI/Starlette, может использоваться в worker и bot.
"""

import asyncio
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from app.core.config import get_app_settings

_metrics: dict[str, Any] = {}


def _init_metrics() -> dict[str, Any]:
    """Создаёт все метрики Prometheus при импорте модуля (eager init).

    Eager init необходим для Celery: при fork() ребёнок наследует registry родителя.
    Если метрики создаются лениво, два воркера могут попытаться зарегистрировать
    одну метрику одновременно, что вызывает ValueError.
    """
    try:
        from prometheus_client import Counter, Gauge, Histogram, Info

        return {
            "PROCESSED_FEEDBACKS": Counter("ifas_feedbacks_processed_total", "Total number of processed feedbacks"),
            "CREATED_CHUNKS": Counter("ifas_chunks_created_total", "Total number of created chunks"),
            "LLM_REQUESTS": Counter("ifas_llm_requests_total", "Total number of LLM requests", ["type"]),
            "RAG_REQUESTS": Counter("ifas_rag_requests_total", "Total number of RAG requests"),
            "TOPICS_TOTAL": Gauge("ifas_topics_total", "Total unique topics in system"),
            "AVG_CHUNKS_PER_FEEDBACK": Gauge("ifas_avg_chunks_per_feedback", "Average chunks per processed feedback"),
            "ERRORS": Counter("ifas_errors_total", "Total number of errors", ["type"]),
            "DATABASE_ERRORS": Counter("ifas_database_errors_total", "Total number of database errors", ["operation"]),
            "DATABASE_QUERY_DURATION": Histogram("ifas_database_query_duration_seconds", "Database query duration in seconds", ["operation"]),
            "LLM_ERRORS": Counter("ifas_llm_errors_total", "Total number of LLM errors", ["type"]),
            "CELERY_TASK_DURATION": Histogram("ifas_celery_task_duration_seconds", "Celery task duration in seconds", ["task_name", "status"]),
            "CELERY_TASK_TOTAL": Counter("ifas_celery_task_total", "Total number of Celery tasks", ["task_name", "status"]),
            "LLM_REQUEST_DURATION": Histogram("ifas_llm_request_duration_seconds", "LLM request duration in seconds", ["type"]),
            "RAG_REQUEST_DURATION": Histogram("ifas_rag_request_duration_seconds", "RAG request duration in seconds"),
            "LLM_TOKENS_PROMPT": Counter("ifas_llm_tokens_prompt_total", "Prompt tokens used", ["type"]),
            "LLM_TOKENS_COMPLETION": Counter("ifas_llm_tokens_completion_total", "Completion tokens used", ["type"]),
            "LLM_TOKENS_REASONING": Counter("ifas_llm_tokens_reasoning_total", "Reasoning tokens used (R1 models)", ["type"]),
            "LLM_COST": Counter("ifas_llm_cost_total", "LLM cost in USD", ["type"]),
            "APP_INFO": Info("ifas_app", "Application information"),
            "CELERY_QUEUE_LENGTH": Gauge("ifas_celery_queue_length", "Current Celery queue length", ["queue"]),
            "DB_POOL_ACTIVE": Gauge("ifas_db_pool_active_connections", "Active database pool connections"),
            "BATCH_BUFFER_SIZE": Gauge("ifas_batch_buffer_size", "Current batch buffer size (feedback count)"),
        }
    except ImportError:
        return {}


_metrics = _init_metrics()


def _is_metrics_enabled() -> bool:
    return get_app_settings().metrics.get("enabled", True)


def _get_metric(name: str) -> Any:
    return _metrics.get(name)


def _m(name: str):
    """Возвращает метрику или None если метрики отключены или метрика не существует."""
    if not _is_metrics_enabled():
        return None
    return _get_metric(name)


def is_metrics_enabled() -> bool:
    return _is_metrics_enabled()


def increment_processed_feedbacks() -> None:
    m = _m("PROCESSED_FEEDBACKS")
    if m:
        m.inc()


def increment_created_chunks(count: int = 1) -> None:
    m = _m("CREATED_CHUNKS")
    if m:
        m.inc(count)


def increment_llm_requests(request_type: str) -> None:
    m = _m("LLM_REQUESTS")
    if m:
        m.labels(type=request_type).inc()


def increment_llm_tokens_prompt(request_type: str, tokens: int) -> None:
    m = _m("LLM_TOKENS_PROMPT")
    if m:
        m.labels(type=request_type).inc(tokens)


def increment_llm_tokens_completion(request_type: str, tokens: int) -> None:
    m = _m("LLM_TOKENS_COMPLETION")
    if m:
        m.labels(type=request_type).inc(tokens)


def increment_llm_tokens_reasoning(request_type: str, tokens: int) -> None:
    m = _m("LLM_TOKENS_REASONING")
    if m:
        m.labels(type=request_type).inc(tokens)


def increment_llm_cost(request_type: str, cost: float) -> None:
    m = _m("LLM_COST")
    if m:
        m.labels(type=request_type).inc(cost)


def increment_rag_requests() -> None:
    m = _m("RAG_REQUESTS")
    if m:
        m.inc()


def set_topics_total(count: int) -> None:
    m = _m("TOPICS_TOTAL")
    if m:
        m.set(count)


def set_avg_chunks_per_feedback(ratio: float) -> None:
    m = _m("AVG_CHUNKS_PER_FEEDBACK")
    if m:
        m.set(ratio)


def update_avg_chunks_per_feedback(created_chunks: int, processed_feedbacks: int) -> None:
    if processed_feedbacks > 0:
        set_avg_chunks_per_feedback(created_chunks / processed_feedbacks)


def increment_errors(error_type: str) -> None:
    m = _m("ERRORS")
    if m:
        m.labels(type=error_type).inc()


def observe_llm_duration(request_type: str, duration: float) -> None:
    m = _m("LLM_REQUEST_DURATION")
    if m:
        m.labels(type=request_type).observe(duration)


def observe_rag_duration(duration: float) -> None:
    m = _m("RAG_REQUEST_DURATION")
    if m:
        m.observe(duration)


def increment_database_error(operation: str) -> None:
    m = _m("DATABASE_ERRORS")
    if m:
        m.labels(operation=operation).inc()


def observe_database_query_duration(operation: str, duration: float) -> None:
    m = _m("DATABASE_QUERY_DURATION")
    if m:
        m.labels(operation=operation).observe(duration)


def increment_llm_error(error_type: str) -> None:
    m = _m("LLM_ERRORS")
    if m:
        m.labels(type=error_type).inc()


def increment_celery_task(task_name: str, status: str) -> None:
    m = _m("CELERY_TASK_TOTAL")
    if m:
        m.labels(task_name=task_name, status=status).inc()


def observe_celery_task_duration(task_name: str, status: str, duration: float) -> None:
    m = _m("CELERY_TASK_DURATION")
    if m:
        m.labels(task_name=task_name, status=status).observe(duration)


def set_celery_queue_length(queue: str, length: int) -> None:
    m = _m("CELERY_QUEUE_LENGTH")
    if m:
        m.labels(queue=queue).set(length)


def set_db_pool_active(count: int) -> None:
    m = _m("DB_POOL_ACTIVE")
    if m:
        m.set(count)


def set_batch_buffer_size(size: int) -> None:
    m = _m("BATCH_BUFFER_SIZE")
    if m:
        m.set(size)


def time_metric(
    metric_func: Callable, metric_name: str, *args: object, **kwargs: object
) -> Callable:
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args: object, **kwargs: object) -> object:
            start = time.time()
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                duration = time.time() - start
                m = _m(metric_name)
                if m:
                    metric_func(metric_name, duration)

        @wraps(func)
        def sync_wrapper(*args: object, **kwargs: object) -> object:
            start = time.time()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                duration = time.time() - start
                metric_func(metric_name, duration)

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator
