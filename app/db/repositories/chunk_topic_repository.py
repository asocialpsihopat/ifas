"""
Репозиторий для работы с темами чанков (chunk_topics).
"""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import join

from app.db.models import ChunkTopic, Topic


class ChunkTopicRepository:
    """
    Репозиторий для работы с таблицей chunk_topics.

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

    async def get_by_chunk_id(self, chunk_id: int) -> list[str]:
        """
        Возвращает список display_name тем для указанного чанка.

        Args:
            chunk_id: ID чанка.

        Returns:
            list[str]: Список тем чанка.
        """
        stmt = (
            select(Topic.display_name)
            .select_from(join(ChunkTopic, Topic, ChunkTopic.topic_id == Topic.id))
            .where(ChunkTopic.chunk_id == chunk_id)
        )
        result = await self.session.execute(stmt)
        return [row[0] for row in result.fetchall()]

    async def get_by_chunk_ids(self, chunk_ids: list[int]) -> dict[int, list[str]]:
        """Возвращает темы для списка чанков одним запросом.

        Args:
            chunk_ids: Список ID чанков.

        Returns:
            dict[int, list[str]]: {chunk_id: [topic_name, ...]}.
        """
        if not chunk_ids:
            return {}
        stmt = (
            select(ChunkTopic.chunk_id, Topic.display_name)
            .select_from(join(ChunkTopic, Topic, ChunkTopic.topic_id == Topic.id))
            .where(ChunkTopic.chunk_id.in_(chunk_ids))
        )
        result = await self.session.execute(stmt)
        rows = result.fetchall()
        topics_map: dict[int, list[str]] = {}
        for chunk_id, name in rows:
            topics_map.setdefault(chunk_id, []).append(name)
        return topics_map

    async def create_batch(self, topics_data: list[dict]) -> list[ChunkTopic]:
        """
        Создаёт несколько записей связей чанк-тема.

        Args:
            topics_data: Список словарей с ключами chunk_id и topic_id.

        Returns:
            list[ChunkTopic]: Созданные записи.
        """
        topics = []
        for data in topics_data:
            topic = ChunkTopic(
                chunk_id=data["chunk_id"],
                topic_id=data["topic_id"],
            )
            topics.append(topic)
        self.session.add_all(topics)
        await self.session.flush()
        for topic in topics:
            await self.session.refresh(topic)
        return topics

    async def delete_by_chunk_id(self, chunk_id: int) -> None:
        """
        Удаляет все темы для конкретного чанка.

        Args:
            chunk_id: ID чанка.
        """
        await self.session.execute(delete(ChunkTopic).where(ChunkTopic.chunk_id == chunk_id))
