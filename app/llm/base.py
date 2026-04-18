"""
Абстрактные интерфейсы для LLM провайдеров.

Содержит базовые классы и dataclasses для работы с различными
LLM провайдерами (DeepSeek, OpenAI и др.). Позволяет легко
добавлять новые провайдеры без изменения бизнес-логики.

Classes:
    LLMProvider: Абстрактный базовый класс для LLM провайдеров.

Dataclasses:
    ChunkResult: Результат разбиения ответа на чанки.
    FeedbackResult: Результат анализа всего отзыва.
    AnswerDetail: Метаданные для одного ответа.
    EmbeddingResult: Результат генерации эмбеддинга.
    ChatMessage: Сообщение для чата.
    ChatResult: Результат чата с LLM.

Constants:
    TOOL_ANALYZE_FEEDBACKS: Schema для function calling анализа нескольких отзывов.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.db.dto import FeedbackInput
from app.llm.deepseek.schemas import BatchResponse

# Автоматически генерируем схемы инструментов из Pydantic моделей
TOOL_ANALYZE_FEEDBACKS = {
    "type": "function",
    "function": {
        "name": "analyze_feedbacks",
        "description": "Анализирует массив отзывов респондентов, разбивает каждый на чанки и возвращает структурированные метаданные.",
        "parameters": BatchResponse.model_json_schema()
    },
}

# Stage 1: Basic chunking
TOOL_STAGE1_CHUNKING = TOOL_ANALYZE_FEEDBACKS

# Stage 2: Enhanced analysis
TOOL_STAGE2_ANALYSIS = TOOL_ANALYZE_FEEDBACKS


@dataclass
class ChunkResult:
    """
    Результат разбиения отзыва на смысловые чанки.

    Attributes:
        chunk_id: Локальный ID чанка в рамках отзыва (p1, s1, etc.).
        text: Текст чанка.
        sentiment: Сентимент (-1.0 до 1.0).
        topics: Список тем на русском языке (до 3).
        chunk_type: Тип чанка (vibe/praise/problem/solution/proposal).
        related_chunk_ids: ID связанных чанков в рамках того же отзыва.
    """

    chunk_id: str
    text: str
    sentiment: float
    topics: list[str]
    chunk_type: str
    related_chunk_ids: list[str] = field(default_factory=list)


@dataclass
class AnswerDetail:
    """
    Метаданные для одного ответа на вопрос.

    Attributes:
        chunk_type: Тип ответа (vibe/praise/problem/solution/proposal).
        headline: Эмоциональный заголовок ответа.
        sentiment: Общая тональность ответа (-1.0 до 1.0).
        is_detailed: Развёрнутый ответ или краткий список.
        detailed_topics: Темы, подробно раскрытые в ответе.
    """

    chunk_type: str
    headline: str
    sentiment: float
    is_detailed: bool
    detailed_topics: list[str] = field(default_factory=list)


@dataclass
class FeedbackSummary:
    """
    Сводка по всему отзыву.

    Attributes:
        overall_sentiment: Общая тональность (-1.0 до 1.0).
        headline: Общий заголовок (до 10 слов).
        is_detailed: Развёрнутый отзыв или краткий список.
        main_topics: 1-2 главные темы.
        writing_style: Стиль написания.
        detailed_topics_overall: Все подробно раскрытые темы.
    """

    overall_sentiment: float
    headline: str
    is_detailed: bool
    main_topics: list[str] = field(default_factory=list)
    writing_style: str | None = None
    detailed_topics_overall: list[str] = field(default_factory=list)


@dataclass
class FeedbackResult:
    """
    Результат анализа всего отзыва.

    Attributes:
        feedback_id: ID отзыва.
        chunks: Список чанков.
        answers_details: Метаданные ответов (headline, detailed_topics) из stage2.
        feedback_summary: Сводка по отзыву.
        answers_basics: Базовые метаданные ответов (sentiment, is_detailed) из stage1.
    """

    feedback_id: int
    chunks: list[ChunkResult]
    answers_details: dict[str, AnswerDetail]
    feedback_summary: FeedbackSummary
    answers_basics: dict[str, dict] = field(
        default_factory=dict
    )  # {question_type: {sentiment, is_detailed}}


@dataclass
class EmbeddingResult:
    """
    Результат генерации векторного представления текста.

    Attributes:
        embedding: Список чисел (вектор).
        model: Название модели, которая использовалась.
    """

    embedding: list[float]
    model: str


@dataclass
class ChatMessage:
    """
    Сообщение для чата с LLM.

    Attributes:
        role: Роль (system/user/assistant).
        content: Текст сообщения.
    """

    role: str
    content: str


@dataclass
class ChatResult:
    """
    Результат ответа от LLM.

    Attributes:
        content: Текст ответа.
        model: Название использованной модели.
        usage: Словарь с информацией об использовании токенов.
    """

    content: str
    model: str
    usage: dict


class LLMProvider(ABC):
    """
    Абстрактный базовый класс для LLM провайдеров.

    Определяет интерфейс для взаимодействия с различными LLM API.
    Реализации должны предоставлять методы для:
    - Чат-взаимодействия
    - Генерации эмбеддингов
    - Анализа целых отзывов

    Example:
        class DeepSeekProvider(LLMProvider):
            async def chat(self, messages, system_prompt=None):
                ...
    """

    @abstractmethod
    async def chat(
        self,
        messages: list[ChatMessage],
        system_prompt: str | None = None,
        temperature: float = 0.7,
    ) -> ChatResult:
        """
        Отправляет сообщения в LLM и получает ответ.

        Args:
            messages: Список сообщений для контекста.
            system_prompt: Системный промпт (опционально).
            temperature: Температура генерации (0.0 - 2.0).

        Returns:
            ChatResult: Ответ от LLM.
        """
        pass

    @abstractmethod
    async def embed(self, text: str) -> EmbeddingResult:
        """
        Генерирует векторное представление текста.

        Args:
            text: Текст для векторизации.

        Returns:
            EmbeddingResult: Векторное представление.
        """
        pass

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        """
        Генерирует векторные представления для списка текстов.

        Args:
            texts: Список текстов для векторизации.

        Returns:
            list[EmbeddingResult]: Список векторных представлений.
        """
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
        """
        Анализирует целые отзывы за один LLM вызов.

        Args:
            feedbacks: Список FeedbackInput с данными отзывов.
            system_prompt: Системный промпт с инструкциями.
            user_template: Шаблон пользовательского промпта.
            stage: Этап обработки (stage1, stage2).
            tool_schema: Кастомная схема для function calling.

        Returns:
            tuple: (список успешных результатов, список ID не прошедших валидацию).
        """
        pass
