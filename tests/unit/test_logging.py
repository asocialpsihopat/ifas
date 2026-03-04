"""
Тесты для модуля логирования.
"""

import pytest
from unittest.mock import patch, MagicMock


class TestLogging:
    """Тесты для функций логирования."""

    def test_configure_logging_json_format(self):
        """Тест настройки логирования в JSON формате."""
        mock_app_settings = MagicMock()
        mock_app_settings.logging = {"level": "INFO", "format": "json"}

        with patch("app.core.logging.get_app_settings", return_value=mock_app_settings):
            from app.core.logging import configure_logging

            configure_logging()

    def test_configure_logging_text_format(self):
        """Тест настройки логирования в текстовом формате."""
        mock_app_settings = MagicMock()
        mock_app_settings.logging = {"level": "DEBUG", "format": "text"}

        with patch("app.core.logging.get_app_settings", return_value=mock_app_settings):
            from app.core.logging import configure_logging

            configure_logging()

    def test_configure_logging_custom_level(self):
        """Тест настройки логирования с пользовательским уровнем."""
        mock_app_settings = MagicMock()
        mock_app_settings.logging = {"level": "WARNING", "format": "json"}

        with patch("app.core.logging.get_app_settings", return_value=mock_app_settings):
            from app.core.logging import configure_logging

            configure_logging()

    def test_get_logger_basic(self):
        """Тест получения базового логгера."""
        from app.core.logging import get_logger

        logger = get_logger("test")

        assert logger is not None

    def test_get_logger_with_context(self):
        """Тест получения логгера с контекстом."""
        from app.core.logging import get_logger

        logger = get_logger("test", request_id="123", user_id=456)

        assert logger is not None

    def test_get_logger_empty_name(self):
        """Тест получения логгера с пустым именем."""
        from app.core.logging import get_logger

        logger = get_logger()

        assert logger is not None
