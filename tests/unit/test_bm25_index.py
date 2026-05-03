"""
Unit-тесты для BM25Index.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from rank_bm25 import BM25Okapi


class TestBM25Index:
    """Тесты для класса BM25Index."""

    @pytest.mark.asyncio
    async def test_build_index_with_data(self):
        """Тест: build_index загружает чанки и строит индекс."""
        from app.services.bm25_index import BM25Index

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.all.return_value = [
            (1, "тест тестовый текст"),
            (2, "другой пример предложение"),
        ]

        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)

        def session_factory():
            mock_s = AsyncMock()
            mock_s.__aenter__ = AsyncMock(return_value=mock_session)
            mock_s.__aexit__ = AsyncMock(return_value=None)
            return mock_s

        index = BM25Index(session_factory)
        await index.build_index()

        assert index.chunk_ids == [1, 2]
        assert len(index.corpus) == 2
        assert index.index is not None

    @pytest.mark.asyncio
    async def test_build_index_empty(self):
        """Тест: build_index с пустым корпусом."""
        from app.services.bm25_index import BM25Index

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.all.return_value = []

        mock_session.execute = AsyncMock(return_value=mock_result)

        def session_factory():
            mock_s = AsyncMock()
            mock_s.__aenter__ = AsyncMock(return_value=mock_session)
            mock_s.__aexit__ = AsyncMock(return_value=None)
            return mock_s

        index = BM25Index(session_factory)
        await index.build_index()

        assert index.chunk_ids == []
        assert index.corpus == []
        assert index.index is None

    @pytest.mark.asyncio
    async def test_add_chunk(self):
        """Тест: add_chunk перестраивает индекс."""
        from app.services.bm25_index import BM25Index

        call_count = 0

        def session_factory():
            nonlocal call_count
            call_count += 1
            mock_s = AsyncMock()
            mock_s.__aenter__ = AsyncMock(return_value=mock_s)
            mock_s.__aexit__ = AsyncMock(return_value=None)
            return mock_s

        index = BM25Index(session_factory)
        await index.add_chunk(1, "новый текст")

        assert call_count == 1

    def test_search_empty_index(self):
        """Тест: search возвращает [] при пустом индексе."""
        from app.services.bm25_index import BM25Index

        def session_factory():
            return AsyncMock()

        index = BM25Index(session_factory)
        index.index = None
        index.corpus = []

        results = index.search("запрос")

        assert results == []

    def test_search_returns_results(self):
        """Тест: search возвращает отсортированные результаты."""
        from app.services.bm25_index import BM25Index

        def session_factory():
            return AsyncMock()

        index = BM25Index(session_factory)
        index.chunk_ids = [1, 2, 3]
        index.corpus = [
            ["тест", "текст"],
            ["другой", "пример"],
            ["тестовый", "вариант"],
        ]
        index.index = BM25Okapi(index.corpus)

        results = index.search("тест")

        assert len(results) > 0
        assert all(isinstance(r[0], int) for r in results)
        assert all(isinstance(r[1], float) for r in results)

    def test_search_top_k(self):
        """Тест: search учитывает top_k."""
        from app.services.bm25_index import BM25Index

        def session_factory():
            return AsyncMock()

        index = BM25Index(session_factory)
        index.chunk_ids = [1, 2, 3, 4, 5]
        index.corpus = [
            ["тест"],
            ["тест"],
            ["тест"],
            ["тест"],
            ["тест"],
        ]
        index.index = BM25Okapi(index.corpus)

        results = index.search("тест", top_k=2)

        assert len(results) == 2