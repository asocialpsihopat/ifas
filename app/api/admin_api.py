"""
JSON API для админ-панели.

Все эндпоинты защищены JWT-аутентификацией.
Возвращают JSON в едином envelope-формате.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.core.auth import create_admin_token, verify_admin_token
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.db.database import get_session_maker
from app.db.dto import BatchSummaryDTO
from app.db.repositories import (
    AnalyticsRepository,
    ChunkRepository,
    FeedbackAnswerRepository,
    FeedbackBatchRepository,
    FeedbackRepository,
    QuestionRepository,
)
from app.db.repositories.chunk_topic_repository import ChunkTopicRepository
from app.services.chunking import EmbeddingService
from app.workers.tasks import (
    generate_embeddings_batch,
    process_csv_upload,
    process_feedback_chunking,
    process_feedbacks_batch,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin-api"])


# ─── Request / Response Schemas ───────────────────────────────────────────────


class LoginRequest(BaseModel):
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str = "admin"
    expires_in: int = 86400


class PaginationInfo(BaseModel):
    total: int
    page: int
    per_page: int
    total_pages: int


class FeedbackListItem(BaseModel):
    id: int
    year: int | None
    age: str | None
    occupation: str | None
    position: str | None
    first_time: bool | None
    willing_to_help: bool | None
    overall_sentiment: float | None
    processing_stage: str | None
    headlines: str | None
    topics: str | None
    chunks_count: int | None
    chars_count: int | None
    batch_id: int | None
    answered_at: str | None = None
    created_at: str | None
    is_detailed: bool | None = None
    writing_style: str | None = None
    is_processed: bool = False



class AnswerItem(BaseModel):
    id: int
    question_type: str
    answer_text: str | None
    sentiment: float | None
    details_flag: bool | None
    detailed_topics: list[str] = []
    headline: str | None = None


class ChunkItem(BaseModel):
    id: int
    feedback_id: int | None = None
    chunk_type: str | None
    chunk_text: str | None
    sentiment: float | None
    embedding_status: str | None = None
    reasoning_text: str | None = None
    topics: list[str] = []


class BatchListItem(BaseModel):
    id: int
    stage: str | None
    status: str | None
    batch_count: int | None
    total_chunks: int
    model: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    reasoning_tokens: int | None
    total_tokens: int | None
    cost: float | None
    duration_ms: float | None
    created_at: str | None
    completed_at: str | None


class BatchDetailItem(BaseModel):
    id: int
    stage: str | None
    status: str | None
    batch_count: int | None
    total_chunks: int
    model: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    reasoning_tokens: int | None
    total_tokens: int | None
    cost: float | None
    duration_ms: float | None
    reasoning_text: str | None
    created_at: str | None
    completed_at: str | None
    feedbacks: list[FeedbackListItem] = []
    feedback_chunks: dict[str, list[ChunkItem]] = {}
    chunk_type_names: dict[str, str] = {}
    emojis: dict[str, str] = {}


class StatsSummaryItem(BaseModel):
    batches_count: int
    total_feedbacks: int
    total_chunks: int
    tokens_stats: dict[str, float | None] | None = None
    prompt_tokens_stats: dict[str, float | None] | None = None
    reasoning_tokens_stats: dict[str, float | None] | None = None
    completion_tokens_stats: dict[str, float | None] | None = None
    cost_stats: dict[str, float | None] | None = None
    duration_stats: dict[str, float | None] | None = None
    chunks_per_feedback_stats: dict[str, float | None] | None = None
    chunks_per_batch_stats: dict[str, float | None] | None = None
    chars_per_feedback_stats: dict[str, float | None] | None = None
    chars_per_batch_stats: dict[str, float | None] | None = None


class TopicListItem(BaseModel):
    topic: str
    count: int
    median_sentiment: float | None
    praise: int = 0
    problem: int = 0
    proposal: int = 0
    solution: int = 0
    personal: int = 0
    praise_median_sentiment: float | None = None
    problem_median_sentiment: float | None = None
    proposal_median_sentiment: float | None = None
    solution_median_sentiment: float | None = None
    personal_median_sentiment: float | None = None


class TopicsTotals(BaseModel):
    total: int = 0
    praise: int = 0
    problem: int = 0
    proposal: int = 0
    solution: int = 0
    personal: int = 0


class QuestionListItem(BaseModel):
    id: int
    text: str
    cache_hits: int
    created_at: str | None


class MetricsSnapshot(BaseModel):
    feedbacks_processed: int = 0
    chunks_created: int = 0
    topics_total: int = 0
    avg_chunks_per_feedback: float = 0
    llm_requests: int = 0
    llm_cost_total: float = 0
    llm_tokens_prompt: int = 0
    llm_tokens_completion: int = 0
    llm_tokens_reasoning: int = 0
    errors_total: int = 0
    database_errors: int = 0
    celery_queue_length: int = 0
    batch_buffer_size: int = 0


# ─── Helpers ──────────────────────────────────────────────────────────────────


def _dt_str(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_current_year() -> int:
    from app.workers.tasks import get_current_year as _get_year

    return _get_year()


def _dto_to_stat_dict(stats: dict[str, float | None] | None) -> dict[str, float | None] | None:
    if stats is None:
        return None
    return {
        "sum": stats.get("sum"),
        "min": stats.get("min"),
        "max": stats.get("max"),
        "avg": stats.get("avg"),
        "median": stats.get("median"),
    }


# ─── Auth ─────────────────────────────────────────────────────────────────────


@router.get("/ping")
async def admin_ping(role: str = Depends(verify_admin_token)):
    return {"status": "ok", "role": role}


@router.post("/login", response_model=LoginResponse)
async def admin_login(body: LoginRequest):
    import secrets

    settings = get_settings()

    if not secrets.compare_digest(body.password.encode(), settings.admin_password.encode()):
        raise HTTPException(status_code=401, detail="Неверный пароль")

    token = create_admin_token()
    return LoginResponse(access_token=token)


# ─── Feedbacks ────────────────────────────────────────────────────────────────


@router.get("/feedbacks")
async def list_feedbacks(
    year: int | None = None,
    page: int = 1,
    sort: str = "id",
    order: str = "asc",
    role: str = Depends(verify_admin_token),
):
    limit = 100
    offset = (page - 1) * limit

    async with get_session_maker()() as session:
        feedback_repo = FeedbackRepository(session)
        feedbacks, total = await feedback_repo.list_(
            year=year, limit=limit, offset=offset, sort_by=sort, sort_order=order
        )

    items = [
        FeedbackListItem(
            id=f["id"],
            year=f["year"],
            age=f.get("age"),
            occupation=f.get("occupation"),
            position=f.get("position"),
            first_time=f.get("first_time"),
            willing_to_help=f.get("willing_to_help"),
            overall_sentiment=f["overall_sentiment"],
            processing_stage=f.get("processing_stage"),
            headlines=f.get("headlines") or f.get("headline"),
            topics=", ".join(f.get("topics") or f.get("main_topics") or []) or None,
            chunks_count=f["chunks_count"],
            chars_count=f.get("chars_count") or f.get("response_length"),
            batch_id=f.get("batch_id"),
            answered_at=_dt_str(f.get("answered_at")),
            created_at=_dt_str(f.get("created_at")),
            is_detailed=f.get("is_detailed"),
            writing_style=f.get("writing_style"),
            is_processed=f.get("is_processed", False),
        )
        for f in feedbacks
    ]

    return {
        "items": items,
        "pagination": PaginationInfo(
            total=total,
            page=page,
            per_page=limit,
            total_pages=max(1, (total + limit - 1) // limit),
        ),
    }


@router.get("/feedbacks/{feedback_id}")
async def get_feedback(
    feedback_id: int,
    role: str = Depends(verify_admin_token),
):
    async with get_session_maker()() as session:
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)
        feedback_answer_repo = FeedbackAnswerRepository(session)
        chunk_topic_repo = ChunkTopicRepository(session)

        feedback = await feedback_repo.get_by_id(feedback_id)
        if not feedback:
            raise HTTPException(status_code=404, detail="Отзыв не найден")

        chunks = await chunk_repo.get_by_feedback_id(feedback_id)
        feedback_answers = await feedback_answer_repo.get_by_feedback_id(feedback_id)

        chunk_topics_map: dict[int, list[str]] = {}
        for chunk in chunks:
            topic_names = await chunk_topic_repo.get_by_chunk_id(chunk.id)
            chunk_topics_map[chunk.id] = topic_names

    app_settings = get_app_settings()
    questions_map = app_settings.csv.get("questions", {})

    return {
        "feedback": FeedbackListItem(
            id=feedback.id,
            year=feedback.year,
            age=feedback.age,
            occupation=feedback.occupation,
            position=feedback.position,
            first_time=feedback.first_time,
            willing_to_help=feedback.willing_to_help,
            overall_sentiment=feedback.overall_sentiment,
            processing_stage=feedback.processing_stage,
            headlines=feedback.headline,
            topics=", ".join(feedback.main_topics) if feedback.main_topics else None,
            chunks_count=len(chunks),
            chars_count=feedback.response_length,
            batch_id=None,
            answered_at=_dt_str(feedback.answered_at),
            created_at=_dt_str(feedback.created_at),
        ),
        "answers": [
            AnswerItem(
                id=a.id,
                question_type=a.question_type,
                answer_text=a.answer_text,
                sentiment=a.sentiment,
                details_flag=a.is_detailed,
                detailed_topics=list(a.detailed_topics or []),
                headline=a.headline,
            )
            for a in feedback_answers
        ],
        "answers_by_type": {
            a.question_type: AnswerItem(
                id=a.id,
                question_type=a.question_type,
                answer_text=a.answer_text,
                sentiment=a.sentiment,
                details_flag=a.is_detailed,
                detailed_topics=list(a.detailed_topics or []),
                headline=a.headline,
            )
            for a in feedback_answers
        },
        "chunks": [
            ChunkItem(
                id=c.id,
                chunk_type=c.chunk_type,
                chunk_text=c.text,
                sentiment=c.sentiment,
                embedding_status="✅" if c.embedding is not None else "❌",
                reasoning_text=None,
                topics=chunk_topics_map.get(c.id, []),
            )
            for c in chunks
        ],
        "questions_map": questions_map,
        "emojis": app_settings.emojis,
        "chunk_type_names": app_settings.chunk_type_names,
    }


@router.post("/feedbacks/{feedback_id}/delete")
async def delete_feedback(
    feedback_id: int,
    role: str = Depends(verify_admin_token),
):
    async with get_session_maker()() as session:
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)

        await chunk_repo.delete_by_feedback_id(feedback_id)
        success = await feedback_repo.delete(feedback_id)

        if not success:
            raise HTTPException(status_code=404, detail="Отзыв не найден")

        await session.commit()

    return {"success": True, "message": "Отзыв удалён"}


@router.post("/feedbacks/{feedback_id}/rechunk")
async def rechunk_feedback(
    feedback_id: int,
    role: str = Depends(verify_admin_token),
):
    settings = get_settings()
    if not settings.llm_enabled:
        raise HTTPException(
            status_code=400, detail="LLM отключён. Включите LLM для переразбиения чанков."
        )

    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        await chunk_repo.delete_by_feedback_id(feedback_id)
        await session.commit()

    process_feedback_chunking.delay(feedback_id)
    logger.info("feedback_rechunked", feedback_id=feedback_id)

    return {"success": True, "message": "Переразбиение запущено"}


@router.post("/feedbacks/{feedback_id}/retry-stage2")
async def retry_stage2(
    feedback_id: int,
    role: str = Depends(verify_admin_token),
):
    settings = get_settings()
    app_settings = get_app_settings()

    if not settings.llm_enabled:
        raise HTTPException(
            status_code=400, detail="LLM отключён. Включите LLM для повтора второго этапа."
        )

    if not app_settings.stage2_enabled:
        raise HTTPException(status_code=400, detail="Второй этап отключён в конфигурации.")

    async with get_session_maker()() as session:
        feedback_repo = FeedbackRepository(session)
        feedback = await feedback_repo.get_by_id(feedback_id)

        if not feedback:
            raise HTTPException(status_code=404, detail="Отзыв не найден")

        if feedback.processing_stage != "stage1":
            raise HTTPException(
                status_code=400,
                detail=f"Невозможно выполнить Stage 2: текущий этап = {feedback.processing_stage}. Требуется stage1.",
            )

        process_feedbacks_batch.delay([feedback_id], stage="stage2")

    logger.info("feedback_stage2_retry", feedback_id=feedback_id)
    return {"success": True, "message": "Stage 2 запущен"}


# ─── Chunks ───────────────────────────────────────────────────────────────────


@router.post("/chunks/{chunk_id}/regenerate-embedding")
async def regenerate_chunk_embedding(
    chunk_id: int,
    role: str = Depends(verify_admin_token),
):
    settings = get_settings()
    if not settings.llm_enabled:
        raise HTTPException(
            status_code=400, detail="LLM отключён. Включите LLM для генерации эмбеддинга."
        )

    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        chunk = await chunk_repo.get_by_id(chunk_id)
        if not chunk:
            raise HTTPException(status_code=404, detail="Чанк не найден")

        chunk.embedding = None
        await session.commit()

    generate_embeddings_batch.delay([chunk_id])
    logger.info("chunk_embedding_regenerated", chunk_id=chunk_id)

    return {"success": True, "message": "Перегенерация эмбеддинга запущена"}


# ─── Batches ──────────────────────────────────────────────────────────────────


@router.get("/batches")
async def list_batches(
    year: int | None = None,
    role: str = Depends(verify_admin_token),
):
    async with get_session_maker()() as session:
        batches_repo = FeedbackBatchRepository(session)
        batches, total = await batches_repo.get_batches(year=year)
        summary = await batches_repo.get_batches_summary(year=year)

    items = [
        BatchListItem(
            id=b.id,
            stage=b.stage,
            status=b.status,
            batch_count=b.batch_count,
            total_chunks=b.total_chunks,
            model=b.model,
            prompt_tokens=b.prompt_tokens,
            completion_tokens=b.completion_tokens,
            reasoning_tokens=b.reasoning_tokens,
            total_tokens=b.total_tokens,
            cost=b.cost,
            duration_ms=b.duration_ms,
            created_at=_dt_str(b.created_at),
            completed_at=_dt_str(b.completed_at),
        )
        for b in batches
    ]

    return {
        "items": items,
        "total": total,
        "summary": _serialize_summary(summary) if summary else None,
    }


@router.get("/batches/{batch_id}")
async def batch_detail(
    batch_id: int,
    role: str = Depends(verify_admin_token),
):
    async with get_session_maker()() as session:
        batches_repo = FeedbackBatchRepository(session)
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)

        batch = await batches_repo.get_by_id(batch_id)
        if not batch:
            raise HTTPException(status_code=404, detail="Батч не найден")

        feedbacks = await feedback_repo.get_by_ids(batch.feedback_ids) if batch.feedback_ids else []

        feedback_chunks: dict[str, list[ChunkItem]] = {}
        for fb in feedbacks:
            chunks = await chunk_repo.get_by_feedback_id(fb.id)
            feedback_chunks[str(fb.id)] = [
                ChunkItem(
                    id=c.id,
                    chunk_type=c.chunk_type,
                    chunk_text=c.text,
                    sentiment=c.sentiment,
                    reasoning_text=None,
                )
                for c in chunks
            ]

    app_settings = get_app_settings()
    settings_names = app_settings.chunk_type_names

    return BatchDetailItem(
        id=batch.id,
        stage=batch.stage,
        status=batch.status,
        batch_count=batch.batch_count,
        total_chunks=batch.total_chunks,
        model=batch.model,
        prompt_tokens=batch.prompt_tokens,
        completion_tokens=batch.completion_tokens,
        reasoning_tokens=batch.reasoning_tokens,
        total_tokens=batch.total_tokens,
        cost=batch.cost,
        duration_ms=batch.duration_ms,
        reasoning_text=batch.reasoning_text,
        created_at=_dt_str(batch.created_at),
        completed_at=_dt_str(batch.completed_at),
        feedbacks=[
            FeedbackListItem(
                id=fb.id,
                year=fb.year,
                age=fb.age,
                occupation=fb.occupation,
                position=fb.position,
                first_time=fb.first_time,
                willing_to_help=fb.willing_to_help,
                overall_sentiment=fb.overall_sentiment,
                processing_stage=fb.processing_stage,
                headlines=fb.headline,
                topics=", ".join(fb.main_topics) if fb.main_topics else None,
                chunks_count=len(feedback_chunks.get(str(fb.id), [])),
                chars_count=fb.response_length,
                batch_id=batch.id,
                created_at=_dt_str(fb.created_at),
            )
            for fb in feedbacks
        ],
        feedback_chunks=feedback_chunks,
        chunk_type_names={
            "personal": settings_names.get("personal", "Личное"),
            "praise": settings_names.get("praise", "Похвала"),
            "problem": settings_names.get("problem", "Проблема"),
            "solution": settings_names.get("solution", "Решение"),
            "proposal": settings_names.get("proposal", "Предложение"),
        },
        emojis={
            "personal": app_settings.emojis.get("personal", ""),
            "praise": app_settings.emojis.get("praise", ""),
            "problem": app_settings.emojis.get("problem", ""),
            "solution": app_settings.emojis.get("solution", ""),
            "proposal": app_settings.emojis.get("proposal", ""),
        },
    )


# ─── Stats ────────────────────────────────────────────────────────────────────


def _serialize_summary(s: BatchSummaryDTO) -> dict:
    return {
        "batches_count": s.batches_count,
        "total_feedbacks": s.total_feedbacks,
        "total_chunks": s.total_chunks,
        "tokens_stats": _dto_to_stat_dict(s.tokens_stats),
        "prompt_tokens_stats": _dto_to_stat_dict(s.prompt_tokens_stats),
        "reasoning_tokens_stats": _dto_to_stat_dict(s.reasoning_tokens_stats),
        "completion_tokens_stats": _dto_to_stat_dict(s.completion_tokens_stats),
        "cost_stats": _dto_to_stat_dict(s.cost_stats),
        "duration_stats": _dto_to_stat_dict(s.duration_stats),
        "chunks_per_feedback_stats": _dto_to_stat_dict(s.chunks_per_feedback_stats),
        "chunks_per_batch_stats": _dto_to_stat_dict(s.chunks_per_batch_stats),
        "chars_per_feedback_stats": _dto_to_stat_dict(s.chars_per_feedback_stats),
        "chars_per_batch_stats": _dto_to_stat_dict(s.chars_per_batch_stats),
    }


@router.get("/stats")
async def view_stats(
    year: int | None = None,
    role: str = Depends(verify_admin_token),
):
    async with get_session_maker()() as session:
        batches_repo = FeedbackBatchRepository(session)
        summary_all = await batches_repo.get_batches_summary(year=year)
        summary_stage1 = await batches_repo.get_batches_summary(year=year, stage="stage1")
        summary_stage2 = await batches_repo.get_batches_summary(year=year, stage="stage2")

    return {
        "all": _serialize_summary(summary_all) if summary_all else None,
        "stage1": _serialize_summary(summary_stage1) if summary_stage1 else None,
        "stage2": _serialize_summary(summary_stage2) if summary_stage2 else None,
    }


# ─── Topics ───────────────────────────────────────────────────────────────────


@router.get("/topics")
async def list_topics(
    type: str | None = None,
    page: int = 1,
    sort: str = "count",
    order: str = "desc",
    role: str = Depends(verify_admin_token),
):
    limit = 30
    offset = (page - 1) * limit

    async with get_session_maker()() as session:
        topic_repo = AnalyticsRepository(session)
        all_topics, all_total = await topic_repo.get_topics_summary(
            limit=limit, offset=offset, sort_by=sort, sort_order=order
        )
        totals = await topic_repo.get_topics_totals()

        filtered_topics = None
        filtered_total = 0
        if type in ("praise", "problem", "proposal", "solution", "personal"):
            valid_sort = {"topic", "count", "median_sentiment"}
            filtered_sort = sort if sort in valid_sort else "count"
            filtered_topics, filtered_total = await topic_repo.get_topics_by_chunk_type(
                type, limit=limit, offset=offset, sort_by=filtered_sort, sort_order=order
            )

    def _topic_to_item(t: dict) -> TopicListItem:
        return TopicListItem(
            topic=t["topic"],
            count=t.get("total") or t.get("count", 0),
            median_sentiment=t.get("total_median_sentiment")
            if "total_median_sentiment" in t
            else t.get("median_sentiment"),
            praise=t.get("praise", 0),
            problem=t.get("problem", 0),
            proposal=t.get("proposal", 0),
            solution=t.get("solution", 0),
            personal=t.get("personal", 0),
            personal_median_sentiment=t.get("personal_median_sentiment"),
            praise_median_sentiment=t.get("praise_median_sentiment"),
            problem_median_sentiment=t.get("problem_median_sentiment"),
            proposal_median_sentiment=t.get("proposal_median_sentiment"),
            solution_median_sentiment=t.get("solution_median_sentiment"),
        )

    return {
        "topics": [_topic_to_item(t) for t in all_topics],
        "filtered_topics": [_topic_to_item(t) for t in filtered_topics]
        if filtered_topics
        else None,
        "pagination": PaginationInfo(
            total=all_total,
            page=page,
            per_page=limit,
            total_pages=max(1, (all_total + limit - 1) // limit),
        ),
        "filtered_pagination": (
            PaginationInfo(
                total=filtered_total,
                page=page,
                per_page=limit,
                total_pages=max(1, (filtered_total + limit - 1) // limit),
            )
            if filtered_topics is not None
            else None
        ),
        "totals": TopicsTotals(
            total=totals.get("total", 0),
            praise=totals.get("praise", 0),
            problem=totals.get("problem", 0),
            proposal=totals.get("proposal", 0),
            solution=totals.get("solution", 0),
            personal=totals.get("personal", 0),
        ),
        "current_type": type,
    }


@router.get("/topics/{topic_name}")
async def topic_detail(
    topic_name: str,
    type: str | None = None,
    page: int = 1,
    role: str = Depends(verify_admin_token),
):
    limit = 50
    offset = (page - 1) * limit

    async with get_session_maker()() as session:
        topic_repo = AnalyticsRepository(session)
        topic_data = await topic_repo.get_topic_details(
            topic_name, chunk_type=type, limit=limit, offset=offset
        )

    app_settings = get_app_settings()
    chunks_data = topic_data.get("chunks", [])

    return {
        "topic_name": topic_name,
        "current_type": type,
        "chunks": [
            ChunkItem(
                id=c["id"],
                feedback_id=c["feedback_id"],
                chunk_type=c["chunk_type"],
                chunk_text=c["text"],
                sentiment=c["sentiment"],
            )
            for c in chunks_data
        ],
        "total": topic_data["total_count"],
        "unique_feedbacks": topic_data["unique_feedbacks"],
        "avg_sentiment": topic_data.get("avg_sentiment"),
        "min_sentiment": topic_data.get("min_sentiment"),
        "max_sentiment": topic_data.get("max_sentiment"),
        "counts_by_type": topic_data.get("counts_by_type", {}),
        "emojis": app_settings.emojis,
        "chunk_type_names": app_settings.chunk_type_names,
    }


# ─── Questions ────────────────────────────────────────────────────────────────


@router.get("/questions")
async def list_questions(
    role: str = Depends(verify_admin_token),
):
    async with get_session_maker()() as session:
        question_repo = QuestionRepository(session)
        questions = await question_repo.get_all(limit=100)

    return {
        "questions": [
            QuestionListItem(
                id=q.id,
                text=q.text,
                cache_hits=q.cache_hits,
                created_at=_dt_str(q.created_at),
            )
            for q in questions
        ]
    }


class QuestionCreateRequest(BaseModel):
    text: str


@router.post("/questions", status_code=201)
async def create_question(
    body: QuestionCreateRequest,
    role: str = Depends(verify_admin_token),
):
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Текст вопроса не может быть пустым")

    async with get_session_maker()() as session:
        question_repo = QuestionRepository(session)
        existing = await question_repo.find_by_text(text)
        if existing:
            return {
                "success": True,
                "duplicate": True,
                "question_id": existing[0].id,
                "message": "Вопрос уже существует",
            }

        embedding_service = EmbeddingService()
        embedding = await embedding_service.embed_text(text)

        question = await question_repo.create(text=text, embedding=embedding)
        await session.commit()

    return {
        "success": True,
        "duplicate": False,
        "question_id": question.id,
        "message": "Вопрос создан",
    }


@router.get("/questions/{question_id}")
async def question_detail(
    question_id: int,
    type: str | None = None,
    role: str = Depends(verify_admin_token),
):
    async with get_session_maker()() as session:
        question_repo = QuestionRepository(session)
        chunk_repo = ChunkRepository(session)

        question = await question_repo.get_by_id(question_id)
        if not question:
            raise HTTPException(status_code=404, detail="Вопрос не найден")

        await question_repo.increment_cache_hits(question_id)

        chunks_with_scores = []
        if question.embedding is not None:
            chunks_with_scores = await chunk_repo.search_by_embedding_with_scores(
                question.embedding, top_k=50
            )

    app_settings = get_app_settings()

    chunk_counts: dict[str, int] = {
        "total": 0,
        "praise": 0,
        "problem": 0,
        "solution": 0,
        "proposal": 0,
        "personal": 0,
    }
    for chunk, _ in chunks_with_scores:
        chunk_counts["total"] += 1
        if chunk.chunk_type in chunk_counts:
            chunk_counts[chunk.chunk_type] += 1

    return {
        "question": QuestionListItem(
            id=question.id,
            text=question.text,
            cache_hits=question.cache_hits + 1,
            created_at=_dt_str(question.created_at),
        ),
        "has_embedding": question.embedding is not None,
        "chunks": [
            {
                "chunk": ChunkItem(
                    id=c.id,
                    feedback_id=c.feedback_id,
                    chunk_type=c.chunk_type,
                    chunk_text=c.text,
                    sentiment=c.sentiment,
                ),
                "similarity": round(float(score), 4) if score is not None else None,
            }
            for c, score in chunks_with_scores
        ],
        "chunk_counts": chunk_counts,
        "current_type": type,
        "emojis": app_settings.emojis,
        "chunk_type_names": app_settings.chunk_type_names,
    }


# ─── CSV Upload ───────────────────────────────────────────────────────────────


@router.post("/upload")
async def upload_csv(
    file: UploadFile = File(...),
    year: int = Form(...),
    role: str = Depends(verify_admin_token),
):
    filename = file.filename or ""
    if not filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Файл должен быть в формате CSV")

    max_csv_size = 50 * 1024 * 1024
    content = await file.read()
    if len(content) > max_csv_size:
        raise HTTPException(
            status_code=413,
            detail=f"Файл слишком большой. Максимальный размер: {max_csv_size // (1024 * 1024)} МБ",
        )

    content_str = content.decode("utf-8")
    process_csv_upload.delay(content_str, year)

    logger.info("csv_uploaded", filename=filename, year=year)

    return {"success": True, "message": "CSV-файл принят к обработке", "year": year}


# ─── Metrics ──────────────────────────────────────────────────────────────────


@router.get("/metrics")
async def admin_metrics(
    role: str = Depends(verify_admin_token),
):
    """Возвращает текущие значения Prometheus-метрик для визуализации."""
    try:
        from app.core import metrics as app_metrics

        return MetricsSnapshot(
            feedbacks_processed=_prom_counter(app_metrics._get_metric("PROCESSED_FEEDBACKS")),
            chunks_created=_prom_counter(app_metrics._get_metric("CREATED_CHUNKS")),
            topics_total=_prom_gauge(app_metrics._get_metric("TOPICS_TOTAL")),
            avg_chunks_per_feedback=_prom_gauge(app_metrics._get_metric("AVG_CHUNKS_PER_FEEDBACK")),
            llm_requests=_prom_counter(app_metrics._get_metric("LLM_REQUESTS"), sum_labels=True),
            llm_cost_total=_prom_counter(app_metrics._get_metric("LLM_COST"), sum_labels=True),
            llm_tokens_prompt=_prom_counter(
                app_metrics._get_metric("LLM_TOKENS_PROMPT"), sum_labels=True
            ),
            llm_tokens_completion=_prom_counter(
                app_metrics._get_metric("LLM_TOKENS_COMPLETION"), sum_labels=True
            ),
            llm_tokens_reasoning=_prom_counter(
                app_metrics._get_metric("LLM_TOKENS_REASONING"), sum_labels=True
            ),
            errors_total=_prom_counter(app_metrics._get_metric("ERRORS"), sum_labels=True),
            database_errors=_prom_counter(
                app_metrics._get_metric("DATABASE_ERRORS"), sum_labels=True
            ),
            celery_queue_length=_prom_gauge(app_metrics._get_metric("CELERY_QUEUE_LENGTH")),
            batch_buffer_size=_prom_gauge(app_metrics._get_metric("BATCH_BUFFER_SIZE")),
        )
    except Exception as e:
        logger.warning("metrics_snapshot_failed", error=str(e))
        return MetricsSnapshot()


def _prom_counter(metric, sum_labels: bool = False) -> int:
    """Безопасно читает значение Prometheus Counter."""
    if metric is None:
        return 0
    try:
        if sum_labels and hasattr(metric, "_metrics"):
            total = 0
            for labels_val in metric._metrics.values():
                for child_val in (
                    labels_val.values() if isinstance(labels_val, dict) else [labels_val]
                ):
                    total += child_val._value.get() if hasattr(child_val, "_value") else 0
            return int(total)
        if hasattr(metric, "_value"):
            return int(metric._value.get())
        return 0
    except Exception:
        return 0


def _prom_gauge(metric) -> float:
    """Безопасно читает значение Prometheus Gauge."""
    if metric is None:
        return 0.0
    try:
        if hasattr(metric, "_metrics"):
            total = 0.0
            for labels_val in metric._metrics.values():
                if isinstance(labels_val, dict):
                    for child_val in labels_val.values():
                        total += child_val._value.get() if hasattr(child_val, "_value") else 0
                else:
                    total += labels_val._value.get() if hasattr(labels_val, "_value") else 0
            return total
        if hasattr(metric, "_value"):
            return float(metric._value.get())
        return 0.0
    except Exception:
        return 0.0
