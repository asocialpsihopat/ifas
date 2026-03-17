from unittest.mock import AsyncMock, MagicMock

import pytest

from app.db.models import Chunk, Feedback, RawFeedback


class TestRawFeedbackModel:
    def test_create_raw_feedback(self):
        feedback = RawFeedback(
            year=2025,
            answers={"question1": "answer1"},
        )

        assert feedback.year == 2025
        assert feedback.answers == {"question1": "answer1"}

    def test_default_values(self):
        feedback = RawFeedback(year=2025, answers={})

        assert feedback.answers == {}


class TestChunkModel:
    def test_create_chunk(self):
        chunk = Chunk(
            feedback_id=1,
            text="Test text",
            embedding=[0.1, 0.2, 0.3],
            sentiment=0.8,
            topics=["topic1", "topic2"],
            chunk_type="praise",
        )

        assert chunk.feedback_id == 1
        assert chunk.text == "Test text"
        assert chunk.embedding == [0.1, 0.2, 0.3]
        assert chunk.sentiment == 0.8
        assert chunk.topics == ["topic1", "topic2"]
        assert chunk.chunk_type == "praise"

    def test_default_values(self):
        chunk = Chunk(
            feedback_id=1,
            text="Test",
            sentiment=0.0,
            topics=[],
            chunk_type="general",
        )

        assert chunk.sentiment == 0.0
        assert chunk.topics == []
        assert chunk.chunk_type == "general"

    def test_sentiment_values(self):
        for sentiment in [1.0, 0.0, -1.0]:
            chunk = Chunk(
                feedback_id=1,
                text="Test",
                sentiment=sentiment,
            )
            assert chunk.sentiment == sentiment

    def test_chunk_type_values(self):
        for chunk_type in ["problem", "praise", "proposal", "solution", "vibe", "general"]:
            chunk = Chunk(
                feedback_id=1,
                text="Test",
                chunk_type=chunk_type,
            )
            assert chunk.chunk_type == chunk_type


class TestRawFeedbackRepository:
    @pytest.mark.asyncio
    async def test_create(self):
        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        await repo.create(
            year=2025,
            answers={"question1": "answer1"},
        )

        mock_session.add.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_returns_object(self):
        """Тест: проверяем что созданный объект имеет правильные поля."""
        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session.refresh = AsyncMock()

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        _feedback = await repo.create(
            year=2025,
            answers={"Вопрос": "Ответ"},
        )

        assert _feedback.year == 2025
        assert _feedback.answers == {"Вопрос": "Ответ"}

    @pytest.mark.asyncio
    async def test_get_by_id(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = RawFeedback(id=1, year=2025, answers={})
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        result = await repo.get_by_id(1)

        assert result is not None
        assert result.id == 1
        assert result.year == 2025

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self):
        """Тест: запись не найдена - возвращает None."""
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        result = await repo.get_by_id(999)

        assert result is None

    @pytest.mark.asyncio
    async def test_delete(self):
        mock_session = AsyncMock()
        mock_feedback = MagicMock()
        mock_feedback.id = 1
        mock_session.execute = AsyncMock(return_value=MagicMock(rowcount=1))

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        result = await repo.delete(1)

        assert result is True
        mock_session.delete.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_not_found(self):
        """Тест: удаление несуществующей записи возвращает False."""
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        result = await repo.delete(999)

        assert result is False

    @pytest.mark.asyncio
    async def test_list_with_year_filter(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [
            MagicMock(
                id=1,
                year=2025,
                age="18-24",
                job_field="IT",
                position="Developer",
                interview_date=None,
                first_time=True,
                willing_to_help=False,
                created_at=MagicMock(),
            )
        ]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        results, total = await repo.list_(year=2025, limit=10, offset=0)

        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_list_without_year_filter(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [
            MagicMock(
                id=1,
                year=2025,
                age="18-24",
                job_field="IT",
                position="Developer",
                interview_date=None,
                first_time=True,
                willing_to_help=False,
                created_at=MagicMock(),
            ),
            MagicMock(
                id=2,
                year=2024,
                age="25-34",
                job_field="Marketing",
                position="Manager",
                interview_date=None,
                first_time=False,
                willing_to_help=True,
                created_at=MagicMock(),
            ),
        ]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        results, total = await repo.list_(limit=10, offset=0)

        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_count_with_year(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one.return_value = 10
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        count = await repo.count(year=2025)

        assert count == 10

    @pytest.mark.asyncio
    async def test_count_without_year(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one.return_value = 25
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        count = await repo.count()

        assert count == 25


class TestChunkRepository:
    @pytest.mark.asyncio
    async def test_create(self):
        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)

        _chunk = await repo.create(
            feedback_id=1,
            text="Test chunk",
            embedding=[0.1, 0.2, 0.3],
            sentiment=0.8,
            topics=["topic1"],
            chunk_type="praise",
        )

        mock_session.add.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_batch(self):
        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)

        chunks_data = [
            {
                "feedback_id": 1,
                "text": f"Chunk {i}",
                "sentiment": 0.8,
                "topics": [],
                "chunk_type": "praise",
            }
            for i in range(5)
        ]

        chunks = await repo.create_batch(chunks_data)

        assert len(chunks) == 5
        mock_session.add_all.assert_called_once()
        mock_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_by_id(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = Chunk(
            id=1,
            feedback_id=1,
            text="Test",
            sentiment=0.8,
            topics=[],
            chunk_type="praise",
        )
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)

        result = await repo.get_by_id(1)

        assert result is not None
        assert result.id == 1

    @pytest.mark.asyncio
    async def test_get_by_feedback_id(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [
            Chunk(
                id=1,
                feedback_id=1,
                text="Chunk 1",
                sentiment=0.8,
                topics=[],
                chunk_type="praise",
            ),
            Chunk(
                id=2,
                feedback_id=1,
                text="Chunk 2",
                sentiment=-0.5,
                topics=[],
                chunk_type="problem",
            ),
        ]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)

        results = await repo.get_by_feedback_id(1)

        assert len(results) == 2
        assert results[0].id == 1
        assert results[1].chunk_type == "problem"

    @pytest.mark.asyncio
    async def test_get_by_feedback_id_empty(self):
        """Тест: нет чанков для отзыва - возвращает пустой список."""
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)

        results = await repo.get_by_feedback_id(999)

        assert results == []

    @pytest.mark.asyncio
    async def test_delete_by_feedback_id(self):
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.row_count = 3
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)

        result = await repo.delete_by_feedback_id(1)

        assert result == 3


class TestChunkRepositoryTopics:
    @pytest.mark.asyncio
    async def test_get_topics_summary(self):
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            MagicMock(
                topic="атмосфера",
                total=5,
                praises_count=3,
                problems_count=1,
                proposals_count=1,
                solutions_count=0,
                vibe_count=0,
            ),
            MagicMock(
                topic="очереди",
                total=3,
                praises_count=0,
                problems_count=3,
                proposals_count=0,
                solutions_count=0,
                vibe_count=0,
            ),
        ]

        mock_sentiment_result = MagicMock()
        mock_sentiment_result.fetchall.return_value = [
            MagicMock(topic="атмосфера", chunk_type="praises", sentiment=0.8),
            MagicMock(topic="атмосфера", chunk_type="praises", sentiment=0.6),
            MagicMock(topic="атмосфера", chunk_type="praises", sentiment=0.9),
            MagicMock(topic="атмосфера", chunk_type="problems", sentiment=-0.3),
            MagicMock(topic="очереди", chunk_type="problems", sentiment=-0.8),
            MagicMock(topic="очереди", chunk_type="problems", sentiment=-0.6),
            MagicMock(topic="очереди", chunk_type="problems", sentiment=-0.9),
        ]

        mock_session.execute = AsyncMock(side_effect=[mock_result, mock_sentiment_result])

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        results = await repo.get_topics_summary()

        assert len(results) == 2
        assert results[0]["topic"] == "атмосфера"
        assert results[0]["total"] == 5
        assert results[0]["praises"] == 3
        assert results[0]["problems"] == 1
        assert results[0]["proposals"] == 1
        assert results[0]["solutions"] == 0
        assert results[0]["vibe"] == 0

    @pytest.mark.asyncio
    async def test_get_topics_summary_empty(self):
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.fetchall.return_value = []

        mock_sentiment_result = MagicMock()
        mock_sentiment_result.fetchall.return_value = []

        mock_session.execute = AsyncMock(side_effect=[mock_result, mock_sentiment_result])

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        results = await repo.get_topics_summary()

        assert results == []

    @pytest.mark.asyncio
    async def test_get_topics_by_chunk_type(self):
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            MagicMock(topic="атмосфера", count=5),
            MagicMock(topic="музыка", count=3),
        ]

        mock_sentiment_result = MagicMock()
        mock_sentiment_result.fetchall.return_value = [
            MagicMock(topic="атмосфера", sentiment=0.8),
            MagicMock(topic="атмосфера", sentiment=0.6),
            MagicMock(topic="музыка", sentiment=0.9),
            MagicMock(topic="музыка", sentiment=0.7),
        ]

        mock_session.execute = AsyncMock(side_effect=[mock_result, mock_sentiment_result])

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        results = await repo.get_topics_by_chunk_type("praises")

        assert len(results) == 2
        assert results[0]["topic"] == "атмосфера"
        assert results[0]["count"] == 5
        assert "median_sentiment" in results[0]

    @pytest.mark.asyncio
    async def test_get_topics_by_chunk_type_empty(self):
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.fetchall.return_value = []

        mock_sentiment_result = MagicMock()
        mock_sentiment_result.fetchall.return_value = []

        mock_session.execute = AsyncMock(side_effect=[mock_result, mock_sentiment_result])

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        results = await repo.get_topics_by_chunk_type("praises")

        assert results == []
