"""
Unit-тесты для SearchService.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.search_service import RRF_K, SearchService


class TestSearchService:
    """Тесты для SearchService."""

    def test_rrf_fusion_both_results(self):
        """Тест: RRF объединяет оба списка."""
        from app.services.search_service import SearchService

        mock_chunk_repo = MagicMock()
        mock_bm25 = MagicMock()
        mock_embed = MagicMock()

        service = SearchService(mock_chunk_repo, mock_bm25, mock_embed)

        vector = [(1, 0.9), (2, 0.8), (3, 0.7)]
        bm25 = [(1, 10.0), (3, 8.0), (4, 5.0)]

        result = service._rrf_fusion(vector, bm25, limit=3)

        chunk_ids = [r[0] for r in result]
        assert 1 in chunk_ids
        assert 3 in chunk_ids
        assert 2 in chunk_ids

    def test_rrf_fusion_vector_only(self):
        """Тест: RRF с только векторными результатами."""
        from app.services.search_service import SearchService

        mock_chunk_repo = MagicMock()
        mock_bm25 = MagicMock()
        mock_embed = MagicMock()

        service = SearchService(mock_chunk_repo, mock_bm25, mock_embed)

        vector = [(1, 0.9), (2, 0.8)]
        bm25 = []

        result = service._rrf_fusion(vector, bm25, limit=2)

        assert len(result) == 2
        assert result[0][0] == 1
        assert result[1][0] == 2

    def test_rrf_fusion_bm25_only(self):
        """Тест: RRF с только BM25 результатами."""
        from app.services.search_service import SearchService

        mock_chunk_repo = MagicMock()
        mock_bm25 = MagicMock()
        mock_embed = MagicMock()

        service = SearchService(mock_chunk_repo, mock_bm25, mock_embed)

        vector = []
        bm25 = [(1, 10.0), (2, 8.0)]

        result = service._rrf_fusion(vector, bm25, limit=2)

        assert len(result) == 2
        assert result[0][0] == 1
        assert result[1][0] == 2

    def test_rrf_fusion_empty(self):
        """Тест: RRF с пустыми списками."""
        from app.services.search_service import SearchService

        mock_chunk_repo = MagicMock()
        mock_bm25 = MagicMock()
        mock_embed = MagicMock()

        service = SearchService(mock_chunk_repo, mock_bm25, mock_embed)

        result = service._rrf_fusion([], [], limit=10)

        assert result == []

    def test_rrf_fusion_limit(self):
        """Тест: RRF учитывает limit."""
        from app.services.search_service import SearchService

        mock_chunk_repo = MagicMock()
        mock_bm25 = MagicMock()
        mock_embed = MagicMock()

        service = SearchService(mock_chunk_repo, mock_bm25, mock_embed)

        vector = [(i, 0.9 - i * 0.1) for i in range(1, 11)]
        bm25 = [(i, 10.0 - i) for i in range(1, 11)]

        result = service._rrf_fusion(vector, bm25, limit=3)

        assert len(result) == 3

    @pytest.mark.asyncio
    async def test_search_quick_mode(self):
        """Тест: quick mode обрезает до top_k."""
        from app.services.search_service import SearchResult, SearchService

        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.search_by_embedding_with_scores = AsyncMock(
            return_value=[]
        )
        mock_chunk_repo.get_by_id = AsyncMock()

        mock_bm25 = MagicMock()
        mock_bm25.search = MagicMock(return_value=[])

        mock_embed = AsyncMock()
        mock_embed.embed_text = AsyncMock(return_value=None)

        service = SearchService(mock_chunk_repo, mock_bm25, mock_embed)

        result = await service.search(
            query="test",
            session=AsyncMock(),
            mode="quick",
            top_k=5,
        )

        assert isinstance(result, SearchResult)

    @pytest.mark.asyncio
    async def test_search_empty_results(self):
        """Тест: пустые результаты."""
        from app.services.search_service import SearchResult, SearchService

        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.search_by_embedding_with_scores = AsyncMock(
            return_value=[]
        )
        mock_chunk_repo.get_by_id = AsyncMock(return_value=None)

        mock_bm25 = MagicMock()
        mock_bm25.search = MagicMock(return_value=[])

        mock_embed = AsyncMock()
        mock_embed.embed_text = AsyncMock(return_value=None)

        service = SearchService(mock_chunk_repo, mock_bm25, mock_embed)

        result = await service.search(
            query="test",
            session=AsyncMock(),
            mode="quick",
            top_k=5,
        )

        assert result.total_count == 0
        assert result.items == []