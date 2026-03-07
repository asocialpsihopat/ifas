"""
Метрики Prometheus для мониторинга приложения.

Содержит определения метрик и эндпоинт для их экспорта.

Classes:
    Инкрементные функции для счетчиков и гистограмм.
"""

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.core.config import get_app_settings

router = APIRouter()

# Инициализируем настройки
app_settings = get_app_settings()

# Проверяем включены ли метрики
if app_settings.metrics.get("enabled", True):
    # Счетчики
    PROCESSED_FEEDBACKS = Counter(
        "ifas_feedbacks_processed_total", "Total number of processed feedbacks"
    )

    CREATED_CHUNKS = Counter("ifas_chunks_created_total", "Total number of created chunks")

    LLM_REQUESTS = Counter("ifas_llm_requests_total", "Total number of LLM requests", ["type"])

    RAG_REQUESTS = Counter("ifas_rag_requests_total", "Total number of RAG requests")

    ERRORS = Counter("ifas_errors_total", "Total number of errors", ["type"])

    # Метрики базы данных
    DATABASE_ERRORS = Counter(
        "ifas_database_errors_total", "Total number of database errors", ["operation"]
    )

    DATABASE_QUERY_DURATION = Histogram(
        "ifas_database_query_duration_seconds",
        "Database query duration in seconds",
        ["operation"],
    )

    # Метрики LLM ошибок
    LLM_ERRORS = Counter(
        "ifas_llm_errors_total",
        "Total number of LLM errors",
        ["type"],  # balance, rate_limit, auth, connection, server, other
    )

    # Гистограммы
    LLM_REQUEST_DURATION = Histogram(
        "ifas_llm_request_duration_seconds", "LLM request duration in seconds", ["type"]
    )

    RAG_REQUEST_DURATION = Histogram(
        "ifas_rag_request_duration_seconds", "RAG request duration in seconds"
    )
else:
    # Если метрики выключены - создаем dummy объекты
    PROCESSED_FEEDBACKS = None  # type: ignore[assignment]
    CREATED_CHUNKS = None  # type: ignore[assignment]
    LLM_REQUESTS = None  # type: ignore[assignment]
    RAG_REQUESTS = None  # type: ignore[assignment]
    ERRORS = None  # type: ignore[assignment]
    DATABASE_ERRORS = None  # type: ignore[assignment]
    DATABASE_QUERY_DURATION = None  # type: ignore[assignment]
    LLM_ERRORS = None  # type: ignore[assignment]
    LLM_REQUEST_DURATION = None  # type: ignore[assignment]
    RAG_REQUEST_DURATION = None  # type: ignore[assignment]


@router.get("/metrics")
async def metrics():
    """
    Эндпоинт для экспорта метрик Prometheus.

    Returns:
        Response: Метрики в формате Prometheus.
    """
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


def increment_processed_feedbacks() -> None:
    """Увеличивает счетчик обработанных отзывов."""
    if app_settings.metrics.get("enabled", True) and PROCESSED_FEEDBACKS:
        PROCESSED_FEEDBACKS.inc()


def increment_created_chunks(count: int = 1) -> None:
    """
    Увеличивает счетчик созданных чанков.

    Args:
        count: Количество созданных чанков.
    """
    if app_settings.metrics.get("enabled", True) and CREATED_CHUNKS:
        CREATED_CHUNKS.inc(count)


def increment_llm_requests(request_type: str) -> None:
    """
    Увеличивает счетчик запросов к LLM.

    Args:
        request_type: Тип запроса (chat/embedding/chunking).
    """
    if app_settings.metrics.get("enabled", True) and LLM_REQUESTS:
        LLM_REQUESTS.labels(type=request_type).inc()


def increment_rag_requests() -> None:
    """Увеличивает счетчик RAG запросов."""
    if app_settings.metrics.get("enabled", True) and RAG_REQUESTS:
        RAG_REQUESTS.inc()


def increment_errors(error_type: str) -> None:
    """
    Увеличивает счетчик ошибок.

    Args:
        error_type: Тип ошибки.
    """
    if app_settings.metrics.get("enabled", True) and ERRORS:
        ERRORS.labels(type=error_type).inc()


def observe_llm_duration(request_type: str, duration: float) -> None:
    """
    Записывает длительность запроса к LLM.

    Args:
        request_type: Тип запроса.
        duration: Длительность в секундах.
    """
    if app_settings.metrics.get("enabled", True) and LLM_REQUEST_DURATION:
        LLM_REQUEST_DURATION.labels(type=request_type).observe(duration)


def observe_rag_duration(duration: float) -> None:
    """
    Записывает длительность RAG запроса.

    Args:
        duration: Длительность в секундах.
    """
    if app_settings.metrics.get("enabled", True) and RAG_REQUEST_DURATION:
        RAG_REQUEST_DURATION.observe(duration)


def increment_database_error(operation: str) -> None:
    """
    Увеличивает счетчик ошибок базы данных.

    Args:
        operation: Операция, вызвавшая ошибку.
    """
    if app_settings.metrics.get("enabled", True) and DATABASE_ERRORS:
        DATABASE_ERRORS.labels(operation=operation).inc()


def observe_database_query_duration(operation: str, duration: float) -> None:
    """
    Записывает длительность запроса к базе данных.

    Args:
        operation: Тип операции.
        duration: Длительность в секундах.
    """
    if app_settings.metrics.get("enabled", True) and DATABASE_QUERY_DURATION:
        DATABASE_QUERY_DURATION.labels(operation=operation).observe(duration)


def increment_llm_error(error_type: str) -> None:
    """
    Увеличивает счетчик ошибок LLM.

    Args:
        error_type: Тип ошибки (balance, rate_limit, auth, connection, server, other).
    """
    if app_settings.metrics.get("enabled", True) and LLM_ERRORS:
        LLM_ERRORS.labels(type=error_type).inc()
