"""
Pydantic v2 модели для валидации LLM-ответов.

Разделены по этапам обработки (Stage 1 и Stage 2) для обеспечения 
консистентности и точности ответов LLM.
"""

from typing import Any
from pydantic import BaseModel, Field, field_validator, validator


def _ensure_list_of_strings(v: Any) -> list[str]:
    """Вспомогательная функция для приведения данных к списку строк."""
    if isinstance(v, str):
        if "," in v:
            return [i.strip() for i in v.split(",") if i.strip()]
        return [v.strip()] if v.strip() else []
    if isinstance(v, list):
        return [str(i).strip() for i in v if i and str(i).strip()]
    if v is None:
        return []
    return [str(v).strip()]


class ChunkResponse(BaseModel):
    """Модель чанка (Stage 1)."""
    chunk_type: str = Field(..., description="Тип чанка (praise, problem, proposal, solution, vibe)")
    text: str = Field(..., description="Дословная цитата из ответа")
    sentiment: float = Field(..., ge=-1.0, le=1.0, description="Тональность от -1 до 1")
    topics: list[str] = Field(default_factory=list, description="Темы чанка (до 3)")
    chunk_id: str | None = Field(default=None, description="Опциональный ID")
    related_chunk_ids: list[str] = Field(default_factory=list, description="Связанные чанки")

    @validator("topics", "related_chunk_ids", pre=True)
    @classmethod
    def ensure_list(cls, v: Any) -> list[str]:
        return _ensure_list_of_strings(v)


class AnswerBasicResponse(BaseModel):
    """Базовые метаданные ответа (Stage 1)."""
    sentiment: float = Field(..., ge=-1.0, le=1.0, description="Тональность ответа")
    is_detailed: bool = Field(..., description="Развёрнутость ответа")


class AnswerDetailResponse(BaseModel):
    """Детали ответа (Stage 2)."""
    headline: str | None = Field(None, description="Эмоциональный заголовок")
    sentiment: float = Field(0.0, ge=-1.0, le=1.0)
    is_detailed: bool = Field(True)
    detailed_topics: list[str] = Field(default_factory=list, description="Детальные темы")

    @validator("detailed_topics", pre=True)
    @classmethod
    def ensure_list(cls, v: Any) -> list[str]:
        return _ensure_list_of_strings(v)


class FeedbackSummaryResponse(BaseModel):
    """Сводка по отзыву (Stage 2)."""
    overall_sentiment: float = Field(..., ge=-1.0, le=1.0)
    headline: str | None = Field(None, description="Заголовок всего отзыва")
    is_detailed: bool = Field(True)
    main_topics: list[str] = Field(..., description="1-2 главные темы")
    writing_style: str | None = Field(None, description="Стиль написания")
    detailed_topics_overall: list[str] = Field(default_factory=list)

    @validator("main_topics", "detailed_topics_overall", pre=True)
    @classmethod
    def ensure_list(cls, v: Any) -> list[str]:
        return _ensure_list_of_strings(v)


# --- Stage 1 Responses ---

class Stage1FeedbackResponse(BaseModel):
    """Результат Stage 1 для одного отзыва."""
    feedback_id: int = Field(..., gt=0)
    chunks: list[ChunkResponse] = Field(..., description="Список семантических чанков")
    answers_basics: dict[str, AnswerBasicResponse] = Field(..., description="Базовая инфо по вопросам")


class Stage1BatchResponse(BaseModel):
    """Батч для Stage 1."""
    feedbacks: list[Stage1FeedbackResponse]


# --- Stage 2 Responses ---

class Stage2FeedbackResponse(BaseModel):
    """Результат Stage 2 для одного отзыва."""
    feedback_id: int = Field(..., gt=0)
    answers_details: dict[str, AnswerDetailResponse] = Field(..., description="Заголовки и темы ответов")
    feedback_summary: FeedbackSummaryResponse = Field(..., description="Общая сводка")


class Stage2BatchResponse(BaseModel):
    """Батч для Stage 2."""
    feedbacks: list[Stage2FeedbackResponse]


# Для обратной совместимости парсера
class FeedbackResponse(BaseModel):
    """Универсальная модель для парсинга (используется в build_feedback_result)."""
    feedback_id: int = Field(..., gt=0)
    chunks: list[ChunkResponse] = Field(default_factory=list)
    answers_basics: dict[str, AnswerBasicResponse] = Field(default_factory=dict)
    answers_details: dict[str, AnswerDetailResponse] = Field(default_factory=dict)
    feedback_summary: FeedbackSummaryResponse | None = None


class BatchResponse(BaseModel):
    """Универсальный батч для парсера."""
    feedbacks: list[FeedbackResponse]
