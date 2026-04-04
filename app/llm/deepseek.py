"""
Провайдер для работы с DeepSeek API.

Содержит реализацию LLMProvider для DeepSeek модели.
Позволяет выполнять чат-взаимодействие, генерировать эмбеддинги
и анализировать отзывы целиком.

Classes:
    DeepSeekProvider: Реализация LLM провайдера для DeepSeek.
    get_llm_provider: Фабричная функция для получения провайдера.
"""

from __future__ import annotations

import asyncio
import asyncio
import json
import re
import time
import fcntl
from pathlib import Path

import httpx
import openai
import yaml
from openai import APIConnectionError, APIStatusError, RateLimitError

from app.api import metrics as app_metrics
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.llm.base import (
    TOOL_ANALYZE_FEEDBACKS,
    AnswerDetail,
    ChatMessage,
    ChatResult,
    ChunkResult,
    EmbeddingResult,
    FeedbackResult,
    FeedbackSummary,
    LLMProvider,
)
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMBalanceError,
    LLMConnectionError,
    LLMRateLimitError,
    LLMServerError,
)
from app.services.prompt_builder import LlmPrompt

logger = get_logger(__name__)

TARGET_EMBEDDING_DIM = 1024

DEBUG_COUNTER_FILE = Path("debug/.prompt_counter")


def _get_next_prompt_number() -> int:
    """
    Получает следующий номер для именования debug файлов.

    Использует файловую блокировку для безопасной работы в многопроцессном окружении.

    Returns:
        int: Следующий порядковый номер.
    """
    DEBUG_COUNTER_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(DEBUG_COUNTER_FILE, "a+") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            f.seek(0)
            content = f.read().strip()
            counter = int(content) + 1 if content else 1
            f.seek(0)
            f.truncate()
            f.write(str(counter))
            return counter
        finally:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)


class DeepSeekProvider(LLMProvider):
    """
    Реализация LLM провайдера для DeepSeek API.

    Обеспечивает взаимодействие с DeepSeek Chat API и Embedding API.
    Загружает промпты из конфигурационного YAML файла.

    Attributes:
        _client: Асинхронный клиент OpenAI.
        _model: Название модели для чата.
        _embedding_model: Название модели для эмбеддингов.
        _prompts: Загруженные промпты из YAML.

    Example:
        provider = DeepSeekProvider()
        result = await provider.chat([ChatMessage(role="user", content="Привет")])
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        embedding_model: str | None = None,
    ) -> None:
        """
        Инициализирует провайдер с настройками из окружения.

        Args:
            api_key: API ключ (опционально, из переменных окружения).
            base_url: Базовый URL API (опционально).
            model: Название модели (опционально).
            embedding_model: Модель эмбеддингов (опционально).
        """
        settings = get_settings()

        self._client = openai.AsyncOpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=base_url or settings.openai_base_url,
        )

        self._model = model or settings.openai_model
        self._embedding_model = embedding_model or settings.openai_embedding_model

        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                self._prompts = yaml.safe_load(f)
        else:
            self._prompts = {}

    def _handle_api_error(self, error: Exception) -> None:
        """
        Обрабатывает ошибки API и поднимает соответствующие исключения.

        Args:
            error: Перехваченная ошибка.

        Raises:
            LLMBalanceError: При HTTP 402.
            LLMRateLimitError: При HTTP 429.
            LLMAuthenticationError: При HTTP 401.
            LLMServerError: При HTTP 5xx.
            LLMConnectionError: При ошибках подключения.
        """
        if isinstance(error, APIStatusError):
            status_code = error.status_code

            if status_code == 402:
                logger.error("llm_insufficient_balance", error=str(error))
                raise LLMBalanceError(str(error)) from error

            if status_code == 429:
                logger.warning("llm_rate_limit_exceeded", error=str(error))
                raise LLMRateLimitError(str(error)) from error

            if status_code == 401:
                logger.error("llm_authentication_failed", error=str(error))
                raise LLMAuthenticationError(str(error)) from error

            if status_code and 500 <= status_code < 600:
                logger.error("llm_server_error", status_code=status_code, error=str(error))
                raise LLMServerError(str(error), status_code=status_code) from error

        if isinstance(error, (APIConnectionError, RateLimitError)):
            logger.error("llm_connection_error", error=str(error))
            raise LLMConnectionError(str(error)) from error

        logger.error("llm_unexpected_error", error=str(error))
        raise error

    async def chat(
        self,
        messages: list[ChatMessage],
        system_prompt: str | None = None,
        temperature: float = 0.7,
    ) -> ChatResult:
        """
        Отправляет сообщения в DeepSeek и получает ответ.

        Args:
            messages: Список сообщений.
            system_prompt: Системный промпт.
            temperature: Температура генерации.

        Returns:
            ChatResult: Ответ от модели.

        Raises:
            LLMBalanceError: При недостаточном балансе.
            LLMRateLimitError: При превышении лимита запросов.
            LLMAuthenticationError: При ошибке аутентификации.
            LLMServerError: При ошибке сервера.
            LLMConnectionError: При ошибке подключения.
        """
        try:
            start_time = time.time()

            if system_prompt:
                messages = [ChatMessage(role="system", content=system_prompt), *messages]

            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=temperature,
            )

            duration = time.time() - start_time

            app_metrics.increment_llm_requests("chat")
            app_metrics.observe_llm_duration("chat", duration)

            return ChatResult(
                content=response.choices[0].message.content or "",
                model=response.model,
                usage={
                    "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                    "total_tokens": response.usage.total_tokens if response.usage else 0,
                },
            )
        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)

    async def embed(self, text: str) -> EmbeddingResult:
        """
        Генерирует эмбеддинг для одного текста.

        Использует параметр dimensions для получения эмбеддинга нужной размерности.
        Qwen3-Embedding-8B возвращает уже нормализованный вектор при указании dimensions.

        Args:
            text: Текст для векторизации.

        Returns:
            EmbeddingResult: Векторное представление.

        Raises:
            LLMBalanceError: При недостаточном балансе.
            LLMRateLimitError: При превышении лимита запросов.
            LLMAuthenticationError: При ошибке аутентификации.
            LLMServerError: При ошибке сервера.
            LLMConnectionError: При ошибке подключения.
        """
        try:
            start_time = time.time()

            raw_response = None
            for attempt in range(3):
                try:
                    raw_response = await self._client.embeddings.create(
                        model=self._embedding_model,
                        input=text,
                        dimensions=TARGET_EMBEDDING_DIM,
                    )
                    break
                except RateLimitError as e:
                    if attempt == 2:
                        raise
                    delay = 5 * (2**attempt)
                    logger.warning(
                        "rate_limit_retry_embed", attempt=attempt, delay=delay, error=str(e)
                    )
                    await asyncio.sleep(delay)

            if raw_response is None:
                raise RuntimeError("Embedding response is None after retries")

            response = raw_response

            if isinstance(response, str):
                data = json.loads(response)
                embedding = data["data"][0]["embedding"]
            else:
                embedding = response.data[0].embedding

            duration = time.time() - start_time

            app_metrics.increment_llm_requests("embedding")
            app_metrics.observe_llm_duration("embedding", duration)

            return EmbeddingResult(
                embedding=embedding,
                model=self._embedding_model,
            )
        except AttributeError as e:
            if "str" in str(e) and "data" in str(e):
                logger.warning("llm_embed_string_response", error=str(e))
                start_time = time.time()
                # Используем base_url из клиента, а не захардкоженный URL
                base_url = str(self._client.base_url).rstrip("/")
                async with httpx.AsyncClient() as client:
                    resp = await client.post(
                        f"{base_url}/embeddings",
                        headers={
                            "Authorization": f"Bearer {self._client.api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self._embedding_model,
                            "input": text,
                            "dimensions": TARGET_EMBEDDING_DIM,
                        },
                    )
                    data = resp.json()
                    embedding = data["data"][0]["embedding"]

                    duration = time.time() - start_time
                    app_metrics.increment_llm_requests("embedding")
                    app_metrics.observe_llm_duration("embedding", duration)
                    return EmbeddingResult(
                        embedding=embedding,
                        model=self._embedding_model,
                    )
            raise
        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        """
        Генерирует эмбеддинги для списка текстов.

        Использует параметр dimensions для получения эмбеддингов нужной размерности.
        Qwen3-Embedding-8B возвращает уже нормализованный вектор при указании dimensions.

        Args:
            texts: Список текстов для векторизации.

        Returns:
            list[EmbeddingResult]: Список векторных представлений.

        Raises:
            LLMBalanceError: При недостаточном балансе.
            LLMRateLimitError: При превышении лимита запросов.
            LLMAuthenticationError: При ошибке аутентификации.
            LLMServerError: При ошибке сервера.
            LLMConnectionError: При ошибке подключения.
        """
        if not texts:
            return []

        try:
            start_time = time.time()

            raw_response = None
            for attempt in range(3):
                try:
                    raw_response = await self._client.embeddings.create(
                        model=self._embedding_model,
                        input=texts,
                        dimensions=TARGET_EMBEDDING_DIM,
                    )
                    break
                except RateLimitError as e:
                    if attempt == 2:
                        raise
                    delay = 5 * (2**attempt)
                    logger.warning(
                        "rate_limit_retry_embed_batch", attempt=attempt, delay=delay, error=str(e)
                    )
                    await asyncio.sleep(delay)

            if raw_response is None:
                raise RuntimeError("Embedding batch response is None after retries")

            response = raw_response

            if isinstance(response, str):
                data = json.loads(response)
                items = data["data"]
            else:
                items = response.data

            duration = time.time() - start_time

            app_metrics.increment_llm_requests("embedding_batch")
            app_metrics.observe_llm_duration("embedding_batch", duration)

            results = []
            for item in items:
                if hasattr(item, "embedding"):
                    embedding_value = item.embedding
                else:
                    embedding_value = item["embedding"]

                results.append(
                    EmbeddingResult(
                        embedding=embedding_value,
                        model=self._embedding_model,
                    )
                )

            return results
        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)
        except AttributeError as e:
            if "str" in str(e) and "data" in str(e):
                logger.warning("llm_embed_string_response", error=str(e))
                start_time = time.time()
                # Используем base_url из клиента, а не захардкоженный URL
                base_url = str(self._client.base_url).rstrip("/")
                async with httpx.AsyncClient() as client:
                    resp = await client.post(
                        f"{base_url}/embeddings",
                        headers={
                            "Authorization": f"Bearer {self._client.api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self._embedding_model,
                            "input": texts,
                            "dimensions": TARGET_EMBEDDING_DIM,
                        },
                    )
                    data = resp.json()
                    items = data["data"]

                    duration = time.time() - start_time
                    app_metrics.increment_llm_requests("embedding_batch")
                    app_metrics.observe_llm_duration("embedding_batch", duration)

                    results = []
                    for item in items:
                        embedding_value = item["embedding"]
                        results.append(
                            EmbeddingResult(
                                embedding=embedding_value,
                                model=self._embedding_model,
                            )
                        )

                    return results
            raise

    async def _chat_with_reasoning(
        self,
        messages: list[ChatMessage],
        model: str,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        return_raw_response: bool = False,
    ) -> dict:
        """
        Отправляет сообщения в модель с reasoning (R1) и получает результат.

        Args:
            messages: Список сообщений.
            model: Название модели для использования.
            system_prompt: Системный промпт.
            temperature: Температура генерации.
            return_raw_response: Если True, возвращает сырой ответ API.

        Returns:
            dict: Словарь с данными из function call, либо сырой ответ если
                  return_raw_response=True.
        """
        try:
            app_settings = get_app_settings()
            reasoning_effort = app_settings.stage1_reasoning_effort

            if system_prompt:
                messages = [ChatMessage(role="system", content=system_prompt), *messages]

            messages_dict = [{"role": m.role, "content": m.content} for m in messages]

            response = await self._client.chat.completions.create(
                model=model,
                messages=messages_dict,
                tools=[TOOL_ANALYZE_FEEDBACKS],
                temperature=temperature,
                extra_body={
                    "reasoning": {
                        "effort": reasoning_effort,
                        "exclude": True,
                    }
                },
            )

            if return_raw_response:
                return response

            message = response.choices[0].message

            if message.tool_calls:
                tool_call = message.tool_calls[0]
                if hasattr(tool_call, "function"):
                    return json.loads(tool_call.function.arguments)
                return {}

            logger.warning("no_tool_call_response", content=message.content)
            return {}

        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)

    async def _save_debug_full_and_stats(
        self,
        settings,
        raw_response,
        feedbacks: list[dict],
        feedbacks_results: list[dict],
        duration: float,
        parsed_result: dict | None,
        prompt_num: int,
        timestamp: int,
        stage: str | None = None,
    ) -> None:
        """
        Сохраняет полный ответ LLM и статистику в debug файлы и БД (per batch).

        Args:
            settings: Настройки приложения.
            raw_response: Полный ответ от LLM API.
            feedbacks: Исходные данные отзывов.
            feedbacks_results: Результаты парсинга от LLM.
            duration: Время выполнения запроса в секундах.
            parsed_result: Распарсенный JSON из tool_call.
            prompt_num: Номер промпта для имени файла.
            timestamp: Временная метка.
        """
        # Always get stats from LLM response (not dependent on debug mode)
        usage = raw_response.usage
        reasoning_tokens: int | None = None
        if (
            usage
            and hasattr(usage, "completion_tokens_details")
            and usage.completion_tokens_details
        ):
            reasoning_tokens = getattr(usage.completion_tokens_details, "reasoning_tokens", None)

        # Cost from LLM provider (e.g., OpenRouter returns cost in response)
        cost: float | None = None
        if usage and hasattr(usage, "cost") and usage.cost:
            cost = usage.cost

        if not settings.llm_debug:
            await self._save_stats_to_db(
                feedbacks=feedbacks,
                feedbacks_results=feedbacks_results,
                raw_response=raw_response,
                duration=duration,
                reasoning_tokens=reasoning_tokens,
                cost=cost,
                stage=stage,
            )
            return

        debug_dir = Path(settings.llm_debug_dir)
        debug_dir.mkdir(parents=True, exist_ok=True)

        provider = None
        if usage:
            if hasattr(usage, "cost") and usage.cost:
                cost = usage.cost
            if hasattr(usage, "provider") and usage.provider:
                provider = str(usage.provider)

        full_file = debug_dir / f"full_{prompt_num}_{timestamp}.json"
        full_data = {
            "id": raw_response.id,
            "model": raw_response.model,
            "choices": [
                {
                    "index": c.index,
                    "message": {
                        "role": c.message.role,
                        "content": c.message.content,
                        "reasoning": getattr(c.message, "reasoning", "") or "",
                        "tool_calls": (
                            [
                                {
                                    "id": tc.id,
                                    "type": tc.type,
                                    "function": {
                                        "name": tc.function.name,
                                        "arguments": tc.function.arguments,
                                    },
                                }
                                for tc in c.message.tool_calls
                            ]
                            if hasattr(c.message, "tool_calls") and c.message.tool_calls
                            else []
                        ),
                    },
                    "finish_reason": c.finish_reason,
                }
                for c in raw_response.choices
            ],
        }
        if usage:
            full_data["usage"] = {
                "completion_tokens": usage.completion_tokens,
                "prompt_tokens": usage.prompt_tokens,
                "total_tokens": usage.total_tokens,
                "provider": provider,
            }
        full_data["parsed_json"] = parsed_result
        full_file.write_text(json.dumps(full_data, ensure_ascii=False, indent=2))
        logger.info("llm_debug_full_saved", path=str(full_file))

        if feedbacks_results:
            stats_file = debug_dir / f"stats_{prompt_num}_{timestamp}.json"
            stats_data = {
                "timestamp": timestamp,
                "feedback_ids": [
                    str(int(fb.get("feedback_id", 0)))
                    for fb in feedbacks_results
                    if fb.get("feedback_id")
                ],
                "batch_count": len(feedbacks_results),
                "model": raw_response.model,
                "provider": provider,
                "duration_ms": duration * 1000,
                "usage": {
                    "prompt_tokens": usage.prompt_tokens if usage else None,
                    "completion_tokens": usage.completion_tokens if usage else None,
                    "reasoning_tokens": reasoning_tokens,
                    "total_tokens": usage.total_tokens if usage else None,
                },
                "cost": cost,
            }
            stats_file.write_text(json.dumps(stats_data, ensure_ascii=False, indent=2))
            logger.info("llm_debug_stats_saved", path=str(stats_file))

        await self._save_stats_to_db(
            feedbacks=feedbacks,
            feedbacks_results=feedbacks_results,
            raw_response=raw_response,
            duration=duration,
            reasoning_tokens=reasoning_tokens,
            cost=cost,
            stage=stage,
        )

    async def _save_stats_to_db(
        self,
        feedbacks: list[dict],
        feedbacks_results: list[dict],
        raw_response,
        duration: float,
        reasoning_tokens: int | None,
        cost: float | None,
        stage: str | None = None,
    ) -> None:
        """
        Сохраняет статистику в таблицу БД feedback_chunking_stats (per batch).

        Args:
            feedbacks: Исходные данные отзывов.
            feedbacks_results: Результаты парсинга от LLM.
            raw_response: Полный ответ от LLM API.
            duration: Время выполнения запроса в секундах.
            reasoning_tokens: Количество токенов в reasoning.
            cost: Стоимость запроса.
        """
        try:
            from app.db.database import create_session_maker_for_worker
            from app.db.repositories import FeedbackChunkingStatsRepository

            session_maker = create_session_maker_for_worker()

            async def _save():
                async with session_maker() as session:
                    stats_repo = FeedbackChunkingStatsRepository(session)
                    usage = raw_response.usage

                    feedback_ids = [
                        int(fb.get("feedback_id", fb.get("id")))
                        for fb in feedbacks_results
                        if fb.get("feedback_id")
                    ]

                    provider = None
                    if usage and hasattr(usage, "provider") and usage.provider:
                        provider = str(usage.provider)

                    await stats_repo.create(
                        feedback_ids=feedback_ids,
                        llm_request_id=raw_response.id,
                        model=raw_response.model,
                        provider=provider,
                        duration_ms=duration * 1000,
                        prompt_tokens=usage.prompt_tokens if usage else None,
                        completion_tokens=usage.completion_tokens if usage else None,
                        reasoning_tokens=reasoning_tokens,
                        total_tokens=usage.total_tokens if usage else None,
                        cost=cost,
                        stage=stage,
                    )

                    await session.commit()

            await _save()

        except Exception as e:
            logger.error(
                "failed_to_save_chunking_stats_to_db",
                error=str(e),
            )

    async def _maybe_save_chunking_stats(
        self,
        feedback_ids: list,
        stage: str | None,
        feedback_count: int,
        duration: float,
        raw_response,
        parse_error: bool | None,
    ) -> None:
        """
        Сохраняет статистику чанкинга в БД (упрощенная версия).

        Используется когда нет доступа к полным данным feedbacks_results.

        Args:
            feedback_ids: IDs обработанных отзывов.
            stage: Этап обработки.
            feedback_count: Количество отзывов.
            duration: Время выполнения в секундах.
            raw_response: Ответ от LLM API.
            parse_error: Была ли ошибка парсинга.
        """
        try:
            from app.db.database import create_session_maker_for_worker
            from app.db.repositories import FeedbackChunkingStatsRepository

            session_maker = create_session_maker_for_worker()

            async def _save():
                async with session_maker() as session:
                    stats_repo = FeedbackChunkingStatsRepository(session)
                    usage = raw_response.usage if raw_response else None

                    provider = None
                    if usage and hasattr(usage, "provider") and usage.provider:
                        provider = str(usage.provider)

                    await stats_repo.create(
                        feedback_ids=[int(fid) for fid in feedback_ids if fid],
                        llm_request_id=raw_response.id if raw_response else None,
                        model=raw_response.model if raw_response else None,
                        provider=provider,
                        duration_ms=duration * 1000,
                        prompt_tokens=usage.prompt_tokens if usage else None,
                        completion_tokens=usage.completion_tokens if usage else None,
                        reasoning_tokens=None,
                        total_tokens=usage.total_tokens if usage else None,
                        cost=getattr(usage, "cost", None) if usage else None,
                        stage=stage,
                    )

                    await session.commit()

            await _save()

        except Exception as e:
            logger.error(
                "failed_to_save_chunking_stats_maybe",
                error=str(e),
            )

    async def analyze_feedbacks(
        self,
        feedbacks: list[dict],
        system_prompt: str,
        user_template: str,
        stage: str | None = None,
        tool_schema: dict | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        max_completion_tokens: int | None = None,
        reasoning_effort: str = "high",
        reasoning_exclude: bool = False,
    ) -> list[FeedbackResult]:
        """
        Анализирует массив отзывов за один LLM вызов.

        Args:
            feedbacks: Список словарей с данными отзывов.
            system_prompt: Системный промпт с инструкциями.
            user_template: Шаблон пользовательского промпта.
            stage: Этап обработки (stage1, stage2) для debug файлов и статистики.
            tool_schema: Кастомная схема для function calling.
            model: Модель для использования (по умолчанию из конфига).
            temperature: Температура генерации.
            max_tokens: Максимальное количество токенов.
            max_completion_tokens: Лимит на completion токены.
            reasoning_effort: Уровень reasoning (low/medium/high).
            reasoning_exclude: Исключить reasoning из ответа.

        Returns:
            list[FeedbackResult]: Список результатов анализа отзывов.
        """
        from app.core.config import get_settings

        settings = get_settings()
        app_settings = get_app_settings()

        # Use stage-specific or fallback to legacy settings
        if stage == "stage1":
            chunking_model = model or app_settings.stage1_model
            chunking_temperature = temperature or app_settings.stage1_temperature
            stage_max_tokens = max_tokens or app_settings.stage1_max_tokens
            stage_max_completion_tokens = (
                max_completion_tokens or app_settings.stage1_max_completion_tokens
            )
            stage_reasoning_effort = reasoning_effort or app_settings.stage1_reasoning_effort
        elif stage == "stage2":
            chunking_model = model or app_settings.stage2_model
            chunking_temperature = temperature or app_settings.stage2_temperature
            stage_max_tokens = max_tokens or app_settings.stage2_max_tokens
            stage_max_completion_tokens = (
                max_completion_tokens or app_settings.stage2_max_completion_tokens
            )
            stage_reasoning_effort = reasoning_effort or app_settings.stage2_reasoning_effort
        else:
            # Fallback to stage1 settings for batch processing
            chunking_model = model or app_settings.stage1_model
            chunking_temperature = temperature or app_settings.stage1_temperature
            stage_max_tokens = max_tokens or app_settings.stage1_max_tokens
            stage_max_completion_tokens = (
                max_completion_tokens or app_settings.stage1_max_completion_tokens
            )
            stage_reasoning_effort = reasoning_effort or app_settings.stage1_reasoning_effort

        # Determine tool schema
        effective_tool_schema = tool_schema
        if effective_tool_schema is None:
            # Default to the old schema for backward compatibility
            effective_tool_schema = TOOL_ANALYZE_FEEDBACKS

        feedback_ids = [str(fb.get("feedback_id", fb.get("id"))) for fb in feedbacks]
        prompt_num = _get_next_prompt_number()
        timestamp = int(time.time() * 1000)

        feedbacks_json = []
        for fb in feedbacks:
            fb_data = {
                "id": fb.get("feedback_id", fb.get("id")),
                "year": fb["year"],
                "answers": {
                    "vibe": fb["answers"].get("vibe", ""),
                    "praise": fb["answers"].get("praise", ""),
                    "problem": fb["answers"].get("problem", ""),
                    "solution": fb["answers"].get("solution", ""),
                    "proposal": fb["answers"].get("proposal", ""),
                },
            }
            # Include answers_basics from stage1 for stage2
            if "answers_basics" in fb:
                fb_data["answers_basics"] = fb["answers_basics"]
            feedbacks_json.append(fb_data)

        feedbacks_block = json.dumps(feedbacks_json, ensure_ascii=False, indent=2)
        user_content = user_template.format(feedbacks=feedbacks_block)

        messages = [{"role": "user", "content": user_content}]
        if system_prompt:
            messages.insert(0, {"role": "system", "content": system_prompt})

        try:
            start_time = time.time()
            extra_body = {
                "reasoning": {
                    "effort": stage_reasoning_effort,
                    "exclude": reasoning_exclude,
                }
            }
            if stage_max_completion_tokens:
                extra_body["max_completion_tokens"] = stage_max_completion_tokens

            if settings.llm_debug:
                debug_dir = Path(settings.llm_debug_dir)
                if stage:
                    debug_dir = debug_dir / stage
                debug_dir.mkdir(parents=True, exist_ok=True)
                request_body = {
                    "model": chunking_model,
                    "messages": messages,
                    "tools": [effective_tool_schema],
                    "temperature": chunking_temperature,
                    "max_tokens": stage_max_tokens,
                    "extra_body": extra_body,
                }
                prompt_file = debug_dir / f"prompt_{prompt_num}_{timestamp}.json"
                prompt_file.write_text(json.dumps(request_body, ensure_ascii=False, indent=2))

                summary_file = debug_dir / f"summary_{prompt_num}_{timestamp}.txt"
                summary_lines = [
                    f"Prompt #{prompt_num}",
                    f"Stage: {stage or 'unknown'}",
                    f"Model: {chunking_model}",
                    f"Timestamp: {timestamp}",
                    f"Feedbacks count: {len(feedback_ids)}",
                    f"Feedback IDs: {', '.join(feedback_ids)}",
                ]
                summary_file.write_text("\n".join(summary_lines))
                logger.info("llm_debug_request_saved", path=str(prompt_file), stage=stage)

            raw_response = None
            max_retries_429 = 3
            base_delay = 5

            for attempt in range(max_retries_429):
                try:
                    raw_response = await self._client.chat.completions.create(
                        model=chunking_model,
                        messages=messages,
                        tools=[effective_tool_schema],
                        temperature=chunking_temperature,
                        max_tokens=stage_max_tokens,
                        extra_body=extra_body,
                    )
                    break
                except RateLimitError as e:
                    if attempt == max_retries_429 - 1:
                        logger.error(
                            "rate_limit_exceeded",
                            attempt=attempt,
                            max_retries=max_retries_429,
                            error=str(e),
                        )
                        raise
                    delay = base_delay * (2**attempt)
                    logger.warning(
                        "rate_limit_retry",
                        attempt=attempt,
                        delay=delay,
                        error=str(e),
                    )
                    await asyncio.sleep(delay)

            if raw_response is None:
                raise RuntimeError("LLM response is None after retries")

            duration = time.time() - start_time

            if settings.llm_debug:
                debug_dir = Path(settings.llm_debug_dir)
                if stage:
                    debug_dir = debug_dir / stage
                debug_dir.mkdir(parents=True, exist_ok=True)
                response_file = debug_dir / f"response_{prompt_num}_{timestamp}.json"
                response_dict = {
                    "id": raw_response.id,
                    "model": raw_response.model,
                    "choices": [
                        {
                            "index": c.index,
                            "message": {
                                "role": c.message.role,
                                "content": c.message.content,
                                "tool_calls": (
                                    [
                                        {
                                            "id": tc.id,
                                            "type": tc.type,
                                            "function": {
                                                "name": tc.function.name,
                                                "arguments": tc.function.arguments,
                                            },
                                        }
                                        for tc in c.message.tool_calls
                                    ]
                                    if hasattr(c.message, "tool_calls") and c.message.tool_calls
                                    else []
                                ),
                            },
                            "finish_reason": c.finish_reason,
                        }
                        for c in raw_response.choices
                    ],
                }
                if raw_response.usage:
                    response_dict["usage"] = {
                        "completion_tokens": raw_response.usage.completion_tokens,
                        "prompt_tokens": raw_response.usage.prompt_tokens,
                        "total_tokens": raw_response.usage.total_tokens,
                    }
                response_file.write_text(json.dumps(response_dict, ensure_ascii=False, indent=2))
                logger.info("llm_debug_response_saved", path=str(response_file), stage=stage)

            message = raw_response.choices[0].message

            # Save reasoning (when exclude=false, reasoning is in message.reasoning field)
            if settings.llm_debug:
                debug_dir = Path(settings.llm_debug_dir)
                if stage:
                    debug_dir = debug_dir / stage
                debug_dir.mkdir(parents=True, exist_ok=True)
                reasoning_file = debug_dir / f"reasoning_{prompt_num}_{timestamp}.json"
                reasoning_file.write_text(
                    json.dumps(
                        {
                            "feedback_ids": feedback_ids,
                            "reasoning": getattr(message, "reasoning", "") or "",
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                logger.info("llm_debug_reasoning_saved", path=str(reasoning_file), stage=stage)

            parsed_result = None

            if message.tool_calls:
                tool_call = message.tool_calls[0]
                try:
                    arguments = tool_call.function.arguments
                    if arguments:
                        parsed_result = json.loads(arguments)
                    logger.info("parsed_json_from_tool_call")
                except json.JSONDecodeError as e:
                    # Try to extract valid JSON by finding the last valid closing brace
                    if arguments:
                        try:
                            # Find the last '}' and try to parse up to there
                            last_brace = arguments.rfind("}")
                            if last_brace > 0:
                                truncated = arguments[: last_brace + 1]
                                parsed_result = json.loads(truncated)
                                logger.info("parsed_json_from_truncated", original_error=str(e))
                        except json.JSONDecodeError:
                            pass
                    logger.error(
                        "feedback_parsing_failed",
                        source="tool_call",
                        error=str(e),
                        raw_arguments=arguments[:500] if arguments else None,
                    )
                except (AttributeError, TypeError) as e:
                    logger.error(
                        "feedback_parsing_failed",
                        source="tool_call",
                        error=str(e),
                    )
            else:
                logger.warning(
                    "no_tool_call_attempting_fallback",
                    content_preview=(message.content or "")[:200],
                )

                fallback_source = None
                fallback_text = None

                if message.content:
                    content = message.content
                    json_match = re.search(r"\[.*\]|\{.*\}", content, re.DOTALL)
                    if json_match:
                        fallback_text = json_match.group()
                        fallback_source = "content"

                if not parsed_result and hasattr(message, "reasoning") and message.reasoning:
                    reasoning_text = message.reasoning
                    json_match = re.search(
                        r"analyze_feedbacks\s*\(\s*(\{[\s\S]*?\})\s*\)"
                        r"|"
                        r'"feedbacks"\s*:\s*\[([\s\S]*?)\]',
                        reasoning_text,
                    )
                    if not json_match:
                        json_match = re.search(
                            r'\{[^{}]*(?:"feedbacks"[\s\S]*?)\}',
                            reasoning_text,
                        )
                    if json_match:
                        fallback_text = json_match.group()
                        fallback_source = "reasoning"

                if fallback_text:
                    try:
                        parsed_result = json.loads(fallback_text)
                        logger.info(
                            "parsed_json_from_fallback",
                            source=fallback_source,
                            text_preview=fallback_text[:200],
                        )
                    except json.JSONDecodeError as e:
                        logger.error(
                            "feedback_parsing_fallback_failed",
                            source=fallback_source,
                            error=str(e),
                            text_preview=fallback_text[:500],
                        )

                if parsed_result is None:
                    logger.error(
                        "feedback_parsing_no_json_found",
                        content_preview=(message.content or "")[:500],
                        reasoning_preview=(getattr(message, "reasoning", "") or "")[:500],
                    )

            usage = raw_response.usage
            if usage:
                app_metrics.increment_llm_tokens_prompt(stage or "chunking", usage.prompt_tokens)
                app_metrics.increment_llm_tokens_completion(
                    stage or "chunking", usage.completion_tokens
                )
                if hasattr(usage, "completion_tokens_details") and usage.completion_tokens_details:
                    reasoning_tokens = (
                        getattr(usage.completion_tokens_details, "reasoning_tokens", 0) or 0
                    )
                    app_metrics.increment_llm_tokens_reasoning(
                        stage or "chunking", reasoning_tokens
                    )
                if hasattr(usage, "cost") and usage.cost:
                    app_metrics.increment_llm_cost(stage or "chunking", usage.cost)

            app_metrics.increment_llm_requests(stage or "chunking")
            app_metrics.observe_llm_duration(stage or "chunking", duration)

            feedbacks_results = []
            results = []

            if parsed_result:
                feedbacks_results = parsed_result.get("feedbacks", [])
                if not isinstance(feedbacks_results, list):
                    logger.error(
                        "feedbacks_not_array",
                        feedbacks_type=type(feedbacks_results).__name__,
                        feedbacks_preview=str(feedbacks_results)[:500]
                        if feedbacks_results
                        else None,
                    )
                    feedbacks_results = []
                else:
                    for fb_result in feedbacks_results:
                        feedback_id = fb_result.get("feedback_id")
                        if feedback_id is None:
                            continue

                        chunks_data = fb_result.get("chunks", [])
                        chunks = [
                            ChunkResult(
                                chunk_id=chunk.get("chunk_id", ""),
                                text=chunk.get("text", ""),
                                sentiment=float(chunk.get("sentiment", 0)),
                                topics=chunk.get("topics", [])[:3],
                                chunk_type=chunk.get("chunk_type", "общее"),
                                related_chunk_ids=chunk.get("related_chunk_ids", []),
                                confidence=float(chunk.get("confidence", 1.0)),
                            )
                            for chunk in chunks_data
                        ]

                        answers_details_raw = fb_result.get("answers_details", {})
                        answers_details = {}
                        for qt, detail in answers_details_raw.items():
                            headline = detail.get("headline")
                            # Handle nullable headline for non-detailed answers
                            if headline is None:
                                headline = None
                            answers_details[qt] = AnswerDetail(
                                chunk_type=qt,
                                headline=headline,
                                sentiment=float(detail.get("sentiment", 0)),
                                is_detailed=bool(detail.get("is_detailed", True)),
                                detailed_topics=detail.get("detailed_topics", []),
                            )

                        summary_raw = fb_result.get("feedback_summary", {})
                        feedback_summary = FeedbackSummary(
                            overall_sentiment=float(summary_raw.get("overall_sentiment", 0)),
                            headline=summary_raw.get("headline", ""),
                            is_detailed=bool(summary_raw.get("is_detailed", True)),
                            main_topics=summary_raw.get("main_topics", [])[:2],
                            writing_style=summary_raw.get("writing_style"),
                            detailed_topics_overall=summary_raw.get("detailed_topics_overall", []),
                        )

                        # Extract answers_basics from input (passed from stage1 for stage2)
                        answers_basics_input = fb.get("answers_basics", {})

                        results.append(
                            FeedbackResult(
                                feedback_id=int(feedback_id),
                                chunks=chunks,
                                answers_basics=answers_basics_input,
                                answers_details=answers_details,
                                feedback_summary=feedback_summary,
                            )
                        )

            await self._save_debug_full_and_stats(
                settings=settings,
                raw_response=raw_response,
                feedbacks=feedbacks,
                feedbacks_results=feedbacks_results,
                duration=duration,
                parsed_result=parsed_result,
                prompt_num=prompt_num,
                timestamp=timestamp,
                stage=stage,
            )

            return results

        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)
        except (KeyError, TypeError, ValueError) as e:
            logger.error("feedback_processing_failed", error=str(e))
            return []

    async def execute_prompt(
        self,
        prompt: LlmPrompt,
        stage: str = "stage1",
        model: str | None = None,
        temperature: float | None = None,
    ) -> list[FeedbackResult]:
        """
        Выполняет предварительно построенный промпт с LLM.

        Разделяет выполнение от построения промптов для поддержки:
        - Динамического батчинга
        - Ручных LLM workflows

        Args:
            prompt: Предварительно построенный промпт (LlmPrompt).
            stage: Этап обработки (stage1, stage2).
            model: Модель для использования (по умолчанию из конфига).
            temperature: Температура генерации.

        Returns:
            list[FeedbackResult]: Результаты анализа отзывов.
        """
        if not isinstance(prompt, LlmPrompt):
            raise TypeError("prompt must be an LlmPrompt instance")

        messages = [ChatMessage(role=m["role"], content=m["content"]) for m in prompt.messages]
        tool_schema = prompt.tool_schema
        feedback_ids = prompt.metadata.get("feedback_ids", [])
        metadata = prompt.metadata

        return await self._execute_llm_call(
            messages=messages,
            tool_schema=tool_schema,
            feedback_ids=feedback_ids,
            stage=stage,
            model=model,
            temperature=temperature,
            metadata=metadata,
        )

    async def _execute_llm_call(
        self,
        messages: list[ChatMessage],
        tool_schema: dict | None,
        feedback_ids: list,
        stage: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        max_completion_tokens: int | None = None,
        reasoning_effort: str = "high",
        reasoning_exclude: bool = False,
        metadata: dict | None = None,
    ) -> list[FeedbackResult]:
        """
        Внутренний метод для выполнения LLM вызова.

        Args:
            messages: Список сообщений.
            tool_schema: Схема tool для function calling.
            feedback_ids: IDs отзывов для отладки.
            stage: Этап обработки.
            model: Модель.
            temperature: Температура.
            max_tokens: Максимальное количество токенов.
            max_completion_tokens: Лимит на completion токены.
            reasoning_effort: Уровень reasoning.
            reasoning_exclude: Исключить reasoning из ответа.
            metadata: Дополнительные метаданные.

        Returns:
            list[FeedbackResult]: Результаты анализа.
        """
        settings = get_settings()
        app_settings = get_app_settings()

        if stage == "stage1":
            chunking_model = model or app_settings.stage1_model
            chunking_temperature = temperature or app_settings.stage1_temperature
            stage_max_tokens = max_tokens or app_settings.stage1_max_tokens
            stage_max_completion_tokens = (
                max_completion_tokens or app_settings.stage1_max_completion_tokens
            )
            stage_reasoning_effort = reasoning_effort or app_settings.stage1_reasoning_effort
        elif stage == "stage2":
            chunking_model = model or app_settings.stage2_model
            chunking_temperature = temperature or app_settings.stage2_temperature
            stage_max_tokens = max_tokens or app_settings.stage2_max_tokens
            stage_max_completion_tokens = (
                max_completion_tokens or app_settings.stage2_max_completion_tokens
            )
            stage_reasoning_effort = reasoning_effort or app_settings.stage2_reasoning_effort
        else:
            chunking_model = model or app_settings.stage1_model
            chunking_temperature = temperature or app_settings.stage1_temperature
            stage_max_tokens = max_tokens or app_settings.stage1_max_tokens
            stage_max_completion_tokens = (
                max_completion_tokens or app_settings.stage1_max_completion_tokens
            )
            stage_reasoning_effort = reasoning_effort or app_settings.stage1_reasoning_effort

        effective_tool_schema = tool_schema or TOOL_ANALYZE_FEEDBACKS

        prompt_num = _get_next_prompt_number()
        timestamp = int(time.time() * 1000)

        try:
            start_time = time.time()
            extra_body = {
                "reasoning": {
                    "effort": stage_reasoning_effort,
                    "exclude": reasoning_exclude,
                }
            }
            if stage_max_completion_tokens:
                extra_body["max_completion_tokens"] = stage_max_completion_tokens

            if settings.llm_debug:
                debug_dir = Path(settings.llm_debug_dir)
                if stage:
                    debug_dir = debug_dir / stage
                debug_dir.mkdir(parents=True, exist_ok=True)
                request_body = {
                    "model": chunking_model,
                    "messages": [{"role": m.role, "content": m.content} for m in messages],
                    "tools": [effective_tool_schema],
                    "temperature": chunking_temperature,
                    "max_tokens": stage_max_tokens,
                    "extra_body": extra_body,
                }
                prompt_file = debug_dir / f"prompt_{prompt_num}_{timestamp}.json"
                prompt_file.write_text(json.dumps(request_body, ensure_ascii=False, indent=2))

                summary_file = debug_dir / f"summary_{prompt_num}_{timestamp}.txt"
                summary_lines = [
                    f"Prompt #{prompt_num}",
                    f"Stage: {stage or 'unknown'}",
                    f"Model: {chunking_model}",
                    f"Timestamp: {timestamp}",
                    f"Feedbacks count: {len(feedback_ids) if feedback_ids else metadata.get('feedback_count', 0)}",
                    f"Feedback IDs: {', '.join(str(fid) for fid in feedback_ids) if feedback_ids else 'N/A'}",
                ]
                summary_file.write_text("\n".join(summary_lines))
                logger.info("llm_debug_request_saved", path=str(prompt_file), stage=stage)

            raw_response = await self._client.chat.completions.create(
                model=chunking_model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                tools=[effective_tool_schema],
                temperature=chunking_temperature,
                max_tokens=stage_max_tokens,
                extra_body=extra_body,
            )
            duration = time.time() - start_time

            if settings.llm_debug:
                debug_dir = Path(settings.llm_debug_dir)
                if stage:
                    debug_dir = debug_dir / stage
                debug_dir.mkdir(parents=True, exist_ok=True)
                response_file = debug_dir / f"response_{prompt_num}_{timestamp}.json"
                response_dict = {
                    "id": raw_response.id,
                    "model": raw_response.model,
                    "choices": [
                        {
                            "index": c.index,
                            "message": {
                                "role": c.message.role,
                                "content": c.message.content,
                                "tool_calls": (
                                    [
                                        {
                                            "id": tc.id,
                                            "type": tc.type,
                                            "function": {
                                                "name": tc.function.name,
                                                "arguments": tc.function.arguments,
                                            },
                                        }
                                        for tc in c.message.tool_calls
                                    ]
                                    if hasattr(c.message, "tool_calls") and c.message.tool_calls
                                    else []
                                ),
                            },
                            "finish_reason": c.finish_reason,
                        }
                        for c in raw_response.choices
                    ],
                }
                if raw_response.usage:
                    response_dict["usage"] = {
                        "completion_tokens": raw_response.usage.completion_tokens,
                        "prompt_tokens": raw_response.usage.prompt_tokens,
                        "total_tokens": raw_response.usage.total_tokens,
                    }
                response_file.write_text(json.dumps(response_dict, ensure_ascii=False, indent=2))
                logger.info("llm_debug_response_saved", path=str(response_file), stage=stage)

            message = raw_response.choices[0].message

            if settings.llm_debug:
                debug_dir = Path(settings.llm_debug_dir)
                if stage:
                    debug_dir = debug_dir / stage
                debug_dir.mkdir(parents=True, exist_ok=True)
                reasoning_file = debug_dir / f"reasoning_{prompt_num}_{timestamp}.json"
                reasoning_file.write_text(
                    json.dumps(
                        {
                            "feedback_ids": feedback_ids,
                            "reasoning": getattr(message, "reasoning", "") or "",
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                logger.info("llm_debug_reasoning_saved", path=str(reasoning_file), stage=stage)

            parsed_result = None
            parse_error = None

            if message.tool_calls:
                tool_call = message.tool_calls[0]
                try:
                    args_str = tool_call.function.arguments
                    parsed_result = json.loads(args_str)
                except json.JSONDecodeError as e:
                    parse_error = f"tool_call args parse failed: {e}"
                    logger.error(
                        "feedback_parsing_failed",
                        error=str(e),
                        arguments_preview=tool_call.function.arguments[:500],
                    )

            if parsed_result is None and message.content:
                content = message.content
                json_match = re.search(r"\[.*\]|\{.*\}", content, re.DOTALL)
                if json_match:
                    try:
                        parsed_result = json.loads(json_match.group())
                    except json.JSONDecodeError:
                        pass

            if parsed_result is None and hasattr(message, "reasoning") and message.reasoning:
                reasoning_text = message.reasoning
                json_match = re.search(
                    r"analyze_feedbacks\s*\(\s*(\{[\s\S]*?\})\s*\)"
                    r"|"
                    r'"feedbacks"\s*:\s*\[([\s\S]*?)\]',
                    reasoning_text,
                )
                if not json_match:
                    json_match = re.search(
                        r"\{[^{}]*(?:\"feedbacks\"[\s\S]*?)\}",
                        reasoning_text,
                    )
                if json_match:
                    try:
                        parsed_result = json.loads(json_match.group())
                    except json.JSONDecodeError:
                        pass

            if parsed_result is None:
                logger.error(
                    "feedback_parsing_no_json_found",
                    content_preview=(message.content or "")[:500],
                    reasoning_preview=(getattr(message, "reasoning", "") or "")[:500],
                )

            usage = raw_response.usage
            if usage:
                app_metrics.increment_llm_tokens_prompt(stage or "chunking", usage.prompt_tokens)
                app_metrics.increment_llm_tokens_completion(
                    stage or "chunking", usage.completion_tokens
                )
                if hasattr(usage, "completion_tokens_details") and usage.completion_tokens_details:
                    reasoning_tokens = (
                        getattr(usage.completion_tokens_details, "reasoning_tokens", 0) or 0
                    )
                    app_metrics.increment_llm_tokens_reasoning(
                        stage or "chunking", reasoning_tokens
                    )
                if hasattr(usage, "cost") and usage.cost:
                    app_metrics.increment_llm_cost(stage or "chunking", usage.cost)

            app_metrics.increment_llm_requests(stage or "chunking")
            app_metrics.observe_llm_duration(stage or "chunking", duration)

            feedbacks_results = []
            results = []

            if parsed_result:
                feedbacks_results = parsed_result.get("feedbacks", [])
                if not isinstance(feedbacks_results, list):
                    feedbacks_results = []

            for fb_result in feedbacks_results:
                feedback_id = fb_result.get("feedback_id")
                if feedback_id is None:
                    continue

                chunks_data = fb_result.get("chunks", [])
                chunks = [
                    ChunkResult(
                        chunk_id=chunk.get("chunk_id", ""),
                        text=chunk.get("text", ""),
                        sentiment=float(chunk.get("sentiment", 0)),
                        topics=chunk.get("topics", [])[:3],
                        chunk_type=chunk.get("chunk_type", "общее"),
                        related_chunk_ids=chunk.get("related_chunk_ids", []),
                        confidence=float(chunk.get("confidence", 1.0)),
                    )
                    for chunk in chunks_data
                ]

                answers_details_raw = fb_result.get("answers_details", {})
                answers_details = {}
                for qt, detail in answers_details_raw.items():
                    headline = detail.get("headline")
                    if headline is None:
                        headline = ""
                    answers_details[qt] = AnswerDetail(
                        chunk_type=qt,
                        headline=headline,
                        sentiment=float(detail.get("sentiment", 0)),
                        is_detailed=bool(detail.get("is_detailed", False)),
                    )

                answers_basics_raw = fb_result.get("answers_basics", {})
                answers_basics = {}
                for qt, basic in answers_basics_raw.items():
                    answers_basics[qt] = AnswerDetail(
                        chunk_type=qt,
                        headline="",
                        sentiment=float(basic.get("sentiment", 0)),
                        is_detailed=bool(basic.get("is_detailed", False)),
                    )

                feedback_summary_raw = fb_result.get("feedback_summary", {})
                feedback_summary = FeedbackSummary(
                    overall_sentiment=float(feedback_summary_raw.get("overall_sentiment", 0)),
                    headline=feedback_summary_raw.get("headline", ""),
                    is_detailed=bool(feedback_summary_raw.get("is_detailed", False)),
                    main_topics=feedback_summary_raw.get("main_topics", [])[:2],
                    writing_style=feedback_summary_raw.get("writing_style"),
                    detailed_topics_overall=feedback_summary_raw.get("detailed_topics_overall", [])[
                        :5
                    ],
                )

                result = FeedbackResult(
                    feedback_id=feedback_id,
                    chunks=chunks,
                    answers_details=answers_details,
                    answers_basics=answers_basics,
                    feedback_summary=feedback_summary,
                )
                results.append(result)

            if settings.llm_debug and parsed_result is not None:
                debug_dir = Path(settings.llm_debug_dir)
                if stage:
                    debug_dir = debug_dir / stage
                debug_dir.mkdir(parents=True, exist_ok=True)
                parsed_file = debug_dir / f"parsed_{prompt_num}_{timestamp}.json"
                parsed_file.write_text(
                    json.dumps(
                        {
                            "feedback_ids": feedback_ids,
                            "parsed_result": parsed_result,
                            "results_count": len(results),
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )

            if metadata and metadata.get("feedback_count"):
                await self._maybe_save_chunking_stats(
                    feedback_ids=feedback_ids,
                    stage=stage,
                    feedback_count=metadata.get("feedback_count", len(feedback_ids)),
                    duration=duration,
                    raw_response=raw_response,
                    parse_error=parse_error,
                )

            return results

        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)
        except (KeyError, TypeError, ValueError) as e:
            logger.error("feedback_processing_failed", error=str(e))
            return []


def get_llm_provider() -> LLMProvider:
    """
    Фабричная функция для получения экземпляра LLM провайдера.

    Returns:
        LLMProvider: Экземпляр DeepSeekProvider.
    """
    return DeepSeekProvider()
