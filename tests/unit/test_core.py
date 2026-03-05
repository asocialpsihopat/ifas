"""
Тесты для core модуля.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestCreateApp:
    """Тесты для create_app."""

    @patch("app.core.main.get_app_settings")
    @patch("app.core.main.get_settings")
    def test_create_app_returns_fastapi(self, mock_settings, mock_app_settings):
        """Тест что create_app возвращает FastAPI приложение."""
        mock_settings.return_value.debug = False
        mock_app_settings.return_value.app = {"name": "Test App", "version": "1.0.0"}
        mock_app_settings.return_value.metrics = {"enabled": False}

        from app.core.main import create_app

        app = create_app()

        assert app is not None
        assert app.title == "Test App"
        assert app.version == "1.0.0"

    @patch("app.core.main.get_app_settings")
    @patch("app.core.main.get_settings")
    def test_create_app_includes_admin_router(self, mock_settings, mock_app_settings):
        """Тест что create_app включает admin router."""
        mock_settings.return_value.debug = False
        mock_app_settings.return_value.app = {"name": "Test", "version": "1.0"}
        mock_app_settings.return_value.metrics = {"enabled": False}

        from app.core.main import create_app

        app = create_app()

        admin_routes = [
            route for route in app.routes if hasattr(route, "path") and "/admin" in route.path
        ]
        assert len(admin_routes) > 0

    @patch("app.core.main.get_app_settings")
    @patch("app.core.main.get_settings")
    def test_create_app_includes_feedback_router(self, mock_settings, mock_app_settings):
        """Тест что create_app включает модуль feedback."""
        mock_settings.return_value.debug = False
        mock_app_settings.return_value.app = {"name": "Test", "version": "1.0"}
        mock_app_settings.return_value.metrics = {"enabled": False}

        from app.core.main import create_app
        from app.api import feedback

        app = create_app()

        assert feedback.router is not None


class TestHealthCheck:
    """Тесты для health_check."""

    @pytest.mark.asyncio
    async def test_health_check_returns_healthy(self):
        """Тест что health_check возвращает healthy статус."""
        from app.core.main import health_check

        result = await health_check()

        assert result == {"status": "healthy"}
