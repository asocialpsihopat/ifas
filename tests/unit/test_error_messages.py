"""Тесты утилиты сообщений об ошибках."""

from unittest.mock import patch

from app.utils.error_messages import ErrorMessageLoader, get_error_message


class TestGetErrorMessage:
    """Тесты функции get_error_message."""

    def test_known_error(self):
        """Тест: известная ошибка."""
        with patch.object(ErrorMessageLoader, "_messages", {"llm": {"rate_limit": "Rate limited"}}):
            msg = get_error_message("llm", "rate_limit")
            assert msg == "Rate limited"

    def test_unknown_category(self):
        """Тест: неизвестная категория."""
        with patch.object(ErrorMessageLoader, "_messages", {"llm": {}}):
            msg = get_error_message("nonexistent", "key")
            assert msg == ""

    def test_unknown_key(self):
        """Тест: неизвестный ключ."""
        with patch.object(ErrorMessageLoader, "_messages", {"llm": {"rate_limit": "Rate limited"}}):
            msg = get_error_message("llm", "nonexistent")
            assert msg == ""

    def test_empty_messages(self):
        """Тест: пустые сообщения."""
        with patch.object(ErrorMessageLoader, "_messages", {}):
            msg = get_error_message("llm", "key")
            assert msg == ""


class TestErrorMessageLoader:
    """Тесты загрузчика сообщений."""

    def test_load_returns_dict(self):
        """Тест: _load возвращает dict."""
        with patch.object(ErrorMessageLoader, "_messages", {"test": {}}):
            result = ErrorMessageLoader._load()
            assert isinstance(result, dict)

    def test_get_returns_string(self):
        """Тест: get возвращает строку."""
        with patch.object(ErrorMessageLoader, "_messages", {"llm": {"key": "value"}}):
            result = ErrorMessageLoader.get("llm", "key")
            assert result == "value"

    def test_get_missing_returns_empty(self):
        """Тест: get для отсутствующего ключа возвращает пустую строку."""
        with patch.object(ErrorMessageLoader, "_messages", {}):
            result = ErrorMessageLoader.get("llm", "key")
            assert result == ""
