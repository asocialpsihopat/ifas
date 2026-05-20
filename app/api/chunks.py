"""
API эндпоинты для работы с чанками по темам.

"""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.database import get_db
from app.db.repositories.analytics_repository import AnalyticsRepository

logger = get_logger(__name__)
router = APIRouter()


class AnswerResponse(BaseModel):
    """Данные ответа на вопрос."""

    answer_text: str | None
    headline: str | None
    sentiment: float | None
    detailed_topics: list[str]


class ChunkWithAnswerItem(BaseModel):
    """Элемент чанка с данными об ответе."""

    id: int
    text: str
    chunk_type: str
    sentiment: float
    topics: list[str]
    feedback_id: int
    start_char: int | None
    end_char: int | None
    answered_at: str | None
    answer: AnswerResponse | None


class ChunksByTopicResponse(BaseModel):
    """Ответ с чанками по темам."""

    total_count: int
    items: list[ChunkWithAnswerItem]


def _validate_type(types: list[str] | None) -> list[str] | None:
    """Валидация типов чанков."""
    if not types:
        return None
    allowed = {"vibe", "praise", "problem", "solution", "proposal"}
    return [t for t in types if t.lower() in allowed]


@router.get("/chunks", response_model=ChunksByTopicResponse, deprecated=True)
@router.get("/chunks/by-topic", response_model=ChunksByTopicResponse, include_in_schema=False)
async def get_chunks_by_topic(
    topics: list[str] = Query(..., description="Список тем для фильтрации"),
    year: int | None = Query(None, description="Год (опционально)"),
    type: list[str] | None = Query(None, description="Типы чанков (vibe/praise/problem/solution/proposal)"),
    sentiment_min: float | None = Query(None, ge=-1, le=1, description="Мин. сентимент"),
    sentiment_max: float | None = Query(None, ge=-1, le=1, description="Макс. сентимент"),
    sort_by: str = Query("sentiment", description="Поле сортировки: sentiment, answered_at"),
    sort_order: str = Query("asc", description="Направление сортировки: asc, desc"),
    page: int = Query(1, ge=1, description="Номер страницы"),
    per_page: int = Query(20, ge=1, description="Количество на странице"),
    session: AsyncSession = Depends(get_db),
) -> ChunksByTopicResponse:
    """
    Получить чанки, отфильтрованные по тегам.

    Args:
        topics: Список нормализованных имён тем (display_name).
        year: Год (опционально).
        type: Фильтр по типам чанков.
        sentiment_min: Минимальный сентимент (опционально).
        sentiment_max: Максимальный сентимент (опционально).
        sort_by: Поле сортировки (sentiment, answered_at).
        sort_order: Направление сортировки (asc, desc).
        page: Номер страницы.
        per_page: Количество результатов на странице.
        session: Сессия БД.

    Returns:
        ChunksByTopicResponse: Чанки с данными об ответах.
    """
    try:
        per_page = min(per_page, 100)
        validated_types = _validate_type(type)
        offset = (page - 1) * per_page

        analytics_repo = AnalyticsRepository(session)
        items_data, total = await analytics_repo.get_chunks_by_topics(
            topics=topics,
            limit=per_page,
            offset=offset,
            year=year,
            sentiment_min=sentiment_min,
            sentiment_max=sentiment_max,
            types=validated_types,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        items = [
            ChunkWithAnswerItem(
                id=item["id"],
                text=item["text"],
                chunk_type=item["chunk_type"],
                sentiment=item["sentiment"],
                topics=item["topics"],
                feedback_id=item["feedback_id"],
                start_char=item["start_char"],
                end_char=item["end_char"],
                answered_at=item["answered_at"],
                answer=AnswerResponse(**item["answer"]) if item["answer"] else None,
            )
            for item in items_data
        ]

        return ChunksByTopicResponse(
            total_count=total,
            items=items,
        )

    except Exception as e:
        logger.error("chunks_by_topic_failed", topics=topics, error=str(e))
        raise
