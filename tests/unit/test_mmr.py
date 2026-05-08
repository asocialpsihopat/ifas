"""
Unit-тесты для MMR и бонуса длины.

Tests:
    TestLengthBonus: Тесты бонуса за длину текста.
    TestMMR: Тесты Maximal Marginal Relevance.
"""

import math
from unittest.mock import AsyncMock, MagicMock

import pytest


class TestLengthBonus:
    """Тесты для бонуса длины."""

    @pytest.fixture
    def search_service(self):
        """Создаёт мок SearchService для тестирования."""
        from app.services.search_service import SearchService

        service = SearchService(
            chunk_repository=MagicMock(),
            bm25_index=MagicMock(),
            embedding_service=MagicMock(),
            reranker=None,
        )
        return service

    @pytest.mark.asyncio
    async def test_long_chunk_gets_weight_above_1(self, search_service):
        """Длинный чанк (>200 символов) должен получить weight > 0.7."""
        candidates = [(1, 0.5), (2, 0.5)]

        search_service.chunk_repository.get_texts_batch = AsyncMock(
            return_value={
                1: "A" * 500,  # 500 символов - длинный
                2: "B" * 20,  # 20 символов - короткий
            }
        )

        result = await search_service._apply_length_bonus(
            candidates, MagicMock(), threshold=50
        )

        result_dict = {chunk_id: score for chunk_id, score in result}

        text_len_1 = 500
        expected_weight_1 = min(1.0, 0.7 + 0.3 * math.log(1 + text_len_1 / 50))

        assert result_dict[1] == pytest.approx(0.5 * expected_weight_1)
        assert expected_weight_1 >= 0.7

    @pytest.mark.asyncio
    async def test_short_chunk_gets_weight_below_1(self, search_service):
        """Короткий чанк должен получить weight < 1.0, но >= 0.7."""
        candidates = [(1, 0.5)]

        search_service.chunk_repository.get_texts_batch = AsyncMock(
            return_value={1: "ABC"}  # 3 символа
        )

        result = await search_service._apply_length_bonus(
            candidates, MagicMock(), threshold=50
        )

        result_dict = {chunk_id: score for chunk_id, score in result}

        text_len = 3
        expected_weight = min(1.0, 0.7 + 0.3 * math.log(1 + text_len / 50))

        assert result_dict[1] == 0.5 * expected_weight
        assert expected_weight < 1.0
        assert expected_weight >= 0.7

    @pytest.mark.asyncio
    async def test_empty_text_gets_min_weight(self, search_service):
        """Пустой текст должен получить минимальный weight = 0.7."""
        candidates = [(1, 0.5)]

        search_service.chunk_repository.get_texts_batch = AsyncMock(
            return_value={1: ""}
        )

        result = await search_service._apply_length_bonus(
            candidates, MagicMock(), threshold=50
        )

        result_dict = {chunk_id: score for chunk_id, score in result}

        assert result_dict[1] == 0.5 * 0.7

    @pytest.mark.asyncio
    async def test_preserves_all_candidates(self, search_service):
        """После бонуса все кандидаты должны сохраниться."""
        candidates = [(1, 0.5), (2, 0.4), (3, 0.3)]

        search_service.chunk_repository.get_texts_batch = AsyncMock(
            return_value={1: "A", 2: "BB", 3: "CCC"}
        )

        result = await search_service._apply_length_bonus(
            candidates, MagicMock(), threshold=50
        )

        result_ids = {chunk_id for chunk_id, _ in result}
        assert result_ids == {1, 2, 3}


class TestMMR:
    """Тесты для Maximal Marginal Relevance."""

    @pytest.fixture
    def search_service(self):
        """Создаёт мок SearchService для тестирования."""
        from app.services.search_service import SearchService

        service = SearchService(
            chunk_repository=MagicMock(),
            bm25_index=MagicMock(),
            embedding_service=MagicMock(),
            reranker=None,
        )
        return service

    @pytest.mark.asyncio
    async def test_respects_top_k_limit(self, search_service):
        """MMR должен вернуть ровно top_k кандидатов."""
        candidates = [(i, 1.0 - i * 0.1) for i in range(50)]

        search_service.chunk_repository.get_embeddings_batch = AsyncMock(
            return_value={i: [float(i)] * 128 for i in range(50)}
        )

        result = await search_service._apply_mmr(
            candidates,
            [0.0] * 128,
            MagicMock(),
            lambda_param=0.6,
            top_k=10,
        )

        assert len(result) == 10

    @pytest.mark.asyncio
    async def test_lambda_zero_uses_only_diversity(self, search_service):
        """При lambda=0 выбираются только разнообразные кандидаты."""
        candidates = [(1, 1.0), (2, 1.0), (3, 1.0), (4, 1.0), (5, 1.0)]

        search_service.chunk_repository.get_embeddings_batch = AsyncMock(
            return_value={
                1: [1.0] * 128,
                2: [1.0] * 128,
                3: [0.9] * 128,
                4: [0.9] * 128,
                5: [0.1] * 128,
            }
        )

        result = await search_service._apply_mmr(
            candidates,
            [0.0] * 128,
            MagicMock(),
            lambda_param=0.0,
            top_k=3,
        )

        result_ids = [chunk_id for chunk_id, _ in result]
        assert 5 in result_ids

    @pytest.mark.asyncio
    async def test_lambda_one_uses_only_score(self, search_service):
        """При lambda=1 выбираются кандидаты только по score."""
        candidates = [(1, 1.0), (2, 0.9), (3, 0.8), (4, 0.7), (5, 0.6)]

        search_service.chunk_repository.get_embeddings_batch = AsyncMock(
            return_value={i: [float(i)] * 128 for i in range(1, 6)}
        )

        result = await search_service._apply_mmr(
            candidates,
            [0.0] * 128,
            MagicMock(),
            lambda_param=1.0,
            top_k=3,
        )

        result_scores = [score for _, score in result]
        assert result_scores == [1.0, 0.9, 0.8]

    @pytest.mark.asyncio
    async def test_fallback_without_embeddings(self, search_service):
        """При отсутствии эмбеддингов возвращаются первые top_k кандидатов."""
        candidates = [(1, 1.0), (2, 0.9), (3, 0.8), (4, 0.7), (5, 0.6)]

        search_service.chunk_repository.get_embeddings_batch = AsyncMock(
            return_value={}
        )

        result = await search_service._apply_mmr(
            candidates,
            [0.0] * 128,
            MagicMock(),
            lambda_param=0.6,
            top_k=3,
        )

        assert len(result) == 3
        assert result[0][0] == 1

    @pytest.mark.asyncio
    async def test_returns_all_if_top_k_greater_than_candidates(self, search_service):
        """Если top_k больше количества кандидатов, возвращаются все."""
        candidates = [(1, 1.0), (2, 0.9)]

        search_service.chunk_repository.get_embeddings_batch = AsyncMock(
            return_value={1: [1.0] * 128, 2: [0.9] * 128}
        )

        result = await search_service._apply_mmr(
            candidates,
            [0.0] * 128,
            MagicMock(),
            lambda_param=0.6,
            top_k=10,
        )

        assert len(result) == 2


class TestCosineSimilarity:
    """Тесты для вычисления косинусного сходства."""

    @pytest.fixture
    def search_service(self):
        """Создаёт SearchService."""
        from app.services.search_service import SearchService

        return SearchService(
            chunk_repository=MagicMock(),
            bm25_index=MagicMock(),
            embedding_service=MagicMock(),
            reranker=None,
        )

    def test_identical_vectors(self, search_service):
        """Одинаковые векторы должны давать similarity = 1.0."""
        a = [1.0, 0.0, 0.0]
        b = [1.0, 0.0, 0.0]

        sim = search_service._cosine_similarity(a, b)
        assert sim == pytest.approx(1.0, abs=0.01)

    def test_orthogonal_vectors(self, search_service):
        """Ортогональные векторы должны давать similarity = 0.0."""
        a = [1.0, 0.0, 0.0]
        b = [0.0, 1.0, 0.0]

        sim = search_service._cosine_similarity(a, b)
        assert sim == pytest.approx(0.0, abs=0.01)

    def test_opposite_vectors(self, search_service):
        """Противоположные векторы должны давать similarity = -1.0."""
        a = [1.0, 0.0, 0.0]
        b = [-1.0, 0.0, 0.0]

        sim = search_service._cosine_similarity(a, b)
        assert sim == pytest.approx(-1.0, abs=0.01)

    def test_empty_vectors(self, search_service):
        """Пустые векторы должны давать similarity = 0.0."""
        a = []
        b = [1.0, 2.0]

        sim = search_service._cosine_similarity(a, b)
        assert sim == 0.0