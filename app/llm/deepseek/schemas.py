"""
Pydantic v2 модели для валидации LLM-ответов.

Используются для строгой валидации JSON-ответов от DeepSeek API
после function calling.

Classes:
    ChunkResponse: Валидация чанка.
    AnswerBasicResponse: Валидация базовых метаданных ответа.
    AnswerDetailResponse: Валидация деталей ответа.
    FeedbackSummaryResponse: Валидация сводки по отзыву.
    FeedbackResponse: Валидация результата анализа отзыва.
    BatchResponse: Валидация пакетного ответа (несколько отзывов).
"""

from pydantic import BaseModel, Field, field_validator


class ChunkResponse(BaseModel):
    """
    Модель для валидации чанка в ответе LLM.

    Attributes:
        chunk_type: Тип чанка (praise, problem, proposal, solution, vibe).
        text: Текст чанка.
        sentiment: Тональность от -1.0 до 1.0.
        topics: Список тем (максимум 3, из промпта).
        chunk_id: Опциональный идентификатор чанка.
        related_chunk_ids: Связанные чанки.
    """

    chunk_type: str = Field(..., description="Тип чанка")
    text: str = Field(..., description="Текст чанка")
    sentiment: float = Field(..., ge=-1.0, le=1.0, description="Тональность")
    topics: list[str] = Field(default_factory=list, max_length=3, description="Темы")
    chunk_id: str | None = Field(default=None, description="Идентификатор чанка")
    related_chunk_ids: list[str] = Field(default_factory=list, description="Связанные чанки")

    @field_validator("topics")
    @classmethod
    def validate_topics(cls, v: list[str]) -> list[str]:
        """Валидирует список тем: не пустые строки, максимум 3."""
        if not v:
            return []
        filtered = [topic.strip() for topic in v if topic and topic.strip()]
        return filtered[:3]


class AnswerDetailResponse(BaseModel):
    """
    Модель для валидации деталей ответа (headline, detailed_topics).

    Attributes:
        headline: Заголовок ответа.
        sentiment: Тональность ответа.
        is_detailed: Развёрнутость ответа.
        detailed_topics: Подробные темы.
    """

    headline: str | None = Field(default=None, description="Заголовок")
    sentiment: float = Field(default=0.0, ge=-1.0, le=1.0, description="Тональность")
    is_detailed: bool = Field(default=True, description="Развёрнутость")
    detailed_topics: list[str] = Field(default_factory=list, description="Подробные темы")

    @field_validator("detailed_topics")
    @classmethod
    def validate_detailed_topics(cls, v: list[str]) -> list[str]:
        """Валидирует подробные темы: не пустые строки."""
        if not v:
            return []
        return [topic.strip() for topic in v if topic and topic.strip()]


class AnswerBasicResponse(BaseModel):
    """
    Модель для валидации базовых метаданных ответа (is_detailed, sentiment).

    Attributes:
        sentiment: Тональность ответа.
        is_detailed: Развёрнутость ответа.
    """

    sentiment: float = Field(default=0.0, ge=-1.0, le=1.0, description="Тональность")
    is_detailed: bool = Field(default=True, description="Развёрнутость")


class FeedbackSummaryResponse(BaseModel):
    """
    Модель для валидации сводки по отзыву.

    Attributes:
        overall_sentiment: Общая тональность отзыва.
        headline: Главный заголовок.
        is_detailed: Развёрнутость сводки.
        main_topics: Основные темы (максимум 2).
        writing_style: Стиль написания.
        detailed_topics_overall: Подробные темы по всему отзыву.
    """

    overall_sentiment: float = Field(default=0.0, ge=-1.0, le=1.0, description="Тональность")
    headline: str | None = Field(default=None, description="Заголовок")
    is_detailed: bool = Field(default=True, description="Развёрнутость")
    main_topics: list[str] = Field(default_factory=list, max_length=2, description="Темы")
    writing_style: str | None = Field(default=None, description="Стиль")
    detailed_topics_overall: list[str] = Field(
        default_factory=list, description="Подробные темы по всему отзыву"
    )

    @field_validator("main_topics")
    @classmethod
    def validate_main_topics(cls, v: list[str]) -> list[str]:
        """Валидирует основные темы: не пустые строки, максимум 2."""
        if not v:
            return []
        filtered = [topic.strip() for topic in v if topic and topic.strip()]
        return filtered[:2]

    @field_validator("detailed_topics_overall")
    @classmethod
    def validate_detailed_topics_overall(cls, v: list[str]) -> list[str]:
        """Валидирует подробные темы: не пустые строки."""
        if not v:
            return []
        return [topic.strip() for topic in v if topic and topic.strip()]


class FeedbackResponse(BaseModel):
    """
    Модель для валидации результата анализа одного отзыва.

    Attributes:
        feedback_id: ID отзыва.
        chunks: Список чанков.
        answers_basics: Базовые метаданные ответов (sentiment, is_detailed) из stage1.
        answers_details: Детали по типам ответов.
        feedback_summary: Сводка по отзыву.
    """

    feedback_id: int = Field(..., gt=0, description="ID отзыва")
    chunks: list[ChunkResponse] = Field(default_factory=list, description="Чанки")
    answers_basics: dict[str, AnswerBasicResponse] = Field(
        default_factory=dict, description="Базовые метаданные ответов"
    )
    answers_details: dict[str, AnswerDetailResponse] = Field(
        default_factory=dict, description="Детали ответов"
    )
    feedback_summary: FeedbackSummaryResponse = Field(
        default_factory=FeedbackSummaryResponse, description="Сводка"
    )


class BatchResponse(BaseModel):
    """
    Модель для валидации пакетного ответа (несколько отзывов).

    Attributes:
        feedbacks: Список результатов анализа отзывов.
    """

    feedbacks: list[FeedbackResponse] = Field(default_factory=list, description="Отзывы")

    @field_validator("feedbacks")
    @classmethod
    def validate_feedbacks(cls, v: list[FeedbackResponse]) -> list[FeedbackResponse]:
        """Валидирует список отзывов: не пустой."""
        return v if v else []
