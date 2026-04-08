"""
Общие утилиты для tools.

Предоставляет единый интерфейс для работы с базой данных в утилитах.

Functions:
    create_tool_session_maker: Создаёт фабрику сессий для утилит.
"""

import re
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

if TYPE_CHECKING:
    from app.core.config import Settings


def create_tool_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    """
    Создаёт фабрику сессий для утилит.

    Args:
        db_host: Опциональный хост БД (localhost или localhost:5432).

    Returns:
        async_sessionmaker[AsyncSession]: Фабрика для создания сессий.

    Example:
        session_maker = create_tool_session_maker("localhost:5432")
        async with session_maker() as session:
            result = await session.execute(select(Chunk))
    """
    from app.core.config import get_settings

    settings = get_settings()
    url = settings.database_url

    if db_host:
        if ":" in db_host:
            host, port = db_host.rsplit(":", 1)
            url = re.sub(r"@[^:/]+(?::\d+)?/", f"@{host}:{port}/", url)
        else:
            url = re.sub(r"@([^:]+):", f"@{db_host}:", url)

    engine = create_async_engine(url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
