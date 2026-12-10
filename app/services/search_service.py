"""Сервис гибридного поиска с RRF.

Объединяет векторный поиск (pgvector) и BM25 через Reciprocal Rank Fusion.
Позволяет искать чанки по семантическому и полнотекстовому критерию.

Classes:
    SearchService: Основной класс для гибридного поиска.
    SearchResult: DTO с результатами поиска.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.repositories.chunk_topic_repository import ChunkTopicRepository
from app.utils.knee import find_knee_point

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.db.repositories.repositories import ChunkRepository
    from app.services.bm25_index import BM25Index
    from app.services.chunking import EmbeddingService
    from app.services.reranker.base import BaseReranker

logger = get_logger(__name__)


# In-memory кэш результатов поиска: {cache_key: (results, cutoff_index, timestamp)}
_search_cache: dict[str, tuple[list[tuple[int, float]], int | None, float]] = {}
_SEARCH_CACHE_TTL = 300  # 5 минут


def _get_rrf_k() -> int:
    """Получает параметр k для RRF из конфига."""
    return get_app_settings().embedding.rrf_k


@dataclass
class SearchResult:
    """Результат гибридного поиска."""

    total_count: int
    items: list[dict]
    cutoff_index: int | None = None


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
        chunk_repository: ChunkRepository,
        bm25_index: BM25Index,
        embedding_service: EmbeddingService,
        reranker: BaseReranker | None = None,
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

    def _get_mmr_config(self) -> dict:
        """Получает конфигурацию MMR из настроек."""
        return get_app_settings().reranker.mmr

    async def _apply_length_bonus(
        self,
        candidates: list[tuple[int, float]],
        session: AsyncSession,
        threshold: int = 50,
    ) -> list[tuple[int, float]]:
        """
        Применяет бонус за длину текста.

        weight = min(1.0, 0.7 + 0.3 * log(1 + len(text) / threshold))

        Args:
            candidates: Список (chunk_id, score) после RRF.
            session: Сессия БД.
            threshold: Порог для расчёта бонуса (символов).

        Returns:
            Список с модифицированными скорами.
        """
        if not candidates:
            return []

        chunk_ids = [chunk_id for chunk_id, _ in candidates]
        texts = await self.chunk_repository.get_texts_batch(chunk_ids)

        scored_candidates = []
        for chunk_id, original_score in candidates:
            text = texts.get(chunk_id, "")
            text_len = len(text) if text else 0
            weight = min(1.0, 0.7 + 0.3 * math.log(1 + text_len / threshold))
            new_score = original_score * weight
            scored_candidates.append((chunk_id, new_score))

        scored_candidates.sort(key=lambda x: x[1], reverse=True)
        return scored_candidates

    async def _apply_mmr(
        self,
        candidates: list[tuple[int, float]],
        query_embedding: list[float],
        session: AsyncSession,
        lambda_param: float = 0.6,
        top_k: int = 30,
    ) -> list[tuple[int, float]]:
        """
        Применяет Maximal Marginal Relevance.

        Векторизованная реализация через numpy:
        1. Загрузить эмбеддинги кандидатов одним SQL-запросом
        2. Нормализовать все эмбеддинги для косинусного сходства
        3. На каждой итерации вычислить mmr для всех оставшихся кандидатов:
           mmr = lambda * score - (1-lambda) * max_similarity_to_selected
        4. Выбрать кандидат с максимальным mmr

        Args:
            candidates: Список (chunk_id, score) после бонуса длины.
            query_embedding: Эмбеддинг запроса.
            lambda_param: Баланс между релевантностью и разнообразием (0-1).
            top_k: Количество кандидатов для отбора.
            session: Сессия БД.

        Returns:
            Список отобранных кандидатов.
        """
        if not candidates or top_k >= len(candidates):
            return candidates

        chunk_ids = [chunk_id for chunk_id, _ in candidates]
        embeddings = await self.chunk_repository.get_embeddings_batch(chunk_ids)

        if not embeddings:
            return candidates[:top_k]

        candidate_scores = dict(candidates)

        # Собираем эмбеддинги в numpy матрицу в порядке кандидатов
        embs = []
        valid_ids = []
        for chunk_id in chunk_ids:
            if chunk_id in embeddings:
                embs.append(np.array(embeddings[chunk_id], dtype=np.float64))
                valid_ids.append(chunk_id)

        if not embs:
            return candidates[:top_k]

        emb_matrix = np.stack(embs)  # (n, dim)

        # Нормализация для косинусного сходства
        norms = np.linalg.norm(emb_matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1
        emb_matrix_norm = emb_matrix / norms

        n = len(valid_ids)
        selected_mask = np.zeros(n, dtype=bool)
        selected: list[tuple[int, float]] = []

        for _ in range(min(top_k, n)):
            if not selected_mask.any():
                # Первая итерация: выбираем по score (нет выбранных для diversity)
                scores_arr = np.array([candidate_scores[cid] for cid in valid_ids])
                best_idx = int(np.argmax(scores_arr))
            else:
                # Векторизованное вычисление MMR для всех оставшихся кандидатов
                remaining_mask = ~selected_mask
                remaining_embs = emb_matrix_norm[remaining_mask]
                selected_embs = emb_matrix_norm[selected_mask]

                # Матрица сходства: (remaining_n, n_selected)
                sim_matrix = remaining_embs @ selected_embs.T
                max_sim = sim_matrix.max(axis=1)  # (remaining_n,)

                remaining_scores = np.array(
                    [candidate_scores[cid] for cid in np.array(valid_ids)[remaining_mask]]
                )

                mmr_vals = lambda_param * remaining_scores - (1 - lambda_param) * max_sim
                best_remaining_idx = int(np.argmax(mmr_vals))

                # Обратное отображение в индекс original valid_ids
                best_idx = int(np.where(remaining_mask)[0][best_remaining_idx])

            selected.append((valid_ids[best_idx], candidate_scores[valid_ids[best_idx]]))
            selected_mask[best_idx] = True

        return selected

    def _make_cache_key(self, query: str, filters: dict, mode: str = "analytics", top_k: int = 10) -> str:
        """Создаёт ключ кэша на основе запроса, фильтров, режима и top_k."""
        return f"{query}::{mode}::{top_k}::{sorted(filters.items())}"

    async def search(  # noqa: PLR0912, PLR0915
        self,
        query: str,
        session: AsyncSession,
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
        cache_key = self._make_cache_key(query, filters, mode, top_k)
        now = time.monotonic()

        # Проверяем кэш
        cached = _search_cache.get(cache_key)
        if cached is not None and (now - cached[2]) < _SEARCH_CACHE_TTL:
            cached_results, cached_cutoff, _ = cached
            logger.info("search_cache_hit", query=query[:50], results=len(cached_results))
            return await self._build_response(cached_results, cached_cutoff, query, session, top_k, start_time)

        # 1. Векторный поиск с фильтрами в SQL
        embedding = await self.embedding_service.embed_text(query)
        vector_results: list[tuple[int, float]] = []

        if embedding:
            candidates = await self.chunk_repository.search_by_embedding_with_scores(
                embedding,
                top_k=500,
                chunk_types=filters.get("chunk_types"),
                year=filters.get("year"),
                sentiment_min=filters.get("sentiment_min"),
                sentiment_max=filters.get("sentiment_max"),
            )
            vector_results = [(c.id, score) for c, score in candidates]

        # 2. BM25 поиск + ранняя фильтрация
        query_lemma = await self._lemmatize(query)
        bm25_results = self.bm25_index.search(query_lemma, top_k=500)
        bm25_results = await self._filter_bm25_results(bm25_results, filters, session)

        # 3. RRF объединение
        mmr_config = self._get_mmr_config()
        mmr_enabled = mmr_config.get("top_k", 50) < 500

        preselection_top = mmr_config.get("preselection_top", 150)
        mmr_top_k = mmr_config.get("top_k", 50)

        final_results = self._rrf_fusion(
            vector_results, bm25_results, limit=preselection_top
        )

        mmr_time_ms = 0
        length_bonus_time_ms = 0

        if mmr_enabled:
            length_start = time.time()
            final_results = await self._apply_length_bonus(
                final_results,
                session,
                threshold=mmr_config.get("length_threshold", 50),
            )
            length_bonus_time_ms = round((time.time() - length_start) * 1000)

            mmr_start = time.time()
            final_results = await self._apply_mmr(
                final_results,
                embedding if embedding else [],
                session,
                lambda_param=mmr_config.get("lambda", 0.6),
                top_k=mmr_top_k,
            )
            mmr_time_ms = round((time.time() - mmr_start) * 1000)

            logger.info(
                "mmr_applied",
                query=query[:50],
                preselection=preselection_top,
                mmr_top_k=mmr_top_k,
                selected=len(final_results),
                length_bonus_ms=length_bonus_time_ms,
                mmr_ms=mmr_time_ms,
            )

        # 3.5. Реранкинг (если включен) — исправлен N+1 через batch get_texts_batch
        if self.reranker and final_results and mode != "quick":
            try:
                chunk_ids_rerank = [cid for cid, _ in final_results]
                texts_map = await self.chunk_repository.get_texts_batch(chunk_ids_rerank)
                texts: list[str] = []
                chunk_id_map: dict[int, int] = {}

                for _idx, cid in enumerate(chunk_ids_rerank):
                    text = texts_map.get(cid)
                    if text:
                        texts.append(text)
                        chunk_id_map[len(texts) - 1] = cid

                if texts:
                    ranked = await self.reranker.rerank(query, texts)

                    if ranked:
                        new_results = []
                        for idx, new_score in ranked:
                            if idx < len(texts):
                                orig_chunk_id = chunk_id_map[idx]
                                new_results.append((orig_chunk_id, new_score))
                        if new_results:
                            final_results = new_results
                        logger.info(
                            "reranking_applied",
                            query=query[:50],
                            candidates=len(texts),
                            reranked=len(new_results),
                        )
                    else:
                        logger.warning(
                            "reranker_returned_empty",
                            query=query[:50],
                            candidates=len(texts),
                        )
            except Exception as e:
                logger.error("reranking_failed", error=str(e))

        # 3.6. Knee detection на всём списке (до фильтрации)
        cutoff_index = None
        if final_results:
            scores = [score for _, score in final_results]
            knee_config = get_app_settings().reranker.knee
            sensitivity = knee_config.get("sensitivity", 0.5)
            early_bias = knee_config.get("early_bias", 0.3)
            cutoff_index = find_knee_point(scores, sensitivity=sensitivity, early_bias=early_bias)
            if cutoff_index is not None:
                logger.info(
                    "knee_detected",
                    query=query[:50],
                    cutoff_index=cutoff_index,
                    sensitivity=sensitivity,
                    early_bias=early_bias,
                )

        # Сохраняем в кэш
        _search_cache[cache_key] = (list(final_results), cutoff_index, now)

        return await self._build_response(final_results, cutoff_index, query, session, top_k, start_time)

    async def _build_response(
        self,
        final_results: list[tuple[int, float]],
        cutoff_index: int | None,
        query: str,
        session: AsyncSession,
        top_k: int,
        start_time: float,
    ) -> SearchResult:
        """Формирует ответ поиска с batch-загрузкой данных."""
        total = len(final_results)
        items: list[dict] = []

        if not final_results:
            elapsed = round(time.time() - start_time, 2)
            logger.info("hybrid_search_completed", query=query[:50], total=0, returned=0, duration_seconds=elapsed)
            return SearchResult(total_count=0, items=[], cutoff_index=cutoff_index)

        chunk_ids = [cid for cid, _ in final_results[:top_k]]
        chunks = await self.chunk_repository.get_by_ids(chunk_ids)
        chunk_map = {c.id: c for c in chunks}

        topic_repo = ChunkTopicRepository(session)
        topics_map = await topic_repo.get_by_chunk_ids(chunk_ids)

        for chunk_id, score in final_results[:top_k]:
            chunk = chunk_map.get(chunk_id)
            if chunk:
                items.append(
                    {
                        "id": chunk.id,
                        "text": chunk.text,
                        "chunk_type": chunk.chunk_type,
                        "sentiment": chunk.sentiment,
                        "topics": topics_map.get(chunk_id, []),
                        "feedback_id": chunk.feedback_id,
                        "score": score,
                    }
                )

        elapsed = round(time.time() - start_time, 2)
        logger.info(
            "hybrid_search_completed",
            query=query[:50],
            total=total,
            returned=len(items),
            duration_seconds=elapsed,
        )

        return SearchResult(total_count=total, items=items, cutoff_index=cutoff_index)

    async def _filter_bm25_results(
        self,
        bm25_results: list[tuple[int, float]],
        filters: dict,
        session: AsyncSession,
    ) -> list[tuple[int, float]]:
        """Применяет фильтры к BM25 результатам до RRF."""
        if not filters or not bm25_results:
            return bm25_results

        year = filters.get("year")
        chunk_types = filters.get("chunk_types")
        sentiment_min = filters.get("sentiment_min")
        sentiment_max = filters.get("sentiment_max")

        if year is None and chunk_types is None and sentiment_min is None and sentiment_max is None:
            return bm25_results

        chunk_ids = [cid for cid, _ in bm25_results]
        chunks = await self.chunk_repository.get_by_ids(chunk_ids)
        chunk_map = {c.id: c for c in chunks}

        filtered = []
        for chunk_id, score in bm25_results:
            chunk = chunk_map.get(chunk_id)
            if not chunk:
                continue
            if year is not None and chunk.feedback and chunk.feedback.year != year:
                continue
            if chunk_types is not None and chunk.chunk_type not in chunk_types:
                continue
            if sentiment_min is not None and chunk.sentiment < sentiment_min:
                continue
            if sentiment_max is not None and chunk.sentiment > sentiment_max:
                continue
            filtered.append((chunk_id, score))
        return filtered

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

        sorted_results = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_results[:limit]

    async def _apply_filters(
        self,
        results: list[tuple[int, float]],
        filters: dict,
        session: AsyncSession,
    ) -> list[tuple[int, float]]:
        """
        Применяет фильтры к результатам.

        Поддерживает: year, sentiment_min, sentiment_max.

        Args:
            results: Список (chunk_id, score).
            filters: Словарь фильтров.
            session: Сессия БД для загрузки данных чанков.

        Returns:
            list[tuple[int, float]]: Отфильтрованные результаты.
        """
        if not filters:
            return results

        year = filters.get("year")
        chunk_types = filters.get("chunk_types")
        sentiment_min = filters.get("sentiment_min")
        sentiment_max = filters.get("sentiment_max")

        if year is None and chunk_types is None and sentiment_min is None and sentiment_max is None:
            return results

        # Загружаем чанки для фильтрации
        from app.db.repositories.repositories import ChunkRepository

        chunk_repo = ChunkRepository(session)
        chunk_ids = [cid for cid, _ in results]
        chunks = await chunk_repo.get_by_ids(chunk_ids)
        chunk_map = {c.id: c for c in chunks}

        filtered = []
        for chunk_id, score in results:
            chunk = chunk_map.get(chunk_id)
            if not chunk:
                continue

            if year is not None and chunk.feedback and chunk.feedback.year != year:
                continue

            if chunk_types is not None and chunk.chunk_type not in chunk_types:
                continue

            if sentiment_min is not None and chunk.sentiment < sentiment_min:
                continue

            if sentiment_max is not None and chunk.sentiment > sentiment_max:
                continue

            filtered.append((chunk_id, score))

        return filtered
