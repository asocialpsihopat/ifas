"""Tests for chunking service module."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestChunkingService:
    """Tests for ChunkingService."""

    @pytest.mark.asyncio
    async def test_chunk_answer_success(self):
        """Тест успешного разбиения ответа на чанки."""
        mock_provider = AsyncMock()
        mock_provider.parse_chunks = AsyncMock(
            return_value=[
                MagicMock(text="Test chunk", sentiment=0.5, topics=["test"], chunk_type="praises")
            ]
        )

        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=mock_provider)

        with patch.object(
            service,
            "_load_prompts",
            return_value={"chunking": {"system": "test", "user_template": "test"}},
        ):
            result = await service.chunk_answer(
                answer="Test answer", question="Test question", question_type="praises"
            )

        assert len(result) == 1
        assert result[0].text == "Test chunk"
        mock_provider.parse_chunks.assert_called_once()

    @pytest.mark.asyncio
    async def test_chunk_answer_empty(self):
        """Тест пустого ответа."""
        mock_provider = AsyncMock()

        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=mock_provider)

        with patch.object(service, "_load_prompts", return_value={}):
            result = await service.chunk_answer(answer="", question="Test", question_type="praises")

        assert result == []
        mock_provider.parse_chunks.assert_not_called()

    @pytest.mark.asyncio
    async def test_chunk_answer_whitespace_only(self):
        """Тест ответа только с пробелами."""
        mock_provider = AsyncMock()

        from app.services.chunking import ChunkingService

        service = ChunkingService(provider=mock_provider)

        with patch.object(service, "_load_prompts", return_value={}):
            result = await service.chunk_answer(
                answer="   ", question="Test", question_type="praises"
            )

        assert result == []
        mock_provider.parse_chunks.assert_not_called()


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
