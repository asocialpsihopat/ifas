"""
Общие утилиты для tools.

Предоставляет единый интерфейс для работы с базой данных в утилитах,
используя engine из app.db.database.

Functions:
    get_session: Контекстный менеджер для работы с сессией БД.
    get_session_with_commit: Контекстный менеджер с автокоммитом.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session_maker


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Контекстный менеджер для получения сессии БД.

    Автоматически закрывает сессию после использования.

    Yields:
        AsyncSession: Асинхронная сессия для работы с БД.

    Example:
        async with get_session() as session:
            result = await session.execute(select(Chunk))
            chunks = result.scalars().all()
    """
    session_maker = get_session_maker()
    async with session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


@asynccontextmanager
async def get_session_with_commit() -> AsyncGenerator[AsyncSession, None]:
    """
    Контекстный менеджер для получения сессии с автокоммитом.

    Автоматически коммитит транзакцию при успешном завершении блока.
    Закрывает сессию при выходе из блока.

    Yields:
        AsyncSession: Асинхронная сессия для работы с БД.

    Example:
        async with get_session_with_commit() as session:
            session.add(new_chunk)
    """
    session_maker = get_session_maker()
    async with session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
