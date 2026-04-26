"""Tests for chunking service module."""

from unittest.mock import AsyncMock, MagicMock, patch
import httpx

import pytest

from app.db.dto import AnswerTexts, FeedbackInput
from app.llm.base import AnswerDetail, ChunkResult, FeedbackSummary


class TestChunkingService:
    """Tests for ChunkingService."""

    @pytest.mark.asyncio
    async def test_analyze_feedbacks_batch_success(self):
        """Тест успешного анализа отзывов."""
        from app.services.chunking import ChunkingService

        # Mock the HTTPX client to avoid real API calls
        with patch("httpx.AsyncClient") as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "choices": [{
                    "message": {
                        "role": "assistant",
                        "content": '{"feedbacks": [{"feedback_id": 1}]}',
                        "tool_calls": None
                    }
                }]
            }
            mock_client = MagicMock()
            mock_client.post.return_value = mock_response
            mock_client_class.return_value.__aenter__.return_value = mock_client

            from app.core.config import get_app_settings
            with patch.object(get_app_settings, "__call__") as mock_settings_call:
                mock_settings = MagicMock()
                mock_settings.llm.stage1.model = "deepseek/deepseek-v4-flash"
                mock_settings.llm.stage1.provider = "deepseek"
                mock_settings.llm.stage1.temperature = 0.3
                mock_settings.llm.stage1.max_completion_tokens = None
                mock_settings.llm.stage2.model = "deepseek/deepseek-v4-flash"
                mock_settings.llm.stage2.provider = "deepseek"
                mock_settings.llm.stage2.temperature = 0.5
                mock_settings.llm.stage2.max_completion_tokens = None
                mock_settings.llm.embedding.model = "qwen/qwen3-embedding-8B"
                mock_settings.llm.embedding.dimension = 1024
                mock_settings_call.return_value = mock_settings

                service = ChunkingService()
                feedbacks = [
                    FeedbackInput(
                        feedback_id=1,
                        year=2025,
                        answers=AnswerTexts(vibe="Amazing!", praise="Great!"),
                    ),
                ]
                result = await service.analyze_feedbacks_batch(feedbacks)

                assert len(result) == 1
                assert result[0].feedback_id == 1

    @pytest.mark.asyncio
    async def test_extract_answers_basics_from_results(self):
        """Тест извлечения answers_basics из результатов."""
        from app.services.chunking import ChunkingService
        service = ChunkingService()
        mock_result = MagicMock()
        mock_result.feedback_id = 1
        mock_result.chunks = []
        mock_result.answers_basics = {}
        mock_result.answers_details = {}

        basics = service.extract_answers_basics_from_results([mock_result])
        assert basics == {}
