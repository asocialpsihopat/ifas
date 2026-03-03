from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings, get_app_settings


class Base(DeclarativeBase):
    pass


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

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    await engine.dispose()
