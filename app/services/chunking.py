"""
Сервисы для обработки текстов и работы с RAG.

Содержит бизнес-логику для:
- Разбиения ответов на смысловые чанки
- Генерации эмбеддингов
- Ответов на вопросы через RAG

Classes:
    ChunkingService: Сервис для разбиения текстов на чанки.
    EmbeddingService: Сервис для генерации эмбеддингов.
"""

from pathlib import Path
from typing import TypedDict

import yaml

from app.llm.base import ChunkResult, LLMProvider
from app.llm.deepseek import get_llm_provider
from app.services.embeddings import format_chunk_for_embedding
from app.utils.llm import skip_llm_call


class ChunkData(TypedDict):
    """Данные чанка для генерации эмбеддинга."""

    text: str
    chunk_type: str
    topics: list[str]


class ChunkingService:
    """
    Сервис для разбиения ответов респондентов на смысловые чанки.

    Использует LLM для семантического разбиения текста и извлечения
    метаданных (сентимент, темы, тип).

    Attributes:
        _provider: LLM провайдер для запросов к модели.
        _prompts: Загруженные промпты из конфигурации.
    """

    def __init__(self, provider: LLMProvider | None = None) -> None:
        """
        Инициализирует сервис.

        Args:
            provider: LLM провайдер (опционально, используется по умолчанию).
        """
        self._provider = provider or get_llm_provider()
        self._prompts = self._load_prompts()

    def _load_prompts(self) -> dict:
        """
        Загружает промпты из YAML файла конфигурации.

        Returns:
            dict: Словарь с промптами.
        """
        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                return yaml.safe_load(f) or {}
        return {}

    @skip_llm_call(default_return=[])
    async def chunk_answer(
        self,
        answer: str,
        question: str,
        question_type: str,
    ) -> list[ChunkResult]:
        """
        Разбивает ответ на вопрос на смысловые чанки.

        Args:
            answer: Текст ответа респондента.
            question: Вопрос, на который был дан ответ.
            question_type: Тип вопроса (vibe/praise/problems/ideas).

        Returns:
            list[ChunkResult]: Список чанков с извлеченными данными.
        """
        chunking_config = self._prompts.get("chunking", {})
        system = chunking_config.get("system", "")
        user_template = chunking_config.get("user_template", "")

        if not answer or not answer.strip():
            return []

        return await self._provider.parse_chunks(
            answer=answer,
            question=question,
            question_type=question_type,
            system_prompt=system,
            user_template=user_template,
        )

    @skip_llm_call(default_return=[])
    async def chunk_answers_batch(
        self,
        feedbacks: list[dict],
    ) -> list[ChunkResult]:
        """
        Разбивает несколько ответов на чанки за один LLM вызов.

        Args:
            feedbacks: Список словарей с ключами:
                - feedback_id: int
                - question: str
                - question_type: str
                - answer: str

        Returns:
            list[ChunkResult]: Список чанков от всех отзывов.
        """
        chunking_batch_config = self._prompts.get("chunking_batch", {})
        if not chunking_batch_config:
            chunking_batch_config = self._prompts.get("chunking", {})

        system = chunking_batch_config.get("system", "")
        user_template = chunking_batch_config.get("user_template", "")

        return await self._provider.parse_chunks_batch(
            feedbacks=feedbacks,
            system_prompt=system,
            user_template=user_template,
        )


class EmbeddingService:
    """
    Сервис для генерации векторных представлений текстов.

    Используется для создания эмбеддингов чанков и запросов
    для векторного поиска. Поддерживает инструкционные префиксы
    для улучшения качества эмбеддингов с Qwen3-Embedding-8B.

    Attributes:
        _provider: LLM провайдер.
    """

    def __init__(self, provider: LLMProvider | None = None) -> None:
        """
        Инициализирует сервис.

        Args:
            provider: LLM провайдер (опционально).
        """
        self._provider = provider or get_llm_provider()

    @skip_llm_call(default_return=None)
    async def embed_text(self, text: str) -> list[float] | None:
        """
        Генерирует эмбеддинг для одного текста.

        Args:
            text: Текст для векторизации.

        Returns:
            list[float] | None: Векторное представление или None если LLM отключён.
        """
        result = await self._provider.embed(text)
        return result.embedding

    @skip_llm_call(default_return=None)
    async def embed_texts(self, chunks: list[ChunkData]) -> list[list[float]] | None:
        """
        Генерирует эмбеддинги для списка чанков.

        Args:
            chunks: Список чанков с metadata (text, chunk_type, topics).

        Returns:
            list[list[float]] | None: Список векторных представлений или None если LLM отключён.
        """
        if not chunks:
            return []

        texts = [
            format_chunk_for_embedding(chunk["text"], chunk["chunk_type"], chunk["topics"])
            for chunk in chunks
        ]

        results = await self._provider.embed_batch(texts)
        return [r.embedding for r in results]
