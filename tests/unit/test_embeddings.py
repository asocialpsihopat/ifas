"""Tests for embeddings service module."""

import pytest
from unittest.mock import AsyncMock, patch

from app.db.repositories.chunk_topic_repository import ChunkTopicRepository


class TestFormatChunkForEmbedding:
    """Tests for format_chunk_for_embedding function."""

    @pytest.mark.asyncio
    async def test_format_with_instruction_prefix(self):
        """Тест: форматирование с префиксом инструкции."""
        with patch("app.services.embeddings.get_app_settings") as mock_settings:
            mock_settings.return_value.embedding = {
                "use_instruction_prefix": True,
                "chunk_instructions": {
                    "problem": "This describes a problem.",
                },
            }

            from app.services.embeddings import format_chunk_for_embedding

            # Мокаем ChunkTopicRepository.get_by_chunk_id
            with patch.object(
                ChunkTopicRepository, "get_by_chunk_id", new_callable=AsyncMock
            ) as mock_get:
                mock_get.return_value = ["парковка", "организация"]

                result = await format_chunk_for_embedding(
                    text="Парковка была плохая",
                    chunk_type="problem",
                    chunk_id=1,
                    session=AsyncMock(),  # Мок сессии
                )

                assert "Instruct: This describes a problem." in result
                assert "Topics: парковка, организация" in result
                assert "Document: Парковка была плохая" in result

    @pytest.mark.asyncio
    async def test_format_without_prefix_flag(self):
        """Тест: без префикса когда флаг выключен."""
        with patch("app.services.embeddings.get_app_settings") as mock_settings:
            mock_settings.return_value.embedding = {
                "use_instruction_prefix": False,
            }

            from app.services.embeddings import format_chunk_for_embedding

            with patch.object(
                ChunkTopicRepository, "get_by_chunk_id", new_callable=AsyncMock
            ) as mock_get:
                mock_get.return_value = ["парковка"]

                result = await format_chunk_for_embedding(
                    text="Парковка была плохая",
                    chunk_type="problem",
                    chunk_id=1,
                    session=AsyncMock(),
                )

                assert result == "Парковка была плохая"

    @pytest.mark.asyncio
    async def test_format_without_instruction_for_type(self):
        """Тест: когда инструкция для типа не найдена."""
        with patch("app.services.embeddings.get_app_settings") as mock_settings:
            mock_settings.return_value.embedding = {
                "use_instruction_prefix": True,
                "chunk_instructions": {},
            }

            from app.services.embeddings import format_chunk_for_embedding

            with patch.object(
                ChunkTopicRepository, "get_by_chunk_id", new_callable=AsyncMock
            ) as mock_get:
                mock_get.return_value = []

                result = await format_chunk_for_embedding(
                    text="Текст",
                    chunk_type="unknown",
                    chunk_id=1,
                    session=AsyncMock(),
                )

                assert result == "Текст"

    @pytest.mark.asyncio
    async def test_format_with_empty_topics(self):
        """Тест: с пустым списком тем."""
        with patch("app.services.embeddings.get_app_settings") as mock_settings:
            mock_settings.return_value.embedding = {
                "use_instruction_prefix": True,
                "chunk_instructions": {
                    "personal": "This is vibe.",
                },
            }

            from app.services.embeddings import format_chunk_for_embedding

            with patch.object(
                ChunkTopicRepository, "get_by_chunk_id", new_callable=AsyncMock
            ) as mock_get:
                mock_get.return_value = []

                result = await format_chunk_for_embedding(
                    text="Волшебно",
                    chunk_type="personal",
                    chunk_id=1,
                    session=AsyncMock(),
                )

                assert "Instruct: This is vibe." in result
                assert "Document: Волшебно" in result
                assert "Topics:" not in result

    @pytest.mark.asyncio
    async def test_format_limits_topics_to_three(self):
        """Тест: ограничение тем до 3."""
        with patch("app.services.embeddings.get_app_settings") as mock_settings:
            mock_settings.return_value.embedding = {
                "use_instruction_prefix": True,
                "chunk_instructions": {
                    "problem": "Problem.",
                },
            }

            from app.services.embeddings import format_chunk_for_embedding

            with patch.object(
                ChunkTopicRepository, "get_by_chunk_id", new_callable=AsyncMock
            ) as mock_get:
                mock_get.return_value = ["т1", "т2", "т3", "т4", "т5"]

                result = await format_chunk_for_embedding(
                    text="Текст",
                    chunk_type="problem",
                    chunk_id=1,
                    session=AsyncMock(),
                )

                assert "Topics: т1, т2, т3" in result
                assert "т4" not in result


class TestFormatQuestionForEmbedding:
    """Tests for format_question_for_embedding function."""

    def test_format_with_instruction_prefix(self):
        """Тест: форматирование вопроса с префиксом."""
        with patch("app.services.embeddings.get_app_settings") as mock_settings:
            mock_settings.return_value.embedding = {
                "use_instruction_prefix": True,
                "question_instruction": "Instruct: Find relevant feedback.",
            }

            from app.services.embeddings import format_question_for_embedding

            result = format_question_for_embedding(text="Что вам понравилось?")

            assert "Instruct: Find relevant feedback." in result
            assert "Что вам понравилось?" in result

    def test_format_without_prefix_flag(self):
        """Тест: без префикса когда флаг выключен."""
        with patch("app.services.embeddings.get_app_settings") as mock_settings:
            mock_settings.return_value.embedding = {
                "use_instruction_prefix": False,
            }

            from app.services.embeddings import format_question_for_embedding

            result = format_question_for_embedding("Что понравилось?")

            assert result == "Что понравилось?"

    def test_format_without_question_instruction(self):
        """Тест: когда инструкция не найдена."""
        with patch("app.services.embeddings.get_app_settings") as mock_settings:
            mock_settings.return_value.embedding = {
                "use_instruction_prefix": True,
                "question_instruction": "",
            }

            from app.services.embeddings import format_question_for_embedding

            result = format_question_for_embedding("Что?")

            assert result == "Что?"
