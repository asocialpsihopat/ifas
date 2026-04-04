"""Тесты для слоя работы с базой данных."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestCloseDb:
    """Тесты функции close_db."""

    @pytest.mark.asyncio
    async def test_close_db_when_initialized(self):
        """Тест: close_db корректно закрывает инициализированный движок."""
        from app.db.database import _db_manager, close_db

        mock_engine = AsyncMock()
        mock_engine.dispose = AsyncMock()

        _db_manager._engine = mock_engine
        _db_manager._session_maker = MagicMock()
        _db_manager._initialized = True

        await close_db()

        mock_engine.dispose.assert_awaited_once()
        assert _db_manager._engine is None
        assert _db_manager._session_maker is None
        assert _db_manager._initialized is False

    @pytest.mark.asyncio
    async def test_close_db_when_not_initialized(self):
        """Тест: close_db ничего не делает если движок не инициализирован."""
        from app.db.database import _db_manager, close_db

        _db_manager._engine = None
        _db_manager._session_maker = None
        _db_manager._initialized = False

        await close_db()

        assert _db_manager._engine is None


class TestCheckDbConnection:
    """Тесты функции check_db_connection."""

    @pytest.mark.asyncio
    async def test_check_db_connection_success(self):
        """Тест: check_db_connection возвращает True при успешном подключении."""
        from app.db.database import check_db_connection

        mock_engine = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn.__aexit__ = AsyncMock(return_value=None)
        mock_conn.execute = AsyncMock()
        mock_engine.connect = MagicMock(return_value=mock_conn)

        with patch("app.db.database.get_engine", return_value=mock_engine):
            result = await check_db_connection()

        assert result is True
        mock_conn.execute.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_check_db_connection_failure(self):
        """Тест: check_db_connection возвращает False при ошибке подключения."""
        from app.db.database import check_db_connection

        mock_engine = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.__aenter__ = AsyncMock(side_effect=ConnectionError("DB unavailable"))
        mock_conn.__aexit__ = AsyncMock(return_value=None)
        mock_engine.connect = MagicMock(return_value=mock_conn)

        with patch("app.db.database.get_engine", return_value=mock_engine):
            result = await check_db_connection()

        assert result is False


class TestEnsurePgvector:
    """Тесты функции ensure_pgvector."""

    @pytest.mark.asyncio
    async def test_ensure_pgvector_creates_extension(self):
        """Тест: ensure_pgvector создаёт расширение vector."""
        from app.db.database import ensure_pgvector

        mock_engine = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn.__aexit__ = AsyncMock(return_value=None)
        mock_conn.execute = AsyncMock()
        mock_conn.commit = AsyncMock()
        mock_engine.connect = MagicMock(return_value=mock_conn)

        with patch("app.db.database.get_engine", return_value=mock_engine):
            await ensure_pgvector()

        mock_conn.execute.assert_awaited_once()
        mock_conn.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_ensure_pgvector_handles_errors(self):
        """Тест: ensure_pgvector обрабатывает ошибки без падения."""
        from app.db.database import ensure_pgvector

        mock_engine = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.__aenter__ = AsyncMock(side_effect=Exception("No permissions"))
        mock_conn.__aexit__ = AsyncMock(return_value=None)
        mock_engine.connect = MagicMock(return_value=mock_conn)

        with patch("app.db.database.get_engine", return_value=mock_engine):
            # Должно выполниться без выброса исключения
            result = await ensure_pgvector()
            assert result is None

        mock_conn.execute.assert_awaited_once()
        # Проверяем что был выполнен CREATE EXTENSION
        call_args = mock_conn.execute.call_args
        assert "CREATE EXTENSION" in str(call_args)
        mock_conn.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_ensure_pgvector_handles_errors(self):
        """Тест: ensure_pgvector обрабатывает ошибки без падения."""
        from app.db.database import ensure_pgvector

        mock_engine = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.__aenter__ = AsyncMock(side_effect=Exception("No permissions"))
        mock_conn.__aexit__ = AsyncMock(return_value=None)
        mock_engine.connect = MagicMock(return_value=mock_conn)

        with patch("app.db.database.get_engine", return_value=mock_engine):
            # Должно выполниться без выброса исключения
            result = await ensure_pgvector()
            assert result is None


class TestCreateSessionMakerForWorker:
    """Тесты функции create_session_maker_for_worker."""

    def test_create_session_maker_for_worker_returns_tuple(self):
        """Тест: create_session_maker_for_worker возвращает async_sessionmaker."""
        from sqlalchemy.ext.asyncio import async_sessionmaker

        mock_settings = MagicMock()
        mock_settings.database_url = "postgresql+asyncpg://test:test@localhost/test"

        mock_app_settings = MagicMock()
        mock_app_settings.database = {
            "pool_size": 5,
            "max_overflow": 10,
            "pool_timeout": 30,
            "pool_recycle": 1800,
            "echo": False,
        }

        with (
            patch("app.db.database.get_settings", return_value=mock_settings),
            patch("app.db.database.get_app_settings", return_value=mock_app_settings),
        ):
            from app.db.database import create_session_maker_for_worker

            result = create_session_maker_for_worker()

            assert isinstance(result, async_sessionmaker)
