"""Исполнитель LLM-запросов с retry при 429.

Отвечает за:
- Вызов chat completions API
- Автоматический retry при RateLimitError (429)
- Запись метрик
"""

import asyncio
import time

from openai import RateLimitError

from app.api import metrics as app_metrics
from app.core.logging import get_logger

logger = get_logger(__name__)


class LLMCaller:
    """Вызывает LLM API с автоматическим retry при 429."""

    def __init__(self, client, max_retries: int = 3, base_delay: float = 5.0, backoff: float = 2.0):
        """
        Инициализирует исполнитель.

        Args:
            client: OpenAI async client.
            max_retries: Максимальное количество попыток.
            base_delay: Начальная задержка в секундах.
            backoff: Множитель экспоненциальной задержки.
        """
        self._client = client
        self._max_retries = max_retries
        self._base_delay = base_delay
        self._backoff = backoff

    async def call(
        self,
        model: str,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        extra_body: dict | None = None,
    ):
        """
        Вызывает chat completions API с retry.

        Args:
            model: Название модели.
            messages: Список сообщений.
            tools: Схема tool calling.
            temperature: Температура генерации.
            max_tokens: Максимальное количество токенов.
            extra_body: Дополнительные параметры.

        Returns:
            Raw response object от OpenAI SDK.

        Raises:
            RateLimitError: После исчерпания всех попыток.
        """
        last_error = None

        for attempt in range(self._max_retries):
            try:
                start_time = time.time()

                # Логирование параметров запроса для диагностики
                logger.info(
                    "llm_request_start",
                    model=model,
                    messages_count=len(messages),
                    base_url=str(self._client.base_url)
                    if hasattr(self._client, "base_url")
                    else "N/A",
                )

                response = await self._client.chat.completions.create(
                    model=model,
                    messages=messages,
                    tools=tools,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    extra_body=extra_body or {},
                )
                duration = time.time() - start_time

                # Debug: логирование типа response для диагностики
                logger.info(
                    "llm_response_received",
                    response_type=type(response).__name__,
                    response_id=response.id if hasattr(response, "id") else "N/A",
                    is_string=isinstance(response, str),
                )

                # Защита от неожиданного типа ответа
                if isinstance(response, str):
                    logger.error(
                        "llm_response_is_string",
                        response_preview=response[:500],
                    )
                    raise TypeError(
                        f"Expected OpenAI response object, got string: {response[:200]}"
                    )

                # Запись метрик
                usage = response.usage
                if usage:
                    app_metrics.increment_llm_tokens_prompt("chunking", usage.prompt_tokens)
                    app_metrics.increment_llm_tokens_completion("chunking", usage.completion_tokens)
                    if (
                        hasattr(usage, "completion_tokens_details")
                        and usage.completion_tokens_details
                    ):
                        reasoning_tokens = (
                            getattr(usage.completion_tokens_details, "reasoning_tokens", 0) or 0
                        )
                        app_metrics.increment_llm_tokens_reasoning("chunking", reasoning_tokens)
                    if hasattr(usage, "cost") and usage.cost:
                        app_metrics.increment_llm_cost("chunking", usage.cost)

                app_metrics.increment_llm_requests("chunking")
                app_metrics.observe_llm_duration("chunking", duration)

                return response

            except RateLimitError as e:
                last_error = e
                if attempt < self._max_retries - 1:
                    delay = self._base_delay * (self._backoff**attempt)
                    logger.warning(
                        "llm_rate_limit_retry",
                        attempt=attempt + 1,
                        max_retries=self._max_retries,
                        delay=delay,
                        error=str(e),
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        "llm_rate_limit_exhausted",
                        max_retries=self._max_retries,
                        error=str(e),
                    )

        raise last_error
