"""Tests for chunking service module."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.llm.base import AnswerDetail, ChunkResult, FeedbackSummary


class TestChunkingService:
    """Tests for ChunkingService."""

    @pytest.mark.asyncio
    async def test_analyze_feedbacks_batch_success(self):
        """Тест успешного анализа отзывов."""
        mock_result = MagicMock()
        mock_result.feedback_id = 1
        mock_result.chunks = [
            ChunkResult(
                chunk_id="p1",
                text="Great vibe",
                sentiment=0.8,
                topics=["атмосфера"],
                chunk_type="praise",
                related_chunk_ids=["s1"],
                confidence=0.7,
            )
        ]
        mock_result.answers_details = {
            "vibe": AnswerDetail(
                chunk_type="vibe",
                headline="Amazing atmosphere",
                sentiment=0.8,
                is_detailed=True,
                detailed_topics=["атмосфера"],
            )
        }
        mock_result.feedback_summary = FeedbackSummary(
            overall_sentiment=0.7,
            headline="Great festival",
            is_detailed=True,
            main_topics=["атмосфера"],
            writing_style="восторженный",
            detailed_topics_overall=["атмосфера", "музыка"],
        )

        mock_provider = AsyncMock()
        mock_provider.analyze_feedbacks = AsyncMock(return_value=[mock_result])

        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=mock_provider)

        with patch.object(
            service,
            "_load_prompts",
            return_value={"chunking_feedback": {"system": "test", "user_template": "test"}},
        ):
            feedbacks = [
                {
                    "source_feedback_id": 1,
                    "feedback_id": 1,
                    "year": 2025,
                    "age": "18-24",
                    "occupation": "IT",
                    "answers": {"vibe": "Amazing!", "praise": "Great!"},
                    "question_texts": {"vibe": "What is Besonnica?", "praise": "What was great?"},
                }
            ]
            result = await service.analyze_feedbacks_batch(feedbacks)

        assert len(result) == 1
        assert result[0].feedback_id == 1
        assert len(result[0].chunks) == 1
        mock_provider.analyze_feedbacks.assert_called_once()

    @pytest.mark.asyncio
    async def test_analyze_feedbacks_batch_empty(self):
        """Тест пустого списка отзывов."""
        mock_provider = AsyncMock()

        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=mock_provider)

        with patch.object(service, "_load_prompts", return_value={}):
            result = await service.analyze_feedbacks_batch([])

        assert result == []
        mock_provider.analyze_feedbacks.assert_not_called()

    @pytest.mark.asyncio
    async def test_extract_chunks_from_results(self):
        """Тест извлечения чанков из результатов."""
        from app.services.chunking import ChunkingService

        mock_result = MagicMock()
        mock_result.feedback_id = 1
        mock_result.chunks = [
            ChunkResult(
                chunk_id="p1",
                text="Test",
                sentiment=0.5,
                topics=["test"],
                chunk_type="praise",
            )
        ]

        service = ChunkingService()
        chunks = service.extract_chunks_from_results([mock_result])

        assert 1 in chunks
        assert len(chunks[1]) == 1

    @pytest.mark.asyncio
    async def test_calculate_response_length(self):
        """Тест вычисления длины ответа."""
        from app.services.chunking import ChunkingService

        service = ChunkingService()
        answers = {"vibe": "Hello", "praise": "World!"}

        length = service.calculate_response_length(answers)

        assert length == len("Hello") + len("World!")

    @pytest.mark.asyncio
    async def test_calculate_response_length_empty(self):
        """Тест вычисления длины для пустых ответов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService()
        length = service.calculate_response_length({})

        assert length == 0

    @pytest.mark.asyncio
    async def test_build_chunk_relations(self):
        """Тест построения связей между чанками."""
        from app.services.chunking import ChunkingService

        mock_result = MagicMock()
        mock_result.chunks = [
            ChunkResult(
                chunk_id="p1",
                text="Problem with queues",
                sentiment=-0.5,
                topics=["очереди"],
                chunk_type="problem",
                related_chunk_ids=["s1"],
                confidence=0.8,
            ),
            ChunkResult(
                chunk_id="s1",
                text="Solution: better organization",
                sentiment=0.3,
                topics=["организация"],
                chunk_type="solution",
                related_chunk_ids=[],
                confidence=1.0,
            ),
        ]

        service = ChunkingService()
        relations = service.build_chunk_relations(mock_result)

        assert len(relations) == 1
        assert relations[0] == ("p1", "s1", 0.8)


class TestEmbeddingService:
    """Tests for EmbeddingService."""

    @pytest.mark.asyncio
    async def test_embed_text_success(self):
        """Тест успешного получения эмбеддинга для текста."""
        mock_provider = AsyncMock()
        mock_provider.embed = AsyncMock(return_value=MagicMock(embedding=[0.1, 0.2, 0.3]))

        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=mock_provider)

        result = await service.embed_text("Test text")

        assert result == [0.1, 0.2, 0.3]
        mock_provider.embed.assert_called_once_with("Test text")

    @pytest.mark.asyncio
    async def test_embed_texts_success(self):
        """Тест успешного получения эмбеддингов для списка чанков."""
        mock_provider = AsyncMock()
        mock_provider.embed_batch = AsyncMock(
            return_value=[
                MagicMock(embedding=[0.1, 0.2, 0.3]),
                MagicMock(embedding=[0.4, 0.5, 0.6]),
            ]
        )

        from app.services.chunking import ChunkData, EmbeddingService

        service = EmbeddingService(provider=mock_provider)

        chunks: list[ChunkData] = [
            {"text": "Text 1", "chunk_type": "praise", "topics": ["test"]},
            {"text": "Text 2", "chunk_type": "problem", "topics": ["test"]},
        ]
        result = await service.embed_texts(chunks)

        assert result == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]

    @pytest.mark.asyncio
    async def test_embed_texts_empty(self):
        """Тест пустого списка текстов."""
        mock_provider = AsyncMock()

        from app.services.chunking import EmbeddingService

        service = EmbeddingService(provider=mock_provider)

        result = await service.embed_texts([])

        assert result == []
        mock_provider.embed_batch.assert_not_called()
