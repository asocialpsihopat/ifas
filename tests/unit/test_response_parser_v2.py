"""
Тесты для parse_feedbacks_results_v2 с поддержкой Stage1 и Stage2.
"""

import pytest
from app.llm.deepseek.response_parser import (
    parse_feedbacks_results_v2,
    build_feedback_result_from_stage2,
)
from app.llm.schemas import Stage2FeedbackResponse


class TestParseFeedbacksResultsV2Stage1:
    """Тесты для parse_feedbacks_results_v2 с stage1."""

    def test_valid_stage1_response(self):
        """Успешный парсинг корректного Stage1 ответа."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_id": "c1",
                            "text": "Текст",
                            "sentiment": 0.5,
                            "topics": ["тема1"],
                            "chunk_type": "vibe",
                        }
                    ],
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1}]

        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage1")

        assert len(success) == 1
        assert success[0].feedback_id == 1
        assert len(success[0].chunks) == 1
        assert len(failed) == 0

    def test_stage1_validation_error(self):
        """Ошибка валидации Stage1 пропускает проблемный отзыв."""
        parsed = {
            "feedbacks": [
                {"feedback_id": 1, "chunks": []},
                {
                    "feedback_id": 2,
                    # Нет обязательного поля chunks
                    "title": "Без чанков",
                },
            ]
        }
        feedbacks_input = [{"feedback_id": 1}, {"feedback_id": 2}]

        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage1")

        assert len(success) == 1
        assert success[0].feedback_id == 1
        assert 2 in failed


class TestParseFeedbacksResultsV2Stage2:
    """Тесты для parse_feedbacks_results_v2 с stage2."""

    def test_valid_stage2_response(self):
        """Успешный парсинг корректного Stage2 ответа."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "answers_details": {
                        "vibe": {
                            "headline": "Хорошо",
                            "detailed_topics": ["атмосфера"],
                            "is_detailed": True,
                            "sentiment": 0.8,
                        }
                    },
                    "feedback_summary": {
                        "overall_sentiment": 0.8,
                        "headline": "Отлично",
                        "is_detailed": True,
                        "main_topics": ["атмосфера"],
                        "writing_style": "позитивный",
                        "detailed_topics_overall": ["атмосфера"],
                    },
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1}]

        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage2")

        assert len(success) == 1
        assert success[0].feedback_id == 1
        assert len(success[0].chunks) == 0
        assert "vibe" in success[0].answers_details
        assert success[0].answers_details["vibe"].headline == "Хорошо"
        assert len(failed) == 0

    def test_stage2_validation_error(self):
        """Ошибка валидации Stage2 пропускает проблемный отзыв."""
        parsed = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "answers_details": {},
                    "feedback_summary": {
                        "overall_sentiment": 0.5,
                        "headline": "Нормально",
                        "is_detailed": False,
                        "main_topics": [],
                        "writing_style": None,
                        "detailed_topics_overall": [],
                    },
                },
                {
                    "feedback_id": 2,
                    # Нет обязательного поля feedback_summary
                    "answers_details": {},
                },
            ]
        }
        feedbacks_input = [{"feedback_id": 1}, {"feedback_id": 2}]

        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage2")

        assert len(success) == 1
        assert success[0].feedback_id == 1
        assert 2 in failed


class TestBuildFeedbackResultFromStage2:
    """Тесты для build_feedback_result_from_stage2."""

    def test_build_from_valid_stage2(self):
        """Тест build_feedback_result_from_stage2 создаёт правильный объект."""
        stage2_data = {
            "feedback_id": 42,
            "answers_details": {
                "problem": {
                    "headline": "Проблема с парковкой",
                    "detailed_topics": ["парковка", "пробки"],
                    "is_detailed": True,
                    "sentiment": -0.5,
                }
            },
            "feedback_summary": {
                "overall_sentiment": -0.3,
                "headline": "Проблемы с инфраструктурой",
                "main_topics": ["парковка"],
                "writing_style": "критический",
                "detailed_topics_overall": ["инфраструктура"],
            },
        }
        validated = Stage2FeedbackResponse.model_validate(stage2_data)
        feedback_input = {
            "feedback_id": 42,
            "answers_basics": {"problem": {"sentiment": -0.5, "is_detailed": True}},
        }

        result = build_feedback_result_from_stage2(validated, feedback_input)

        assert result.feedback_id == 42
        assert len(result.chunks) == 0
        assert "problem" in result.answers_details
        # Теперь answers_details содержит объекты AnswerDetail
        problem_detail = result.answers_details["problem"]
        assert problem_detail.headline == "Проблема с парковкой"
        assert problem_detail.sentiment == -0.5
        assert problem_detail.is_detailed is True
        assert problem_detail.detailed_topics == ["парковка", "пробки"]

        # Проверяем feedback_summary
        assert result.feedback_summary.overall_sentiment == -0.3
        assert result.feedback_summary.headline == "Проблемы с инфраструктурой"
        assert result.feedback_summary.main_topics == ["парковка"]
        assert result.feedback_summary.writing_style == "критический"
        assert result.feedback_summary.detailed_topics_overall == ["инфраструктура"]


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
                        "headline": "Тест",
                        "is_detailed": False,
                        "main_topics": [],
                        "writing_style": None,
                        "detailed_topics_overall": [],
                    },
                }
            ]
        }
        feedbacks_input = [{"feedback_id": 1}]

        # При stage1 должна быть ошибка валидации
        success, failed = parse_feedbacks_results_v2(parsed, feedbacks_input, stage="stage1")

        assert len(success) == 0
        assert 1 in failed
