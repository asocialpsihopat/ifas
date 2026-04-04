"""
Тесты для модуля логирования.
"""

import logging
from unittest.mock import MagicMock, patch

import structlog


class TestLogging:
    """Тесты для функций логирования."""

    def test_configure_logging_json_format(self):
        """Тест настройки логирования в JSON формате."""
        mock_app_settings = MagicMock()
        mock_app_settings.logging = {"level": "INFO", "format": "json"}

        with patch("app.core.logging.get_app_settings", return_value=mock_app_settings):
            with patch("structlog.configure") as mock_configure:
                from app.core.logging import configure_logging

                configure_logging()

                # Убеждаемся что structlog.configure был вызван
                mock_configure.assert_called_once()

    def test_configure_logging_text_format(self):
        """Тест настройки логирования в текстовом формате."""
        mock_app_settings = MagicMock()
        mock_app_settings.logging = {"level": "DEBUG", "format": "text"}

        with patch("app.core.logging.get_app_settings", return_value=mock_app_settings):
            with patch("structlog.configure") as mock_configure:
                from app.core.logging import configure_logging

                configure_logging()

                mock_configure.assert_called_once()

    def test_configure_logging_custom_level(self):
        """Тест настройки логирования с пользовательским уровнем."""
        mock_app_settings = MagicMock()
        mock_app_settings.logging = {"level": "WARNING", "format": "json"}

        with patch("app.core.logging.get_app_settings", return_value=mock_app_settings):
            with patch("structlog.configure") as mock_configure:
                from app.core.logging import configure_logging

                configure_logging()

                mock_configure.assert_called_once()

    def test_get_logger_returns_structlog_logger(self):
        """Тест что get_logger возвращает structlog BoundLogger."""
        from app.core.logging import get_logger

        logger = get_logger("test")

        # structlog возвращает BoundLoggerLazyProxy до первого вызова
        assert "structlog" in type(logger).__module__

    def test_get_logger_with_context(self):
        """Тест получения логгера с контекстом."""
        from app.core.logging import get_logger

        logger = get_logger("test", request_id="123", user_id=456)

        assert "structlog" in type(logger).__module__

    def test_get_logger_empty_name(self):
        """Тест получения логгера с пустым именем."""
        from app.core.logging import get_logger

        logger = get_logger()

        assert "structlog" in type(logger).__module__
