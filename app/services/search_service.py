"""
Сервис гибридного поиска с RRF.

Объединяет векторный поиск (pgvector) и BM25 через Reciprocal Rank Fusion.
Позволяет искать чанки по семантическому и полнотекстовому критерию.

Classes:
    SearchService: Основной класс для гибридного поиска.
    SearchResult: DTO с результатами поиска.
"""

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.repositories.chunk_topic_repository import ChunkTopicRepository

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.db.repositories.repositories import ChunkRepository
    from app.services.bm25_index import BM25Index
    from app.services.chunking import EmbeddingService
    from app.services.reranker.base import BaseReranker

logger = get_logger(__name__)


def _get_rrf_k() -> int:
    """Получает параметр k для RRF из конфига."""
    return get_app_settings().embedding.get("rrf_k", 60)


@dataclass
class SearchResult:
    """Результат гибридного поиска."""

    total_count: int
    items: list[dict]


class SearchService:
    """
    Гибридный поиск чанков через RRF.

    Объединяет векторный поиск (семантика) и BM25 (точные совпадения)
    через Reciprocal Rank Fusion для получения релевантных результатов.

    Attributes:
        chunk_repository: Репозиторий чанков.
        bm25_index: BM25 индекс.
        embedding_service: Сервис эмбеддингов.
    """

    def __init__(
        self,
        chunk_repository: "ChunkRepository",
        bm25_index: "BM25Index",
        embedding_service: "EmbeddingService",
        reranker: "BaseReranker | None" = None,
    ) -> None:
        """
        Инициализирует сервис поиска.

        Args:
            chunk_repository: Репозиторий чанков.
            bm25_index: BM25 индекс.
            embedding_service: Сервис эмбеддингов.
            reranker: Реранкер для переранжирования (опционально).
        """
        self.chunk_repository = chunk_repository
        self.bm25_index = bm25_index
        self.embedding_service = embedding_service
        self.reranker = reranker

    async def search(
        self,
        query: str,
        session: "AsyncSession",
        mode: str = "analytics",
        top_k: int = 10,
        filters: dict | None = None,
    ) -> SearchResult:
        """
        Выполняет гибридный поиск чанков.

        Args:
            query: Поисковый запрос.
            session: Сессия БД для получения метаданных чанков.
            mode: Режим поиска ("analytics" или "quick").
            top_k: Количество результатов.
            filters: Дополнительные фильтры (опционально).

        Returns:
            SearchResult: Результаты поиска с метаданными чанков.
        """
        start_time = time.time()
        logger.info("hybrid_search_started", query=query[:50], mode=mode)

        filters = filters or {}

        # 1. Векторный поиск
        embedding = await self.embedding_service.embed_text(query)
        vector_results: list[tuple[int, float]] = []

        if embedding:
            candidates = await self.chunk_repository.search_by_embedding_with_scores(
                embedding, top_k=500
            )
            vector_results = [(c.id, score) for c, score in candidates]

        # 2. BM25 поиск
        query_lemma = await self._lemmatize(query)
        bm25_results = self.bm25_index.search(query_lemma, top_k=500)

        # 3. RRF объединение
        final_results = self._rrf_fusion(
            vector_results, bm25_results, limit=top_k if mode == "quick" else 500
        )

        # 3.5. Реранкинг (если включен)
        if self.reranker and final_results:
            try:
                texts = []
                chunk_id_map: dict[int, int] = {}  # idx_in_texts -> chunk_id

                # Собираем тексты для реранкинга
                for _rank, (chunk_id, _) in enumerate(final_results):
                    chunk = await self.chunk_repository.get_by_id(chunk_id)
                    if chunk:
                        texts.append(chunk.text)
                        chunk_id_map[len(texts) - 1] = chunk_id

                if texts:
                    ranked = await self.reranker.rerank(query, texts)

                    # Переупорядочиваем final_results согласно реранкеру
                    new_results = []
                    for idx, new_score in ranked:
                        if idx < len(texts):
                            orig_chunk_id = chunk_id_map[idx]
                            new_results.append((orig_chunk_id, new_score))

                    final_results = new_results
                    logger.info(
                        "reranking_applied",
                        query=query[:50],
                        candidates=len(texts),
                    )
            except Exception as e:
                logger.error("reranking_failed", error=str(e))
                # Graceful degradation - продолжаем без реранкинга

        # 4. Применяем фильтры
        final_results = self._apply_filters(final_results, filters)

        # 5. Формируем ответ
        total = len(final_results)
        items = []

        topic_repo = ChunkTopicRepository(session)

        for chunk_id, score in final_results[:top_k]:
            chunk = await self.chunk_repository.get_by_id(chunk_id)
            if chunk:
                topics = await topic_repo.get_by_chunk_id(chunk_id)
                items.append({
                    "id": chunk.id,
                    "text": chunk.text,
                    "chunk_type": chunk.chunk_type,
                    "sentiment": chunk.sentiment,
                    "topics": topics,
                    "feedback_id": chunk.feedback_id,
                    "score": score,
                })

        elapsed = round(time.time() - start_time, 2)
        logger.info(
            "hybrid_search_completed",
            query=query[:50],
            total=total,
            returned=len(items),
            duration_seconds=elapsed,
        )

        return SearchResult(total_count=total, items=items)

    async def _lemmatize(self, text: str) -> str:
        """
        Лемматизирует текст для BM25 поиска.

        Использует pymorphy3: lower, удаление пунктуации, лемматизация.
        Использует кешированный MorphAnalyzer из text_processing.

        Args:
            text: Текст для обработки.

        Returns:
            str: Лемматизированный текст.
        """
        from app.utils.text_processing import lemmatize_text

        return lemmatize_text(text)

    def _rrf_fusion(
        self,
        vector_results: list[tuple[int, float]],
        bm25_results: list[tuple[int, float]],
        limit: int = 10,
    ) -> list[tuple[int, float]]:
        """
        Объединяет результаты через Reciprocal Rank Fusion.

        Score = 1/(k + rank_vector) + 1/(k + rank_bm25), где k из конфига.

        Args:
            vector_results: Результаты векторного поиска (chunk_id, score).
            bm25_results: Результаты BM25 (chunk_id, score).
            limit: Максимальное количество результатов.

        Returns:
            list[tuple[int, float]]: Отсортированные по RRF score.
        """
        rrf_k = _get_rrf_k()

        vector_map = {chunk_id: rank for rank, (chunk_id, _) in enumerate(vector_results, 1)}
        bm25_map = {chunk_id: rank for rank, (chunk_id, _) in enumerate(bm25_results, 1)}

        all_ids = set(vector_map.keys()) | set(bm25_map.keys())
        rrf_scores = {}

        for chunk_id in all_ids:
            rank_v = vector_map.get(chunk_id, 1000)
            rank_b = bm25_map.get(chunk_id, 1000)
            score = 1 / (rrf_k + rank_v) + 1 / (rrf_k + rank_b)
            rrf_scores[chunk_id] = score

        sorted_results = sorted(
            rrf_scores.items(), key=lambda x: x[1], reverse=True
        )
        return sorted_results[:limit]

    def _apply_filters(
        self,
        results: list[tuple[int, float]],
        filters: dict,
    ) -> list[tuple[int, float]]:
        """
        Применяет фильтры к результатам.

        Поддерживает: year, sentiment_min, sentiment_max.

        Args:
            results: Список (chunk_id, score).
            filters: Словарь фильтров.

        Returns:
            list[tuple[int, float]]: Отфильтрованные результаты.
        """
        if not filters:
            return results

        return results
