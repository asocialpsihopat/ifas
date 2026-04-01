"""
Тесты для модуля подсчёта токенов.

Tests:
    TestCountTokens: Тесты функции count_tokens.
    TestCountFeedbackTokens: Тесты функции count_feedback_tokens.
    TestEstimateBatchOverhead: Тесты функции estimate_batch_overhead.
    TestEstimateAvailableTokens: Тесты функции estimate_available_tokens.
"""

from unittest.mock import MagicMock, patch

import pytest


class TestCountTokens:
    """Тесты для функции count_tokens."""

    def test_count_tokens_with_tiktoken(self):
        """Тест подсчёта токенов с tiktoken."""
        from app.llm.token_counter import count_tokens

        text = "Привет, мир!"
        tokens = count_tokens(text)

        assert isinstance(tokens, int)
        assert tokens > 0

    def test_count_tokens_empty_string(self):
        """Тест пустой строки."""
        from app.llm.token_counter import count_tokens

        tokens = count_tokens("")
        assert tokens == 0

    def test_count_tokens_with_chars_method(self):
        """Тест подсчёта методом chars (символы / 4)."""
        from app.llm.token_counter import count_tokens

        text = "Привет, мир!"

        mock_settings = MagicMock()
        mock_settings.token_estimation_method = "chars"

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            tokens = count_tokens(text)

            assert tokens == len(text) // 4

    def test_count_tokens_russian_text(self):
        """Тест подсчёта токенов русского текста."""
        from app.llm.token_counter import count_tokens

        text = "Это тест русского текста для проверки подсчёта токенов"
        tokens = count_tokens(text)

        assert isinstance(tokens, int)
        assert tokens > 0

    def test_count_tokens_long_text(self):
        """Тест длинного текста."""
        from app.llm.token_counter import count_tokens

        text = "А" * 1000
        tokens = count_tokens(text)

        assert isinstance(tokens, int)
        assert tokens > 0


class TestCountFeedbackTokens:
    """Тесты для функции count_feedback_tokens."""

    def test_count_feedback_tokens_all_fields(self):
        """Тест с заполненными полями."""
        from app.llm.token_counter import count_feedback_tokens

        answers = {
            "vibe": "Отличная атмосфера!",
            "praise": "Волонтёры молодцы!",
            "problem": "Длинные очереди",
            "solution": "Нужно больше туалетов",
            "proposal": "Добавить зоны отдыха",
        }

        tokens = count_feedback_tokens(answers)

        assert isinstance(tokens, int)
        assert tokens > 0

    def test_count_feedback_tokens_partial(self):
        """Тест с частично заполненными полями."""
        from app.llm.token_counter import count_feedback_tokens

        answers = {
            "vibe": "Отлично",
            "praise": "",
            "problem": None,
            "solution": "",
            "proposal": None,
        }

        tokens = count_feedback_tokens(answers)

        assert isinstance(tokens, int)
        assert tokens > 0

    def test_count_feedback_tokens_empty(self):
        """Тест с пустыми ответами."""
        from app.llm.token_counter import count_feedback_tokens

        answers = {}
        tokens = count_feedback_tokens(answers)

        assert tokens == 0

    def test_count_feedback_tokens_none_values(self):
        """Тест с None значениями."""
        from app.llm.token_counter import count_feedback_tokens

        answers = {
            "vibe": None,
            "praise": None,
        }

        tokens = count_feedback_tokens(answers)

        assert tokens == 0


class TestEstimateBatchOverhead:
    """Тесты для функции estimate_batch_overhead."""

    def test_estimate_batch_overhead_returns_positive(self):
        """Тест что overhead возвращает положительное значение."""
        from app.llm.token_counter import estimate_batch_overhead

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            overhead = estimate_batch_overhead("stage1")

            assert isinstance(overhead, int)
            assert overhead > 0

    def test_estimate_batch_overhead_stage1_vs_stage2(self):
        """Тест что overhead для stage1 и stage2 может отличаться."""
        from app.llm.token_counter import estimate_batch_overhead

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            overhead1 = estimate_batch_overhead("stage1")
            overhead2 = estimate_batch_overhead("stage2")

            assert isinstance(overhead1, int)
            assert isinstance(overhead2, int)


class TestEstimateAvailableTokens:
    """Тесты для функции estimate_available_tokens."""

    def test_estimate_available_tokens_returns_positive(self):
        """Тест что возвращается положительное значение."""
        from app.llm.token_counter import estimate_available_tokens

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            available = estimate_available_tokens(
                max_batch_tokens=12000,
                reserve_tokens=4000,
            )

            assert isinstance(available, int)
            assert available > 0

    def test_estimate_available_tokens_calculation(self):
        """Тест корректности расчёта."""
        from app.llm.token_counter import estimate_available_tokens

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}

        max_tokens = 10000
        reserve = 2000

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            available = estimate_available_tokens(
                max_batch_tokens=max_tokens,
                reserve_tokens=reserve,
            )

            assert available >= 1000
            assert available <= max_tokens - reserve

    def test_estimate_available_tokens_minimum(self):
        """Тест минимального значения."""
        from app.llm.token_counter import estimate_available_tokens

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            available = estimate_available_tokens(
                max_batch_tokens=2000,
                reserve_tokens=500,
            )

            assert available >= 1000
