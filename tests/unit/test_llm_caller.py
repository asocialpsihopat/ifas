"""
Тесты для LLMCaller — исполнителя LLM-запросов с retry при 429.

Проверяют:
- Успешный вызов API
- Retry при RateLimitError (429)
- Запись метрик
- Правильную обработку usage
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from openai import RateLimitError


def _make_rate_limit_error():
    """Создаёт RateLimitError с валидными аргументами."""
    from httpx import Request, Response

    request = MagicMock(spec=Request)
    request.headers = {}
    response = MagicMock(spec=Response)
    response.status_code = 429
    response.request = request
    response.headers = {"x-request-id": "test-id"}
    return RateLimitError("rate limited", response=response, body="{}")


class TestLLMCaller:
    """Тесты для LLMCaller."""

    @pytest.mark.asyncio
    async def test_call_success(self):
        """Тест: успешный вызов возвращает response и usage."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_response = MagicMock()
        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 100
        mock_usage.completion_tokens = 50
        mock_usage.completion_tokens_details = None
        mock_usage.cost = None
        mock_response.usage = mock_usage

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        caller = LLMCaller(mock_client, max_retries=3, base_delay=1.0)

        with patch("app.llm.deepseek.llm_caller.app_metrics"):
            result = await caller.call(
                model="deepseek-v3",
                messages=[{"role": "user", "content": "test"}],
            )

            assert result[0] is mock_response
            assert result[1] is mock_usage
            mock_client.chat.completions.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_call_retry_on_rate_limit(self):
        """Тест: при 429 происходит retry с экспоненциальной задержкой."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_response = MagicMock()
        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 50
        mock_usage.completion_tokens = 25
        mock_usage.completion_tokens_details = None
        mock_usage.cost = None
        mock_response.usage = mock_usage

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(
            side_effect=[_make_rate_limit_error(), mock_response]
        )

        caller = LLMCaller(mock_client, max_retries=3, base_delay=1.0)

        with patch("app.llm.deepseek.llm_caller.app_metrics") as mock_metrics:
            with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
                result = await caller.call(
                    model="deepseek-v3",
                    messages=[{"role": "user", "content": "test"}],
                )

                assert result[0] is mock_response
                assert mock_client.chat.completions.create.call_count == 2
                mock_sleep.assert_called_once()

    @pytest.mark.asyncio
    async def test_call_exhausted_retries_raises(self):
        """Тест: после исчерпания retry выбрасывается RateLimitError."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(side_effect=_make_rate_limit_error())

        caller = LLMCaller(mock_client, max_retries=3, base_delay=1.0)

        with patch("asyncio.sleep", new_callable=AsyncMock):
            with pytest.raises(RateLimitError):
                await caller.call(
                    model="deepseek-v3",
                    messages=[{"role": "user", "content": "test"}],
                )

            assert mock_client.chat.completions.create.call_count == 3

    @pytest.mark.asyncio
    async def test_call_records_metrics_on_success(self):
        """Тест: при успехе записываются все метрики."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_response = MagicMock()
        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 200
        mock_usage.completion_tokens = 100
        mock_usage.completion_tokens_details = MagicMock(reasoning_tokens=50)
        mock_usage.cost = 0.01
        mock_response.usage = mock_usage

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        caller = LLMCaller(mock_client)

        with patch("app.llm.deepseek.llm_caller.app_metrics") as mock_metrics:
            await caller.call(model="deepseek-v3", messages=[])

            mock_metrics.increment_llm_tokens_prompt.assert_called_once_with("chunking", 200)
            mock_metrics.increment_llm_tokens_completion.assert_called_once_with("chunking", 100)
            mock_metrics.increment_llm_tokens_reasoning.assert_called_once_with("chunking", 50)
            mock_metrics.increment_llm_cost.assert_called_once_with("chunking", 0.01)
            mock_metrics.increment_llm_requests.assert_called_once_with("chunking")
            mock_metrics.observe_llm_duration.assert_called_once()

    @pytest.mark.asyncio
    async def test_call_handles_missing_usage(self):
        """Тест: при отсутствии usage метрики не записываются."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_response = MagicMock()
        mock_response.usage = None

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        caller = LLMCaller(mock_client)

        with patch("app.llm.deepseek.llm_caller.app_metrics") as mock_metrics:
            await caller.call(model="deepseek-v3", messages=[])

            mock_metrics.increment_llm_requests.assert_called_once_with("chunking")
            mock_metrics.observe_llm_duration.assert_called_once()

    @pytest.mark.asyncio
    async def test_call_handles_missing_completion_tokens_details(self):
        """Тест: при отсутствии completion_tokens_details reasoning_tokens не запрашивается."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_response = MagicMock()
        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 100
        mock_usage.completion_tokens = 50
        mock_usage.completion_tokens_details = None
        mock_usage.cost = None
        mock_response.usage = mock_usage

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        caller = LLMCaller(mock_client)

        with patch("app.llm.deepseek.llm_caller.app_metrics") as mock_metrics:
            await caller.call(model="deepseek-v3", messages=[])

            mock_metrics.increment_llm_tokens_reasoning.assert_not_called()

    @pytest.mark.asyncio
    async def test_call_passes_extra_body(self):
        """Тест: extra_body передаётся в API вызов."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_response = MagicMock()
        mock_response.usage = None

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        caller = LLMCaller(mock_client)

        with patch("app.llm.deepseek.llm_caller.app_metrics"):
            await caller.call(
                model="deepseek-v3",
                messages=[],
                extra_body={"extra": "body"},
            )

            mock_client.chat.completions.create.assert_called_once()
            call_kwargs = mock_client.chat.completions.create.call_args.kwargs
            assert call_kwargs["extra_body"] == {"extra": "body"}

    @pytest.mark.asyncio
    async def test_call_passes_tools_and_temperature(self):
        """Тест: tools, temperature, max_tokens передаются в API вызов."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_response = MagicMock()
        mock_response.usage = None

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        caller = LLMCaller(mock_client)
        tools = [{"type": "function", "function": {"name": "test", "parameters": {}}}]

        with patch("app.llm.deepseek.llm_caller.app_metrics"):
            await caller.call(
                model="deepseek-v3",
                messages=[],
                tools=tools,
                temperature=0.5,
                max_tokens=1000,
            )

            call_kwargs = mock_client.chat.completions.create.call_args.kwargs
            assert call_kwargs["tools"] == tools
            assert call_kwargs["temperature"] == 0.5
            assert call_kwargs["max_tokens"] == 1000

    @pytest.mark.asyncio
    async def test_call_logs_retry_attempt(self):
        """Тест: при retry логируется информация о попытке."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_response = MagicMock()
        mock_response.usage = None

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(
            side_effect=[_make_rate_limit_error(), mock_response]
        )

        caller = LLMCaller(mock_client, max_retries=3, base_delay=1.0)

        with patch("asyncio.sleep", new_callable=AsyncMock):
            with patch("app.llm.deepseek.llm_caller.app_metrics"):
                with patch("app.llm.deepseek.llm_caller.logger") as mock_logger:
                    await caller.call(model="deepseek-v3", messages=[])

                    mock_logger.warning.assert_called()
                    warning_call = mock_logger.warning.call_args
                    assert warning_call.kwargs.get("attempt") == 1

    @pytest.mark.asyncio
    async def test_call_exhausted_retries_raises_and_logs(self):
        """Тест: при исчерпании retry выбрасывается исключение и логируется."""
        from app.llm.deepseek.llm_caller import LLMCaller

        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(side_effect=_make_rate_limit_error())

        caller = LLMCaller(mock_client, max_retries=3, base_delay=1.0)

        with patch("asyncio.sleep", new_callable=AsyncMock):
            with patch("app.llm.deepseek.llm_caller.app_metrics"):
                with patch("app.llm.deepseek.llm_caller.logger") as mock_logger:
                    exception_raised = None
                    try:
                        await caller.call(model="deepseek-v3", messages=[])
                    except RateLimitError as e:
                        exception_raised = e

                    assert exception_raised is not None
                    mock_logger.error.assert_called()
