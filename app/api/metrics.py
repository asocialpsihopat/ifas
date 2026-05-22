"""
API-обёртка для метрик Prometheus.

Делегирует определения в app.core.metrics (без FastAPI зависимостей).
FastAPI endpoint /metrics доступен только в app-сервисе.
"""

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core import metrics as _metrics

# Re-export metric objects for backward compatibility (tests)
PROCESSED_FEEDBACKS = _metrics._metrics.get("PROCESSED_FEEDBACKS")
CREATED_CHUNKS = _metrics._metrics.get("CREATED_CHUNKS")
LLM_REQUESTS = _metrics._metrics.get("LLM_REQUESTS")
RAG_REQUESTS = _metrics._metrics.get("RAG_REQUESTS")
TOPICS_TOTAL = _metrics._metrics.get("TOPICS_TOTAL")
AVG_CHUNKS_PER_FEEDBACK = _metrics._metrics.get("AVG_CHUNKS_PER_FEEDBACK")
ERRORS = _metrics._metrics.get("ERRORS")
DATABASE_ERRORS = _metrics._metrics.get("DATABASE_ERRORS")
DATABASE_QUERY_DURATION = _metrics._metrics.get("DATABASE_QUERY_DURATION")
LLM_ERRORS = _metrics._metrics.get("LLM_ERRORS")
CELERY_TASK_DURATION = _metrics._metrics.get("CELERY_TASK_DURATION")
CELERY_TASK_TOTAL = _metrics._metrics.get("CELERY_TASK_TOTAL")
LLM_REQUEST_DURATION = _metrics._metrics.get("LLM_REQUEST_DURATION")
RAG_REQUEST_DURATION = _metrics._metrics.get("RAG_REQUEST_DURATION")
LLM_TOKENS_PROMPT = _metrics._metrics.get("LLM_TOKENS_PROMPT")
LLM_TOKENS_COMPLETION = _metrics._metrics.get("LLM_TOKENS_COMPLETION")
LLM_TOKENS_REASONING = _metrics._metrics.get("LLM_TOKENS_REASONING")
LLM_COST = _metrics._metrics.get("LLM_COST")
APP_INFO = _metrics._metrics.get("APP_INFO")
CELERY_QUEUE_LENGTH = _metrics._metrics.get("CELERY_QUEUE_LENGTH")
DB_POOL_ACTIVE = _metrics._metrics.get("DB_POOL_ACTIVE")
BATCH_BUFFER_SIZE = _metrics._metrics.get("BATCH_BUFFER_SIZE")

router = APIRouter()


@router.get("/metrics")
async def metrics():
    """Эндпоинт для экспорта метрик Prometheus."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


is_metrics_enabled = _metrics.is_metrics_enabled
increment_processed_feedbacks = _metrics.increment_processed_feedbacks
increment_created_chunks = _metrics.increment_created_chunks
increment_llm_requests = _metrics.increment_llm_requests
increment_llm_tokens_prompt = _metrics.increment_llm_tokens_prompt
increment_llm_tokens_completion = _metrics.increment_llm_tokens_completion
increment_llm_tokens_reasoning = _metrics.increment_llm_tokens_reasoning
increment_llm_cost = _metrics.increment_llm_cost
increment_rag_requests = _metrics.increment_rag_requests
set_topics_total = _metrics.set_topics_total
set_avg_chunks_per_feedback = _metrics.set_avg_chunks_per_feedback
update_avg_chunks_per_feedback = _metrics.update_avg_chunks_per_feedback
increment_errors = _metrics.increment_errors
observe_llm_duration = _metrics.observe_llm_duration
observe_rag_duration = _metrics.observe_rag_duration
increment_database_error = _metrics.increment_database_error
observe_database_query_duration = _metrics.observe_database_query_duration
increment_llm_error = _metrics.increment_llm_error
increment_celery_task = _metrics.increment_celery_task
observe_celery_task_duration = _metrics.observe_celery_task_duration
time_metric = _metrics.time_metric
