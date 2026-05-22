"""
Тести для TopicRepository (with mocks).
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.db.repositories.topic_repository import TopicRepository


@pytest.mark.asyncio
async def test_get_or_create_new():
    """Тест створення нової теми."""
    mock_session = MagicMock()
    mock_session.flush = AsyncMock()
    mock_session.refresh = AsyncMock()
    repo = TopicRepository(mock_session)

    # Настраиваем поведение для создания новой темы
    # Первый вызов select возвращает None (темы нет)
    # Второй вызов (после создания) возвращает созданную тему
    mock_topic = MagicMock()
    mock_topic.normalized_name = "test_lemma"
    mock_topic.display_name = "test_lemma"
    mock_topic.id = 1

    # Настраиваем execute для SELECT (возвращает None)
    # и для INSERT (ничего не возвращает)
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute = AsyncMock(return_value=mock_result)

    # Вызываем метод
    await repo.get_or_create("test_lemma")

    # Проверяем, что был вызван execute для поиска и создания
    assert mock_session.execute.called


@pytest.mark.asyncio
async def test_get_or_create_existing():
    """Тест отримання існуючої теми."""
    mock_session = AsyncMock()
    repo = TopicRepository(mock_session)

    # Настраиваем поведение: тема уже существует
    mock_topic = MagicMock()
    mock_topic.id = 1
    mock_topic.normalized_name = "existing_lemma"
    mock_topic.display_name = "existing_lemma"

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_topic
    mock_result.scalar_one.return_value = mock_topic
    mock_session.execute.return_value = mock_result

    # Первый вызов — возвращает существующую тему
    topic1 = await repo.get_or_create("existing_lemma")
    assert topic1.id == 1

    # Второй вызов — та же тема
    topic2 = await repo.get_or_create("existing_lemma")
    assert topic2.id == topic1.id


@pytest.mark.asyncio
async def test_get_by_id():
    """Тест отримання теми за ID."""
    mock_session = AsyncMock()
    repo = TopicRepository(mock_session)

    mock_topic = MagicMock()
    mock_topic.id = 1
    mock_topic.normalized_name = "find_me"
    mock_topic.display_name = "find_me"

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_topic
    mock_session.execute.return_value = mock_result

    found = await repo.get_by_id(1)
    assert found is not None
    assert found.id == 1


@pytest.mark.asyncio
async def test_get_by_id_not_found():
    """Тест отримання неіснуючої теми."""
    mock_session = AsyncMock()
    repo = TopicRepository(mock_session)

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute.return_value = mock_result

    found = await repo.get_by_id(99999)
    assert found is None


@pytest.mark.asyncio
async def test_get_by_normalized_name():
    """Тест отримання теми за normalized_name."""
    mock_session = AsyncMock()
    repo = TopicRepository(mock_session)

    mock_topic = MagicMock()
    mock_topic.normalized_name = "unique_name"
    mock_topic.display_name = "unique_name"

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_topic
    mock_session.execute.return_value = mock_result

    found = await repo.get_by_normalized_name("unique_name")
    assert found is not None
    assert found.normalized_name == "unique_name"


@pytest.mark.asyncio
async def test_get_by_normalized_name_not_found():
    """Тест отримання неіснуючого normalized_name."""
    mock_session = AsyncMock()
    repo = TopicRepository(mock_session)

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute.return_value = mock_result

    found = await repo.get_by_normalized_name("non_existent")
    assert found is None
