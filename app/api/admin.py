import secrets

import secrets

import secrets
from datetime import UTC, timedelta, tzinfo

import secrets
from datetime import UTC, timedelta, tzinfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.templating import Jinja2Templates

from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.db.database import get_session_maker
from app.db.repositories import (
    BatchStatsRepository,
    ChunkRelationRepository,
    ChunkRepository,
    FeedbackAnswerRepository,
    FeedbackRepository,
    QuestionRepository,
)
from app.db.repositories.topic_repository import TopicRepository
from app.services.chunking import EmbeddingService
from app.utils.colors import get_chunk_color, get_sentiment_color
from app.workers.tasks import get_current_year, process_csv_upload

logger = get_logger(__name__)
router = APIRouter()

security = HTTPBasic()

templates = Jinja2Templates(directory="templates")
templates.env.filters["chunk_color"] = get_chunk_color
templates.env.filters["sentiment_color"] = get_sentiment_color


def _get_display_timezone() -> tzinfo:
    """Возвращает timezone для отображения из конфига."""
    from app.core.config import get_app_settings

    tz_name = get_app_settings().app.get("display_timezone", "UTC")
    return timedelta(hours=3) if tz_name == "Europe/Moscow" else timedelta()


def _format_datetime_msk(dt) -> str:
    """Форматирует datetime в локальном timezone."""
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    tz = _get_display_timezone()
    local_dt = dt.astimezone(tz)
    return local_dt.strftime("%d.%m.%Y %H:%M")


templates.env.filters["msk"] = _format_datetime_msk


def _get_display_timezone() -> tzinfo:
    """Возвращает timezone для отображения из конфига."""
    from app.core.config import get_app_settings

    tz_name = get_app_settings().app.get("display_timezone", "UTC")
    return timedelta(hours=3) if tz_name == "Europe/Moscow" else timedelta()


def _format_datetime_msk(dt) -> str:
    """Форматирует datetime в локальном timezone."""
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    tz = _get_display_timezone()
    local_dt = dt.astimezone(tz)
    return local_dt.strftime("%d.%m.%Y %H:%M")


templates.env.filters["msk"] = _format_datetime_msk

settings = get_settings()


def verify_credentials(credentials: HTTPBasicCredentials = Depends(security)) -> bool:
    if secrets.compare_digest(
        credentials.username.encode(), settings.admin_username.encode()
    ) and secrets.compare_digest(credentials.password.encode(), settings.admin_password.encode()):
        return True
    raise HTTPException(status_code=401, detail="Неверные учетные данные")


@router.get("/", response_class=HTMLResponse)
async def admin_index(request: Request, authenticated: bool = Depends(verify_credentials)):
    return templates.TemplateResponse(
        "index.html", {"request": request, "title": "Панель администратора"}
    )


@router.get("/feedbacks", response_class=HTMLResponse)
async def list_feedbacks(
    request: Request,
    year: int | None = None,
    page: int = 1,
    message: str | None = None,
    sort: str = "id",
    order: str = "asc",
    authenticated: bool = Depends(verify_credentials),
):
    limit = 100
    offset = (page - 1) * limit

    async with get_session_maker()() as session:
        feedback_repo = FeedbackRepository(session)
        batches_repo = BatchStatsRepository(session)

        feedbacks, total = await feedback_repo.list_(
            year=year, limit=limit, offset=offset, sort_by=sort, sort_order=order
        )

        batches = await batches_repo.get_batches(year=year)
        batches_total = len(batches)
        summary_all = await batches_repo.get_batches_summary(year=year)
        summary_stage1 = await batches_repo.get_batches_summary(year=year, stage="stage1")
        summary_stage2 = await batches_repo.get_batches_summary(year=year, stage="stage2")

    pages = (total + limit - 1) // limit

    years = list(range(2020, get_current_year() + 2))

    return templates.TemplateResponse(
        "feedbacks/list.html",
        {
            "request": request,
            "feedbacks": feedbacks,
            "current_year": year,
            "years": years,
            "page": page,
            "pages": pages,
            "total": total,
            "sort_by": sort,
            "sort_order": order,
            "title": "Список отзывов",
            "message": message,
            "batches": batches,
            "batches_total": batches_total,
            "summary_all": summary_all,
            "summary_stage1": summary_stage1,
            "summary_stage2": summary_stage2,
        },
    )


@router.get("/batch/{stats_id}", response_class=HTMLResponse)
async def view_batch(
    request: Request,
    stats_id: int,
    authenticated: bool = Depends(verify_credentials),
):
    async with get_session_maker()() as session:
        batches_repo = BatchStatsRepository(session)
        feedback_repo = FeedbackRepository(session)

        batch = await batches_repo.get_batch_by_id(stats_id)
        if not batch:
            raise HTTPException(status_code=404, detail="Батч не найден")

        feedbacks = await feedback_repo.get_by_ids(batch.feedback_ids) if batch.feedback_ids else []

    return templates.TemplateResponse(
        "feedbacks/batch_detail.html",
        {
            "request": request,
            "batch": batch,
            "feedbacks": feedbacks,
            "title": f"Батч #{stats_id}",
        },
    )


@router.get("/feedbacks/{feedback_id}", response_class=HTMLResponse)
async def view_feedback(
    request: Request, feedback_id: int, authenticated: bool = Depends(verify_credentials)
):
    async with get_session_maker()() as session:
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)
        chunk_relation_repo = ChunkRelationRepository(session)
        feedback_answer_repo = FeedbackAnswerRepository(session)

        feedback = await feedback_repo.get_by_id(feedback_id)
        if not feedback:
            raise HTTPException(status_code=404, detail="Отзыв не найден")

        chunks = await chunk_repo.get_by_feedback_id(feedback_id)
        chunk_relations = await chunk_relation_repo.get_by_feedback_id(feedback_id)
        feedback_answers = await feedback_answer_repo.get_by_feedback_id(feedback_id)
        answers = {fa.question_type: fa.answer_text for fa in feedback_answers}

    chunk_map = {c.id: c for c in chunks}

    return templates.TemplateResponse(
        "feedbacks/detail.html",
        {
            "request": request,
            "feedback": feedback,
            "answers": answers,
            "feedback_answers": feedback_answers,
            "chunks": chunks,
            "chunk_relations": chunk_relations,
            "chunk_map": chunk_map,
            "title": f"Отзыв #{feedback_id}",
            "emojis": get_app_settings().emojis,
            "chunk_type_names": get_app_settings().chunk_type_names,
        },
    )


@router.post("/feedbacks/{feedback_id}/delete")
async def delete_feedback(feedback_id: int, authenticated: bool = Depends(verify_credentials)):
    async with get_session_maker()() as session:
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)

        await chunk_repo.delete_by_feedback_id(feedback_id)

        success = await feedback_repo.delete(feedback_id)

        if not success:
            raise HTTPException(status_code=404, detail="Отзыв не найден")

        await session.commit()

    return RedirectResponse(url="/admin/feedbacks?message=delete_success", status_code=303)


@router.post("/feedbacks/{feedback_id}/rechunk")
async def rechunk_feedback(feedback_id: int, authenticated: bool = Depends(verify_credentials)):
    from app.workers.tasks import process_feedback_chunking

    settings = get_settings()
    if not settings.llm_enabled:
        raise HTTPException(
            status_code=400,
            detail="LLM отключён. Включите LLM для переразбиения чанков.",
        )

    async with get_session_maker()() as session:
        chunk_repo = ChunkRepository(session)
        await chunk_repo.delete_by_feedback_id(feedback_id)
        await session.commit()

    process_feedback_chunking.delay(feedback_id)

    logger.info("feedback_rechunked", feedback_id=feedback_id)

    return RedirectResponse(
        url=f"/admin/feedbacks/{feedback_id}?message=rechunk_started",
        status_code=303,
    )


@router.post("/feedbacks/{feedback_id}/retry-stage2")
async def retry_stage2(feedback_id: int, authenticated: bool = Depends(verify_credentials)):
    """
    Повторяет второй этап обработки отзыва (детальный анализ).

    Используется, если первый этап выполнен, но второй по какой-то причине не был.
    """
    from app.core.config import get_app_settings
    from app.workers.tasks import process_feedback_chunking

    settings = get_settings()
    app_settings = get_app_settings()

    if not settings.llm_enabled:
        raise HTTPException(
            status_code=400,
            detail="LLM отключён. Включите LLM для повтора второго этапа.",
        )

    if not app_settings.stage2_enabled:
        raise HTTPException(
            status_code=400,
            detail="Второй этап отключён в конфигурации.",
        )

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

        # Запускаем stage2 напрямую, без сброса на stage1
        from app.workers.tasks import process_feedbacks_batch

        process_feedbacks_batch.delay([feedback_id], stage="stage2")

    logger.info("feedback_stage2_retry", feedback_id=feedback_id)

    return RedirectResponse(
        url=f"/admin/feedbacks/{feedback_id}?message=stage2_retry_started",
        status_code=303,
    )


@router.post("/chunks/{chunk_id}/regenerate-embedding")
async def regenerate_chunk_embedding(
    chunk_id: int, authenticated: bool = Depends(verify_credentials)
):
    from app.workers.tasks import generate_embeddings_batch

    settings = get_settings()
    if not settings.llm_enabled:
        raise HTTPException(
            status_code=400,
            detail="LLM отключён. Включите LLM для генерации эмбеддинга.",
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

    return RedirectResponse(
        url=f"/admin/feedbacks/{chunk.feedback_id}?message=embedding_regen_started",
        status_code=303,
    )


@router.get("/upload", response_class=HTMLResponse)
async def upload_page(request: Request, authenticated: bool = Depends(verify_credentials)):
    return templates.TemplateResponse(
        "upload.html",
        {"request": request, "title": "Загрузка CSV", "current_year": get_current_year()},
    )


@router.post("/upload")
async def upload_csv(
    file: UploadFile = File(...),
    year: int = Form(...),
    authenticated: bool = Depends(verify_credentials),
):
    filename = file.filename or ""
    if not filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Файл должен быть в формате CSV")

    # Лимит размера файла: 50 МБ
    MAX_CSV_SIZE = 50 * 1024 * 1024
    content = await file.read()
    if len(content) > MAX_CSV_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"Файл слишком большой. Максимальный размер: {MAX_CSV_SIZE // (1024 * 1024)} МБ",
        )
    content_str = content.decode("utf-8")

    process_csv_upload.delay(content_str, year)

    logger.info("csv_uploaded", filename=filename, year=year)

    return RedirectResponse(
        url=f"/admin/feedbacks?year={year}&message=upload_success", status_code=303
    )


@router.get("/topics", response_class=HTMLResponse)
async def list_topics(
    request: Request,
    type: str | None = None,
    page: int = 1,
    sort: str = "total",
    order: str = "desc",
    authenticated: bool = Depends(verify_credentials),
):
    """Отображает страницу со списком тем.

    Args:
        type: Тип фильтрации (None - все, praise - похвала, problem - проблема, proposal - предложение, solution - решение, vibe - вайб).
        page: Номер страницы для пагинации.
        sort: Поле для сортировки.
        order: Направление сортировки (asc, desc).
    """
    limit = 30
    offset = (page - 1) * limit

    async with get_session_maker()() as session:
        topic_repo = TopicRepository(session)

        # Все темы (для основной таблицы) — без лимита для подсчёта общей суммы
        all_topics, all_total = await topic_repo.get_topics_summary(
            limit=limit, offset=offset, sort_by=sort, sort_order=order
        )
        all_total_mentions, _ = await topic_repo.get_topics_summary(
            limit=999999, offset=0, sort_by="topic", sort_order="asc"
        )

        # Фильтрованные темы
        filtered_topics = None
        filtered_total = 0
        filtered_total_mentions = 0
        if type == "praise":
            filtered_topics, filtered_total = await topic_repo.get_topics_by_chunk_type(
                "praise", limit=limit, offset=offset, sort_by=sort, sort_order=order
            )
            filtered_total_mentions, _ = await topic_repo.get_topics_by_chunk_type(
                "praise", limit=999999, offset=0, sort_by="topic", sort_order="asc"
            )
        elif type == "problem":
            filtered_topics, filtered_total = await topic_repo.get_topics_by_chunk_type(
                "problem", limit=limit, offset=offset, sort_by=sort, sort_order=order
            )
            filtered_total_mentions, _ = await topic_repo.get_topics_by_chunk_type(
                "problem", limit=999999, offset=0, sort_by="topic", sort_order="asc"
            )
        elif type == "proposal":
            filtered_topics, filtered_total = await topic_repo.get_topics_by_chunk_type(
                "proposal", limit=limit, offset=offset, sort_by=sort, sort_order=order
            )
            filtered_total_mentions, _ = await topic_repo.get_topics_by_chunk_type(
                "proposal", limit=999999, offset=0, sort_by="topic", sort_order="asc"
            )
        elif type == "solution":
            filtered_topics, filtered_total = await topic_repo.get_topics_by_chunk_type(
                "solution", limit=limit, offset=offset, sort_by=sort, sort_order=order
            )
            filtered_total_mentions, _ = await topic_repo.get_topics_by_chunk_type(
                "solution", limit=999999, offset=0, sort_by="topic", sort_order="asc"
            )
        elif type == "vibe":
            filtered_topics, filtered_total = await topic_repo.get_topics_by_chunk_type(
                "vibe", limit=limit, offset=offset, sort_by=sort, sort_order=order
            )
            filtered_total_mentions, _ = await topic_repo.get_topics_by_chunk_type(
                "vibe", limit=999999, offset=0, sort_by="topic", sort_order="asc"
            )

    all_pages = (all_total + limit - 1) // limit if all_total > 0 else 1
    filtered_pages = (filtered_total + limit - 1) // limit if filtered_total > 0 else 1

    # Суммируем упоминания по всем данным (не только по текущей странице)
    total_all_mentions = sum(t["total"] for t in all_total_mentions)
    total_filtered_mentions = (
        sum(t["count"] for t in filtered_total_mentions) if filtered_total_mentions else 0
    )

    # Суммы по каждому типу для вкладок (по всем данным, не по странице)
    praise_total = sum(t["praise"] for t in all_total_mentions)
    problem_total = sum(t["problem"] for t in all_total_mentions)
    solution_total = sum(t["solution"] for t in all_total_mentions)
    proposal_total = sum(t["proposal"] for t in all_total_mentions)
    vibe_total = sum(t["vibe"] for t in all_total_mentions)

    return templates.TemplateResponse(
        "topics/index.html",
        {
            "request": request,
            "title": "Темы",
            "topics": all_topics,
            "filtered_topics": filtered_topics,
            "current_type": type,
            "current_page": page,
            "all_pages": all_pages,
            "filtered_pages": filtered_pages,
            "total_topics": all_total,
            "total_filtered": filtered_total,
            "total_all_mentions": total_all_mentions,
            "total_filtered_mentions": total_filtered_mentions,
            "praise_total_count": praise_total,
            "problem_total_count": problem_total,
            "solution_total_count": solution_total,
            "proposal_total_count": proposal_total,
            "vibe_total_count": vibe_total,
            "sort_by": sort,
            "sort_order": order,
            "emojis": get_app_settings().emojis,
            "chunk_type_names": get_app_settings().chunk_type_names,
        },
    )

    # Суммы по каждому типу для вкладок (по всем данным, не по странице)
    praise_total = sum(t["praise"] for t in all_total_mentions)
    problem_total = sum(t["problem"] for t in all_total_mentions)
    solution_total = sum(t["solution"] for t in all_total_mentions)
    proposal_total = sum(t["proposal"] for t in all_total_mentions)
    vibe_total = sum(t["vibe"] for t in all_total_mentions)

    return templates.TemplateResponse(
        "topics/index.html",
        {
            "request": request,
            "title": "Темы",
            "topics": all_topics,
            "filtered_topics": filtered_topics,
            "current_type": type,
            "current_page": page,
            "all_pages": all_pages,
            "filtered_pages": filtered_pages,
            "total_topics": all_total,
            "total_filtered": filtered_total,
            "total_all_mentions": total_all_mentions,
            "total_filtered_mentions": total_filtered_mentions,
            "praise_total_count": praise_total,
            "problem_total_count": problem_total,
            "solution_total_count": solution_total,
            "proposal_total_count": proposal_total,
            "vibe_total_count": vibe_total,
            "sort_by": sort,
            "sort_order": order,
            "emojis": get_app_settings().emojis,
            "chunk_type_names": get_app_settings().chunk_type_names,
        },
    )

    return templates.TemplateResponse(
        "topics/index.html",
        {
            "request": request,
            "title": "Темы",
            "topics": all_topics,
            "filtered_topics": filtered_topics,
            "current_type": type,
            "current_page": page,
            "all_pages": all_pages,
            "filtered_pages": filtered_pages,
            "total_topics": all_total,
            "total_filtered": filtered_total,
            "total_all_mentions": total_all_mentions,
            "total_filtered_mentions": total_filtered_mentions,
            "sort_by": sort,
            "sort_order": order,
            "emojis": get_app_settings().emojis,
            "chunk_type_names": get_app_settings().chunk_type_names,
        },
    )


@router.get("/topics/{topic_name}", response_class=HTMLResponse)
async def get_topic_detail(
    request: Request,
    topic_name: str,
    type: str | None = None,
    page: int = 1,
    authenticated: bool = Depends(verify_credentials),
):
    """
    Отображает страницу с детальной информацией о топике.

    Args:
        topic_name: Имя топика.
        type: Опциональный фильтр по типу чанка.
        page: Номер страницы для пагинации.
    """
    limit = 50
    offset = (page - 1) * limit

    async with get_session_maker()() as session:
        topic_repo = TopicRepository(session)
        topic_data = await topic_repo.get_topic_details(
            topic_name, chunk_type=type, limit=limit, offset=offset
        )

    app_settings = get_app_settings()
    emojis = app_settings.emojis
    chunk_type_names = app_settings.chunk_type_names

    return templates.TemplateResponse(
        "topics/detail.html",
        {
            "request": request,
            "title": f"Топик: {topic_name}",
            "topic_data": topic_data,
            "current_type": type,
            "page": page,
            "limit": limit,
            "emojis": emojis,
            "chunk_type_names": chunk_type_names,
        },
    )


@router.get("/questions", response_class=HTMLResponse)
async def list_questions(
    request: Request,
    message: str | None = None,
    authenticated: bool = Depends(verify_credentials),
):
    """
    Отображает список вопросов пользователей.

    Args:
        request: Объект запроса.
        message: Сообщение для отображения (например, об успешном создании).
    """
    async with get_session_maker()() as session:
        question_repo = QuestionRepository(session)
        questions = await question_repo.get_all(limit=100)

    return templates.TemplateResponse(
        "questions/index.html",
        {
            "request": request,
            "title": "Вопросы",
            "questions": questions,
            "message": message,
        },
    )


@router.post("/questions", response_class=RedirectResponse)
async def create_question(
    text: str = Form(...),
    authenticated: bool = Depends(verify_credentials),
):
    """
    Создаёт новый вопрос.

    При наличии дубликата - показывает его пользователю.

    Args:
        text: Текст вопроса.
    """
    text = text.strip()
    if not text:
        return RedirectResponse("/admin/questions?message=empty", status_code=302)

    async with get_session_maker()() as session:
        question_repo = QuestionRepository(session)

        existing = await question_repo.find_by_text(text)
        if existing:
            return RedirectResponse(
                f"/admin/questions?message=duplicate&id={existing[0].id}",
                status_code=302,
            )

        embedding_service = EmbeddingService()
        embedding = await embedding_service.embed_text(text)

        question = await question_repo.create(text=text, embedding=embedding)
        await session.commit()

    return RedirectResponse(f"/admin/questions?message=created&id={question.id}", status_code=302)


@router.get("/questions/{question_id}", response_class=HTMLResponse)
async def question_detail(
    request: Request,
    question_id: int,
    type: str | None = None,
    authenticated: bool = Depends(verify_credentials),
):
    """
    Отображает детали вопроса и связанные чанки.

    При отображении увеличивает счётчик cache_hits.

    Args:
        request: Объект запроса.
        question_id: ID вопроса.
        type: Опциональный фильтр по типу чанка.
    """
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
                question.embedding,
                top_k=50,
            )

    app_settings = get_app_settings()
    emojis = app_settings.emojis
    chunk_type_names = app_settings.chunk_type_names

    chunk_counts = {
        "total": len(chunks_with_scores),
        "praise": 0,
        "problem": 0,
        "solution": 0,
        "proposal": 0,
        "vibe": 0,
    }
    for chunk, _ in chunks_with_scores:
        if chunk.chunk_type in chunk_counts:
            chunk_counts[chunk.chunk_type] += 1

    return templates.TemplateResponse(
        "questions/detail.html",
        {
            "request": request,
            "title": f"Вопрос #{question_id}",
            "question": question,
            "chunks": chunks_with_scores,
            "current_type": type,
            "chunk_counts": chunk_counts,
            "emojis": emojis,
            "chunk_type_names": chunk_type_names,
        },
    )
