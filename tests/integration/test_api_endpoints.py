"""
Интеграционные тесты API endpoints с FastAPI TestClient.

Тестируют HTTP-стек: маршрутизация, аутентификация,
валидация входных данных.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
def mock_settings():
    """Создаёт мок настроек приложения."""
    settings = MagicMock()
    settings.debug = False
    settings.admin_username = "admin"
    settings.admin_password = "password"
    settings.database_url = "postgresql://test:test@localhost/test"
    settings.llm_debug = False
    settings.llm_debug_dir = "debug"
    return settings


@pytest.fixture
def mock_app_settings():
    """Создаёт мок настроек приложения."""
    app_settings = MagicMock()
    app_settings.app = {"name": "Test", "version": "1.0"}
    app_settings.metrics = {"enabled": False}
    app_settings.stage1_enabled = True
    app_settings.stage2_enabled = True
    app_settings.stage1_model = "test-model"
    app_settings.stage2_model = "test-model"
    app_settings.stage1_temperature = 0.7
    app_settings.stage2_temperature = 0.7
    app_settings.stage1_max_tokens = 8000
    app_settings.stage2_max_tokens = 8000
    app_settings.stage1_max_completion_tokens = 4000
    app_settings.stage2_max_completion_tokens = 4000
    app_settings.stage1_reasoning_effort = "high"
    app_settings.stage2_reasoning_effort = "high"
    app_settings.database = {
        "pool_size": 5,
        "max_overflow": 10,
        "pool_timeout": 30,
        "pool_recycle": 1800,
        "echo": False,
    }
    app_settings.rag = {"top_k": 10, "conversation_history_limit": 5}
    app_settings.emojis = {
        "praise": "👍",
        "problem": "👎",
        "solution": "💡",
        "proposal": "📝",
        "vibe": "🎵",
    }
    app_settings.chunk_type_names = {
        "praise": "Похвала",
        "problem": "Проблема",
        "solution": "Решение",
        "proposal": "Предложение",
        "vibe": "Вайб",
    }
    return app_settings


@pytest.fixture
def mock_session():
    """Создаёт мок сессии БД."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)
    return session


def _create_test_app(mock_settings, mock_app_settings, mock_session):
    """Создаёт FastAPI приложение с мокированными зависимостями."""
    import sys

    # Очищаем registry prometheus_client чтобы избежать дубликатов
    from prometheus_client import REGISTRY

    for collector in list(REGISTRY._collector_to_names.keys()):
        try:
            REGISTRY.unregister(collector)
        except Exception:
            pass

    session_maker = MagicMock(return_value=mock_session)

    # Мокаем зависимости ДО импорта модулей
    patches = [
        patch("app.core.config.get_settings", return_value=mock_settings),
        patch("app.core.config.get_app_settings", return_value=mock_app_settings),
        patch("app.db.database.get_session_maker", return_value=session_maker),
        patch("app.db.database.get_engine"),
        patch("app.db.database.ensure_pgvector"),
    ]

    # Запускаем патчи
    for p in patches:
        p.start()

    try:
        from app.core.main import create_app

        app_instance = create_app()
        from app.api.admin import verify_credentials

        app_instance.dependency_overrides[verify_credentials] = lambda: True

        return app_instance
    finally:
        for p in patches:
            p.stop()


class TestAdminUpload:
    """Тесты загрузки CSV."""

    @pytest.mark.asyncio
    async def test_rejects_non_csv(self, mock_settings, mock_app_settings, mock_session):
        """Тест: отклоняет не-CSV файлы."""
        app = _create_test_app(mock_settings, mock_app_settings, mock_session)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/admin/upload",
                files={"file": ("test.txt", b"content", "text/plain")},
                data={"year": "2025"},
            )
            assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_rejects_large_file(self, mock_settings, mock_app_settings, mock_session):
        """Тест: отклоняет слишком большие файлы."""
        app = _create_test_app(mock_settings, mock_app_settings, mock_session)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            large_content = b"x" * (51 * 1024 * 1024)  # 51 МБ
            response = await client.post(
                "/admin/upload",
                files={"file": ("test.csv", large_content, "text/csv")},
                data={"year": "2025"},
            )
            assert response.status_code == 413


class TestAdminAuth:
    """Тесты аутентификации."""

    def test_verify_credentials_accepts_correct(self, mock_settings):
        """Тест: правильные учётные данные принимаются."""
        from app.api.admin import verify_credentials
        from fastapi.security import HTTPBasicCredentials

        with patch("app.api.admin.settings", mock_settings):
            creds = HTTPBasicCredentials(username="admin", password="password")
            assert verify_credentials(creds) is True

    def test_verify_credentials_rejects_wrong_password(self, mock_settings):
        """Тест: неправильный пароль отклоняется."""
        from app.api.admin import verify_credentials
        from fastapi import HTTPException
        from fastapi.security import HTTPBasicCredentials

        with patch("app.api.admin.settings", mock_settings):
            creds = HTTPBasicCredentials(username="admin", password="wrong")
            with pytest.raises(HTTPException) as exc_info:
                verify_credentials(creds)
            assert exc_info.value.status_code == 401

    def test_verify_credentials_rejects_wrong_username(self, mock_settings):
        """Тест: неправильное имя пользователя отклоняется."""
        from app.api.admin import verify_credentials
        from fastapi import HTTPException
        from fastapi.security import HTTPBasicCredentials

        with patch("app.api.admin.settings", mock_settings):
            creds = HTTPBasicCredentials(username="wrong", password="password")
            with pytest.raises(HTTPException) as exc_info:
                verify_credentials(creds)
            assert exc_info.value.status_code == 401
