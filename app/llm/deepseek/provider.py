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

import fcntl
import json
import time
import traceback
from pathlib import Path

import httpx
import openai
import yaml
from openai import APIConnectionError, APIStatusError, RateLimitError

from app.api import metrics as app_metrics
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.llm.base import (
    TOOL_STAGE1_CHUNKING,
    ChatMessage,
    ChatResult,
    EmbeddingResult,
    FeedbackResult,
    LLMProvider,
)
from app.llm.deepseek.chat_executor import (
    execute_and_parse,
    resolve_stage_settings,
)
from app.llm.deepseek.llm_caller import LLMCaller
from app.llm.deepseek.response_parser import (
    parse_feedbacks_results,
    parse_feedbacks_results_v2,
    parse_json_from_response,
)
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMBalanceError,
    LLMConnectionError,
    LLMRateLimitError,
    LLMServerError,
)
from app.services.prompt_builder import LlmPrompt
from app.utils.retry import async_retry

logger = get_logger(__name__)

DEBUG_COUNTER_FILE = Path("debug/.prompt_counter")


def _get_next_prompt_number() -> int:
    """
    Получает следующий номер для именования debug файлов.

    Использует файловую блокировку для безопасной работы в многопроцессном окружении.

    Returns:
        int: Следующий порядковый номер.
    """
    try:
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
    except PermissionError:
        logger.warning("prompt_counter_permission_denied")
        return int(time.time() * 1000) % 100000
    except PermissionError:
        logger.warning("prompt_counter_permission_denied")
        return int(time.time() * 1000) % 100000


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
        embedding_model: str | None = None,
    ) -> None:
        """
        Инициализирует провайдер с настройками из окружения.

        Args:
            api_key: API ключ (опционально, из переменных окружения).
            base_url: Базовый URL API (опционально).
            embedding_model: Модель эмбеддингов (опционально).
        """
        settings = get_settings()
        app_settings = get_app_settings()

        self._client = openai.AsyncOpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=base_url or app_settings.llm.base_url,
            timeout=httpx.Timeout(60.0, connect=10.0),  # 60s timeout for reading response
        )

        self._embedding_model = embedding_model or app_settings.llm.embedding.model

        # Initialize LLM caller with retry
        self._llm_caller = LLMCaller(
            client=self._client,
            max_retries=3,
            base_delay=5.0,
            backoff=2.0,
        )

        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                self._prompts = yaml.safe_load(f)
        else:
            self._prompts = {}

    @async_retry(max_attempts=3, delay=5.0, backoff=2.0, exceptions=(RateLimitError,))
    async def _call_embeddings_create(self, input_data, dimensions: int):
        """Вызывает embedding API с автоматическим retry при 429."""
        return await self._client.embeddings.create(
            model=self._embedding_model,
            input=input_data,
            dimensions=dimensions,
        )

    @async_retry(max_attempts=3, delay=5.0, backoff=2.0, exceptions=(RateLimitError,))
    async def _call_chat_completions_create(
        self, model, messages, tools, temperature, max_tokens, extra_body
    ):
        """Вызывает chat completions API с автоматическим retry при 429."""
        return await self._client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            temperature=temperature,
            max_tokens=max_tokens,
            extra_body=extra_body,
        )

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

    @staticmethod
    def _extract_feedback_ids(feedbacks) -> list[int]:
        """
        Извлекает feedback_id из списка feedbacks.

        Поддерживает как объекты FeedbackInput, так и словари.

        Args:
            feedbacks: Список FeedbackInput или словарей с feedback_id.

        Returns:
            Список feedback_id.
        """
        if not feedbacks:
            return []
        failed_ids = []
        for fb in feedbacks:
            if isinstance(fb, dict):
                fb_id = fb.get("feedback_id")
                if fb_id is not None:
                    failed_ids.append(fb_id)
            elif hasattr(fb, "feedback_id"):
                failed_ids.append(fb.feedback_id)
        return failed_ids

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

            app_settings = get_app_settings()
            model = app_settings.llm.stage1.model

            if system_prompt:
                messages = [ChatMessage(role="system", content=system_prompt), *messages]

            response = await self._client.chat.completions.create(
                model=model,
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
        """Генерирует эмбеддинг для одного текста."""
        try:
            from app.llm.deepseek.embedding_handler import embed_text, embed_text_fallback

            return await embed_text(
                client=self._client,
                embedding_model=self._embedding_model,
                text=text,
                create_fn=self._call_embeddings_create,
            )
        except AttributeError as e:
            if "str" in str(e) and "data" in str(e):
                logger.warning("llm_embed_string_response", error=str(e))
                from app.llm.deepseek.embedding_handler import embed_text_fallback

                return await embed_text_fallback(
                    client=self._client,
                    embedding_model=self._embedding_model,
                    text=text,
                )
            raise
        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        """Генерирует эмбеддинги для списка текстов."""
        if not texts:
            return []

        try:
            from app.llm.deepseek.embedding_handler import (
                embed_texts_batch,
                embed_texts_batch_fallback,
            )

            return await embed_texts_batch(
                client=self._client,
                embedding_model=self._embedding_model,
                texts=texts,
                create_fn=self._call_embeddings_create,
            )
        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)
        except AttributeError as e:
            if "str" in str(e) and "data" in str(e):
                logger.warning("llm_embed_string_response", error=str(e))
                from app.llm.deepseek.embedding_handler import embed_texts_batch_fallback

                return await embed_texts_batch_fallback(
                    client=self._client,
                    embedding_model=self._embedding_model,
                    texts=texts,
                )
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
            reasoning_effort = app_settings.llm.stage1.reasoning_effort

            if system_prompt:
                messages = [ChatMessage(role="system", content=system_prompt), *messages]

            messages_dict = [{"role": m.role, "content": m.content} for m in messages]

            response = await self._client.chat.completions.create(
                model=model,
                messages=messages_dict,
                tools=[TOOL_STAGE1_CHUNKING],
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
        messages: list[dict] | None = None,
        measured_duration_ms: float | None = None,
        tool_name: str | None = None,
    ) -> None:
        """Делегирует сохранение debug и статистики в debug_manager."""
        from app.llm.deepseek.debug_manager import save_debug_full_and_stats

        debug_dir = Path(settings.llm_debug_dir)
        if stage:
            debug_dir = debug_dir / stage

        if not settings.llm_debug:
            return

        debug_dir.mkdir(parents=True, exist_ok=True)

        await save_debug_full_and_stats(
            debug_dir=debug_dir,
            raw_response=raw_response,
            feedbacks=feedbacks,
            feedbacks_results=feedbacks_results,
            duration=duration,
            parsed_result=parsed_result,
            prompt_num=prompt_num,
            timestamp=timestamp,
            stage=stage,
            messages=messages,
            measured_duration_ms=measured_duration_ms,
            tool_name=tool_name,
        )

    async def analyze_feedbacks(
        self,
        feedbacks: list[FeedbackInput],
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
    ) -> tuple[list[FeedbackResult], list[int]]:
        """
        Анализирует массив отзывов за один LLM вызов.

        Args:
            feedbacks: Список FeedbackInput с данными отзывов.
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
            tuple: (список успешных результатов, список ID не прошедших валидацию).
        """
        settings = get_settings()
        stage_settings = resolve_stage_settings(
            stage=stage,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            max_completion_tokens=max_completion_tokens,
            reasoning_effort=reasoning_effort,
        )

        # Convert FeedbackInput to dict for JSON serialization
        feedbacks_dict = [fb.to_dict() if isinstance(fb, FeedbackInput) else fb for fb in feedbacks]
        feedbacks_block = json.dumps(feedbacks_dict, ensure_ascii=False, indent=2)
        user_content = user_template.format(feedbacks=feedbacks_block)

        messages = [{"role": "user", "content": user_content}]
        if system_prompt:
            messages.insert(0, {"role": "system", "content": system_prompt})

        try:
            extra_body = {
                "reasoning": {
                    "effort": stage_settings["reasoning_effort"],
                    "exclude": reasoning_exclude,
                }
            }
            if stage_settings["max_completion_tokens"]:
                extra_body["max_completion_tokens"] = stage_settings["max_completion_tokens"]
            if stage_settings.get("provider"):
                extra_body["provider"] = {"only": [stage_settings["provider"]]}

            # Convert ChatMessage objects to dicts
            messages_dicts = [
                {"role": m.role, "content": m.content}
                if hasattr(m, "role")
                else m
                for m in messages
            ]

            response_message, usage = await execute_and_parse(
                caller=self._llm_caller,
                messages=messages_dicts,
                tool_schema=tool_schema,
                stage=stage,
                model=stage_settings["model"],
                temperature=stage_settings.get("temperature"),
                max_tokens=stage_settings.get("max_tokens"),
                extra_body=extra_body,
                feedbacks=feedbacks,
                settings=settings,
                prompt_num=_get_next_prompt_number(),
                timestamp=int(time.time() * 1000),
                save_debug_fn=self._save_debug_full_and_stats,
                tool_name=tool_schema.get("function", {}).get("name") if tool_schema else None,
            )

            # Извлекаем JSON
            parsed_json = parse_json_from_response(response_message)

            # Парсим результаты с пообъектной валидацией
            return parse_feedbacks_results_v2(parsed_json, feedbacks, stage=stage or "stage1")

        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)
            return [], self._extract_feedback_ids(feedbacks)
        except (KeyError, TypeError, ValueError) as e:
            logger.error("feedback_processing_failed", error=str(e))
            return [], self._extract_feedback_ids(feedbacks)

    async def execute_prompt(
        self,
        prompt: LlmPrompt,
        stage: str = "stage1",
        model: str | None = None,
        temperature: float | None = None,
    ) -> tuple[list[FeedbackResult], list[int], dict | None, str | None]:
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
            tuple: (список успешных результатов, список ID не прошедших валидацию, usage dict, reasoning_text).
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
        reasoning_effort: str = "high",
        reasoning_exclude: bool = False,
        metadata: dict | None = None,
    ) -> tuple[list[FeedbackResult], list[int], dict | None, str | None]:
        """Делегирует выполнение LLM-запроса в chat_executor."""
        settings = get_settings()
        app_settings = get_app_settings()
        stage_settings = resolve_stage_settings(
            stage=stage,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            reasoning_effort=reasoning_effort,
        )

        llm_config = app_settings.llm.stage2 if stage == "stage2" else app_settings.llm.stage1
        max_completion_tokens = llm_config.max_completion_tokens

        try:
            extra_body = {
                "reasoning": {
                    "effort": stage_settings["reasoning_effort"],
                    "exclude": reasoning_exclude,
                }
            }
            if max_completion_tokens:
                extra_body["max_completion_tokens"] = max_completion_tokens
            if stage_settings.get("provider"):
                extra_body["provider"] = {"only": [stage_settings["provider"]]}

            # Convert ChatMessage objects to dicts
            messages_dicts = [
                {"role": m.role, "content": m.content}
                if hasattr(m, "role")
                else m
                for m in messages
            ]

            response_message_result, usage, reasoning_text = await execute_and_parse(
                caller=self._llm_caller,
                messages=messages_dicts,
                tool_schema=tool_schema,
                stage=stage,
                model=stage_settings["model"],
                temperature=stage_settings["temperature"],
                max_tokens=stage_settings["max_tokens"],
                extra_body=extra_body,
                feedbacks=metadata.get("feedbacks", []) if metadata else [],
                settings=settings,
                prompt_num=_get_next_prompt_number(),
                timestamp=int(time.time() * 1000),
                save_debug_fn=self._save_debug_full_and_stats,
                tool_name=tool_schema.get("function", {}).get("name") if tool_schema else None,
            )

            # Извлекаем JSON
            parsed_json = parse_json_from_response(response_message_result)

            # Парсим результаты с пообъектной валидацией
            feedbacks_input = metadata.get("feedbacks", []) if metadata else []
            success_results, parse_failed_ids = parse_feedbacks_results_v2(
                parsed_json, feedbacks_input, stage=stage or "stage1"
            )

            return success_results, parse_failed_ids, usage, reasoning_text






        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)
            return [], feedback_ids, None, None
        except (KeyError, TypeError, ValueError) as e:
            logger.error("feedback_processing_failed", error=str(e), traceback=traceback.format_exc())
            return [], feedback_ids, None, None

    async def process_saved_response(
        self,
        debug_file_path: Path | str,
        feedbacks_input: list[FeedbackInput],
        use_pydantic_validation: bool = True,
    ) -> list[FeedbackResult]:
        """
        Повторно обрабатывает сохранённый debug файл с LLM-ответом.

        Полезно для:
        - Тестирования новых версий парсера
        - Повторного импорта данных при изменении схемы
        - Отладки без расхода токенов

        Args:
            debug_file_path: Путь к debug файлу (full_*.json).
            feedbacks_input: Входные данные отзывов (для answers_basics).
            use_pydantic_validation: Использовать ли Pydantic валидацию.

        Returns:
            list[FeedbackResult]: Результаты анализа.

        Raises:
            FileNotFoundError: Если файл не найден.
            json.JSONDecodeError: Если JSON невалиден.
        """
        file_path = Path(debug_file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Debug file not found: {file_path}")

        with open(file_path) as f:
            full_data = json.load(f)

        parsed_json = full_data.get("parsed_json")
        if not parsed_json:
            logger.error(
                "no_parsed_json_in_debug_file",
                file_path=str(file_path),
            )
            return []

        results = parse_feedbacks_results(
            parsed_result=parsed_json,
            feedbacks_input=feedbacks_input,
            use_pydantic_validation=use_pydantic_validation,
        )

        logger.info(
            "processed_saved_response",
            file_path=str(file_path),
            results_count=len(results),
        )

        return results


def get_llm_provider() -> LLMProvider:
    """
    Фабричная функция для получения экземпляра LLM провайдера.

    Returns:
        LLMProvider: Экземпляр DeepSeekProvider.
    """
    return DeepSeekProvider()
