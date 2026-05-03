"""
Тести для TopicRepository.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Topic
from app.db.repositories.topic_repository import TopicRepository


@pytest.mark.asyncio
async def test_get_or_create_new(db_session_sqlite: AsyncSession):
    """Тест створення нової теми."""
    repo = TopicRepository(db_session_sqlite)
    topic = await repo.get_or_create("test_lemma")

    assert topic is not None
    assert topic.normalized_name == "test_lemma"
    assert topic.display_name == "test_lemma"

    # Перевіряємо, що тема збережена в БД
    stmt = select(Topic).where(Topic.normalized_name == "test_lemma")
    result = await db_session_sqlite.execute(stmt)
    db_topic = result.scalar_one()
    assert db_topic.id == topic.id


@pytest.mark.asyncio
async def test_get_or_create_existing(db_session_sqlite: AsyncSession):
    """Тест отримання існуючої теми."""
    # Створюємо тему
    repo = TopicRepository(db_session_sqlite)
    topic1 = await repo.get_or_create("existing_lemma")

    # Отримуємо ту ж тему
    topic2 = await repo.get_or_create("existing_lemma")

    assert topic1.id == topic2.id
    assert topic2.normalized_name == "existing_lemma"


@pytest.mark.asyncio
async def test_get_by_id(db_session_sqlite: AsyncSession):
    """Тест отримання теми за ID."""
    repo = TopicRepository(db_session_sqlite)
    topic = await repo.get_or_create("find_me")

    found = await repo.get_by_id(topic.id)
    assert found is not None
    assert found.id == topic.id


@pytest.mark.asyncio
async def test_get_by_id_not_found(db_session_sqlite: AsyncSession):
    """Тест отримання неіснуючої теми."""
    repo = TopicRepository(db_session_sqlite)
    found = await repo.get_by_id(99999)
    assert found is None


@pytest.mark.asyncio
async def test_get_by_normalized_name(db_session_sqlite: AsyncSession):
    """Тест отримання теми за normalized_name."""
    repo = TopicRepository(db_session_sqlite)
    await repo.get_or_create("unique_name")

    found = await repo.get_by_normalized_name("unique_name")
    assert found is not None
    assert found.normalized_name == "unique_name"


@pytest.mark.asyncio
async def test_get_by_normalized_name_not_found(db_session_sqlite: AsyncSession):
    """Тест отримання теми за неіснуючим ім'ям."""
    repo = TopicRepository(db_session_sqlite)
    found = await repo.get_by_normalized_name("non_existent")
    assert found is None
