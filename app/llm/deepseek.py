"""
Провайдер для работы с DeepSeek API.

Содержит реализацию LLMProvider для DeepSeek модели.
Позволяет выполнять чат-взаимодействие, генерировать эмбеддинги
и разбивать тексты на смысловые чанки.

Classes:
    DeepSeekProvider: Реализация LLM провайдера для DeepSeek.
    get_llm_provider: Фабричная функция для получения провайдера.
"""

import json
import time
from pathlib import Path
from typing import ClassVar

import httpx
import numpy as np
import openai
import yaml
from openai import APIConnectionError, APIStatusError, RateLimitError

from app.api import metrics as app_metrics
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.llm.base import (
    TOOL_ANALYZE_CHUNKS,
    ChatMessage,
    ChatResult,
    ChunkResult,
    EmbeddingResult,
    LLMProvider,
)
from app.llm.exceptions import (
    LLMAuthenticationError,
    LLMBalanceError,
    LLMConnectionError,
    LLMRateLimitError,
    LLMServerError,
)

logger = get_logger(__name__)

TARGET_EMBEDDING_DIM = 1024


def _normalize_l2(vector: list[float]) -> list[float]:
    """
    Выполняет L2 нормализацию вектора.

    Args:
        vector: Вектор для нормализации.

    Returns:
        L2-нормализованный вектор.
    """
    arr = np.array(vector, dtype=np.float32)
    norm = np.linalg.norm(arr)
    if norm > 0:
        arr = arr / norm
    return arr.tolist()


def _truncate_and_normalize(
    embedding: list[float], target_dim: int = TARGET_EMBEDDING_DIM
) -> list[float]:
    """
    Обрезает эмбеддинг до target_dim и выполняет L2 нормализацию.

    Matryoshka embeddings требуют нормализации после обрезания.

    Args:
        embedding: Полный эмбеддинг.
        target_dim: Целевая размерность.

    Returns:
        Обрезанный и нормализованный эмбеддинг.
    """
    truncated = embedding[:target_dim]
    return _normalize_l2(truncated)


class DeepSeekProvider(LLMProvider):
    """
    Реализация LLM провайдера для DeepSeek API.

    Обеспечивает взаимодействие с DeepSeek Chat API и Embedding API.
    Загружает промпты из конфигурационного YAML файла.

    Attributes:
        _client: Асинхронный клиент OpenAI.
        _model: Название модели для чата.
        _embedding_model: Название модели для эмбеддингов.
        _embedding_dim: Размерность эмбеддингов.
        _prompts: Загруженные промпты из YAML.

    Example:
        provider = DeepSeekProvider()
        result = await provider.chat([ChatMessage(role="user", content="Привет")])
    """

    QUESTION_TYPE_TO_CHUNK_TYPE: ClassVar[dict[str, str]] = {
        "vibe": "vibe",
        "praise": "praise",
        "problem": "problem",
        "proposal": "proposal",
        "solution": "solution",
        "general": "general",
    }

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
        self._embedding_dim = settings.openai_embedding_dim

        # Загружаем промпты из YAML файла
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

            # Добавляем системный промпт в начало
            if system_prompt:
                messages = [ChatMessage(role="system", content=system_prompt), *messages]

            # Вызываем API
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=temperature,
            )

            duration = time.time() - start_time

            # Записываем метрики
            app_metrics.increment_llm_requests("chat")
            app_metrics.observe_llm_duration("chat", duration)

            # Извлекаем данные из ответа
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

        Запрашиваем полную размерность (4096), затем обрезаем до 1024
        и выполняем L2 нормализацию (Matryoshka embeddings).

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

            response = await self._client.embeddings.create(
                model=self._embedding_model,
                input=text,
            )

            # OpenRouter может возвращать строку вместо объекта
            # Парсим вручную если нужно
            if isinstance(response, str):
                data = json.loads(response)
                embedding = data["data"][0]["embedding"]
            else:
                embedding = response.data[0].embedding

            # Обрезаем до 1024 и нормализуем (Matryoshka)
            embedding = _truncate_and_normalize(embedding)

            duration = time.time() - start_time

            # Записываем метрики
            app_metrics.increment_llm_requests("embedding")
            app_metrics.observe_llm_duration("embedding", duration)

            return EmbeddingResult(
                embedding=embedding,
                model=self._embedding_model,
            )
        except AttributeError as e:
            # OpenRouter может вернуть строку вместо объекта - парсим вручную
            if "str" in str(e) and "data" in str(e):
                logger.warning("llm_embed_string_response", error=str(e))
                # Получаем сырой ответ через http запрос
                # Важно: OpenRouter использует /api/v1/embeddings для embeddings
                async with httpx.AsyncClient() as client:
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/embeddings",
                        headers={
                            "Authorization": f"Bearer {self._client.api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self._embedding_model,
                            "input": text,
                        },
                    )
                    data = resp.json()
                    embedding = data["data"][0]["embedding"]

                    # Обрезаем до 1024 и нормализуем (Matryoshka)
                    embedding = _truncate_and_normalize(embedding)

                    app_metrics.increment_llm_requests("embedding")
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

        Запрашиваем полную размерность (4096), затем обрезаем до 1024
        и выполняем L2 нормализацию (Matryoshka embeddings).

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

            response = await self._client.embeddings.create(
                model=self._embedding_model,
                input=texts,
            )

            # OpenRouter может возвращать строку вместо объекта
            # Парсим вручную если нужно
            if isinstance(response, str):
                import json

                data = json.loads(response)
                items = data["data"]
            else:
                items = response.data

            duration = time.time() - start_time

            # Записываем метрики
            app_metrics.increment_llm_requests("embedding_batch")
            app_metrics.observe_llm_duration("embedding_batch", duration)

            results = []
            for item in items:
                # Поддерживаем как объект (MagicMock в тестах), так и dict (реальный ответ)
                if hasattr(item, "embedding"):
                    embedding_value = item.embedding
                else:
                    embedding_value = item["embedding"]

                # Обрезаем до 1024 и нормализуем (Matryoshka)
                embedding_value = _truncate_and_normalize(embedding_value)

                results.append(
                    EmbeddingResult(
                        embedding=embedding_value,
                        model=self._embedding_model,
                    )
                )

            results.sort(key=lambda x: x.embedding[0])
            return results
        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)
        except AttributeError as e:
            if "str" in str(e) and "data" in str(e):
                logger.warning("llm_embed_batch_string_response", error=str(e))
                import json

                async with httpx.AsyncClient() as client:
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/embeddings",
                        headers={
                            "Authorization": f"Bearer {self._client.api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self._embedding_model,
                            "input": texts,
                        },
                    )
                    data = resp.json()
                    items = data["data"]

                    results = []
                    for item in items:
                        embedding_value = item["embedding"]
                        # Обрезаем до 1024 и нормализуем (Matryoshka)
                        embedding_value = _truncate_and_normalize(embedding_value)
                        results.append(
                            EmbeddingResult(
                                embedding=embedding_value,
                                model=self._embedding_model,
                            )
                        )

                    results.sort(key=lambda x: x.embedding[0])
                    return results
            raise

    async def _chat_with_tools(
        self,
        messages: list[ChatMessage],
        system_prompt: str | None = None,
        temperature: float = 0.7,
    ) -> dict:
        """
        Отправляет сообщения в DeepSeek с function calling и получает результат.

        Args:
            messages: Список сообщений.
            system_prompt: Системный промпт.
            temperature: Температура генерации.

        Returns:
            dict: Словарь с данными из function call.
        """
        try:
            if system_prompt:
                messages = [ChatMessage(role="system", content=system_prompt), *messages]

            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                tools=[TOOL_ANALYZE_CHUNKS],
                temperature=temperature,
            )

            message = response.choices[0].message

            if message.tool_calls:
                tool_call = message.tool_calls[0]
                return json.loads(tool_call.function.arguments)

            logger.warning("no_tool_call_response", content=message.content)
            return {}

        except (APIStatusError, APIConnectionError, RateLimitError) as e:
            self._handle_api_error(e)

    async def _chat_with_reasoning(
        self,
        messages: list[ChatMessage],
        model: str,
        system_prompt: str | None = None,
        temperature: float = 0.7,
    ) -> dict:
        """
        Отправляет сообщения в модель с reasoning (R1) и получает результат.

        Args:
            messages: Список сообщений.
            model: Название модели для использования.
            system_prompt: Системный промпт.
            temperature: Температура генерации.

        Returns:
            dict: Словарь с данными из function call.
        """
        try:
            app_settings = get_app_settings()
            reasoning_effort = app_settings.chunking_reasoning_effort

            if system_prompt:
                messages = [ChatMessage(role="system", content=system_prompt), *messages]

            response = await self._client.chat.completions.create(
                model=model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                tools=[TOOL_ANALYZE_CHUNKS],
                temperature=temperature,
                extra_body={
                    "reasoning": {
                        "effort": reasoning_effort,
                        "exclude": True,
                    }
                },
            )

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

    async def parse_chunks(
        self,
        answer: str,
        question: str,
        question_type: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        """
        Разбивает ответ на смысловые чанки с помощью function calling.

        Args:
            answer: Текст ответа.
            question: Вопрос, на который дан ответ.
            question_type: Тип вопроса (vibe/praise/problems/ideas).
            system_prompt: Системный промпт.
            user_template: Шаблон для форматирования.

        Returns:
            list[ChunkResult]: Список чанков.
        """
        user_content = user_template.format(question=question, answer=answer)

        messages = [ChatMessage(role="user", content=user_content)]
        result = await self._chat_with_tools(messages, system_prompt=system_prompt)

        chunk_type = self.QUESTION_TYPE_TO_CHUNK_TYPE.get(question_type, "общее")

        try:
            chunks_data = result.get("chunks", [])
            return [
                ChunkResult(
                    text=chunk["text"],
                    sentiment=float(chunk["sentiment"]),
                    topics=chunk.get("topics", [])[:3],
                    chunk_type=chunk_type,
                )
                for chunk in chunks_data
            ]
        except (KeyError, TypeError, ValueError) as e:
            logger.error("chunk_parsing_failed", error=str(e), result=result)
            return []

    async def parse_chunks_batch(
        self,
        feedbacks: list[dict],
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        """
        Разбивает несколько ответов на чанки за один LLM вызов.

        Args:
            feedbacks: Список словарей с ключами:
                - feedback_id: int
                - question: str
                - question_type: str
                - answer: str
            system_prompt: Системный промпт с инструкциями.
            user_template: Шаблон пользовательского промпта.

        Returns:
            list[ChunkResult]: Список чанков от всех отзывов.
        """
        app_settings = get_app_settings()
        chunking_model = app_settings.chunking_model

        feedbacks_text = []
        for fb in feedbacks:
            feedbacks_text.append(
                f"feedback_id: {fb['feedback_id']}, "
                f"тип: {fb['question_type']}, "
                f"вопрос: {fb['question']}\n"
                f'ответ: "{fb["answer"]}"'
            )

        feedbacks_block = "\n\n---\n\n".join(feedbacks_text)
        user_content = user_template.format(feedbacks=feedbacks_block)

        messages = [ChatMessage(role="user", content=user_content)]
        result = await self._chat_with_reasoning(
            messages,
            model=chunking_model,
            system_prompt=system_prompt,
        )

        try:
            chunks_data = result.get("chunks", [])
            return [
                ChunkResult(
                    text=chunk["text"],
                    sentiment=float(chunk["sentiment"]),
                    topics=chunk.get("topics", [])[:3],
                    chunk_type=chunk.get("chunk_type", "общее"),
                    feedback_id=chunk.get("feedback_id"),
                )
                for chunk in chunks_data
            ]
        except (KeyError, TypeError, ValueError) as e:
            logger.error("chunk_parsing_batch_failed", error=str(e), result=result)
            return []


def get_llm_provider() -> LLMProvider:
    """
    Фабричная функция для получения экземпляра LLM провайдера.

    Returns:
        LLMProvider: Экземпляр DeepSeekProvider.
    """
    return DeepSeekProvider()
