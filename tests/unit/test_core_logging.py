"""Тесты модуля логирования."""

from unittest.mock import patch

import structlog


class TestGetLogger:
    """Тесты функции get_logger."""

    def test_returns_structlog_logger(self):
        """Тест: возвращает structlog BoundLogger."""
        from app.core.logging import get_logger

        logger = get_logger("test")
        assert hasattr(logger, "info")
        assert hasattr(logger, "warning")
        assert hasattr(logger, "error")

    def test_with_extra_context(self):
        """Тест: логгер принимает дополнительный контекст."""
        from app.core.logging import get_logger

        logger = get_logger("test", request_id="123")
        assert hasattr(logger, "info")

    def test_default_name(self):
        """Тест: логгер без имени."""
        from app.core.logging import get_logger

        logger = get_logger()
        assert hasattr(logger, "info")


class TestConfigureLogging:
    """Тесты функции configure_logging."""

    def test_configures_structlog(self):
        """Тест: настраивает structlog."""
        from app.core.logging import configure_logging

        with patch("app.core.logging.get_app_settings") as mock_settings:
            mock_settings.return_value.logging = {"level": "INFO", "format": "json"}

            with patch("structlog.configure") as mock_configure:
                configure_logging()
                mock_configure.assert_called_once()

    def test_text_format(self):
        """Тест: текстовый формат логов."""
        from app.core.logging import configure_logging

        with patch("app.core.logging.get_app_settings") as mock_settings:
            mock_settings.return_value.logging = {"level": "DEBUG", "format": "text"}

            with patch("structlog.configure") as mock_configure:
                configure_logging()
                mock_configure.assert_called_once()

    def test_custom_log_level(self):
        """Тест: пользовательский уровень логирования."""
        from app.core.logging import configure_logging

        with patch("app.core.logging.get_app_settings") as mock_settings:
            mock_settings.return_value.logging = {"level": "WARNING", "format": "json"}

            with patch("structlog.configure") as mock_configure:
                configure_logging()
                mock_configure.assert_called_once()
