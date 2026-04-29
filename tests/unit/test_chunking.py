"""Tests for chunking service module."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.db.dto import AnswerTexts, FeedbackInput


class TestChunkingService:
    """Tests for ChunkingService."""

    @pytest.mark.asyncio
    async def test_analyze_feedbacks_batch_success(self):
        """Тест успешного анализа отзывов."""
        from app.services.chunking import ChunkingService

        # Mock LLMProvider
        with patch("app.services.chunking.get_llm_provider") as mock_get_provider:
            mock_provider = AsyncMock()
            mock_provider.analyze_feedbacks.return_value = (
                [
                    MagicMock(
                        feedback_id=1,
                        chunks=[],
                        answers_basics={},
                        answers_details={},
                        summary=None,
                    )
                ],
                [],  # failed_ids
                MagicMock(prompt_tokens=100, completion_tokens=50),  # usage
            )
            mock_get_provider.return_value = mock_provider

            # Mock settings
            with patch("app.services.chunking.get_app_settings") as mock_settings:
                mock_settings.return_value.llm.stage1.model = "deepseek/deepseek-v4-flash"
                mock_settings.return_value.llm.stage1.provider = "deepseek"
                mock_settings.return_value.llm.stage1.temperature = 0.3
                mock_settings.return_value.llm.stage1.max_completion_tokens = None
                mock_settings.return_value.llm.stage2.model = "deepseek/deepseek-v4-flash"
                mock_settings.return_value.llm.stage2.provider = "deepseek"
                mock_settings.return_value.llm.stage2.temperature = 0.5
                mock_settings.return_value.llm.stage2.max_completion_tokens = None
                mock_settings.return_value.llm.embedding.model = "qwen/qwen3-embedding-8B"
                mock_settings.return_value.llm.embedding.dimension = 1024

                service = ChunkingService()
                feedbacks = [
                    FeedbackInput(
                        feedback_id=1,
                        year=2025,
                        answers=AnswerTexts(vibe="Amazing!", praise="Great!"),
                    ),
                ]
                result = await service.analyze_feedbacks_batch(feedbacks)

                assert len(result) == 3  # (results, failed_ids, usage)
                assert len(result[0]) == 1
                assert result[0][0].feedback_id == 1

    @pytest.mark.asyncio
    async def test_extract_answers_basics_from_results(self):
        """Тест извлечения answers_basics из результатов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService()
        mock_result = MagicMock()
        mock_result.feedback_id = 1
        mock_result.chunks = []
        mock_result.answers_basics = {
            "vibe": {"sentiment": 0.8, "is_detailed": False},
            "praise": {"sentiment": 0.9, "is_detailed": True},
        }
        mock_result.answers_details = {}
        mock_result.summary = None

        basics = service.extract_answers_basics_from_results([mock_result])
        assert basics == {
            1: {
                "vibe": {"sentiment": 0.8, "is_detailed": False},
                "praise": {"sentiment": 0.9, "is_detailed": True},
            }
        }

    @pytest.mark.asyncio
    async def test_extract_chunks_from_results(self):
        """Тест извлечения чанков из результатов."""
        from app.services.chunking import ChunkingService

        service = ChunkingService()
        mock_result = MagicMock()
        mock_result.feedback_id = 1
        mock_result.chunks = [
            MagicMock(text="chunk1", sentiment=0.5, topics=["topic1"], chunk_type="vibe"),
            MagicMock(text="chunk2", sentiment=-0.3, topics=["topic2"], chunk_type="problem"),
        ]
        mock_result.answers_basics = {}
        mock_result.answers_details = {}
        mock_result.summary = None

        chunks_by_feedback = service.extract_chunks_from_results([mock_result])
        assert 1 in chunks_by_feedback
        assert len(chunks_by_feedback[1]) == 2
        assert chunks_by_feedback[1][0].text == "chunk1"
