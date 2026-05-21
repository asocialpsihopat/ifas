"""Тесты DTO классов."""

import pytest

from app.db.dto import AnswerTexts, FeedbackInput


class TestAnswerTexts:
    """Тесты AnswerTexts."""

    def test_default_values(self):
        """Тест: все значения по умолчанию — пустые строки."""
        texts = AnswerTexts()
        assert texts.personal == ""
        assert texts.praise == ""
        assert texts.problem == ""
        assert texts.solution == ""
        assert texts.proposal == ""

    def test_from_dict(self):
        """Тест: создание из dict."""
        texts = AnswerTexts.from_dict(
            {
                "personal": "Круто",
                "praise": "Супер",
                "problem": "Нет",
                "solution": "Да",
                "proposal": "Может быть",
            }
        )
        assert texts.personal == "Круто"
        assert texts.praise == "Супер"

    def test_from_dict_missing_keys(self):
        """Тест: отсутствующие ключи возвращают пустые строки."""
        texts = AnswerTexts.from_dict({"personal": "Ок"})
        assert texts.personal == "Ок"
        assert texts.praise == ""
        assert texts.problem == ""

    def test_from_dict_empty(self):
        """Тест: пустой dict возвращает значения по умолчанию."""
        texts = AnswerTexts.from_dict({})
        assert texts.personal == ""
        assert texts.praise == ""

    def test_frozen(self):
        """Тест: экземпляр иммутабельный."""
        texts = AnswerTexts(personal="Test")
        with pytest.raises(Exception):  # FrozenInstanceError
            texts.personal = "Changed"


class TestFeedbackInput:
    """Тесты FeedbackInput."""

    def test_from_dict_full(self):
        """Тест: создание из dict со всеми полями."""
        fb = FeedbackInput.from_dict(
            {
                "feedback_id": 42,
                "year": 2025,
                "answers": {"personal": "Круто", "praise": "Супер"},
                "source_feedback_id": 100,
                "age": "18-24",
                "occupation": "IT",
                "answers_basics": {"personal": {"sentiment": 0.5}},
            }
        )
        assert fb.feedback_id == 42
        assert fb.year == 2025
        assert fb.answers.personal == "Круто"
        assert fb.source_feedback_id == 100
        assert fb.age == "18-24"
        assert fb.occupation == "IT"
        assert fb.answers_basics == {"personal": {"sentiment": 0.5}}

    def test_from_dict_minimal(self):
        """Тест: создание из dict с минимальными полями."""
        fb = FeedbackInput.from_dict(
            {
                "feedback_id": 1,
                "year": 2025,
                "answers": {},
            }
        )
        assert fb.feedback_id == 1
        assert fb.year == 2025
        assert fb.answers.personal == ""
        assert fb.source_feedback_id is None

    def test_from_dict_fallback_to_id(self):
        """Тест: fallback на 'id' когда нет 'feedback_id'."""
        fb = FeedbackInput.from_dict(
            {
                "id": 99,
                "year": 2025,
                "answers": {},
            }
        )
        assert fb.feedback_id == 99

    def test_to_dict_full(self):
        """Тест: сериализация со всеми полями."""
        fb = FeedbackInput(
            feedback_id=1,
            year=2025,
            answers=AnswerTexts(personal="Тест", praise="Похвала"),
            source_feedback_id=100,
            age="25-34",
            occupation="IT",
            answers_basics={"personal": {"sentiment": 0.5}},
        )
        d = fb.to_dict()
        assert d["feedback_id"] == 1
        assert d["year"] == 2025
        assert d["answers"]["personal"] == "Тест"
        assert d["answers"]["praise"] == "Похвала"
        assert d["answers"]["problem"] == ""
        assert d["source_feedback_id"] == 100
        assert d["age"] == "25-34"
        assert d["occupation"] == "IT"
        assert d["answers_basics"] == {"personal": {"sentiment": 0.5}}

    def test_to_dict_minimal(self):
        """Тест: сериализация с минимальными полями."""
        fb = FeedbackInput(
            feedback_id=1,
            year=2025,
            answers=AnswerTexts(),
        )
        d = fb.to_dict()
        assert d["feedback_id"] == 1
        assert d["year"] == 2025
        assert "source_feedback_id" not in d
        assert "age" not in d
        assert "occupation" not in d
        assert "answers_basics" not in d

    def test_feedback_ids_property(self):
        """Тест: feedback_ids возвращает список из одного ID."""
        fb = FeedbackInput(
            feedback_id=42,
            year=2025,
            answers=AnswerTexts(),
        )
        assert fb.feedback_ids == [42]

    def test_frozen(self):
        """Тест: экземпляр иммутабельный."""
        fb = FeedbackInput(
            feedback_id=1,
            year=2025,
            answers=AnswerTexts(),
        )
        with pytest.raises(Exception):  # FrozenInstanceError
            fb.feedback_id = 2

    def test_roundtrip(self):
        """Тест: from_dict → to_dict → from_dict сохраняет данные."""
        original = {
            "feedback_id": 1,
            "year": 2025,
            "answers": {"personal": "Тест", "praise": "Хорошо"},
            "age": "18-24",
            "occupation": "IT",
        }
        fb = FeedbackInput.from_dict(original)
        restored = fb.to_dict()
        assert restored["feedback_id"] == original["feedback_id"]
        assert restored["year"] == original["year"]
        assert restored["answers"]["personal"] == original["answers"]["personal"]
        assert restored["answers"]["praise"] == original["answers"]["praise"]
        assert restored["age"] == original["age"]
        assert restored["occupation"] == original["occupation"]
