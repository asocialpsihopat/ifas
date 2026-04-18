"""
Конфигурация Alembic для миграций базы данных.

Настраивает Alembic для работы с async SQLAlchemy engine
и использует модели SQLAlchemy для автогенерации миграций.

"""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Импортируем модели для target_metadata (необходимо для автогенерации)
from app.db.database import Base
from app.db.models import (  # noqa: F401
    Chunk,
    ChunkRelation,
    Feedback,
    FeedbackAnswer,
    FeedbackBatch,
    Question,
    SourceFeedback,
)

target_metadata = Base.metadata


def get_url() -> str:
    """Получает URL базы данных из переменной окружения."""
    return os.getenv("DATABASE_URL", "postgresql+asyncpg://ifas:ifas_password@localhost:5432/ifas")


def run_migrations_offline() -> None:
    """
    Запускает миграции в offline режиме.

    Конфигурирует контекст без подключения к БД.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Выполняет миграции с указанным соединением."""
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """
    Запускает миграции в async режиме.

    Создает async engine и выполняет миграции.
    """
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = get_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Запускает миграции в online режиме (async)."""
    import asyncio

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
