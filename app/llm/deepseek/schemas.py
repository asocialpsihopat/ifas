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


from typing import Any

from pydantic import BaseModel, Field, field_validator, validator


def _ensure_list_of_strings(v: Any) -> list[str]:
    """Вспомогательная функция для приведения данных к списку строк."""
    if isinstance(v, str):
        # Если пришла строка, пробуем разделить по запятой
        if "," in v:
            return [i.strip() for i in v.split(",") if i.strip()]
        return [v.strip()] if v.strip() else []
    if isinstance(v, list):
        return [str(i).strip() for i in v if i and str(i).strip()]
    if v is None:
        return []
    return [str(v).strip()]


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
    topics: list[str] = Field(default_factory=list, description="Темы")
    chunk_id: str | None = Field(default=None, description="Идентификатор чанка")
    related_chunk_ids: list[str] = Field(default_factory=list, description="Связанные чанки")

    @validator("topics", pre=True)
    @classmethod
    def ensure_topics_list(cls, v: Any) -> list[str]:
        """Обеспечивает, что темы всегда являются списком строк."""
        return _ensure_list_of_strings(v)

    @validator("related_chunk_ids", pre=True)
    @classmethod
    def ensure_related_ids_list(cls, v: Any) -> list[str]:
        """Обеспечивает, что IDs всегда являются списком строк."""
        return _ensure_list_of_strings(v)

    @field_validator("topics")
    @classmethod
    def validate_topics(cls, v: list[str]) -> list[str]:
        """Валидирует список тем: не пустые строки."""
        return [topic.strip() for topic in v if topic and topic.strip()]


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

    @validator("detailed_topics", pre=True)
    @classmethod
    def ensure_detailed_topics_list(cls, v: Any) -> list[str]:
        """Обеспечивает, что темы всегда являются списком строк."""
        return _ensure_list_of_strings(v)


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
    main_topics: list[str] = Field(default_factory=list, description="Темы")
    writing_style: str | None = Field(default=None, description="Стиль")
    detailed_topics_overall: list[str] = Field(
        default_factory=list, description="Подробные темы по всему отзыву"
    )

    @validator("main_topics", pre=True)
    @classmethod
    def ensure_main_topics_list(cls, v: Any) -> list[str]:
        """Обеспечивает, что темы всегда являются списком строк."""
        return _ensure_list_of_strings(v)

    @validator("detailed_topics_overall", pre=True)
    @classmethod
    def ensure_detailed_overall_list(cls, v: Any) -> list[str]:
        """Обеспечивает, что темы всегда являются списком строк."""
        return _ensure_list_of_strings(v)

    @field_validator("main_topics")
    @classmethod
    def validate_main_topics(cls, v: list[str]) -> list[str]:
        """Валидирует основные темы: не пустые строки."""
        return [topic.strip() for topic in v if topic and topic.strip()]

    @field_validator("detailed_topics_overall")
    @classmethod
    def validate_detailed_topics_overall(cls, v: list[str]) -> list[str]:
        """Валидирует подробные темы: не пустые строки."""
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
