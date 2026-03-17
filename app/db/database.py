"""
Модуль работы с базой данных.

Содержит классы и функции для асинхронной работы с PostgreSQL базой данных
с использованием SQLAlchemy 2.0 и расширения pgvector для векторного поиска.

Classes:
    Base: Базовый класс для SQLAlchemy моделей.
    AsyncSession: Асинхронная сессия для работы с БД.

Functions:
    get_db: Генератор для получения сессии БД в зависимостях FastAPI.
    init_db: Инициализация базы данных (создание таблиц).
    close_db: Закрытие соединений с базой данных.
    check_db_connection: Проверка подключения к БД.
    get_engine: Получить движок БД.
    get_session_maker: Получить фабрику сессий.
"""

from collections.abc import AsyncGenerator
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


async def init_db() -> bool:
    """
    Инициализирует базу данных.

    Создает все таблицы, определенные в моделях, если они еще не существуют.
    При ошибке подключения логирует предупреждение, но не падает.

    Returns:
        bool: True если инициализация успешна, False если БД недоступна.
    """
    # Импортируем модели для их регистрации в Base.metadata
    from app.db import models  # noqa: F401

    try:
        logger.info("initializing_database")
        engine = get_engine()
        async with engine.begin() as conn:
            # Сначала создаём расширение pgvector (если ещё не создано)
            try:
                await conn.run_sync(
                    lambda sync_conn: sync_conn.execute(
                        __import__("sqlalchemy").text("CREATE EXTENSION IF NOT EXISTS vector")
                    )
                )
                logger.info("pgvector_extension_created")
            except Exception as ext_err:
                logger.warning("pgvector_extension_skip", error=str(ext_err))

            # Создаём таблицы (без индексов)
            try:
                # Создаём только таблицы, без индексов (индексы создаём отдельно)
                for table in Base.metadata.sorted_tables:
                    if not table.exists(bind=conn.sync_connection):
                        table.create(conn.sync_connection, checkfirst=True)
                logger.info(
                    "database_tables_created", tables=[t.name for t in Base.metadata.sorted_tables]
                )
            except Exception as table_err:
                error_str = str(table_err)
                logger.error("database_tables_error", error=error_str)
                raise

            # Создаём индексы отдельно (они могут уже существовать)
            try:
                for table in Base.metadata.sorted_tables:
                    for index in table.indexes:
                        index.create(conn.sync_connection, checkfirst=True)
                logger.info("database_indexes_created")
            except Exception as index_err:
                # Игнорируем ошибки индексов - они могут уже существовать
                error_str = str(index_err)
                if "already exists" in error_str:
                    logger.warning("database_indexes_skip", reason="already_exist")
                else:
                    logger.warning("database_indexes_warning", error=error_str)
        logger.info("database_initialized_successfully")
        _db_manager._initialized = True
        return True
    except Exception as e:
        logger.error("database_init_failed", error=str(e))
        return False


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


def create_session_maker_for_worker() -> async_sessionmaker[AsyncSession]:
    """
    Создает новую фабрику сессий для Celery worker процессов.

    Важно: Celery использует fork(), после чего соединения с БД
    из родительского процесса становятся невалидными.
    Эта функция создает изолированный движок для каждого worker процесса.

    Returns:
        async_sessionmaker: Новая фабрика сессий для worker.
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

    return session_maker
