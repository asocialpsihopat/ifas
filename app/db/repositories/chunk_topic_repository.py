"""
Репозиторий для работы с темами чанков (chunk_topics).
"""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ChunkTopic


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
        Возвращает список topic_text для указанного чанка.

        Args:
            chunk_id: ID чанка.

        Returns:
            list[str]: Список тем чанка.
        """
        stmt = select(ChunkTopic.topic_text).where(ChunkTopic.chunk_id == chunk_id)
        result = await self.session.execute(stmt)
        return [row[0] for row in result.fetchall()]

    async def create_batch(self, topics_data: list[dict]) -> list[ChunkTopic]:
        """
        Создаёт несколько записей тем чанков.

        Args:
            topics_data: Список словарей с данными тем.

        Returns:
            list[ChunkTopic]: Созданные записи.
        """
        topics = []
        for data in topics_data:
            topic = ChunkTopic(
                chunk_id=data["chunk_id"],
                topic_text=data["topic_text"],
                topic_normalized=data["topic_normalized"],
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
