"""Тесты модулей chat_executor, debug_manager."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _mock_llm_settings(stage1_model="model1", stage2_model="model2"):
    """Создаёт мок для LLM настроек."""
    mock_stage1 = MagicMock()
    mock_stage1.model = stage1_model
    mock_stage1.temperature = 0.7
    mock_stage1.max_completion_tokens = 4000
    mock_stage1.reasoning_effort = "high"

    mock_stage2 = MagicMock()
    mock_stage2.model = stage2_model
    mock_stage2.temperature = 0.5
    mock_stage2.max_completion_tokens = 8000
    mock_stage2.reasoning_effort = "medium"

    mock_llm = MagicMock()
    mock_llm.stage1 = mock_stage1
    mock_llm.stage2 = mock_stage2

    mock_app_settings = MagicMock()
    mock_app_settings.llm = mock_llm

    return mock_app_settings


class TestResolveStageSettings:
    """Тесты resolve_stage_settings."""

    def test_stage1_settings(self):
        """Тест: настройки для stage1."""
        from app.llm.deepseek.chat_executor import resolve_stage_settings

        mock_app_settings = _mock_llm_settings(stage1_model="model1")

        with patch(
            "app.llm.deepseek.chat_executor.get_app_settings", return_value=mock_app_settings
        ):
            result = resolve_stage_settings("stage1")

        assert result["model"] == "model1"
        assert result["temperature"] == 0.7
        assert result["max_tokens"] == 4000

    def test_stage2_settings(self):
        """Тест: настройки для stage2."""
        from app.llm.deepseek.chat_executor import resolve_stage_settings

        mock_app_settings = _mock_llm_settings(stage2_model="model2")

        with patch(
            "app.llm.deepseek.chat_executor.get_app_settings", return_value=mock_app_settings
        ):
            result = resolve_stage_settings("stage2")

        assert result["model"] == "model2"
        assert result["temperature"] == 0.5

    def test_override_settings(self):
        """Тест: переопределение настроек."""
        from app.llm.deepseek.chat_executor import resolve_stage_settings

        mock_app_settings = _mock_llm_settings()

        with patch(
            "app.llm.deepseek.chat_executor.get_app_settings", return_value=mock_app_settings
        ):
            result = resolve_stage_settings("stage1", model="override-model", temperature=0.9)

        assert result["model"] == "override-model"
        assert result["temperature"] == 0.9

    def test_fallback_to_stage1(self):
        """Тест: fallback на stage1 при неизвестном stage."""
        from app.llm.deepseek.chat_executor import resolve_stage_settings

        mock_app_settings = _mock_llm_settings()

        with patch(
            "app.llm.deepseek.chat_executor.get_app_settings", return_value=mock_app_settings
        ):
            result = resolve_stage_settings(None)

        assert result["model"] == "model1"


class TestExecuteAndParse:
    """Тесты execute_and_parse."""

    @pytest.mark.asyncio
    async def test_returns_results(self):
        """Тест: execute_and_parse возвращает результаты."""
        from app.db.dto import AnswerTexts, FeedbackInput
        from app.llm.deepseek.chat_executor import execute_and_parse
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_message = MagicMock()
        mock_message.content = '{"feedbacks": [{"feedback_id": 1, "chunks": [], "answers_details": {}, "feedback_summary": {"overall_sentiment": 0.5, "headline": "Test", "is_detailed": false, "main_topics": [], "writing_style": null, "detailed_topics_overall": []}}]}'
        mock_message.tool_calls = []
        mock_message.reasoning = ""

        mock_choice = MagicMock()
        mock_choice.message = mock_message

        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 100
        mock_usage.completion_tokens = 50
        mock_usage.completion_tokens_details = None
        mock_usage.cost = None

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_response.usage = mock_usage

        mock_caller = MagicMock(spec=LLMCaller)
        mock_caller.call = AsyncMock(return_value=mock_response)
        mock_save_debug = AsyncMock()

        fb_input = FeedbackInput(
            feedback_id=1,
            year=2025,
            answers=AnswerTexts(praise="test"),
        )

        result = await execute_and_parse(
            caller=mock_caller,
            messages=[{"role": "user", "content": "test"}],
            tool_schema=None,
            stage="stage1",
            model="test-model",
            temperature=0.7,
            max_tokens=8000,
            extra_body={},
            feedbacks=[fb_input],
            settings=MagicMock(),
            prompt_num=1,
            timestamp=1234567890,
            save_debug_fn=mock_save_debug,
        )

        assert len(result) == 1
        assert result[0].feedback_id == 1
        mock_save_debug.assert_called_once()

    @pytest.mark.asyncio
    async def test_handles_empty_response(self):
        """Тест: пустой ответ LLM возвращает пустой список."""
        from app.llm.deepseek.chat_executor import execute_and_parse
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_message = MagicMock()
        mock_message.content = ""
        mock_message.tool_calls = []
        mock_message.reasoning = ""

        mock_choice = MagicMock()
        mock_choice.message = mock_message

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_response.usage = MagicMock(
            prompt_tokens=100,
            completion_tokens=50,
            completion_tokens_details=None,
            cost=None,
        )

        mock_caller = MagicMock(spec=LLMCaller)
        mock_caller.call = AsyncMock(return_value=mock_response)

        result = await execute_and_parse(
            caller=mock_caller,
            messages=[{"role": "user", "content": "test"}],
            tool_schema=None,
            stage="stage1",
            model="test-model",
            temperature=0.7,
            max_tokens=8000,
            extra_body={},
            feedbacks=[],
            settings=MagicMock(),
            prompt_num=1,
            timestamp=1234567890,
            save_debug_fn=AsyncMock(),
        )

        assert result == []
