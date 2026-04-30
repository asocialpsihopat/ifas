"""
Тесты для parse_feedbacks_results_v2 с поддержкой Stage1 и Stage2.

Проверяют:
- Валидацию Stage1 ответов (с chunks)
- Валидацию Stage2 ответов (с answers_details и feedback_summary)
- Корректное построение FeedbackResult
- Обработку ошибок валидации
"""

import pytest
from pydantic import ValidationError

from app.llm.deepseek.response_parser import (
    parse_feedbacks_results_v2,
    build_feedback_result_from_stage2,
)
from app.llm.schemas import Stage1FeedbackResponse, Stage2FeedbackResponse


class TestParseFeedbacksResultsV2Stage1:
    """Тесты для Stage1 (chunking)."""

    def test_valid_stage1_response(self):
        """Успешный парсинг Stage1 ответа с chunks."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "Отлично!",
                            "sentiment": 0.8,
                            "topics": ["атмосфера"],
                        }
                    ],
                    "answers_basics": {
                        "praise": {"sentiment": 0.8, "is_detailed": True}
                    },
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1, "answers_basics": {}}]

        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage1")

        assert len(success) == 1
        assert success[0].feedback_id == 1
        assert len(success[0].chunks) == 1
        assert success[0].chunks[0].chunk_type == "praise"
        assert len(failed) == 0

    def test_stage1_validation_error(self):
        """Обработка невалидных данных Stage1."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    # Нет обязательного поля chunks
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1}]

        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage1")

        assert len(success) == 0
        assert 1 in failed


class TestParseFeedbacksResultsV2Stage2:
    """Тесты для Stage2 (aggregation)."""

    def test_valid_stage2_response(self):
        """Успешный парсинг Stage2 ответа с answers_details и feedback_summary."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "answers_details": {
                        "praise": {
                            "headline": "Отличный опыт",
                            "sentiment": 0.8,
                            "is_detailed": True,
                            "detailed_topics": ["атмосфера"],
                        }
                    },
                    "feedback_summary": {
                        "overall_sentiment": 0.7,
                        "headline": "Хороший отзыв",
                        "is_detailed": True,
                        "main_topics": ["атмосфера"],
                        "writing_style": "описательный",
                        "detailed_topics_overall": ["атмосфера"],
                    },
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1, "answers_basics": {}}]

        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage2")

        assert len(success) == 1
        assert success[0].feedback_id == 1
        assert len(success[0].chunks) == 0  # Stage2 не возвращает chunks
        assert "praise" in success[0].answers_details
        assert success[0].answers_details["praise"]["headline"] == "Отличный опыт"
        assert success[0].feedback_summary.overall_sentiment == 0.7
        assert success[0].feedback_summary.headline == "Хороший отзыв"
        assert len(failed) == 0

    def test_stage2_validation_error(self):
        """Обработка невалидных данных Stage2."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    # Нет обязательного поля answers_details
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1}]

        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage2")

        assert len(success) == 0
        assert 1 in failed


class TestBuildFeedbackResultFromStage2:
    """Тесты для build_feedback_result_from_stage2."""

    def test_build_from_valid_stage2(self):
        """Корректное построение FeedbackResult из Stage2FeedbackResponse."""
        stage2_data = {
            "feedback_id": 42,
            "answers_details": {
                "problem": {
                    "headline": "Проблема с парковкой",
                    "sentiment": -0.5,
                    "is_detailed": True,
                    "detailed_topics": ["инфраструктура"],
                }
            },
            "feedback_summary": {
                "overall_sentiment": -0.3,
                "headline": "Есть проблемы",
                "is_detailed": True,
                "main_topics": ["инфраструктура"],
                "writing_style": "критический",
                "detailed_topics_overall": ["инфраструктура"],
            },
        }
        validated = Stage2FeedbackResponse.model_validate(stage2_data)
        feedback_input = {"feedback_id": 42, "answers_basics": {"problem": {"sentiment": -0.5, "is_detailed": True}}}

        result = build_feedback_result_from_stage2(validated, feedback_input)

        assert result.feedback_id == 42
        assert len(result.chunks) == 0
        assert "problem" in result.answers_details
        assert result.answers_details["problem"]["headline"] == "Проблема с парковкой"
        assert result.feedback_summary.overall_sentiment == -0.3
        assert result.answers_basics == {"problem": {"sentiment": -0.5, "is_detailed": True}}


class TestStageCompatibility:
    """Тесты совместимости этапов."""

    def test_default_stage_is_stage1(self):
        """По умолчанию используется stage1."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [],
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1}]

        # Без указания stage должен работать как stage1
        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input)

        assert len(success) == 1

    def test_stage2_data_fails_on_stage1_validation(self):
        """Данные Stage2 не проходят валидацию Stage1."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "answers_details": {},
                    "feedback_summary": {
                        "overall_sentiment": 0.5,
                        "headline": "Test",
                        "is_detailed": True,
                        "main_topics": [],
                        "writing_style": None,
                        "detailed_topics_overall": [],
                    },
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1}]

        # При stage1 валидация должна упасть (нет chunks)
        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage1")

        assert len(success) == 0
        assert 1 in failed
