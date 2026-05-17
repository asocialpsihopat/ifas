"""
Репозиторий для работы со справочником тем (topics).
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Topic


class TopicRepository:
    """
    Репозиторий для работы с таблицей topics.

    Attributes:
        session: Асинхронная сессия SQLAlchemy.
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Инициализирует репозиторий.

        Args:
            session: Асинхронная сессия базы данных.
        """
        self.session = session

    async def get_or_create(self, normalized_name: str, display_name: str | None = None) -> Topic:
        """
        Возвращает тему по normalized_name или создаёт новую.

        Использует INSERT ... ON CONFLICT DO NOTHING для защиты
        от race condition при параллельных вызовах.

        Args:
            normalized_name: Нормализованное имя темы (лемма).
            display_name: Имя для отображения (оригинал). Если None — используется normalized_name.

        Returns:
            Topic: Объект темы.
        """
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        name_to_show = display_name or normalized_name
        stmt = pg_insert(Topic).values(
            normalized_name=normalized_name,
            display_name=name_to_show,
        ).on_conflict_do_nothing(index_elements=["normalized_name"])
        await self.session.execute(stmt)

        select_stmt = select(Topic).where(Topic.normalized_name == normalized_name)
        result = await self.session.execute(select_stmt)
        topic = result.scalar_one()
        return topic

    async def get_by_id(self, topic_id: int) -> Topic | None:
        """
        Возвращает тему по ID.

        Args:
            topic_id: ID темы.

        Returns:
            Topic | None: Объект темы или None.
        """
        stmt = select(Topic).where(Topic.id == topic_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_normalized_name(self, normalized_name: str) -> Topic | None:
        """
        Возвращает тему по normalized_name.

        Args:
            normalized_name: Нормализованное имя.

        Returns:
            Topic | None: Объект темы или None.
        """
        stmt = select(Topic).where(Topic.normalized_name == normalized_name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
