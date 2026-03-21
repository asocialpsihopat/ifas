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

from app.llm.base import AnswerDetail, ChunkResult, FeedbackResult, FeedbackSummary, LLMProvider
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
    метаданных (сентимент, темы, тип). Обрабатывает целые отзывы
    (все 5 ответов) за один LLM вызов для понимания связей между ними.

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
    async def analyze_feedbacks_batch(
        self,
        feedbacks: list[dict],
    ) -> list[FeedbackResult]:
        """
        Анализирует несколько отзывов за один LLM вызов.

        Обрабатывает целые отзывы (все 5 ответов респондента) за один
        LLM вызов, что позволяет LLM понимать связи между ответами.

        Args:
            feedbacks: Список словарей с данными отзывов:
                - source_feedback_id: int - ID записи в source_feedbacks
                - year: int - Год фестиваля
                - age: str - Возрастная группа
                - occupation: str - Сфера деятельности
                - answers: dict - Ответы {question_type: answer_text}
                - question_texts: dict - Тексты вопросов {question_type: text}

        Returns:
            list[FeedbackResult]: Список результатов анализа отзывов.
        """
        chunking_config = self._prompts.get("chunking_feedback", {})

        if not chunking_config:
            chunking_config = self._prompts.get("chunking", {})

        system = chunking_config.get("system", "")
        user_template = chunking_config.get("user_template", "")

        if not feedbacks:
            return []

        return await self._provider.analyze_feedbacks(
            feedbacks=feedbacks,
            system_prompt=system,
            user_template=user_template,
        )

    def extract_chunks_from_results(
        self,
        results: list[FeedbackResult],
    ) -> dict[int, list[ChunkResult]]:
        """
        Извлекает чанки из результатов анализа.

        Args:
            results: Список результатов от LLM.

        Returns:
            dict[int, list[ChunkResult]]: Словарь {feedback_id: [chunks]}.
        """
        chunks_by_feedback: dict[int, list[ChunkResult]] = {}
        for result in results:
            chunks_by_feedback[result.feedback_id] = result.chunks
        return chunks_by_feedback

    def extract_answers_details_from_results(
        self,
        results: list[FeedbackResult],
    ) -> dict[int, dict[str, AnswerDetail]]:
        """
        Извлекает метаданные ответов из результатов анализа.

        Args:
            results: Список результатов от LLM.

        Returns:
            dict[int, dict[str, AnswerDetail]]: Словарь {feedback_id: {question_type: AnswerDetail}}.
        """
        details_by_feedback: dict[int, dict[str, AnswerDetail]] = {}
        for result in results:
            details_by_feedback[result.feedback_id] = result.answers_details
        return details_by_feedback

    def extract_summaries_from_results(
        self,
        results: list[FeedbackResult],
    ) -> dict[int, FeedbackSummary]:
        """
        Извлекает сводки по отзывам из результатов анализа.

        Args:
            results: Список результатов от LLM.

        Returns:
            dict[int, FeedbackSummary]: Словарь {feedback_id: FeedbackSummary}.
        """
        summaries_by_feedback: dict[int, FeedbackSummary] = {}
        for result in results:
            summaries_by_feedback[result.feedback_id] = result.feedback_summary
        return summaries_by_feedback

    def calculate_response_length(self, answers: dict[str, str]) -> int:
        """
        Вычисляет общую длину ответов.

        Args:
            answers: Словарь ответов {question_type: text}.

        Returns:
            int: Сумма длин всех ответов в символах.
        """
        return sum(len(text) for text in answers.values() if text)

    def build_chunk_relations(
        self,
        result: FeedbackResult,
    ) -> list[tuple[str, str, float]]:
        """
        Строит список связей между чанками из результата анализа.

        NOTE: Временно не используется — поиск связей между чанками
        отключён, так как перегружает LLM и ухудшает качество чанкинга.
        Код сохранён для возможного возврата к этой схеме.

        Args:
            result: Результат анализа одного отзыва.

        Returns:
            list[tuple[str, str, float]]: Список кортежей (source_chunk_id, target_chunk_id, confidence).
        """
        relations: list[tuple[str, str, float]] = []

        chunk_ids_in_result = {chunk.chunk_id for chunk in result.chunks}

        for chunk in result.chunks:
            if chunk.related_chunk_ids:
                for related_id in chunk.related_chunk_ids:
                    if related_id in chunk_ids_in_result:
                        relations.append((chunk.chunk_id, related_id, chunk.confidence))

        return relations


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
