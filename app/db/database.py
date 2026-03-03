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
"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings, get_app_settings


class Base(DeclarativeBase):
    """
    Базовый класс для всех моделей SQLAlchemy.
    
    Наследует DeclarativeBase для автоматического создания таблиц
    на основе определенных классов моделей.
    """
    pass


# Инициализация движка базы данных
settings = get_settings()
app_settings = get_app_settings()
db_config = app_settings.database

# Создаем асинхронный движок для работы с PostgreSQL
engine = create_async_engine(
    settings.database_url,
    pool_size=db_config.get("pool_size", 10),
    max_overflow=db_config.get("max_overflow", 20),
    pool_timeout=db_config.get("pool_timeout", 30),
    pool_recycle=db_config.get("pool_recycle", 3600),
    echo=db_config.get("echo", False),
)

# Фабрика асинхронных сессий
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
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
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    """
    Инициализирует базу данных.
    
    Создает все таблицы, определенные в моделях, если они еще не существуют.
    Обычно вызывается при запуске приложения.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """
    Закрывает все соединения с базой данных.
    
    Вызывается при остановке приложения для корректного
    завершения соединений и освобождения ресурсов.
    """
    await engine.dispose()
