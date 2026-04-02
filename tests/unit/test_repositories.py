from unittest.mock import AsyncMock, MagicMock

import pytest

from app.db.models import Chunk, SourceFeedback


class TestSourceFeedbackModel:
    def test_create_source_feedback(self):
        feedback = SourceFeedback(
            year=2025,
            answers={"question1": "answer1"},
        )

        assert feedback.year == 2025
        assert feedback.answers == {"question1": "answer1"}

    def test_default_values(self):
        feedback = SourceFeedback(year=2025, answers={})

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


class TestSourceFeedbackRepository:
    @pytest.mark.asyncio
    async def test_create(self):
        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.refresh = AsyncMock()

        from app.db.repositories import SourceFeedbackRepository

        repo = SourceFeedbackRepository(mock_session)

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

        from app.db.repositories import SourceFeedbackRepository

        repo = SourceFeedbackRepository(mock_session)

        _feedback = await repo.create(
            year=2025,
            answers={"Вопрос": "Ответ"},
        )

        assert _feedback.year == 2025
        assert _feedback.answers == {"Вопрос": "Ответ"}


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
        type(mock_result).rowcount = property(lambda self: 3)
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)

        result = await repo.delete_by_feedback_id(1)

        assert result == 3


class TestChunkRepositoryTopics:
    @pytest.mark.asyncio
    async def test_get_topics_summary(self):
        mock_session = AsyncMock()

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 10

        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            MagicMock(
                topic="атмосфера",
                total=5,
                praise_count=3,
                problem_count=1,
                proposal_count=1,
                solution_count=0,
                vibe_count=0,
            ),
            MagicMock(
                topic="очереди",
                total=3,
                praise_count=0,
                problem_count=3,
                proposal_count=0,
                solution_count=0,
                vibe_count=0,
            ),
        ]

        mock_sentiment_result = MagicMock()
        mock_sentiment_result.fetchall.return_value = [
            MagicMock(topic="атмосфера", chunk_type="praise", sentiment=0.8),
            MagicMock(topic="атмосфера", chunk_type="praise", sentiment=0.6),
            MagicMock(topic="атмосфера", chunk_type="praise", sentiment=0.9),
            MagicMock(topic="атмосфера", chunk_type="problem", sentiment=-0.3),
            MagicMock(topic="очереди", chunk_type="problem", sentiment=-0.8),
            MagicMock(topic="очереди", chunk_type="problem", sentiment=-0.6),
            MagicMock(topic="очереди", chunk_type="problem", sentiment=-0.9),
        ]

        mock_session.execute = AsyncMock(
            side_effect=[mock_sentiment_result, mock_count_result, mock_result]
        )

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        results, total = await repo.get_topics_summary()

        assert total == 10
        assert len(results) == 2
        assert results[0]["topic"] == "атмосфера"
        assert results[0]["total"] == 5
        assert results[0]["praise"] == 3
        assert results[0]["problem"] == 1
        assert results[0]["proposal"] == 1
        assert results[0]["solution"] == 0
        assert results[0]["vibe"] == 0

    @pytest.mark.asyncio
    async def test_get_topics_summary_empty(self):
        mock_session = AsyncMock()

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0

        mock_result = MagicMock()
        mock_result.fetchall.return_value = []

        mock_sentiment_result = MagicMock()
        mock_sentiment_result.fetchall.return_value = []

        mock_session.execute = AsyncMock(
            side_effect=[mock_sentiment_result, mock_count_result, mock_result]
        )

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        results, total = await repo.get_topics_summary()

        assert results == []
        assert total == 0

    @pytest.mark.asyncio
    async def test_get_topics_by_chunk_type(self):
        mock_session = AsyncMock()

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 10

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

        mock_session.execute = AsyncMock(
            side_effect=[mock_sentiment_result, mock_count_result, mock_result]
        )

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        results, total = await repo.get_topics_by_chunk_type("praise")

        assert total == 10
        assert len(results) == 2
        assert results[0]["topic"] == "атмосфера"
        assert results[0]["count"] == 5
        assert "median_sentiment" in results[0]

    @pytest.mark.asyncio
    async def test_get_topics_by_chunk_type_empty(self):
        mock_session = AsyncMock()

        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 0

        mock_result = MagicMock()
        mock_result.fetchall.return_value = []

        mock_sentiment_result = MagicMock()
        mock_sentiment_result.fetchall.return_value = []

        mock_session.execute = AsyncMock(
            side_effect=[mock_sentiment_result, mock_count_result, mock_result]
        )

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        results, total = await repo.get_topics_by_chunk_type("praise")

        assert results == []
        assert total == 0


class TestChunkRepositoryVectorSearch:
    """Тесты для векторного поиска чанков."""

    @pytest.mark.asyncio
    async def test_search_by_embedding(self):
        """Тест базового векторного поиска чанков."""
        mock_session = AsyncMock()

        mock_chunk = MagicMock()
        mock_chunk.id = 1
        mock_chunk.text = "Тестовый чанк"
        mock_chunk.sentiment = 0.8
        mock_chunk.topics = ["атмосфера"]
        mock_chunk.chunk_type = "praises"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_chunk]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding(embedding, top_k=10)

        assert len(results) == 1
        assert results[0].id == 1
        assert results[0].text == "Тестовый чанк"

    @pytest.mark.asyncio
    async def test_search_by_embedding_empty(self):
        """Тест векторного поиска без результатов."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding(embedding, top_k=10)

        assert results == []


class TestChunkRepositoryVectorSearchWithScores:
    """Тесты для векторного поиска чанков с оценками схожести."""

    @pytest.mark.asyncio
    async def test_search_by_embedding_with_scores(self):
        """Тест векторного поиска с возвратом similarity score."""
        mock_session = AsyncMock()

        mock_chunk = MagicMock()
        mock_chunk.id = 1
        mock_chunk.text = "Тестовый чанк"
        mock_chunk.sentiment = 0.8
        mock_chunk.topics = ["атмосфера"]
        mock_chunk.chunk_type = "praises"

        mock_result = MagicMock()
        mock_result.all.return_value = [(mock_chunk, 0.95)]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding_with_scores(embedding, top_k=10)

        assert len(results) == 1
        assert results[0][0].id == 1
        assert results[0][1] == 0.95

    @pytest.mark.asyncio
    async def test_search_by_embedding_with_scores_empty(self):
        """Тест векторного поиска с оценками без результатов."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding_with_scores(embedding, top_k=10)

        assert results == []

    @pytest.mark.asyncio
    async def test_search_by_embedding_with_sentiment_filter_positive(self):
        """Тест векторного поиска с фильтром по положительному сентименту."""
        mock_session = AsyncMock()

        mock_chunk = MagicMock()
        mock_chunk.id = 1
        mock_chunk.text = "Положительный отзыв"
        mock_chunk.sentiment = 0.8
        mock_chunk.topics = ["атмосфера"]
        mock_chunk.chunk_type = "praise"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_chunk]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding(embedding, top_k=10, sentiment_filter=0.8)

        assert len(results) == 1
        assert results[0].id == 1
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_search_by_embedding_with_sentiment_filter_negative(self):
        """Тест векторного поиска с фильтром по отрицательному сентименту."""
        mock_session = AsyncMock()

        mock_chunk = MagicMock()
        mock_chunk.id = 2
        mock_chunk.text = "Негативный отзыв"
        mock_chunk.sentiment = -0.7
        mock_chunk.topics = ["очереди"]
        mock_chunk.chunk_type = "problem"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_chunk]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding(embedding, top_k=10, sentiment_filter=-0.7)

        assert len(results) == 1
        assert results[0].id == 2
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_search_by_embedding_with_chunk_type_filter(self):
        """Тест векторного поиска с фильтром по типу чанка."""
        mock_session = AsyncMock()

        mock_chunk = MagicMock()
        mock_chunk.id = 3
        mock_chunk.text = "Похвала"
        mock_chunk.sentiment = 0.9
        mock_chunk.topics = ["еда"]
        mock_chunk.chunk_type = "praise"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_chunk]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding(embedding, top_k=10, chunk_type_filter="praise")

        assert len(results) == 1
        assert results[0].id == 3
        assert results[0].chunk_type == "praise"
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_search_by_embedding_with_combined_filters(self):
        """Тест векторного поиска с комбинированными фильтрами."""
        mock_session = AsyncMock()

        mock_chunk = MagicMock()
        mock_chunk.id = 4
        mock_chunk.text = "Положительная похвала"
        mock_chunk.sentiment = 0.6
        mock_chunk.topics = ["музыка"]
        mock_chunk.chunk_type = "praise"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_chunk]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding(
            embedding, top_k=10, sentiment_filter=0.6, chunk_type_filter="praise"
        )

        assert len(results) == 1
        assert results[0].id == 4
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_search_by_embedding_with_scores_returns_correct_format(self):
        """Тест формата возврата векторного поиска с оценками."""
        mock_session = AsyncMock()

        mock_chunk = MagicMock()
        mock_chunk.id = 5
        mock_chunk.text = "Проблема"
        mock_chunk.sentiment = -0.5
        mock_chunk.topics = ["звук"]
        mock_chunk.chunk_type = "problem"

        mock_result = MagicMock()
        mock_result.all.return_value = [(mock_chunk, 0.88)]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import ChunkRepository

        repo = ChunkRepository(mock_session)
        embedding = [0.1] * 4096

        results = await repo.search_by_embedding_with_scores(embedding, top_k=10)

        assert len(results) == 1
        assert results[0][0].id == 5
        assert results[0][1] == 0.88
        mock_session.execute.assert_called_once()


class TestQuestionRepository:
    """Тесты для QuestionRepository."""

    @pytest.mark.asyncio
    async def test_get_by_id(self):
        """Тест получения вопроса по ID."""
        mock_session = AsyncMock()

        mock_question = MagicMock()
        mock_question.id = 1
        mock_question.text = "Какие проблемы были?"
        mock_question.embedding = [0.1] * 4096
        mock_question.cache_hits = 5

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_question
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import QuestionRepository

        repo = QuestionRepository(mock_session)
        result = await repo.get_by_id(1)

        assert result is not None
        assert result.id == 1
        assert result.text == "Какие проблемы были?"
        assert result.embedding == [0.1] * 4096
        mock_session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self):
        """Тест получения несуществующего вопроса."""
        mock_session = AsyncMock()

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)

        from app.db.repositories import QuestionRepository

        repo = QuestionRepository(mock_session)
        result = await repo.get_by_id(999)

        assert result is None
