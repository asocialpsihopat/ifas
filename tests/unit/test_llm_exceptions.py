"""
Тесты для кастомных исключений LLM.
"""

import pytest

from app.llm.exceptions import (
    LLMError,
    LLMAuthenticationError,
    LLMBalanceError,
    LLMConnectionError,
    LLMRateLimitError,
    LLMServerError,
)


class TestLLMExceptions:
    """Тесты для LLM исключений."""

    def test_llm_error_base(self):
        """Тест базового исключения LLMError."""
        error = LLMError("Test error", status_code=500)
        assert error.message == "Test error"
        assert error.status_code == 500
        assert str(error) == "Test error"

    def test_llm_balance_error(self):
        """Тест исключения LLMBalanceError."""
        error = LLMBalanceError()
        assert error.status_code == 402
        assert "balance" in error.message.lower()

    def test_llm_balance_error_with_message(self):
        """Тест LLMBalanceError с кастомным сообщением."""
        error = LLMBalanceError("Not enough money")
        assert error.status_code == 402
        assert error.message == "Not enough money"

    def test_llm_rate_limit_error(self):
        """Тест исключения LLMRateLimitError."""
        error = LLMRateLimitError()
        assert error.status_code == 429
        assert "rate" in error.message.lower()

    def test_llm_connection_error(self):
        """Тест исключения LLMConnectionError."""
        error = LLMConnectionError()
        assert error.status_code is None
        assert "connect" in error.message.lower()

    def test_llm_authentication_error(self):
        """Тест исключения LLMAuthenticationError."""
        error = LLMAuthenticationError()
        assert error.status_code == 401
        assert "auth" in error.message.lower()

    def test_llm_server_error(self):
        """Тест исключения LLMServerError."""
        error = LLMServerError("Internal error", status_code=500)
        assert error.status_code == 500
        assert error.message == "Internal error"

    def test_exception_hierarchy(self):
        """Тест иерархии исключений."""
        assert issubclass(LLMBalanceError, LLMError)
        assert issubclass(LLMRateLimitError, LLMError)
        assert issubclass(LLMConnectionError, LLMError)
        assert issubclass(LLMAuthenticationError, LLMError)
        assert issubclass(LLMServerError, LLMError)

    def test_exception_chaining(self):
        """Тест цепочки исключений."""
        original = ValueError("original error")
        try:
            raise LLMBalanceError("balance error") from original
        except LLMBalanceError as e:
            assert e.__cause__ is original
            assert "balance" in str(e).lower()

    def test_catching_by_base_class(self):
        """Тест перехвата по базовому классу."""
        errors = [
            LLMBalanceError(),
            LLMRateLimitError(),
            LLMConnectionError(),
            LLMAuthenticationError(),
            LLMServerError(),
        ]
        for error in errors:
            assert isinstance(error, LLMError)
