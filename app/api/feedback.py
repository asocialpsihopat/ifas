"""
API эндпоинты для фронтенда.

Предоставляет endpoints для списка отзывов, детальной страницы
и облака тем.
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.database import get_db
from app.db.repositories import (
    AnalyticsRepository,
    FeedbackAnswerRepository,
    FeedbackRepository,
)

logger = get_logger(__name__)
router = APIRouter()


# --- Response Models ---


class AnswerItem(BaseModel):
    """Элемент ответа в списке отзывов."""

    question_type: str
    question_text: str
    answer_text: str | None = None
    headline: str | None = None
    sentiment: float | None = None
    is_detailed: bool | None = None
    detailed_topics: list[str] | None = None


class FeedbackItem(BaseModel):
    """Элемент списка отзывов."""

    id: int
    year: int
    age: str | None = None
    occupation: str | None = None
    position: str | None = None
    first_time: bool | None = None
    willing_to_help: bool | None = None
    answered_at: datetime | None = None
    is_processed: bool
    overall_sentiment: float | None = None
    headline: str | None = None
    main_topics: list[str] | None = None
    is_detailed: bool | None = None
    writing_style: str | None = None
    chunks_count: int
    response_length: int
    answers: list[AnswerItem]


class FeedbacksListResponse(BaseModel):
    """Ответ списка отзывов."""

    total: int
    page: int
    per_page: int
    feedbacks: list[FeedbackItem]


class ChunkItem(BaseModel):
    """Элемент чанка в детальном ответе."""

    id: int
    chunk_type: str
    text: str
    sentiment: float
    topics: list[str]
    position: int | None = None
    start_char: int | None = None
    end_char: int | None = None


class FeedbackDetailResponse(BaseModel):
    """Ответ детальной страницы отзыва."""

    id: int
    year: int
    age: str | None = None
    occupation: str | None = None
    position: str | None = None
    first_time: bool | None = None
    willing_to_help: bool | None = None
    answered_at: datetime | None = None
    is_processed: bool
    processing_stage: str | None = None
    overall_sentiment: float | None = None
    headline: str | None = None
    main_topics: list[str] | None = None
    is_detailed: bool | None = None
    writing_style: str | None = None
    response_length: int
    chunks_count: int
    answers: list[AnswerItem]
    chunks: list[ChunkItem]


class TopicCloudItem(BaseModel):
    """Элемент облака тем."""

    topic: str
    total_count: int
    median_sentiment: float | None = None
    counts_by_type: dict[str, int] = {}
    median_sentiment_by_type: dict[str, float | None] = {}


class TopicsCloudResponse(BaseModel):
    """Ответ облака тем."""

    topics: list[TopicCloudItem]


# --- Validators ---


def _validate_type(type_value: list[str] | str | None) -> list[str] | None:
    """Валидация параметра type."""
    if type_value is None:
        return None
    if isinstance(type_value, str):
        type_value = [type_value]
    allowed = {"personal", "praise", "problem", "solution", "proposal"}
    for t in type_value:
        if t not in allowed:
            raise HTTPException(status_code=422, detail=f"Invalid type. Must be one of: {allowed}")
    return type_value


def _validate_sort_by(sort_by: str) -> str:
    """Валидация и нормализация sort_by."""
    allowed = {"id", "answered_at", "overall_sentiment", "chunks_count", "response_length"}
    if sort_by not in allowed:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=f"Invalid sort_by: {sort_by}. Allowed: {', '.join(sorted(allowed))}")
    return sort_by


# --- Endpoints ---


@router.get("/feedbacks", response_model=FeedbacksListResponse)
async def list_feedbacks(
    year: int = Query(..., description="Год (обязательно)"),
    type: list[str] | None = Query(
        None, description="Тип ответа (можно несколько: type=praise&type=problem)"
    ),
    age: str | None = Query(None, description="Возрастная группа"),
    occupation: str | None = Query(None, description="Сфера деятельности"),
    position: str | None = Query(None, description="Позиция/должность"),
    first_time: bool | None = Query(None, description="Первый раз на фестивале?"),
    willing_to_help: bool | None = Query(None, description="Готов помочь?"),
    is_detailed: bool | None = Query(None, description="Развернутый ответ?"),
    sentiment_min: float | None = Query(None, ge=-1, le=1, description="Мин. общий сентимент"),
    sentiment_max: float | None = Query(None, ge=-1, le=1, description="Макс. общий сентимент"),
    page: int = Query(1, ge=1, description="Номер страницы"),
    per_page: int = Query(50, ge=1, description="Количество на страницу"),
    sort_by: str = Query("answered_at", description="Поле для сортировки"),
    sort_order: Literal["asc", "desc"] = Query("desc", description="Направление сортировки"),
    session: AsyncSession = Depends(get_db),
) -> FeedbacksListResponse:
    """
    Список отзывов с фильтрацией и пагинацией.

    Args:
        year: Год (обязательно).
        type: Фильтр по типу ответа.
        age: Фильтр по возрасту.
        occupation: Фильтр по сфере деятельности.
        position: Фильтр по позиции.
        first_time: Фильтр по первому разу.
        willing_to_help: Фильтр по готовности помочь.
        is_detailed: Фильтр по развернутому ответу.
        sentiment_min: Минимальный общий сентимент.
        sentiment_max: Максимальный общий сентимент.
        page: Номер страницы.
        per_page: Количество на страницу.
        sort_by: Поле для сортировки.
        sort_order: Направление сортировки.
        session: Сессия БД.

    Returns:
        FeedbacksListResponse: Список отзывов с пагинацией.
    """
    try:
        per_page = min(per_page, 100)
        # Валидация
        type = _validate_type(type)
        sort_by = _validate_sort_by(sort_by)

        # Получаем тексты вопросов из настроек
        question_texts = get_app_settings().csv.get("questions", {})

        feedback_repo = FeedbackRepository(session)

        # Получаем отзывы с фильтрацией
        feedbacks_data, total = await feedback_repo.get_feedbacks_with_filters(
            year=year,
            type=type,
            age=age,
            occupation=occupation,
            position=position,
            first_time=first_time,
            willing_to_help=willing_to_help,
            is_detailed=is_detailed,
            sentiment_min=sentiment_min,
            sentiment_max=sentiment_max,
            page=page,
            per_page=per_page,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        # Получаем answers для каждого отзыва
        answer_repo = FeedbackAnswerRepository(session)
        result_feedbacks = []

        for fb_data in feedbacks_data:
            # Получаем ответы
            answers_result = await answer_repo.get_by_feedback_id(fb_data["id"])
            sorted_answers = sorted(
                answers_result,
                key=lambda a: {
                    "personal": 0,
                    "praise": 1,
                    "problem": 2,
                    "solution": 3,
                    "proposal": 4,
                }.get(a.question_type, 99),
            )

            answers = [
                AnswerItem(
                    question_type=ans.question_type,
                    question_text=question_texts.get(ans.question_type, ans.question_type),
                    answer_text=ans.answer_text,
                    headline=ans.headline,
                    sentiment=ans.sentiment,
                    is_detailed=ans.is_detailed,
                    detailed_topics=ans.detailed_topics,
                )
                for ans in sorted_answers
            ]

            result_feedbacks.append(
                FeedbackItem(
                    id=fb_data["id"],
                    year=fb_data["year"],
                    age=fb_data["age"],
                    occupation=fb_data["occupation"],
                    position=fb_data["position"],
                    first_time=fb_data["first_time"],
                    willing_to_help=fb_data["willing_to_help"],
                    answered_at=fb_data["answered_at"],
                    is_processed=fb_data["is_processed"],
                    overall_sentiment=fb_data["overall_sentiment"],
                    headline=fb_data["headline"],
                    main_topics=fb_data["main_topics"],
                    is_detailed=fb_data["is_detailed"],
                    writing_style=fb_data["writing_style"],
                    chunks_count=fb_data["chunks_count"],
                    response_length=fb_data["response_length"],
                    answers=answers,
                )
            )

        return FeedbacksListResponse(
            total=total,
            page=page,
            per_page=per_page,
            feedbacks=result_feedbacks,
        )

    except Exception as e:
        logger.error("feedbacks_list_failed", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to fetch feedbacks") from e


@router.get("/feedbacks/{feedback_id}", response_model=FeedbackDetailResponse)
async def get_feedback_detail(
    feedback_id: int = Path(..., ge=1, description="ID отзыва"),
    session: AsyncSession = Depends(get_db),
) -> FeedbackDetailResponse:
    """
    Детальная страница отзыва.

    Args:
        feedback_id: ID отзыва.
        session: Сессия БД.

    Returns:
        FeedbackDetailResponse: Детальная информация об отзыве.

    Raises:
        HTTPException: 404 если отзыв не найден.
    """
    try:
        feedback_repo = FeedbackRepository(session)
        feedback_data = await feedback_repo.get_by_id_with_relations(feedback_id)

        if not feedback_data:
            raise HTTPException(status_code=404, detail="Feedback not found")

        # Сортировка answers по фиксированному порядку
        answers = feedback_data["answers"]
        sorted_answers = sorted(
            answers,
            key=lambda a: {"personal": 0, "praise": 1, "problem": 2, "solution": 3, "proposal": 4}.get(
                a["question_type"], 99
            ),
        )

        question_texts = get_app_settings().csv.get("questions", {})

        # Сортировка chunks по position
        chunks = feedback_data["chunks"]
        sorted_chunks = sorted(
            chunks, key=lambda c: c["position"] if c["position"] is not None else 999999
        )

        return FeedbackDetailResponse(
            id=feedback_data["id"],
            year=feedback_data["year"],
            age=feedback_data["age"],
            occupation=feedback_data["occupation"],
            position=feedback_data["position"],
            first_time=feedback_data["first_time"],
            willing_to_help=feedback_data["willing_to_help"],
            answered_at=feedback_data["answered_at"],
            is_processed=feedback_data["is_processed"],
            processing_stage=feedback_data["processing_stage"],
            overall_sentiment=feedback_data["overall_sentiment"],
            headline=feedback_data["headline"],
            main_topics=feedback_data["main_topics"],
            is_detailed=feedback_data["is_detailed"],
            writing_style=feedback_data["writing_style"],
            response_length=feedback_data["response_length"],
            chunks_count=len(chunks),
            answers=[
                AnswerItem(
                    question_type=ans["question_type"],
                    question_text=question_texts.get(ans["question_type"], ans["question_type"]),
                    answer_text=ans["answer_text"],
                    headline=ans["headline"],
                    sentiment=ans["sentiment"],
                    is_detailed=ans["is_detailed"],
                    detailed_topics=ans["detailed_topics"],
                )
                for ans in sorted_answers
            ],
            chunks=[
                ChunkItem(
                    id=c["id"],
                    chunk_type=c["chunk_type"],
                    text=c["text"],
                    sentiment=c["sentiment"],
                    topics=c["topics"],
                    position=c["position"],
                    start_char=c["start_char"],
                    end_char=c["end_char"],
                )
                for c in sorted_chunks
            ],
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("feedback_detail_failed", feedback_id=feedback_id, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to fetch feedback") from e


class ConfigChunkTypeNamesResponse(BaseModel):
    """Ответ с названиями типов чанков из конфига."""

    chunk_type_names: dict[str, str]


class SentimentLabelsResponse(BaseModel):
    """Метки сентимента с emoji."""

    positive: str
    neutral: str
    negative: str


class ConfigResponse(BaseModel):
    """Полный ответ конфигурации для фронтенда."""

    sentiment: dict[str, str]
    sentiment_labels: SentimentLabelsResponse
    chunk_type_names: dict[str, str]
    chunk_type_emojis: dict[str, str]
    chunk_type_colors: dict[str, str]
    default_year: int
    cloud_display_limit: int


@router.get("/config", response_model=ConfigResponse)
async def get_config() -> ConfigResponse:
    """
    Получить цвета и названия типов чанков из конфига (для фронтенда).
    """
    try:
        app_settings = get_app_settings()
        sentiment_colors = app_settings.colors.get("sentiment", {})
        sentiment_labels_raw = app_settings.colors.get("sentiment_labels", {})
        chunk_type_names = app_settings.chunk_type_names
        chunk_type_emojis_raw = app_settings.emojis
        chunk_colors_raw = app_settings.colors.get("chunks", {})
        chunk_type_emojis = {
            type_name: chunk_type_emojis_raw.get(type_name, "")
            for type_name in ["personal", "praise", "problem", "solution", "proposal"]
        }

        return ConfigResponse(
            sentiment={
                "positive": sentiment_colors.get("positive", "#22c55e"),
                "neutral": sentiment_colors.get("neutral", "#6b7280"),
                "negative": sentiment_colors.get("negative", "#ef4444"),
            },
            sentiment_labels=SentimentLabelsResponse(
                positive=sentiment_labels_raw.get("positive", "😍"),
                neutral=sentiment_labels_raw.get("neutral", "😐"),
                negative=sentiment_labels_raw.get("negative", "😡"),
            ),
            chunk_type_names={
                "personal": chunk_type_names.get("personal", "Личное"),
                "praise": chunk_type_names.get("praise", "Похвала"),
                "problem": chunk_type_names.get("problem", "Проблема"),
                "solution": chunk_type_names.get("solution", "Решение"),
                "proposal": chunk_type_names.get("proposal", "Предложение"),
            },
            chunk_type_emojis=chunk_type_emojis,
            chunk_type_colors={
                "proposal": chunk_colors_raw.get("proposal", "#3b82f6"),
                "solution": chunk_colors_raw.get("solution", "#14b8a6"),
                "personal": chunk_colors_raw.get("personal", "#f97316"),
            },
            default_year=app_settings.default_year,
            cloud_display_limit=app_settings.cloud_display_limit,
        )
    except Exception as e:
        logger.error("config_failed", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to fetch config") from e


@router.get("/topics/cloud", response_model=TopicsCloudResponse)
async def get_topics_cloud(
    year: int | None = Query(None, description="Год (опционально)"),
    type: list[str] | None = Query(
        None, description="Типы (personal/praise/problem/solution/proposal)"
    ),
    sentiment_min: float | None = Query(None, ge=-1, le=1, description="Мин. сентимент"),
    sentiment_max: float | None = Query(None, ge=-1, le=1, description="Макс. сентимент"),
    filter_topics: list[str] | None = Query(
        None, description="Темы для фильтрации по совместной встречаемости"
    ),
    min_count: int = Query(1, ge=1, description="Минимальное количество"),
    limit: int = Query(100, ge=1, le=10000, description="Максимум результатов"),
    session: AsyncSession = Depends(get_db),
) -> TopicsCloudResponse:
    """
    Данные для облака тегов.

    Args:
        year: Год (опционально).
        type: Список типов (опционально). Тема включается если есть хотя бы один из типов.
        sentiment_min: Минимальный сентимент (опционально).
        sentiment_max: Максимальный сентимент (опционально).
        filter_topics: Темы для фильтрации по совместной встречаемости (опционально).
        min_count: Минимальное количество.
        limit: Максимум результатов.
        session: Сессия БД.

    Returns:
        TopicsCloudResponse: Список тем с агрегированными данными.
    """
    try:
        validated_types = _validate_type(type)

        analytics_repo = AnalyticsRepository(session)

        if filter_topics:
            topics_data, _ = await analytics_repo.get_topics_by_cooccurrence(
                filter_topics=filter_topics,
                limit=limit,
                offset=0,
                sort_by="count",
                sort_order="desc",
                year=year,
                sentiment_min=sentiment_min,
                sentiment_max=sentiment_max,
                types=validated_types,
            )
        else:
            topics_data, _ = await analytics_repo.get_topics_summary(
                limit=limit,
                offset=0,
                sort_by="count",
                sort_order="desc",
                year=year,
                sentiment_min=sentiment_min,
                sentiment_max=sentiment_max,
                types=validated_types,
            )

        filtered_topics = []
        for topic in topics_data:
            if topic["total"] < min_count:
                continue

            if validated_types and not filter_topics:
                if not any(topic.get(t, 0) > 0 for t in validated_types):
                    continue

            filtered_topics.append(
                TopicCloudItem(
                    topic=topic["topic"],
                    total_count=topic["total"],
                    median_sentiment=topic.get("total_median_sentiment"),
                    counts_by_type={
                        "praise": topic.get("praise", 0),
                        "problem": topic.get("problem", 0),
                        "solution": topic.get("solution", 0),
                        "proposal": topic.get("proposal", 0),
                        "personal": topic.get("personal", 0),
                    },
                    median_sentiment_by_type={
                        "praise": topic.get("praise_median_sentiment"),
                        "problem": topic.get("problem_median_sentiment"),
                        "solution": topic.get("solution_median_sentiment"),
                        "proposal": topic.get("proposal_median_sentiment"),
                        "personal": topic.get("personal_median_sentiment"),
                    },
                )
            )

        return TopicsCloudResponse(topics=filtered_topics)

    except HTTPException:
        raise
    except Exception as e:
        logger.error("topics_cloud_failed", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to fetch topics cloud") from e
