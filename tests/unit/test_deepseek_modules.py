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


class TestSaveStatsToDb:
    """Тесты save_stats_to_db."""

    @pytest.mark.asyncio
    async def test_saves_stats_with_usage(self):
        """Тест: статистика сохраняется при наличии usage."""
        from app.llm.deepseek.stats_persister import save_stats_to_db

        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 100
        mock_usage.completion_tokens = 50
        mock_usage.completion_tokens_details = MagicMock(reasoning_tokens=10)
        mock_usage.cost = 0.001
        mock_usage.total_tokens = 160
        mock_response = MagicMock(usage=mock_usage, id="req-123", model="test-model")

        mock_repo = AsyncMock()
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.commit = AsyncMock()

        with patch("app.db.database.worker_session", return_value=mock_session):
            with patch(
                "app.db.repositories.FeedbackChunkingStatsRepository",
                return_value=mock_repo,
            ) as mock_repo_class:
                await save_stats_to_db(
                    feedbacks=[],
                    feedbacks_results=[{"feedback_id": 1}],
                    raw_response=mock_response,
                    duration=1.5,
                    reasoning_tokens=10,
                    cost=0.001,
                    stage="stage1",
                )

                assert mock_repo_class.called
                assert mock_repo.create.called
                call_kwargs = mock_repo.create.call_args[1]
                assert call_kwargs["prompt_tokens"] == 100
                assert call_kwargs["completion_tokens"] == 50
                assert call_kwargs["reasoning_tokens"] == 10
                assert call_kwargs["cost"] == 0.001
                assert call_kwargs["stage"] == "stage1"

    @pytest.mark.asyncio
    async def test_handles_none_usage(self):
        """Тест: None usage не вызывает ошибок."""
        from app.llm.deepseek.stats_persister import save_stats_to_db

        mock_response = MagicMock(usage=None, id="req-456", model="test-model")

        mock_repo = AsyncMock()
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.commit = AsyncMock()

        with patch("app.db.database.worker_session", return_value=mock_session):
            with patch(
                "app.db.repositories.FeedbackChunkingStatsRepository",
                return_value=mock_repo,
            ) as mock_repo_class:
                await save_stats_to_db(
                    feedbacks=[],
                    feedbacks_results=[],
                    raw_response=mock_response,
                    duration=1.0,
                    reasoning_tokens=None,
                    cost=None,
                    stage="stage1",
                )

                assert mock_repo_class.called
                assert mock_repo.create.called
                call_kwargs = mock_repo.create.call_args[1]
                assert call_kwargs["prompt_tokens"] == 100
                assert call_kwargs["completion_tokens"] == 50
                assert call_kwargs["reasoning_tokens"] == 10
                assert call_kwargs["cost"] == 0.001
                assert call_kwargs["stage"] == "stage1"

    @pytest.mark.asyncio
    async def test_handles_none_usage(self):
        """Тест: None usage не вызывает ошибок."""
        from app.llm.deepseek.stats_persister import save_stats_to_db

        mock_response = MagicMock(usage=None, id="req-456", model="test-model")

        mock_repo = AsyncMock()
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.commit = AsyncMock()

        with patch("app.db.database.worker_session", return_value=mock_session):
            with patch(
                "app.db.repositories.FeedbackChunkingStatsRepository",
                return_value=mock_repo,
            ) as mock_repo_class:
                await save_stats_to_db(
                    feedbacks=[],
                    feedbacks_results=[],
                    raw_response=mock_response,
                    duration=1.0,
                    reasoning_tokens=None,
                    cost=None,
                    stage="stage1",
                )

                assert mock_repo_class.called
                assert mock_repo.create.called
                call_kwargs = mock_repo.create.call_args[1]
                assert call_kwargs["prompt_tokens"] == 100
                assert call_kwargs["completion_tokens"] == 50
                assert call_kwargs["reasoning_tokens"] == 10
                assert call_kwargs["cost"] == 0.001
                assert call_kwargs["stage"] == "stage1"

    @pytest.mark.asyncio
    async def test_handles_none_usage(self):
        """Тест: None usage не вызывает ошибок."""
        from app.llm.deepseek.stats_persister import save_stats_to_db

        mock_response = MagicMock(usage=None, id="req-456", model="test-model")

        mock_repo = AsyncMock()
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.commit = AsyncMock()

        with patch("app.db.database.worker_session", return_value=mock_session):
            with patch(
                "app.db.repositories.FeedbackChunkingStatsRepository",
                return_value=mock_repo,
            ) as mock_repo_class:
                await save_stats_to_db(
                    feedbacks=[],
                    feedbacks_results=[],
                    raw_response=mock_response,
                    duration=1.0,
                    reasoning_tokens=None,
                    cost=None,
                    stage="stage1",
                )

                assert mock_repo_class.called
                assert mock_repo.create.called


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
        mock_save_stats = AsyncMock()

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
            max_completion_tokens=4000,
            extra_body={},
            feedbacks=[fb_input],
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
