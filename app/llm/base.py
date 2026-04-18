"""
Абстрактные интерфейсы для LLM провайдеров.

Содержит базовые классы и dataclasses для работы с различными
LLM провайдерами.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.db.dto import FeedbackInput
from app.llm.schemas import Stage1BatchResponse, Stage2BatchResponse

# Stage 1: Basic chunking
TOOL_STAGE1_CHUNKING = {
    "type": "function",
    "function": {
        "name": "stage1_chunking",
        "description": "Базовое чанкирование отзывов: разбиение на чанки и сентимент ответов.",
        "parameters": Stage1BatchResponse.model_json_schema()
    },
}

# Stage 2: Enhanced analysis
TOOL_STAGE2_ANALYSIS = {
    "type": "function",
    "function": {
        "name": "stage2_analysis",
        "description": "Детальный анализ: заголовки ответов, детальные темы и общая сводка.",
        "parameters": Stage2BatchResponse.model_json_schema()
    },
}

# Оставляем для совместимости, если где-то используется в коде
TOOL_ANALYZE_FEEDBACKS = TOOL_STAGE1_CHUNKING


@dataclass
class ChunkResult:
    chunk_id: str
    text: str
    sentiment: float
    topics: list[str]
    chunk_type: str
    related_chunk_ids: list[str] = field(default_factory=list)


@dataclass
class AnswerDetail:
    chunk_type: str
    headline: str | None
    sentiment: float
    is_detailed: bool
    detailed_topics: list[str] = field(default_factory=list)


@dataclass
class FeedbackSummary:
    overall_sentiment: float
    headline: str | None
    is_detailed: bool
    main_topics: list[str] = field(default_factory=list)
    writing_style: str | None = None
    detailed_topics_overall: list[str] = field(default_factory=list)


@dataclass
class FeedbackResult:
    feedback_id: int
    chunks: list[ChunkResult]
    answers_details: dict[str, AnswerDetail]
    feedback_summary: FeedbackSummary
    answers_basics: dict[str, dict] = field(default_factory=dict)


@dataclass
class EmbeddingResult:
    embedding: list[float]
    model: str


@dataclass
class ChatMessage:
    role: str
    content: str


@dataclass
class ChatResult:
    content: str
    model: str
    usage: dict


class LLMProvider(ABC):
    @abstractmethod
    async def chat(self, messages: list[ChatMessage], system_prompt: str | None = None, temperature: float = 0.7) -> ChatResult:
        pass

    @abstractmethod
    async def embed(self, text: str) -> EmbeddingResult:
        pass

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        pass

    @abstractmethod
    async def analyze_feedbacks(
        self,
        feedbacks: list[FeedbackInput],
        system_prompt: str,
        user_template: str,
        stage: str | None = None,
        tool_schema: dict | None = None,
    ) -> tuple[list[FeedbackResult], list[int]]:
        pass

    @abstractmethod
    async def execute_prompt(
        self,
        prompt: Any,
        stage: str = "stage1",
        model: str | None = None,
        temperature: float | None = None,
    ) -> tuple[list[FeedbackResult], list[int]]:
        pass
