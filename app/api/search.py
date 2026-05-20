"""
API эндпоинты для гибридного поиска.

Предоставляет endpoint /api/search для семантического
и полнотекстового поиска чанков через RRF.

"""

import traceback

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.database import get_db

logger = get_logger(__name__)
router = APIRouter()


class SearchResponse(BaseModel):
    """Ответ поиска."""

    total_count: int
    items: list[dict]
    cutoff_index: int | None = None


@router.get("/search", response_model=SearchResponse)
async def search(
    request: Request,
    q: str = Query(..., description="Поисковый запрос"),
    type: list[str] | None = Query(None, description="Типы чанков (фильтр)"),
    sentiment_min: float | None = Query(None, ge=-1, le=1, description="Мин. сентимент"),
    sentiment_max: float | None = Query(None, ge=-1, le=1, description="Макс. сентимент"),
    year: int | None = Query(None, description="Год отзыва"),
    mode: str = Query("analytics", description="Режим: analytics или quick"),
    limit: int = Query(10, ge=1, le=100, description="Количество результатов"),
    offset: int = Query(0, ge=0, description="Смещение"),
    auto_cutoff: bool = Query(False, description="Автоматически обрезать до knee point"),
    session: AsyncSession = Depends(get_db),
) -> SearchResponse:
    """
    Гибридный поиск чанков.

    Объединяет векторный поиск (pgvector) и BM25 через RRF.
    Поддерживает фильтры по типу, сентименту и году.
    При auto_cutoff=true и наличии knee point автоматически обрезает
    результаты до порога релевантности.

    Args:
        request: Объект запроса (для доступа к app.state).
        q: Поисковый запрос.
        type: Фильтр по типу чанка.
        sentiment_min: Минимальный сентимент.
        sentiment_max: Максимальный сентимент.
        year: Год отзыва.
        mode: Режим поиска.
        limit: Количество результатов.
        offset: Смещение.
        session: Сессия БД.

    Returns:
        SearchResponse: Результаты поиска.
    """
    if not q or not q.strip():
        raise HTTPException(status_code=422, detail="Query cannot be empty")

    try:
        from app.db.repositories.repositories import ChunkRepository
        from app.services.bm25_index import get_bm25_index
        from app.services.chunking import EmbeddingService
        from app.services.search_service import SearchService

        chunk_repo = ChunkRepository(session)
        embedding_service = EmbeddingService()

        # Получаем BM25 индекс
        bm25_index = await get_bm25_index()

        # Получаем реранкер из app.state
        reranker = getattr(request.app.state, "reranker", None)

        search_service = SearchService(
            chunk_repository=chunk_repo,
            bm25_index=bm25_index,
            embedding_service=embedding_service,
            reranker=reranker,
        )

        filters = {}
        if type:
            filters["chunk_types"] = type
        if sentiment_min is not None:
            filters["sentiment_min"] = sentiment_min
        if sentiment_max is not None:
            filters["sentiment_max"] = sentiment_max
        if year:
            filters["year"] = year

        result = await search_service.search(
            query=q,
            session=session,
            mode=mode,
            top_k=limit + offset,
            filters=filters,
        )

        # Auto cutoff до пагинации (иначе на странице 2+ будет пусто)
        cutoff_index = result.cutoff_index
        all_items = result.items
        total_count = result.total_count

        if auto_cutoff and cutoff_index is not None:
            cutoff_limit = cutoff_index + 1
            all_items = all_items[:cutoff_limit]
            total_count = cutoff_limit

        items = all_items[offset : offset + limit]

        return SearchResponse(
            total_count=total_count,
            items=items,
            cutoff_index=cutoff_index,
        )

    except Exception as e:
        logger.error("search_failed", query=q[:50], error=str(e), traceback=traceback.format_exc())
        raise HTTPException(status_code=502, detail="Search service unavailable") from e
