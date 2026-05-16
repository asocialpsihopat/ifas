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

_counter_vars: dict[str, Any] = {}


def _is_metrics_enabled() -> bool:
    """Проверяет, включены ли метрики (читает конфиг при каждом вызове)."""
    return get_app_settings().metrics.get("enabled", True)


def _get_metric(name: str) -> Any:
    """Ленивый геттер для метрик (инициализирует при первом обращении)."""
    if name not in _counter_vars:
        from prometheus_client import Counter, Gauge, Histogram, Info

        _counter_vars[name] = {
            "PROCESSED_FEEDBACKS": Counter(
                "ifas_feedbacks_processed_total",
                "Total number of processed feedbacks",
            ),
            "CREATED_CHUNKS": Counter(
                "ifas_chunks_created_total",
                "Total number of created chunks",
            ),
            "LLM_REQUESTS": Counter(
                "ifas_llm_requests_total",
                "Total number of LLM requests",
                ["type"],
            ),
            "RAG_REQUESTS": Counter(
                "ifas_rag_requests_total",
                "Total number of RAG requests",
            ),
            "TOPICS_TOTAL": Gauge(
                "ifas_topics_total",
                "Total unique topics in system",
            ),
            "AVG_CHUNKS_PER_FEEDBACK": Gauge(
                "ifas_avg_chunks_per_feedback",
                "Average chunks per processed feedback",
            ),
            "ERRORS": Counter(
                "ifas_errors_total",
                "Total number of errors",
                ["type"],
            ),
            "DATABASE_ERRORS": Counter(
                "ifas_database_errors_total",
                "Total number of database errors",
                ["operation"],
            ),
            "DATABASE_QUERY_DURATION": Histogram(
                "ifas_database_query_duration_seconds",
                "Database query duration in seconds",
                ["operation"],
            ),
            "LLM_ERRORS": Counter(
                "ifas_llm_errors_total",
                "Total number of LLM errors",
                ["type"],
            ),
            "CELERY_TASK_DURATION": Histogram(
                "ifas_celery_task_duration_seconds",
                "Celery task duration in seconds",
                ["task_name", "status"],
            ),
            "CELERY_TASK_TOTAL": Counter(
                "ifas_celery_task_total",
                "Total number of Celery tasks",
                ["task_name", "status"],
            ),
            "LLM_REQUEST_DURATION": Histogram(
                "ifas_llm_request_duration_seconds",
                "LLM request duration in seconds",
                ["type"],
            ),
            "RAG_REQUEST_DURATION": Histogram(
                "ifas_rag_request_duration_seconds",
                "RAG request duration in seconds",
            ),
            "LLM_TOKENS_PROMPT": Counter(
                "ifas_llm_tokens_prompt_total",
                "Prompt tokens used",
                ["type"],
            ),
            "LLM_TOKENS_COMPLETION": Counter(
                "ifas_llm_tokens_completion_total",
                "Completion tokens used",
                ["type"],
            ),
            "LLM_TOKENS_REASONING": Counter(
                "ifas_llm_tokens_reasoning_total",
                "Reasoning tokens used (R1 models)",
                ["type"],
            ),
            "LLM_COST": Counter(
                "ifas_llm_cost_total",
                "LLM cost in USD",
                ["type"],
            ),
            "APP_INFO": Info(
                "ifas_app",
                "Application information",
            ),
            "CELERY_QUEUE_LENGTH": Gauge(
                "ifas_celery_queue_length",
                "Current Celery queue length",
                ["queue"],
            ),
            "DB_POOL_ACTIVE": Gauge(
                "ifas_db_pool_active_connections",
                "Active database pool connections",
            ),
            "BATCH_BUFFER_SIZE": Gauge(
                "ifas_batch_buffer_size",
                "Current batch buffer size (feedback count)",
            ),
        }[name]
    return _counter_vars[name]


def is_metrics_enabled() -> bool:
    """Проверяет, включены ли метрики."""
    return _is_metrics_enabled()


def increment_processed_feedbacks() -> None:
    """Увеличивает счетчик обработанных отзывов."""
    if _is_metrics_enabled():
        _get_metric("PROCESSED_FEEDBACKS").inc()


def increment_created_chunks(count: int = 1) -> None:
    """Увеличивает счетчик созданных чанков."""
    if _is_metrics_enabled():
        _get_metric("CREATED_CHUNKS").inc(count)


def increment_llm_requests(request_type: str) -> None:
    """Увеличивает счетчик запросов к LLM."""
    if _is_metrics_enabled():
        _get_metric("LLM_REQUESTS").labels(type=request_type).inc()


def increment_llm_tokens_prompt(request_type: str, tokens: int) -> None:
    """Увеличивает счетчик prompt токенов."""
    if _is_metrics_enabled():
        _get_metric("LLM_TOKENS_PROMPT").labels(type=request_type).inc(tokens)


def increment_llm_tokens_completion(request_type: str, tokens: int) -> None:
    """Увеличивает счетчик completion токенов."""
    if _is_metrics_enabled():
        _get_metric("LLM_TOKENS_COMPLETION").labels(type=request_type).inc(tokens)


def increment_llm_tokens_reasoning(request_type: str, tokens: int) -> None:
    """Увеличивает счетчик reasoning токенов (для R1 моделей)."""
    if _is_metrics_enabled():
        _get_metric("LLM_TOKENS_REASONING").labels(type=request_type).inc(tokens)


def increment_llm_cost(request_type: str, cost: float) -> None:
    """Увеличивает счетчик стоимости запросов к LLM."""
    if _is_metrics_enabled():
        _get_metric("LLM_COST").labels(type=request_type).inc(cost)


def increment_rag_requests() -> None:
    """Увеличивает счетчик RAG запросов."""
    if _is_metrics_enabled():
        _get_metric("RAG_REQUESTS").inc()


def set_topics_total(count: int) -> None:
    """Устанавливает общее количество уникальных тем."""
    if _is_metrics_enabled():
        _get_metric("TOPICS_TOTAL").set(count)


def set_avg_chunks_per_feedback(ratio: float) -> None:
    """Устанавливает среднее количество чанков на отзыв."""
    if _is_metrics_enabled():
        _get_metric("AVG_CHUNKS_PER_FEEDBACK").set(ratio)


def update_avg_chunks_per_feedback(created_chunks: int, processed_feedbacks: int) -> None:
    """Вычисляет и устанавливает среднее количество чанков на отзыв."""
    if _is_metrics_enabled() and processed_feedbacks > 0:
        ratio = created_chunks / processed_feedbacks
        _get_metric("AVG_CHUNKS_PER_FEEDBACK").set(ratio)


def increment_errors(error_type: str) -> None:
    """Увеличивает счетчик ошибок."""
    if _is_metrics_enabled():
        _get_metric("ERRORS").labels(type=error_type).inc()


def observe_llm_duration(request_type: str, duration: float) -> None:
    """Записывает длительность запроса к LLM."""
    if _is_metrics_enabled():
        _get_metric("LLM_REQUEST_DURATION").labels(type=request_type).observe(duration)


def observe_rag_duration(duration: float) -> None:
    """Записывает длительность RAG запроса."""
    if _is_metrics_enabled():
        _get_metric("RAG_REQUEST_DURATION").observe(duration)


def increment_database_error(operation: str) -> None:
    """Увеличивает счетчик ошибок базы данных."""
    if _is_metrics_enabled():
        _get_metric("DATABASE_ERRORS").labels(operation=operation).inc()


def observe_database_query_duration(operation: str, duration: float) -> None:
    """Записывает длительность запроса к базе данных."""
    if _is_metrics_enabled():
        _get_metric("DATABASE_QUERY_DURATION").labels(operation=operation).observe(duration)


def increment_llm_error(error_type: str) -> None:
    """Увеличивает счетчик ошибок LLM."""
    if _is_metrics_enabled():
        _get_metric("LLM_ERRORS").labels(type=error_type).inc()


def increment_celery_task(task_name: str, status: str) -> None:
    """Увеличивает счетчик выполненных Celery задач."""
    if _is_metrics_enabled():
        _get_metric("CELERY_TASK_TOTAL").labels(task_name=task_name, status=status).inc()


def observe_celery_task_duration(task_name: str, status: str, duration: float) -> None:
    """Записывает длительность выполнения Celery задачи."""
    if _is_metrics_enabled():
        _get_metric("CELERY_TASK_DURATION").labels(task_name=task_name, status=status).observe(
            duration
        )


def set_celery_queue_length(queue: str, length: int) -> None:
    """Устанавливает длину очереди Celery."""
    if _is_metrics_enabled():
        _get_metric("CELERY_QUEUE_LENGTH").labels(queue=queue).set(length)


def set_db_pool_active(count: int) -> None:
    """Устанавливает количество активных соединений в пуле БД."""
    if _is_metrics_enabled():
        _get_metric("DB_POOL_ACTIVE").set(count)


def set_batch_buffer_size(size: int) -> None:
    """Устанавливает размер текущего буфера батча."""
    if _is_metrics_enabled():
        _get_metric("BATCH_BUFFER_SIZE").set(size)


def time_metric(
    metric_func: Callable, metric_name: str, *args: object, **kwargs: object
) -> Callable:
    """Декоратор для автоматического замера времени выполнения функции."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args: object, **kwargs: object) -> object:
            start = time.time()
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                duration = time.time() - start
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
