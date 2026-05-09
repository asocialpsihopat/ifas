"""
Сервисы для обработки текстов и работы с RAG.

Содержит бизнес-логику для:
- Разбиения ответов на смысловые чанки
- Генерации эмбеддингов
- Ответов на вопросы через RAG
- Многоэтапной обработки отзывов

Classes:
    ChunkingService: Сервис для разбиения текстов на чанки.
    EmbeddingService: Сервис для генерации эмбеддингов.
    MultistageResult: Результат многоэтапной обработки.
    StageResult: Результат одного этапа обработки.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar, TypedDict

import yaml
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.dto import FeedbackInput
from app.llm.base import (
    AnswerDetail,
    ChunkResult,
    FeedbackResult,
    FeedbackSummary,
    LLMProvider,
)
from app.services.embeddings import format_chunk_for_embedding
from app.services.prompt_builder import LlmPrompt, PromptBuilder
from app.utils.llm import skip_llm_call


class ChunkData(TypedDict):
    """Данные чанка для генерации эмбеддинга."""

    text: str
    chunk_type: str
    chunk_id: int
    topics: list[str]  # Темы чанка (для форматирования эмбеддинга)


@dataclass
class StageStats:
    """Статистика выполнения одного этапа."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0
    total_tokens: int = 0
    cost: float = 0.0
    duration_ms: float = 0.0
    requests_count: int = 0


@dataclass
class StageResult:
    """Результат одного этапа обработки."""

    stage_name: str
    results: list[FeedbackResult]
    stats: StageStats = field(default_factory=StageStats)


@dataclass
class MultistageResult:
    """Результат многоэтапной обработки отзывов."""

    stage1_results: list[FeedbackResult] | None = None
    stage2_results: list[FeedbackResult] | None = None
    stage1_failed_ids: list[int] = field(default_factory=list)
    stage2_failed_ids: list[int] = field(default_factory=list)
    stage1_stats: StageStats = field(default_factory=StageStats)
    stage2_stats: StageStats = field(default_factory=StageStats)
    total_stats: StageStats = field(default_factory=StageStats)


class ChunkingService:
    """
    Сервис для разбиения ответов респондентов на смысловые чанки.

    Использует LLM для семантического разбиения текста и извлечения
    метаданных (сентимент, темы, тип). Поддерживает многоэтапную
    обработку: Stage 1 - базовое чанкирование, Stage 2 - детальный анализ.

    Attributes:
        _provider: LLM провайдер для запросов к модели.
        _prompts: Загруженные промпты из конфигурации.
    """

    STAGES: ClassVar[tuple[str, ...]] = ("stage1", "stage2")

    def __init__(
        self,
        provider: LLMProvider | None = None,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        """
        Инициализирует сервис.

        Args:
            provider: LLM провайдер (опционально, создаётся по умолчанию).
            prompt_builder: Конструктор промптов (опционально).
        """
        from app.llm.deepseek import get_llm_provider

        self._provider = provider or get_llm_provider()
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._prompts = self._load_prompts()
        self._app_settings = None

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

    def _get_app_settings(self):
        """Лениво загружает настройки приложения."""
        if self._app_settings is None:
            from app.core.config import get_app_settings

            self._app_settings = get_app_settings()
        return self._app_settings

    def _inject_common_preamble(self, system_prompt: str) -> str:
        """Вставляет общую преамбулу в системный промпт."""
        common = self._prompts.get("common", {})
        preamble = common.get("preamble", "")
        if preamble and "{common_preamble}" in system_prompt:
            return system_prompt.replace("{common_preamble}", preamble)
        return system_prompt

    @skip_llm_call(default_return=MultistageResult())
    async def process_feedbacks_multistage(
        self,
        feedbacks: list[FeedbackInput],
    ) -> MultistageResult:
        """
        Обрабатывает отзывы в несколько этапов.

        Stage 1: Базовое чанкирование - возвращает чанки, sentiment, is_detailed.
        Stage 2: Детальный анализ - возвращает headline, detailed_topics, feedback_summary.

        Args:
            feedbacks: Список FeedbackInput с данными отзывов.

        Returns:
            MultistageResult: Результаты всех этапов и статистика.
        """
        from dataclasses import replace

        app_settings = self._get_app_settings()
        result = MultistageResult()
        stage2_feedbacks = feedbacks  # по умолчанию используем оригинальные данные

        # Stage 1
        if app_settings.stage1_enabled and feedbacks:
            stage1_config = self._prompts.get("chunking_stage1", {})
            system = self._inject_common_preamble(stage1_config.get("system", ""))
            user_template = stage1_config.get("user_template", "")

            from app.llm.base import TOOL_STAGE1_CHUNKING

            stage1_results, stage1_failed = await self._provider.analyze_feedbacks(
                feedbacks=feedbacks,
                system_prompt=system,
                user_template=user_template,
                stage="stage1",
                tool_schema=TOOL_STAGE1_CHUNKING,
            )
            result.stage1_results = stage1_results
            result.stage1_failed_ids = stage1_failed

            # Extract answers_basics from stage1 results to pass to stage2
            if stage1_results:
                stage1_answers_basics = self.extract_answers_basics_from_results(stage1_results)
                stage2_feedbacks = []
                for fb in feedbacks:
                    # Пропускаем те, что провалились на stage1
                    fb_id = fb.get("feedback_id") if isinstance(fb, dict) else fb.feedback_id
                    if fb_id in stage1_failed:
                        continue

                    if fb_id in stage1_answers_basics:
                        # Handle both dict and FeedbackInput
                        if isinstance(fb, dict):
                            fb_updated = {**fb, "answers_basics": stage1_answers_basics[fb_id]}
                        else:
                            fb_updated = replace(fb, answers_basics=stage1_answers_basics[fb_id])
                        stage2_feedbacks.append(fb_updated)
                    else:
                        stage2_feedbacks.append(fb)
            else:
                # Если все провалились
                stage2_feedbacks = []

        # Stage 2
        if app_settings.stage2_enabled and stage2_feedbacks:
            stage2_config = self._prompts.get("chunking_stage2", {})
            system = self._inject_common_preamble(stage2_config.get("system", ""))
            user_template = stage2_config.get("user_template", "")

            from app.llm.base import TOOL_STAGE2_ANALYSIS

            stage2_results, stage2_failed = await self._provider.analyze_feedbacks(
                feedbacks=stage2_feedbacks,
                system_prompt=system,
                user_template=user_template,
                stage="stage2",
                tool_schema=TOOL_STAGE2_ANALYSIS,
            )
            result.stage2_results = stage2_results
            result.stage2_failed_ids = stage2_failed

        return result

    def extract_answers_basics_from_results(
        self,
        results: list[FeedbackResult],
    ) -> dict[int, dict[str, AnswerDetail]]:
        """
        Извлекает базовые метаданные ответов (sentiment, is_detailed) из результатов stage1.

        Args:
            results: Список результатов от LLM.

        Returns:
            dict[int, dict[str, AnswerDetail]]: Словарь {feedback_id: {question_type: AnswerDetail}}.
        """
        basics_by_feedback: dict[int, dict[str, AnswerDetail]] = {}
        for result in results:
            basics_by_feedback[result.feedback_id] = result.answers_basics
        return basics_by_feedback

    @skip_llm_call(default_return=([], [], None, None))
    async def analyze_feedbacks_batch(
        self,
        feedbacks: list[FeedbackInput],
        stage: str = "stage1",
    ) -> tuple[list[FeedbackResult], list[int], dict | None, str | None]:
        """
        Анализирует несколько отзывов за один LLM вызов.

        Args:
            feedbacks: Список FeedbackInput с данными отзывов.
            stage: Этап обработки (stage1 или stage2).

        Returns:
            tuple: (список результатов анализа отзывов, список ID проваленных, usage dict, reasoning_text).
        """
        if not feedbacks:
            return [], [], None, None

        prompt = self.build_batch_prompt(feedbacks, stage)
        return await self.execute_prompt(prompt)

    def build_batch_prompt(
        self,
        feedbacks: list[FeedbackInput],
        stage: str = "stage1",
    ) -> LlmPrompt:
        """
        Строит промпт для batch обработки без выполнения LLM.

        Позволяет получить готовый промпт для:
        - Динамического батчинга
        - Ручных LLM workflows

        Args:
            feedbacks: Список словарей с данными отзывов.
            stage: Этап обработки (stage1 или stage2).

        Returns:
            LlmPrompt: Готовый промпт для выполнения.
        """
        chunking_config = self._get_stage_config(stage)
        system = self._inject_common_preamble(chunking_config.get("system", ""))
        user_template = chunking_config.get("user_template", "")

        return self._prompt_builder.build_batch_prompt(
            feedbacks=feedbacks,
            stage=stage,
            system_prompt=system,
            user_template=user_template,
        )

    async def execute_prompt(
        self,
        prompt: LlmPrompt,
        model: str | None = None,
        temperature: float | None = None,
    ) -> tuple[list[FeedbackResult], list[int], dict | None, str | None]:
        """
        Выполняет предварительно построенный промпт с LLM.

        Args:
            prompt: Предварительно построенный промпт.
            model: Модель для использования (опционально).
            temperature: Температура генерации (опционально).

        Returns:
            tuple: (список результатов анализа отзывов, список ID проваленных, usage dict, reasoning_text).
        """
        stage = prompt.metadata.get("stage", "stage1")
        return await self._provider.execute_prompt(
            prompt=prompt,
            stage=stage,
            model=model,
            temperature=temperature,
        )

    def _get_stage_config(self, stage: str) -> dict:
        """
        Получает конфигурацию промптов для этапа.

        Args:
            stage: Этап обработки.

        Returns:
            dict: Конфигурация промптов.
        """
        if stage == "stage2":
            config = self._prompts.get("chunking_stage2", {})
            if config:
                return config

        config = self._prompts.get("chunking_stage1", {})
        if config:
            return config

        config = self._prompts.get("chunking_feedback", {})
        if config:
            return config

        return self._prompts.get("chunking", {})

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


class EmbeddingService:
    """
    Сервис для генерации векторных представлений текстов.

    Используется для создания эмбеддингов чанков и запросов
    для векторного поиска. Поддерживает инструкционные префиксы
    для улучшения качества эмбеддингов с моделью Qwen3-Embedding.

    Attributes:
        _provider: LLM провайдер.
    """

    def __init__(self, provider: LLMProvider | None = None) -> None:
        """
        Инициализирует сервис.

        Args:
            provider: LLM провайдер (опционально).
        """
        from app.llm.deepseek import get_llm_provider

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
    async def embed_texts(
        self, chunks: list[ChunkData], session: AsyncSession
    ) -> list[list[float]] | None:
        """
        Генерирует эмбеддинги для списка чанков.

        Args:
            chunks: Список чанков с metadata (text, chunk_type, chunk_id).
            session: Сессия БД для получения тем.

        Returns:
            list[list[float]] | None: Список векторных представлений или None если LLM отключён.
        """
        if not chunks:
            return []

        texts = [
            await format_chunk_for_embedding(
                chunk["text"], chunk["chunk_type"], chunk["chunk_id"], session
            )
            for chunk in chunks
        ]

        results = await self._provider.embed_batch(texts)
        return [r.embedding for r in results]
