"""
Тесты для Pydantic схем и парсера ответов LLM.
"""

import pytest
from pydantic import ValidationError

from app.db.dto import AnswerTexts, FeedbackInput
from app.llm.base import AnswerDetail, ChunkResult, FeedbackResult, FeedbackSummary
from app.llm.deepseek.response_parser import (
    build_feedback_result,
    build_feedback_result_from_validated,
    parse_feedbacks_results,
    validate_batch_response,
)
from app.llm.deepseek.schemas import (
    AnswerDetailResponse,
    BatchResponse,
    ChunkResponse,
    FeedbackResponse,
    FeedbackSummaryResponse,
)
from app.llm.deepseek.schemas import (
    AnswerDetailResponse,
    BatchResponse,
    ChunkResponse,
    FeedbackResponse,
    FeedbackSummaryResponse,
)


class TestChunkResponse:
    """Тесты для ChunkResponse модели."""

    def test_valid_chunk(self):
        """Тест валидного чанка."""
        chunk = ChunkResponse(
            chunk_type="praise",
            text="Отличная атмосфера",
            sentiment=0.8,
            topics=["атмосфера", "персонал"],
        )

        assert chunk.chunk_type == "praise"
        assert chunk.sentiment == 0.8
        assert len(chunk.topics) == 2

    def test_sentiment_bounds(self):
        """Тест границ тональности."""
        chunk_min = ChunkResponse(chunk_type="problem", text="Ужасно", sentiment=-1.0)
        chunk_max = ChunkResponse(chunk_type="praise", text="Отлично", sentiment=1.0)

        assert chunk_min.sentiment == -1.0
        assert chunk_max.sentiment == 1.0

        with pytest.raises(ValidationError):
            ChunkResponse(chunk_type="test", text="test", sentiment=1.5)

        with pytest.raises(ValidationError):
            ChunkResponse(chunk_type="test", text="test", sentiment=-1.5)

    def test_topics_max_length_validation(self):
        """Тест ограничения количества тем (валидация)."""
        with pytest.raises(ValidationError) as exc_info:
            ChunkResponse(
                chunk_type="vibe",
                text="text",
                sentiment=0.5,
                topics=["тема1", "тема2", "тема3", "тема4", "тема5"],
            )

        assert "at most 3 items" in str(exc_info.value)

    def test_empty_topics(self):
        """Тест пустых тем."""
        chunk = ChunkResponse(chunk_type="test", text="text", sentiment=0.0, topics=[])
        assert chunk.topics == []

        chunk2 = ChunkResponse(chunk_type="test", text="text", sentiment=0.0, topics=["", "  "])
        assert chunk2.topics == []

    def test_confidence_bounds(self):
        """Тест границ уверенности."""
        chunk = ChunkResponse(chunk_type="test", text="text", sentiment=0.0, confidence=0.75)
        assert chunk.confidence == 0.75

        with pytest.raises(ValidationError):
            ChunkResponse(chunk_type="test", text="text", sentiment=0.0, confidence=1.5)


class TestAnswerDetailResponse:
    """Тесты для AnswerDetailResponse модели."""

    def test_valid_detail(self):
        """Тест валидной детали."""
        detail = AnswerDetailResponse(
            headline="Заголовок",
            sentiment=0.6,
            is_detailed=True,
            detailed_topics=["тема1", "тема2"],
        )

        assert detail.headline == "Заголовок"
        assert detail.sentiment == 0.6
        assert detail.is_detailed is True
        assert len(detail.detailed_topics) == 2

    def test_optional_fields(self):
        """Тест опциональных полей."""
        detail = AnswerDetailResponse()

        assert detail.headline is None
        assert detail.sentiment == 0.0
        assert detail.is_detailed is True
        assert detail.detailed_topics == []


class TestFeedbackSummaryResponse:
    """Тесты для FeedbackSummaryResponse модели."""

    def test_valid_summary(self):
        """Тест валидной сводки."""
        summary = FeedbackSummaryResponse(
            overall_sentiment=0.7,
            headline="Главный заголовок",
            is_detailed=True,
            main_topics=["тема1", "тема2"],
            writing_style="эмоциональный",
            detailed_topics_overall=["тема1", "тема2", "тема3"],
        )

        assert summary.overall_sentiment == 0.7
        assert summary.headline == "Главный заголовок"
        assert len(summary.main_topics) == 2
        assert len(summary.detailed_topics_overall) == 3

    def test_main_topics_max_length_validation(self):
        """Тест ограничения количества основных тем (валидация)."""
        with pytest.raises(ValidationError) as exc_info:
            FeedbackSummaryResponse(
                overall_sentiment=0.0,
                main_topics=["тема1", "тема2", "тема3", "тема4"],
            )

        assert "at most 2 items" in str(exc_info.value)


class TestFeedbackResponse:
    """Тесты для FeedbackResponse модели."""

    def test_valid_feedback(self):
        """Тест валидного отзыва."""
        feedback = FeedbackResponse(
            feedback_id=1,
            chunks=[
                ChunkResponse(chunk_type="praise", text="Отлично", sentiment=0.9, topics=["сервис"])
            ],
            answers_details={
                "praise": AnswerDetailResponse(headline="Хороший сервис", sentiment=0.9)
            },
            feedback_summary=FeedbackSummaryResponse(overall_sentiment=0.9),
        )

        assert feedback.feedback_id == 1
        assert len(feedback.chunks) == 1
        assert "praise" in feedback.answers_details

    def test_feedback_id_positive(self):
        """Тест положительности feedback_id."""
        with pytest.raises(ValidationError):
            FeedbackResponse(feedback_id=0)

        with pytest.raises(ValidationError):
            FeedbackResponse(feedback_id=-1)


class TestBatchResponse:
    """Тесты для BatchResponse модели."""

    def test_valid_batch(self):
        """Тест валидного пакета."""
        batch = BatchResponse(
            feedbacks=[
                FeedbackResponse(feedback_id=1, chunks=[]),
                FeedbackResponse(feedback_id=2, chunks=[]),
            ]
        )

        assert len(batch.feedbacks) == 2

    def test_empty_batch(self):
        """Тест пустого пакета."""
        batch = BatchResponse()
        assert len(batch.feedbacks) == 0


class TestValidateBatchResponse:
    """Тесты для validate_batch_response."""

    def test_valid_raw_data(self):
        """Тест валидных сырых данных."""
        raw_data = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "Отличная атмосфера",
                            "sentiment": 0.8,
                            "topics": ["атмосфера"],
                        }
                    ],
                }
            ]
        }

        validated = validate_batch_response(raw_data)
        assert validated is not None
        assert len(validated.feedbacks) == 1
        assert validated.feedbacks[0].feedback_id == 1

    def test_invalid_sentiment(self):
        """Тест невалидной тональности."""
        raw_data = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "text",
                            "sentiment": 2.0,  # Недопустимое значение
                            "topics": [],
                        }
                    ],
                }
            ]
        }

        validated = validate_batch_response(raw_data)
        assert validated is None

    def test_missing_feedback_id(self):
        """Тест отсутствующего feedback_id."""
        raw_data = {
            "feedbacks": [
                {
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "text",
                            "sentiment": 0.5,
                            "topics": [],
                        }
                    ]
                }
            ]
        }

        validated = validate_batch_response(raw_data)
        assert validated is None


class TestBuildFeedbackResultFromValidated:
    """Тесты для build_feedback_result_from_validated."""

    def test_conversion(self):
        """Тест конвертации валидированной модели в FeedbackResult."""
        validated_fb = FeedbackResponse(
            feedback_id=1,
            chunks=[
                ChunkResponse(
                    chunk_type="praise",
                    text="Отличная атмосфера",
                    sentiment=0.8,
                    topics=["атмосфера", "персонал"],
                    chunk_id="chunk_1",
                    confidence=0.9,
                )
            ],
            answers_details={
                "praise": AnswerDetailResponse(
                    headline="Хороший сервис",
                    sentiment=0.8,
                    is_detailed=True,
                    detailed_topics=["сервис", "атмосфера"],
                )
            },
            feedback_summary=FeedbackSummaryResponse(
                overall_sentiment=0.75,
                headline="В целом хорошо",
                is_detailed=True,
                main_topics=["атмосфера", "сервис"],
                writing_style="эмоциональный",
            ),
        )

        fb_input = FeedbackInput(
            feedback_id=1,
            year=2025,
            answers=AnswerTexts(praise="Отличная атмосфера"),
            age="25-34",
            occupation="IT",
            answers_basics={"praise": {"sentiment": 0.8, "is_detailed": True}},
        )

        result = build_feedback_result_from_validated(validated_fb, fb_input)

        assert isinstance(result, FeedbackResult)
        assert result.feedback_id == 1
        assert len(result.chunks) == 1
        assert result.chunks[0].text == "Отличная атмосфера"
        assert result.chunks[0].sentiment == 0.8
        assert "атмосфера" in result.chunks[0].topics
        assert "praise" in result.answers_details
        assert result.answers_details["praise"].headline == "Хороший сервис"
        assert result.feedback_summary.overall_sentiment == 0.75


class TestParseFeedbacksResults:
    """Тесты для parse_feedbacks_results."""

    def test_with_pydantic_validation(self):
        """Тест с Pydantic валидацией."""
        parsed_result = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "Отличная работа",
                            "sentiment": 0.9,
                            "topics": ["работа"],
                        }
                    ],
                }
            ]
        }

        fb_input = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(praise="Отличная работа"),
            )
        ]

        results = parse_feedbacks_results(
            parsed_result=parsed_result,
            feedbacks_input=fb_input,
            use_pydantic_validation=True,
        )

        assert len(results) == 1
        assert results[0].feedback_id == 1
        assert len(results[0].chunks) == 1

    def test_without_pydantic_validation(self):
        """Тест без Pydantic валидации (fallback)."""
        parsed_result = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_type": "problem",
                            "text": "Долгая загрузка",
                            "sentiment": -0.6,
                            "topics": ["производительность"],
                        }
                    ],
                }
            ]
        }

        fb_input = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(problem="Долгая загрузка"),
            )
        ]

        results = parse_feedbacks_results(
            parsed_result=parsed_result,
            feedbacks_input=fb_input,
            use_pydantic_validation=False,
        )

        assert len(results) == 1
        assert results[0].chunks[0].chunk_type == "problem"
        assert results[0].chunks[0].sentiment == -0.6

    def test_empty_result(self):
        """Тест пустого результата."""
        fb_input = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(),
            )
        ]

        results = parse_feedbacks_results(
            parsed_result=None,
            feedbacks_input=fb_input,
        )

        assert len(results) == 0

    def test_feedbacks_not_array(self):
        """Тест когда feedbacks не массив."""
        parsed_result = {"feedbacks": "not_array"}

        fb_input = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(),
            )
        ]

        results = parse_feedbacks_results(
            parsed_result=parsed_result,
            feedbacks_input=fb_input,
        )

        assert len(results) == 0
