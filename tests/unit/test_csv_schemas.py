"""
Тесты для CSV валидации.
"""

from datetime import datetime

import pytest
from pydantic import ValidationError

from app.llm.deepseek.csv_schemas import CSVFeedbackRow


class TestCSVFeedbackRow:
    """Тесты для CSVFeedbackRow модели."""

    def test_valid_row(self):
        """Тест валидной строки CSV."""
        row = CSVFeedbackRow(
            age="25—34",
            occupation="IT",
            position="Разработчик",
            first_time=True,
            willing_to_help=False,
            vibe="Свобода и творчество",
            praise="Отличная атмосфера",
            problem="Долгие очереди",
            proposal="Больше туалетов",
            solution="Улучшить инфраструктуру",
            year=2025,
        )

        assert row.age == "25—34"
        assert row.occupation == "IT"
        assert row.first_time is True
        assert row.willing_to_help is False
        assert row.vibe == "Свобода и творчество"

    def test_empty_answers_default(self):
        """Тест: пустые ответы по умолчанию."""
        row = CSVFeedbackRow()

        assert row.age is None
        assert row.occupation is None
        assert row.position is None
        assert row.first_time is None
        assert row.willing_to_help is None
        assert row.vibe == ""
        assert row.praise == ""
        assert row.problem == ""
        assert row.proposal == ""
        assert row.solution == ""

    def test_first_time_as_bool(self):
        """Тест: first_time как bool."""
        row_true = CSVFeedbackRow(first_time=True)
        row_false = CSVFeedbackRow(first_time=False)

        assert row_true.first_time is True
        assert row_false.first_time is False

    def test_first_time_as_string(self):
        """Тест: first_time как строка."""
        row_yes = CSVFeedbackRow(first_time="Да")
        row_no = CSVFeedbackRow(first_time="Нет")
        row_lower = CSVFeedbackRow(first_time="да")
        row_upper = CSVFeedbackRow(first_time="ДА")

        assert row_yes.first_time is True
        assert row_no.first_time is False
        assert row_lower.first_time is True
        assert row_upper.first_time is True

    def test_first_time_empty(self):
        """Тест: пустой first_time."""
        row_none = CSVFeedbackRow(first_time=None)
        row_empty = CSVFeedbackRow(first_time="")

        assert row_none.first_time is None
        assert row_empty.first_time is None

    def test_willing_to_help_as_bool(self):
        """Тест: willing_to_help как bool."""
        row_true = CSVFeedbackRow(willing_to_help=True)
        row_false = CSVFeedbackRow(willing_to_help=False)

        assert row_true.willing_to_help is True
        assert row_false.willing_to_help is False

    def test_willing_to_help_as_string(self):
        """Тест: willing_to_help как строка."""
        row_yes = CSVFeedbackRow(willing_to_help="Да, я хочу помочь")
        row_no = CSVFeedbackRow(willing_to_help="Нет")

        assert row_yes.willing_to_help is True
        assert row_no.willing_to_help is False

    def test_willing_to_help_empty(self):
        """Тест: пустой willing_to_help."""
        row_none = CSVFeedbackRow(willing_to_help=None)
        row_empty = CSVFeedbackRow(willing_to_help="")

        assert row_none.willing_to_help is None
        assert row_empty.willing_to_help is None

    def test_age_valid_formats(self):
        """Тест: валидные форматы возраста."""
        valid_ages = ["18—24", "25—34", "35—44", "45—54", "55—64", "65+"]

        for age in valid_ages:
            row = CSVFeedbackRow(age=age)
            assert row.age == age

    def test_age_invalid_format(self):
        """Тест: невалидный формат возраста пропускается без ошибки."""
        row = CSVFeedbackRow(age="invalid")
        assert row.age == "invalid"

    def test_age_empty(self):
        """Тест: пустой возраст."""
        row_none = CSVFeedbackRow(age=None)
        row_empty = CSVFeedbackRow(age="")

        assert row_none.age is None
        assert row_empty.age is None

    def test_answered_at_as_datetime(self):
        """Тест: answered_at как datetime."""
        dt = datetime(2025, 7, 21, 12, 34, 31)
        row = CSVFeedbackRow(answered_at=dt)

        assert row.answered_at == dt

    def test_year_as_int(self):
        """Тест: year как int."""
        row = CSVFeedbackRow(year=2025)
        assert row.year == 2025

    def test_year_none(self):
        """Тест: year как None."""
        row = CSVFeedbackRow(year=None)
        assert row.year is None


class TestCSVFeedbackRowIntegration:
    """Интеграционные тесты для CSVFeedbackRow."""

    def test_from_csv_row_dict(self):
        """Тест: создание из dict (как из CSV)."""
        csv_dict = {
            "Отметка времени": "7/21/2025 12:34:31",
            "age": "25—34",
            "occupation": "IT",
            "position": "Разработчик",
            "first_time": "Да",
            "willing_to_help": "Нет",
            "vibe": "Свобода",
            "praise": "Отличная организация",
            "problem": "",
            "proposal": "",
            "solution": "",
        }

        row = CSVFeedbackRow(**csv_dict)

        assert row.age == "25—34"
        assert row.occupation == "IT"
        assert row.first_time is True
        assert row.willing_to_help is False
        assert row.vibe == "Свобода"

    def test_multiline_text(self):
        """Тест: многострочный текст."""
        multiline_text = "Строка 1\nСтрока 2\nСтрока 3"
        row = CSVFeedbackRow(problem=multiline_text)

        assert row.problem == multiline_text
        assert "\n" in row.problem

    def test_special_characters(self):
        """Тест: специальные символы."""
        row = CSVFeedbackRow(
            vibe="Эмоции 😍🎉",
            praise="Спасибо!!!",
            problem="Проблема «кавычки» и 'апострофы'",
        )

        assert "😍" in row.vibe
        assert "!!!" in row.praise
        assert "«" in row.problem
