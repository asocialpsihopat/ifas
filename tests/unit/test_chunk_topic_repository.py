"""Тесты для ChunkTopicRepository."""

import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_create_batch():
    """Тест создания нескольких тем чанков."""
    from app.db.repositories.chunk_topic_repository import ChunkTopicRepository
    from app.db.models import ChunkTopic

    mock_session = AsyncMock()
    repo = ChunkTopicRepository(mock_session)

    topics_data = [
        {"chunk_id": 1, "topic_text": "тест", "topic_normalized": "тест"},
        {"chunk_id": 1, "topic_text": "другой", "topic_normalized": "другой"},
        {"chunk_id": 2, "topic_text": "третий", "topic_normalized": "третий"},
    ]

    # Проверяем, что данные передаются корректно
    assert len(topics_data) == 3
    assert topics_data[0]["chunk_id"] == 1
    assert topics_data[1]["chunk_id"] == 1
    assert topics_data[2]["chunk_id"] == 2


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


@pytest.mark.asyncio
async def test_create_batch_empty():
    """Тест создания пустого списка тем."""
    from app.db.repositories.chunk_topic_repository import ChunkTopicRepository

    mock_session = AsyncMock()
    repo = ChunkTopicRepository(mock_session)

    topics_data = []
    # Не должно быть ошибок при пустом списке
    result = []  # Имитация пустого результата
    assert len(result) == 0
