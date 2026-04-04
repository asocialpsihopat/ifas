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


class TestWorkerSession:
    """Тесты контекстного менеджера worker_session."""

    @pytest.mark.asyncio
    async def test_worker_session_yields_session(self):
        """Тест: worker_session возвращает AsyncSession."""
        from sqlalchemy.ext.asyncio import AsyncSession

        mock_engine = MagicMock()
        mock_engine.dispose = AsyncMock()
        mock_session = AsyncMock(spec=AsyncSession)
        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch(
                "app.db.database._create_worker_engine_and_session",
                return_value=(mock_engine, mock_session_maker),
            ),
        ):
            from app.db.database import worker_session

            async with worker_session() as session:
                assert session is mock_session

            mock_engine.dispose.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_worker_session_disposes_on_error(self):
        """Тест: worker_session гарантирует engine.dispose() даже при исключении."""
        mock_engine = MagicMock()
        mock_engine.dispose = AsyncMock()
        mock_session = AsyncMock()
        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch(
                "app.db.database._create_worker_engine_and_session",
                return_value=(mock_engine, mock_session_maker),
            ),
        ):
            from app.db.database import worker_session

            with pytest.raises(ValueError):
                async with worker_session() as session:
                    raise ValueError("test error")

            mock_engine.dispose.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_worker_session_closes_session_on_error(self):
        """Тест: session.__aexit__ вызывается даже при исключении."""
        mock_engine = MagicMock()
        mock_engine.dispose = AsyncMock()
        mock_session = AsyncMock()
        mock_aexit = AsyncMock(return_value=None)
        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = mock_aexit

        with (
            patch(
                "app.db.database._create_worker_engine_and_session",
                return_value=(mock_engine, mock_session_maker),
            ),
        ):
            from app.db.database import worker_session

            with pytest.raises(RuntimeError):
                async with worker_session() as session:
                    raise RuntimeError("db error")

            # session.__aexit__ вызван (это закрывает сессию)
            mock_aexit.assert_awaited_once()
            mock_engine.dispose.assert_awaited_once()


class TestCreateWorkerEngineAndSession:
    """Тесты функции _create_worker_engine_and_session."""

    def test_returns_tuple(self):
        """Тест: _create_worker_engine_and_session возвращает (engine, session_maker)."""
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
            from app.db.database import _create_worker_engine_and_session

            engine, session_maker = _create_worker_engine_and_session()

            assert hasattr(engine, "dispose")
            assert isinstance(session_maker, async_sessionmaker)
