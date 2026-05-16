"""
Общие утилиты для tools.

Предоставляет единый интерфейс для:
- Работы с базой данных
- Вычисления cosine similarity
- Reciprocal Rank Fusion (RRF)

Functions:
    create_tool_session_maker: Создаёт фабрику сессий для утилит.
    cosine_similarity: Вычисляет косинусное сходство между двумя векторами.
    rrf_fusion: Объединяет результаты через Reciprocal Rank Fusion.
"""

import math
import re
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

if TYPE_CHECKING:
    pass


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Вычисляет косинусное сходство между двумя векторами."""
    dot_product = sum(a * b for a, b in zip(v1, v2, strict=True))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot_product / (norm1 * norm2)


def rrf_fusion(
    vector_results: list[tuple[int, float]],
    bm25_results: list[tuple[int, float]],
    k: int = 60,
    limit: int = 10,
) -> list[tuple[int, float]]:
    """Объединяет результаты векторного и BM25 поиска через Reciprocal Rank Fusion."""
    vector_map = {chunk_id: rank for rank, (chunk_id, _) in enumerate(vector_results, 1)}
    bm25_map = {chunk_id: rank for rank, (chunk_id, _) in enumerate(bm25_results, 1)}
    all_ids = set(vector_map.keys()) | set(bm25_map.keys())
    rrf_scores: dict[int, float] = {}
    for chunk_id in all_ids:
        rank_v = vector_map.get(chunk_id, 1000)
        rank_b = bm25_map.get(chunk_id, 1000)
        score = 1.0 / (k + rank_v) + 1.0 / (k + rank_b)
        rrf_scores[chunk_id] = score
    sorted_results = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
    return sorted_results[:limit]


def create_tool_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    """
    Создаёт фабрику сессий для утилит.

    Args:
        db_host: Опциональный хост БД (localhost или localhost:5432).

    Returns:
        async_sessionmaker[AsyncSession]: Фабрика для создания сессий.

    Example:
        session_maker = create_tool_session_maker("localhost:5432")
        async with session_maker() as session:
            result = await session.execute(select(Chunk))
    """
    from app.core.config import get_settings

    settings = get_settings()
    url = settings.database_url

    if db_host:
        if ":" in db_host:
            host, port = db_host.rsplit(":", 1)
            url = re.sub(r"@[^:/]+(?::\d+)?/", f"@{host}:{port}/", url)
        else:
            url = re.sub(r"@([^:]+):", f"@{db_host}:", url)

    engine = create_async_engine(url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
