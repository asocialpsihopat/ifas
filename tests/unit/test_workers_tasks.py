"""Working tests for workers/tasks.py (no real LLM calls).

Focus on simplest functions that can be tested without complex mocking.
Follows 2026 best practices: test actual behavior, mock external deps only.
"""

from datetime import datetime
from unittest.mock import patch


# Mock Celery task decorator to make functions testable
with patch("app.workers.celery.celery_app.task") as mock_task:
    mock_task.return_value = lambda f: f  # Pass-through decorator
    from app.workers import tasks


class TestGetCurrentYear:
    """Tests for get_current_year."""

    def test_before_june_returns_previous_year(self):
        """If month <= 6, return previous year."""
        with patch("app.workers.tasks.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 5, 15)  # May 2025

            result = tasks.get_current_year()

            assert result == 2024  # Previous year

    def test_after_june_returns_current_year(self):
        """If month > 6, return current year."""
        with patch("app.workers.tasks.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 10, 15)  # October 2025

            result = tasks.get_current_year()

            assert result == 2025

    def test_in_june_returns_previous_year(self):
        """If month == 6 (festival month), return previous year."""
        with patch("app.workers.tasks.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 6, 15)  # June 2025

            result = tasks.get_current_year()

            assert result == 2024


class TestGetCsvQuestionsMapping:
    """Tests for get_csv_questions_mapping."""

    def test_returns_reverse_mapping(self):
        """Returns {question_text: question_type} mapping."""
        with patch("app.workers.tasks.get_app_settings") as mock_settings:
            mock_settings.return_value.csv = {
                "questions": {
                    "praise": "What is good?",
                    "problem": "What is bad?",
                }
            }

            result = tasks.get_csv_questions_mapping()

            assert isinstance(result, dict)
            # Returns reverse mapping: {question_text: question_type}
            assert result["What is good?"] == "praise"
            assert result["What is bad?"] == "problem"

    def test_returns_empty_for_no_questions(self):
        """Returns empty dict when no questions configured."""
        with patch("app.workers.tasks.get_app_settings") as mock_settings:
            mock_settings.return_value.csv = {"questions": {}}

            result = tasks.get_csv_questions_mapping()

            assert result == {}


class TestParseCsvRow:
    """Tests for parse_csv_row - using actual Russian column names."""

    def test_parse_valid_row(self):
        """Parse valid CSV row with all fields."""
        questions_map = {
            "What is good?": "praise",
            "What is bad?": "problem",
        }

        row = {
            "year": "2025",
            "Сколько вам лет?": "25-34",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Developer",
            "Вы были первый раз на «Бессоннице»?": "да",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "да",
            "What is good?": "Great festival!",
            "What is bad?": "Bad food",
        }

        result = tasks.parse_csv_row(row, questions_map)

        # parse_csv_row returns a tuple: (answers, metadata, answered_at, first_time, willing_to_help)
        assert isinstance(result, tuple)
        answers, metadata, answered_at, first_time, willing_to_help = result

        assert isinstance(answers, dict)
        # Answers dict uses question_type as keys
        assert answers["praise"] == "Great festival!"
        assert answers["problem"] == "Bad food"

        assert metadata["age"] == "25-34"
        assert metadata["occupation"] == "IT"
        assert metadata["position"] == "Developer"

        assert first_time is True
        assert willing_to_help is True

    def test_parse_row_missing_fields(self):
        """Handle missing fields gracefully."""
        questions_map = {}

        row = {
            "year": "2025",
        }

        result = tasks.parse_csv_row(row, questions_map)

        assert isinstance(result, tuple)
        answers, metadata, answered_at, first_time, willing_to_help = result
        assert isinstance(answers, dict)
        assert metadata["age"] is None

    def test_parse_row_invalid_year(self):
        """Handle invalid year gracefully."""
        questions_map = {}

        row = {
            "year": "invalid",
        }

        result = tasks.parse_csv_row(row, questions_map)

        # Should still return a tuple (may have None values)
        assert isinstance(result, tuple)
