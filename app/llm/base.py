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

TOOL_ANALYZE_FEEDBACKS = {
    "type": "function",
    "function": {
        "name": "analyze_feedbacks",
        "description": "Анализирует массив отзывов респондентов, разбивает каждый на чанки и возвращает структурированные метаданные.",
        "parameters": {
            "type": "object",
            "properties": {
                "feedbacks": {
                    "type": "array",
                    "description": "Массив результатов анализа — по одному объекту для каждого отзыва.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "feedback_id": {
                                "type": "number",
                                "description": "ID отзыва, к которому относятся все данные.",
                            },
                            "chunks": {
                                "type": "array",
                                "description": "Все чанки, полученные из всех ответов этого респондента.",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "chunk_id": {
                                            "type": "string",
                                            "description": "Уникальный ID чанка (просто строка, например 'chunk_1').",
                                        },
                                        "chunk_type": {
                                            "type": "string",
                                            "enum": [
                                                "vibe",
                                                "praise",
                                                "problem",
                                                "solution",
                                                "proposal",
                                            ],
                                        },
                                        "text": {
                                            "type": "string",
                                            "description": "Дословная цитата из ответа.",
                                        },
                                        "sentiment": {
                                            "type": "number",
                                            "description": "Тональность чанка от -1 до 1 с шагом 0.1.",
                                        },
                                        "topics": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                            "maxItems": 3,
                                            "description": "Конкретные темы чанка (до 3), извлечённые из текста.",
                                        },
                                        # related_chunk_ids и confidence временно отключены
                                        # (поиск связей между чанками перегружает LLM и ухудшает качество чанкинга)
                                        # "related_chunk_ids": {
                                        #     "type": "array",
                                        #     "items": {"type": "string"},
                                        #     "description": "ID чанков этого же отзыва, которые напрямую связаны с данным (например, problem → solution). Если связей нет, массив пуст.",
                                        # },
                                        # "confidence": {
                                        #     "type": "number",
                                        #     "minimum": 0,
                                        #     "maximum": 1,
                                        #     "description": "Уверенность в связи (0..1). Используй 3 уровня: 0.3 (низкая), 0.6 (средняя), 0.9 (высокая).",
                                        # },
                                    },
                                    "required": [
                                        "chunk_id",
                                        "chunk_type",
                                        "text",
                                        "sentiment",
                                        "topics",
                                        # "related_chunk_ids",  # отключено
                                        # "confidence",         # отключено
                                    ],
                                },
                            },
                            "answers_details": {
                                "type": "object",
                                "description": "Метаданные по каждому ответу. Ключи — типы ответов (vibe, praise, problem, solution, proposal).",
                                "additionalProperties": {
                                    "type": "object",
                                    "properties": {
                                        "headline": {
                                            "type": "string",
                                            "maxLength": 200,
                                            "description": "Короткий эмоциональный заголовок для этого ответа (до 10 слов).",
                                        },
                                        "sentiment": {
                                            "type": "number",
                                            "description": "Общая тональность всего ответа от -1 до 1.",
                                        },
                                        "is_detailed": {
                                            "type": "boolean",
                                            "description": "True, если ответ написан развёрнуто с деталями и примерами; false, если это краткий список или односложный ответ.",
                                        },
                                        "detailed_topics": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                            "description": "Темы, подробно раскрытые в этом ответе. Если ни одной, массив пуст.",
                                        },
                                    },
                                    "required": [
                                        "headline",
                                        "sentiment",
                                        "is_detailed",
                                        "detailed_topics",
                                    ],
                                },
                            },
                            "feedback_summary": {
                                "type": "object",
                                "description": "Сводная информация по всему отзыву.",
                                "properties": {
                                    "overall_sentiment": {
                                        "type": "number",
                                        "description": "Общая тональность всего отзыва от -1 до 1.",
                                    },
                                    "headline": {
                                        "type": "string",
                                        "maxLength": 200,
                                        "description": "Общий заголовок для всего отзыва (до 10 слов).",
                                    },
                                    "is_detailed": {
                                        "type": "boolean",
                                        "description": "True, если отзыв написан развёрнуто с деталями и примерами; false, если это краткий список или односложные ответы.",
                                    },
                                    "main_topics": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "maxItems": 2,
                                        "description": "1–2 самые важные темы всего отзыва (для быстрой навигации).",
                                    },
                                    "writing_style": {
                                        "type": ["string", "null"],
                                        "enum": [
                                            "эмоциональный",
                                            "сдержанный",
                                            "с юмором",
                                            "критичный",
                                            "восторженный",
                                            "фактологический",
                                            "телеграфный",
                                            None,
                                        ],
                                        "description": "Стиль написания отзыва.",
                                    },
                                    "detailed_topics_overall": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "description": "Темы, подробно раскрытые во всём отзыве.",
                                    },
                                },
                                "required": [
                                    "overall_sentiment",
                                    "headline",
                                    "is_detailed",
                                    "main_topics",
                                    "writing_style",
                                    "detailed_topics_overall",
                                ],
                            },
                        },
                        "required": [
                            "feedback_id",
                            "chunks",
                            "answers_details",
                            "feedback_summary",
                        ],
                    },
                },
            },
            "required": ["feedbacks"],
        },
    },
}


# Stage 1: Basic chunking (chunks, sentiment, is_detailed per answer)
TOOL_STAGE1_CHUNKING = {
    "type": "function",
    "function": {
        "name": "stage1_chunking",
        "description": "Выполняет базовое чанкирование отзывов: разбиение на чанки, определение тональности и развёрнутости каждого ответа.",
        "parameters": {
            "type": "object",
            "properties": {
                "feedbacks": {
                    "type": "array",
                    "description": "Массив отзывов для чанкирования.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "feedback_id": {
                                "type": "number",
                                "description": "ID отзыва.",
                            },
                            "chunks": {
                                "type": "array",
                                "description": "Массив чанков из всех ответов этого отзыва.",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "chunk_type": {
                                            "type": "string",
                                            "enum": [
                                                "vibe",
                                                "praise",
                                                "problem",
                                                "solution",
                                                "proposal",
                                            ],
                                        },
                                        "text": {
                                            "type": "string",
                                            "description": "Дословная цитата из ответа.",
                                        },
                                        "sentiment": {
                                            "type": "number",
                                            "description": "Тональность чанка от -1 до 1 с шагом 0.1.",
                                        },
                                        "topics": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                            "maxItems": 3,
                                            "description": "Темы чанка (до 3).",
                                        },
                                    },
                                    "required": [
                                        "chunk_type",
                                        "text",
                                        "sentiment",
                                        "topics",
                                    ],
                                },
                            },
                            "answers_basics": {
                                "type": "object",
                                "description": "Базовые метаданные для каждого ответа. Ключи — типы ответов (vibe, praise, problem, solution, proposal).",
                                "additionalProperties": {
                                    "type": "object",
                                    "properties": {
                                        "sentiment": {
                                            "type": "number",
                                            "description": "Общая тональность ответа от -1 до 1.",
                                        },
                                        "is_detailed": {
                                            "type": "boolean",
                                            "description": "True, если ответ развёрнутый (2+ связанных предложений), false если краткий.",
                                        },
                                    },
                                    "required": [
                                        "sentiment",
                                        "is_detailed",
                                    ],
                                },
                            },
                        },
                        "required": [
                            "feedback_id",
                            "chunks",
                            "answers_basics",
                        ],
                    },
                },
            },
            "required": ["feedbacks"],
        },
    },
}


# Stage 2: Enhanced analysis (headlines, detailed_topics, feedback_summary)
TOOL_STAGE2_ANALYSIS = {
    "type": "function",
    "function": {
        "name": "stage2_analysis",
        "description": "Выполняет детальный анализ отзывов: заголовки для развёрнутых ответов, главные темы и стиль всего отзыва.",
        "parameters": {
            "type": "object",
            "properties": {
                "feedbacks": {
                    "type": "array",
                    "description": "Массив отзывов для детального анализа.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "feedback_id": {
                                "type": "number",
                                "description": "ID отзыва.",
                            },
                            "answers_details": {
                                "type": "object",
                                "description": "Детальные метаданные для ответов. Для is_detailed=false возвращай headline=null, detailed_topics=[].",
                                "additionalProperties": {
                                    "type": "object",
                                    "properties": {
                                        "headline": {
                                            "type": ["string", "null"],
                                            "maxLength": 200,
                                            "description": "Эмоциональный заголовок ответа (до 10 слов). null для не-детальных ответов.",
                                        },
                                        "detailed_topics": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                            "description": "Темы, подробно раскрытые в ответе. Пустой массив для не-детальных ответов.",
                                        },
                                    },
                                },
                            },
                            "feedback_summary": {
                                "type": "object",
                                "description": "Сводная информация по всему отзыву.",
                                "properties": {
                                    "headline": {
                                        "type": "string",
                                        "maxLength": 200,
                                        "description": "Общий заголовок отзыва (до 10 слов).",
                                    },
                                    "main_topics": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                        "maxItems": 2,
                                        "description": "1-2 главные темы отзыва.",
                                    },
                                    "writing_style": {
                                        "type": ["string", "null"],
                                        "enum": [
                                            "эмоциональный",
                                            "сдержанный",
                                            "с юмором",
                                            "критичный",
                                            "восторженный",
                                            "фактологический",
                                            "телеграфный",
                                            None,
                                        ],
                                        "description": "Стиль написания отзыва.",
                                    },
                                    "overall_sentiment": {
                                        "type": "number",
                                        "description": "Общая тональность отзыва от -1 до 1.",
                                    },
                                },
                                "required": [
                                    "headline",
                                    "main_topics",
                                    "writing_style",
                                    "overall_sentiment",
                                ],
                            },
                        },
                        "required": [
                            "feedback_id",
                            "answers_details",
                            "feedback_summary",
                        ],
                    },
                },
            },
            "required": ["feedbacks"],
        },
    },
}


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
        confidence: Уверенность в связи (0-1).
    """

    chunk_id: str
    text: str
    sentiment: float
    topics: list[str]
    chunk_type: str
    related_chunk_ids: list[str] = field(default_factory=list)
    confidence: float = 1.0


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
        feedbacks: list[dict],
        system_prompt: str,
        user_template: str,
    ) -> list[FeedbackResult]:
        """
        Анализирует целые отзывы за один LLM вызов.

        Args:
            feedbacks: Список словарей с данными отзывов (id, year, age, answers, etc.).
            system_prompt: Системный промпт с инструкциями.
            user_template: Шаблон пользовательского промпта.

        Returns:
            list[FeedbackResult]: Список результатов анализа отзывов.
        """
        pass
