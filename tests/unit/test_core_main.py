"""Тесты модуля core/main."""

from unittest.mock import MagicMock, patch


class TestCreateApp:
    """Тесты функции create_app."""

    @patch("app.core.main.get_app_settings")
    @patch("app.core.main.get_settings")
    def test_create_app_returns_fastapi_instance(self, mock_settings, mock_app_settings):
        """Тест: create_app возвращает экземпляр FastAPI."""
        from fastapi import FastAPI

        mock_settings.return_value.debug = False
        mock_settings.return_value.admin_username = "admin"
        mock_settings.return_value.admin_password = "password"
        mock_app_settings.return_value.app = {"name": "Test", "version": "1.0"}
        mock_app_settings.return_value.metrics = {"enabled": False}

        from app.core.main import create_app

        app = create_app()
        assert isinstance(app, FastAPI)

    @patch("app.core.main.get_app_settings")
    @patch("app.core.main.get_settings")
    def test_create_app_sets_title_and_version(self, mock_settings, mock_app_settings):
        """Тест: приложение получает title и version из конфига."""
        mock_settings.return_value.debug = False
        mock_settings.return_value.admin_username = "admin"
        mock_settings.return_value.admin_password = "password"
        mock_app_settings.return_value.app = {"name": "MyApp", "version": "2.0"}
        mock_app_settings.return_value.metrics = {"enabled": False}

        from app.core.main import create_app

        app = create_app()
        assert app.title == "MyApp"
        assert app.version == "2.0"

    @patch("app.core.main.get_app_settings")
    @patch("app.core.main.get_settings")
    def test_create_app_includes_admin_router(self, mock_settings, mock_app_settings):
        """Тест: приложение включает admin router."""
        mock_settings.return_value.debug = False
        mock_settings.return_value.admin_username = "admin"
        mock_settings.return_value.admin_password = "password"
        mock_app_settings.return_value.app = {"name": "Test", "version": "1.0"}
        mock_app_settings.return_value.metrics = {"enabled": False}

        from app.core.main import create_app

        app = create_app()
        admin_routes = [r for r in app.routes if hasattr(r, "path") and "/admin" in r.path]
        assert len(admin_routes) > 0

    @patch("app.core.main.get_app_settings")
    @patch("app.core.main.get_settings")
    def test_create_app_debug_mode(self, mock_settings, mock_app_settings):
        """Тест: debug mode включается через конфиг."""
        mock_settings.return_value.debug = True
        mock_settings.return_value.admin_username = "admin"
        mock_settings.return_value.admin_password = "password"
        mock_app_settings.return_value.app = {"name": "Test", "version": "1.0"}
        mock_app_settings.return_value.metrics = {"enabled": False}

        from app.core.main import create_app

        app = create_app()
        assert app.debug is True
