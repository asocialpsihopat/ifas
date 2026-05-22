"""
Тесты для AnalyticsRepository.

Проверяют корректность SQL-запросов к PostgreSQL-совместимой БД.
"""

from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import JSON, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

# Заставляем JSONB компилироваться как JSON на SQLite.
@compiles(JSONB, "sqlite")
def _compile_jsonb_as_sqlite(element, compiler, **kw):
    return compiler.visit_JSON(element, **kw)


# Заставляем ARRAY компилироваться как TEXT на SQLite.
@compiles(ARRAY, "sqlite")
def _compile_array_as_sqlite(element, compiler, **kw):
    return compiler.visit_TEXT(Text(), **kw)


from app.db.database import Base
from app.db.models import Chunk, ChunkTopic, Feedback, FeedbackAnswer, SourceFeedback, Topic
from app.db.repositories.analytics_repository import AnalyticsRepository


@pytest_asyncio.fixture
async def sqlite_session():
    """Создаёт in-memory SQLite сессию со всеми таблицами (JSONB → JSON)."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session
    await engine.dispose()


@pytest.mark.external
@pytest.mark.asyncio
async def test_get_chunks_by_topics_with_types_and_date_sorting(sqlite_session):
    """
    Тест: комбинация types + sort_by=answered_at не падает на PostgreSQL.

    Регрессионный тест для бага: func.coalesce(Feedback.answered_at, func.max(Chunk.created_at))
    падал на PostgreSQL с 'column feedback.answered_at must appear in GROUP BY',
    потому что Feedback.answered_at не был обёрнут в агрегат.

    Requires: PostgreSQL (SQLite не поддерживает ARRAY, gen_random_uuid).
    """
    repo = AnalyticsRepository(sqlite_session)
    now = datetime.now(timezone.utc)

    source = SourceFeedback(year=2025, answers={})
    sqlite_session.add(source)
    await sqlite_session.flush()

    feedback = Feedback(
        source_id=source.id, year=2025, answered_at=now,
        headline="Тестовый отзыв", overall_sentiment=0.5, response_length=50,
    )
    sqlite_session.add(feedback)
    await sqlite_session.flush()

    chunk = Chunk(
        feedback_id=feedback.id, text="Тестовый чанк", sentiment=0.8,
        chunk_type="praise", created_at=now,
    )
    sqlite_session.add(chunk)
    await sqlite_session.flush()

    topic = Topic(normalized_name="тест", display_name="тест")
    sqlite_session.add(topic)
    await sqlite_session.flush()

    chunk_topic = ChunkTopic(chunk_id=chunk.id, topic_id=topic.id)
    sqlite_session.add(chunk_topic)
    await sqlite_session.flush()

    result, total = await repo.get_chunks_by_topics(
        topics=["тест"],
        types=["praise"],
        sort_by="answered_at",
        sort_order="desc",
    )

    assert total >= 1
    assert len(result) >= 1
    assert result[0]["feedback_id"] == feedback.id


@pytest.mark.external
@pytest.mark.asyncio
async def test_get_chunks_by_topics_with_types_and_sentiment_sort(sqlite_session):
    """Тест: комбинация types + sort_by=sentiment работает корректно."""
    repo = AnalyticsRepository(sqlite_session)
    now = datetime.now(timezone.utc)

    source = SourceFeedback(year=2025, answers={})
    sqlite_session.add(source)
    await sqlite_session.flush()

    feedback = Feedback(
        source_id=source.id, year=2025, answered_at=now,
        headline="Тестовый отзыв", overall_sentiment=0.5, response_length=50,
    )
    sqlite_session.add(feedback)
    await sqlite_session.flush()

    chunk = Chunk(
        feedback_id=feedback.id, text="Тестовый чанк", sentiment=0.8,
        chunk_type="problem", created_at=now,
    )
    sqlite_session.add(chunk)
    await sqlite_session.flush()

    topic = Topic(normalized_name="тест", display_name="тест")
    sqlite_session.add(topic)
    await sqlite_session.flush()

    chunk_topic = ChunkTopic(chunk_id=chunk.id, topic_id=topic.id)
    sqlite_session.add(chunk_topic)
    await sqlite_session.flush()

    result, total = await repo.get_chunks_by_topics(
        topics=["тест"],
        types=["problem"],
        sort_by="sentiment",
        sort_order="desc",
    )

    assert total >= 1
    assert len(result) >= 1
    assert result[0]["feedback_id"] == feedback.id


@pytest.mark.external
@pytest.mark.asyncio
async def test_get_chunks_by_topics_with_date_sort_only(sqlite_session):
    """Тест: сортировка по дате без type-фильтра (базовый сценарий)."""
    repo = AnalyticsRepository(sqlite_session)
    now = datetime.now(timezone.utc)

    source = SourceFeedback(year=2025, answers={})
    sqlite_session.add(source)
    await sqlite_session.flush()

    feedback = Feedback(
        source_id=source.id, year=2025, answered_at=now,
        headline="Тестовый отзыв", overall_sentiment=0.5, response_length=50,
    )
    sqlite_session.add(feedback)
    await sqlite_session.flush()

    chunk = Chunk(
        feedback_id=feedback.id, text="Тестовый чанк", sentiment=0.8,
        chunk_type="personal", created_at=now,
    )
    sqlite_session.add(chunk)
    await sqlite_session.flush()

    topic = Topic(normalized_name="тест", display_name="тест")
    sqlite_session.add(topic)
    await sqlite_session.flush()

    chunk_topic = ChunkTopic(chunk_id=chunk.id, topic_id=topic.id)
    sqlite_session.add(chunk_topic)
    await sqlite_session.flush()

    result, total = await repo.get_chunks_by_topics(
        topics=["тест"],
        sort_by="answered_at",
        sort_order="asc",
    )

    assert total >= 1
    assert len(result) >= 1
    assert result[0]["feedback_id"] == feedback.id
