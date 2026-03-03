from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi import APIRouter, Response

from app.core.config import get_app_settings

router = APIRouter()

app_settings = get_app_settings()
if app_settings.metrics.get("enabled", True):
    PROCESSED_FEEDBACKS = Counter(
        'ifas_feedbacks_processed_total',
        'Total number of processed feedbacks'
    )
    
    CREATED_CHUNKS = Counter(
        'ifas_chunks_created_total',
        'Total number of created chunks'
    )
    
    LLM_REQUESTS = Counter(
        'ifas_llm_requests_total',
        'Total number of LLM requests',
        ['type']
    )
    
    RAG_REQUESTS = Counter(
        'ifas_rag_requests_total',
        'Total number of RAG requests'
    )
    
    ERRORS = Counter(
        'ifas_errors_total',
        'Total number of errors',
        ['type']
    )
    
    LLM_REQUEST_DURATION = Histogram(
        'ifas_llm_request_duration_seconds',
        'LLM request duration in seconds',
        ['type']
    )
    
    RAG_REQUEST_DURATION = Histogram(
        'ifas_rag_request_duration_seconds',
        'RAG request duration in seconds'
    )


@router.get("/metrics")
async def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


def increment_processed_feedbacks():
    if app_settings.metrics.get("enabled", True):
        PROCESSED_FEEDBACKS.inc()


def increment_created_chunks(count: int = 1):
    if app_settings.metrics.get("enabled", True):
        CREATED_CHUNKS.inc(count)


def increment_llm_requests(request_type: str):
    if app_settings.metrics.get("enabled", True):
        LLM_REQUESTS.labels(type=request_type).inc()


def increment_rag_requests():
    if app_settings.metrics.get("enabled", True):
        RAG_REQUESTS.inc()


def increment_errors(error_type: str):
    if app_settings.metrics.get("enabled", True):
        ERRORS.labels(type=error_type).inc()


def observe_llm_duration(request_type: str, duration: float):
    if app_settings.metrics.get("enabled", True):
        LLM_REQUEST_DURATION.labels(type=request_type).observe(duration)


def observe_rag_duration(duration: float):
    if app_settings.metrics.get("enabled", True):
        RAG_REQUEST_DURATION.observe(duration)
