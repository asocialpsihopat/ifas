"""Тесты для TopicRepository."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.topic_repository import TopicRepository


class TestGetTopicsByChunkType:
    """Тесты для get_topics_by_chunk_type."""

    @pytest.mark.asyncio
    async def test_invalid_sort_by_falls_back_to_count(self):
        """Тест: невалидная сортировка (chunk_type) заменяется на 'count'."""
        mock_session = AsyncMock(spec=AsyncSession)
        repo = TopicRepository(mock_session)

        # Мокаем результат выполнения запроса
        mock_result = MagicMock()
        mock_result.all.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        # Передаём невалидный sort_by (например, "problem")
        topics, total = await repo.get_topics_by_chunk_type(
            chunk_type="problem", sort_by="problem", sort_order="desc"
        )
        # Не должно быть исключения AttributeError
        assert isinstance(topics, list)
        assert total == 0
        # total будет 0, так как mock_scalar() вернёт 0
        assert total == 0

    @pytest.mark.asyncio
    async def test_invalid_sort_by_falls_back_to_count(self):
        """Тест: невалидная сортировка (chunk_type) заменяется на 'count'."""
        mock_session = AsyncMock(spec=AsyncSession)
        repo = TopicRepository(mock_session)

        # Мокаем результат выполнения запроса
        mock_result = MagicMock()
        mock_result.all.return_value = []
        
        # Мокаем scalar() для total
        mock_scalar_result = MagicMock()
        mock_scalar_result.scalar.return_value = 0
        mock_session.execute.side_effect = [mock_result, mock_scalar_result]

        # Передаём невалидный sort_by (например, "problem")
        topics, total = await repo.get_topics_by_chunk_type(
            chunk_type="problem", sort_by="problem", sort_order="desc"
        )
        # Не должно быть исключения AttributeError
        assert isinstance(topics, list)

    @pytest.mark.asyncio
    async def test_valid_sort_by_topic(self):
        """Тест: валидная сортировка 'topic' работает."""
        mock_session = AsyncMock(spec=AsyncSession)
        repo = TopicRepository(mock_session)

        mock_result = MagicMock()
        mock_result.all.return_value = []
        mock_session.execute.return_value = mock_result

        topics, total = await repo.get_topics_by_chunk_type(
            chunk_type="praise", sort_by="topic", sort_order="asc"
        )
        assert isinstance(topics, list)

    @pytest.mark.asyncio
    async def test_valid_sort_by_median_sentiment(self):
        """Тест: валидная сортировка 'median_sentiment' работает."""
        mock_session = AsyncMock(spec=AsyncSession)
        repo = TopicRepository(mock_session)

        mock_result = MagicMock()
        mock_result.all.return_value = []
        mock_session.execute.return_value = mock_result

        topics, total = await repo.get_topics_by_chunk_type(
            chunk_type="vibe", sort_by="median_sentiment", sort_order="desc"
        )
        assert isinstance(topics, list)
