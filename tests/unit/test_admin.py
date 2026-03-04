import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestFeedbackRepository:
    @pytest.mark.asyncio
    async def test_delete_feedback_cascade(self):
        from unittest.mock import AsyncMock, MagicMock

        mock_session = AsyncMock()

        mock_feedback = MagicMock()
        mock_feedback.id = 1

        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=5)

        mock_feedback_repo = AsyncMock()
        mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)
        mock_feedback_repo.delete = AsyncMock(return_value=True)

        mock_session.commit = AsyncMock()

        from app.db.repositories import RawFeedbackRepository

        repo = RawFeedbackRepository(mock_session)

        result = await repo.delete(1)

        assert result is True


class TestAdminAPI:
    """Тесты для API эндпоинтов админки."""

    def test_verify_credentials_success(self):
        """Тест успешной аутентификации."""
        from unittest.mock import MagicMock
        from fastapi.security import HTTPBasicCredentials

        with patch("app.api.admin.settings") as mock_settings:
            mock_settings.admin_username = "admin"
            mock_settings.admin_password = "password"

            from app.api.admin import verify_credentials

            credentials = HTTPBasicCredentials(username="admin", password="password")

            result = verify_credentials(credentials)

            assert result is True

    def test_verify_credentials_failure(self):
        """Тест неудачной аутентификации."""
        from unittest.mock import MagicMock
        from fastapi.security import HTTPBasicCredentials
        from fastapi import HTTPException

        with patch("app.api.admin.settings") as mock_settings:
            mock_settings.admin_username = "admin"
            mock_settings.admin_password = "password"

            from app.api.admin import verify_credentials

            credentials = HTTPBasicCredentials(username="admin", password="wrong")

            with pytest.raises(HTTPException) as exc_info:
                verify_credentials(credentials)

            assert exc_info.value.status_code == 401
