"""
Модуль работы с базой данных.

Содержит классы и функции для асинхронной работы с PostgreSQL базой данных
с использованием SQLAlchemy 2.0 и расширения pgvector для векторного поиска.

Classes:
    Base: Базовый класс для SQLAlchemy моделей.
    AsyncSession: Асинхронная сессия для работы с БД.

Functions:
    get_db: Генератор для получения сессии БД в зависимостях FastAPI.
    close_db: Закрытие соединений с базой данных.
    check_db_connection: Проверка подключения к БД.
    get_engine: Получить движок БД.
    get_session_maker: Получить фабрику сессий.
    ensure_pgvector: Убедиться что расширение pgvector установлено.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)


class Base(DeclarativeBase):
    """
    Базовый класс для всех моделей SQLAlchemy.

    Наследует DeclarativeBase для автоматического создания таблиц
    на основе определенных классов моделей.
    """

    pass


class _DatabaseManager:
    """
    Менеджер для lazy initialization движка базы данных.

    Обеспечивает отложенное создание движка и грациозную обработку
    ошибок подключения.
    """

    _engine: AsyncEngine | None = None
    _session_maker: async_sessionmaker[AsyncSession] | None = None
    _initialized: bool = False

    def _create_engine(self) -> AsyncEngine:
        """Создает движок базы данных."""
        settings = get_settings()
        app_settings = get_app_settings()
        db_config = app_settings.database

        engine = create_async_engine(
            settings.database_url,
            pool_size=db_config.get("pool_size", 10),
            max_overflow=db_config.get("max_overflow", 20),
            pool_timeout=db_config.get("pool_timeout", 30),
            pool_recycle=db_config.get("pool_recycle", 3600),
            echo=db_config.get("echo", False),
        )
        return engine

    def get_engine(self) -> AsyncEngine:
        """Lazy creation of database engine."""
        if self._engine is None:
            logger.info("creating_database_engine", database_url="postgresql://***")
            self._engine = self._create_engine()
        return self._engine

    def get_session_maker(self) -> async_sessionmaker[AsyncSession]:
        """Lazy creation of session maker."""
        if self._session_maker is None:
            self._session_maker = async_sessionmaker(
                self.get_engine(),
                class_=AsyncSession,
                expire_on_commit=False,
            )
        return self._session_maker


_db_manager = _DatabaseManager()


def get_engine() -> AsyncEngine:
    """Возвращает движок базы данных (lazy initialization)."""
    return _db_manager.get_engine()


def get_session_maker() -> async_sessionmaker[AsyncSession]:
    """Возвращает фабрику сессий (lazy initialization)."""
    return _db_manager.get_session_maker()


async def get_db() -> AsyncGenerator[AsyncSession]:
    """
    Генератор для получения асинхронной сессии базы данных.

    Предназначен для использования в качестве Depends() в FastAPI.
    Автоматически закрывает сессию после использования.

    Yields:
        AsyncSession: Асинхронная сессия для работы с БД.

    Example:
        @app.get("/items")
        async def get_items(db: AsyncSession = Depends(get_db)):
            result = await db.execute(select(Item))
            return result.scalars().all()
    """
    session_maker = get_session_maker()
    async with session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


async def ensure_pgvector() -> None:
    """
    Убеждается что расширение pgvector установлено.

    Создает расширение если оно ещё не существует.
    Безопасно вызывать多次 - использует IF NOT EXISTS.

    Raises:
        Exception: При ошибке создания расширения (пропускается с warning).
    """
    from sqlalchemy import text

    engine = get_engine()
    try:
        async with engine.connect() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.commit()
        logger.info("pgvector_extension_ready")
    except Exception as e:
        # Extension creation is non-critical — app can start without vector search
        logger.warning("pgvector_extension_skip", error=str(e))


async def check_db_connection() -> bool:
    """
    Проверяет подключение к базе данных.

    Выполняет тестовый запрос для проверки доступности БД.

    Returns:
        bool: True если подключение работает, False в противном случае.
    """
    try:
        from sqlalchemy import text

        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.warning(
            "database_connection_check_failed",
            error=str(e),
        )
        return False


async def close_db() -> None:
    """
    Закрывает все соединения с базой данных.

    Вызывается при остановке приложения для корректного
    завершения соединений и освобождения ресурсов.
    """
    if _db_manager._engine is not None:
        logger.info("closing_database_connections")
        await _db_manager._engine.dispose()
        _db_manager._engine = None
        _db_manager._session_maker = None
        _db_manager._initialized = False


async_session_maker = get_session_maker


def _create_worker_engine_and_session() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """
    Создаёт изолированный engine и session_maker для Celery worker.

    Важно: Celery использует fork(), после чего соединения с БД
    из родительского процесса становятся невалидными.
    Эта функция создает изолированный движок для каждого worker процесса.

    Returns:
        tuple[AsyncEngine, async_sessionmaker]: Движок и фабрика сессий.
    """
    settings = get_settings()
    app_settings = get_app_settings()
    db_config = app_settings.database

    engine = create_async_engine(
        settings.database_url,
        pool_size=db_config.get("pool_size", 5),
        max_overflow=db_config.get("max_overflow", 10),
        pool_timeout=db_config.get("pool_timeout", 30),
        pool_recycle=db_config.get("pool_recycle", 1800),
        echo=db_config.get("echo", False),
    )

    session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    return engine, session_maker


@asynccontextmanager
async def worker_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Контекстный менеджер для Celery worker процессов.

    Создаёт изолированный engine + session_maker, гарантирует
    engine.dispose() при выходе (даже при исключении).

    Важно: Celery использует fork(), соединения из родительского
    процесса невалидны — нужен изолированный engine.

    Yields:
        AsyncSession: Асинхронная сессия для работы с БД.

    Example:
        async def my_celery_task():
            async with worker_session() as session:
                repo = FeedbackRepository(session)
                feedback = await repo.get_by_id(123)
                await session.commit()
    """
    engine, session_maker = _create_worker_engine_and_session()
    try:
        async with session_maker() as session:
            yield session
    finally:
        await engine.dispose()
        logger.debug("worker_session_disposed")
