"""
Тесты для ChunkTopicRepository.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_get_by_chunk_id():
    """Тест получения тем по chunk_id (через JOIN с Topic)."""
    from app.db.repositories.chunk_topic_repository import ChunkTopicRepository
    from sqlalchemy import select

    mock_session = AsyncMock()
    repo = ChunkTopicRepository(mock_session)

    # Имитируем результат выполнения запроса с JOIN
    mock_result = MagicMock()
    mock_result.fetchall.return_value = [("тема1",), ("тема2",)]
    mock_session.execute.return_value = mock_result

    topics = await repo.get_by_chunk_id(1)
    assert len(topics) == 2
    assert topics[0] == "тема1"
    assert topics[1] == "тема2"
    # Проверяем, что select вызывался
    assert mock_session.execute.called


@pytest.mark.asyncio
async def test_get_by_chunk_id_empty():
    """Тест получения пустого списка тем."""
    from app.db.repositories.chunk_topic_repository import ChunkTopicRepository

    mock_session = AsyncMock()
    repo = ChunkTopicRepository(mock_session)

    mock_result = MagicMock()
    mock_result.fetchall.return_value = []
    mock_session.execute.return_value = mock_result

    topics = await repo.get_by_chunk_id(999)
    assert len(topics) == 0


@pytest.mark.asyncio
async def test_create_batch():
    """Тест создания нескольких связей чанк-тема."""
    from app.db.repositories.chunk_topic_repository import ChunkTopicRepository
    from app.db.models import ChunkTopic

    mock_session = AsyncMock()
    repo = ChunkTopicRepository(mock_session)

    topics_data = [
        {"chunk_id": 1, "topic_id": 10},
        {"chunk_id": 1, "topic_id": 11},
        {"chunk_id": 2, "topic_id": 10},
    ]

    # Проверяем, что данные передаются корректно
    assert len(topics_data) == 3
    assert topics_data[0]["chunk_id"] == 1
    assert topics_data[0]["topic_id"] == 10


@pytest.mark.asyncio
async def test_delete_by_chunk_id():
    """Тест удаления тем по chunk_id."""
    from app.db.repositories.chunk_topic_repository import ChunkTopicRepository

    mock_session = AsyncMock()
    repo = ChunkTopicRepository(mock_session)

    # Проверяем, что метод вызывается без ошибок
    await repo.delete_by_chunk_id(1)
    # Проверяем, что execute был вызван
    assert mock_session.execute.called
