"""Тесты модулей chat_executor, debug_manager, stats_persister."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestResolveStageSettings:
    """Тесты resolve_stage_settings."""

    def test_stage1_settings(self):
        """Тест: настройки для stage1."""
        from app.llm.deepseek.chat_executor import resolve_stage_settings

        mock_app_settings = MagicMock()
        mock_app_settings.stage1_model = "model1"
        mock_app_settings.stage1_temperature = 0.7
        mock_app_settings.stage1_max_tokens = 8000
        mock_app_settings.stage1_max_completion_tokens = 4000
        mock_app_settings.stage1_reasoning_effort = "high"

        with patch(
            "app.llm.deepseek.chat_executor.get_app_settings", return_value=mock_app_settings
        ):
            result = resolve_stage_settings("stage1")

        assert result["model"] == "model1"
        assert result["temperature"] == 0.7
        assert result["max_tokens"] == 8000

    def test_stage2_settings(self):
        """Тест: настройки для stage2."""
        from app.llm.deepseek.chat_executor import resolve_stage_settings

        mock_app_settings = MagicMock()
        mock_app_settings.stage2_model = "model2"
        mock_app_settings.stage2_temperature = 0.5
        mock_app_settings.stage2_max_tokens = 16000
        mock_app_settings.stage2_max_completion_tokens = 8000
        mock_app_settings.stage2_reasoning_effort = "medium"

        with patch(
            "app.llm.deepseek.chat_executor.get_app_settings", return_value=mock_app_settings
        ):
            result = resolve_stage_settings("stage2")

        assert result["model"] == "model2"
        assert result["temperature"] == 0.5

    def test_override_settings(self):
        """Тест: переопределение настроек."""
        from app.llm.deepseek.chat_executor import resolve_stage_settings

        mock_app_settings = MagicMock()
        mock_app_settings.stage1_model = "model1"
        mock_app_settings.stage1_temperature = 0.7
        mock_app_settings.stage1_max_tokens = 8000
        mock_app_settings.stage1_max_completion_tokens = 4000
        mock_app_settings.stage1_reasoning_effort = "high"

        with patch(
            "app.llm.deepseek.chat_executor.get_app_settings", return_value=mock_app_settings
        ):
            result = resolve_stage_settings("stage1", model="override-model", temperature=0.9)

        assert result["model"] == "override-model"
        assert result["temperature"] == 0.9

    def test_fallback_to_stage1(self):
        """Тест: fallback на stage1 при неизвестном stage."""
        from app.llm.deepseek.chat_executor import resolve_stage_settings

        mock_app_settings = MagicMock()
        mock_app_settings.stage1_model = "model1"
        mock_app_settings.stage1_temperature = 0.7
        mock_app_settings.stage1_max_tokens = 8000
        mock_app_settings.stage1_max_completion_tokens = 4000
        mock_app_settings.stage1_reasoning_effort = "high"

        with patch(
            "app.llm.deepseek.chat_executor.get_app_settings", return_value=mock_app_settings
        ):
            result = resolve_stage_settings(None)

        assert result["model"] == "model1"


class TestRecordMetrics:
    """Тесты record_metrics."""

    def test_records_metrics_with_usage(self):
        """Тест: метрики записываются при наличии usage."""
        from app.llm.deepseek.chat_executor import record_metrics

        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 100
        mock_usage.completion_tokens = 50
        mock_usage.completion_tokens_details = MagicMock(reasoning_tokens=10)
        mock_usage.cost = 0.001
        mock_response = MagicMock(usage=mock_usage)

        with (
            patch("app.api.metrics.increment_llm_tokens_prompt") as mock_prompt,
            patch("app.api.metrics.increment_llm_tokens_completion") as mock_completion,
            patch("app.api.metrics.increment_llm_tokens_reasoning") as mock_reasoning,
            patch("app.api.metrics.increment_llm_cost") as mock_cost,
            patch("app.api.metrics.increment_llm_requests") as mock_requests,
        ):
            record_metrics("stage1", mock_response)

            mock_prompt.assert_called_once_with("stage1", 100)
            mock_completion.assert_called_once_with("stage1", 50)
            mock_reasoning.assert_called_once_with("stage1", 10)
            mock_cost.assert_called_once_with("stage1", 0.001)
            mock_requests.assert_called_once_with("stage1")

    def test_handles_none_usage(self):
        """Тест: None usage не вызывает ошибок."""
        from app.llm.deepseek.chat_executor import record_metrics

        mock_response = MagicMock(usage=None)

        with (
            patch("app.api.metrics.increment_llm_tokens_prompt") as mock_prompt,
            patch("app.api.metrics.increment_llm_requests") as mock_requests,
        ):
            record_metrics("stage1", mock_response)

            mock_prompt.assert_not_called()
            mock_requests.assert_called_once_with("stage1")

    def test_default_metric_type(self):
        """Тест: при None stage используется 'chunking'."""
        from app.llm.deepseek.chat_executor import record_metrics

        mock_response = MagicMock(usage=None)

        with patch("app.api.metrics.increment_llm_requests") as mock_requests:
            record_metrics(None, mock_response)
            mock_requests.assert_called_once_with("chunking")


class TestExecuteAndParse:
    """Тесты execute_and_parse."""

    @pytest.mark.asyncio
    async def test_returns_results(self):
        """Тест: execute_and_parse возвращает результаты."""
        from app.llm.deepseek.chat_executor import execute_and_parse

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

        mock_call_fn = AsyncMock(return_value=mock_response)
        mock_save_debug = AsyncMock()
        mock_save_stats = AsyncMock()

        result = await execute_and_parse(
            client=None,
            call_fn=mock_call_fn,
            messages=[{"role": "user", "content": "test"}],
            tool_schema=None,
            stage="stage1",
            model="test-model",
            temperature=0.7,
            max_tokens=8000,
            max_completion_tokens=4000,
            extra_body={},
            feedbacks=[{"feedback_id": 1, "year": 2025, "answers": {}}],
            settings=MagicMock(),
            prompt_num=1,
            timestamp=1234567890,
            save_debug_fn=mock_save_debug,
            save_stats_fn=mock_save_stats,
        )

        assert len(result) == 1
        assert result[0].feedback_id == 1
        mock_save_debug.assert_called_once()

    @pytest.mark.asyncio
    async def test_handles_empty_response(self):
        """Тест: пустой ответ LLM возвращает пустой список."""
        from app.llm.deepseek.chat_executor import execute_and_parse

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

        mock_call_fn = AsyncMock(return_value=mock_response)

        with (
            patch("app.api.metrics.increment_llm_tokens_prompt"),
            patch("app.api.metrics.increment_llm_tokens_completion"),
            patch("app.api.metrics.increment_llm_requests"),
            patch("app.api.metrics.observe_llm_duration"),
        ):
            result = await execute_and_parse(
                client=None,
                call_fn=mock_call_fn,
                messages=[{"role": "user", "content": "test"}],
                tool_schema=None,
                stage="stage1",
                model="test-model",
                temperature=0.7,
                max_tokens=8000,
                max_completion_tokens=4000,
                extra_body={},
                feedbacks=[],
                settings=MagicMock(),
                prompt_num=1,
                timestamp=1234567890,
                save_debug_fn=AsyncMock(),
                save_stats_fn=AsyncMock(),
            )

        assert result == []
