"""
Специфичные методы для tools.

Методы, не покрытые app/db/repositories.py, но необходимые
для работы утилит. Следует паттерну Repository для согласованности
с production кодом.

Classes:
    ToolChunkRepository: Специфичные методы для работы с чанками.
    ToolQuestionRepository: Специфичные методы для работы с вопросами.
    ToolFeedbackAnswerRepository: Специфичные методы для работы с ответами.
"""

from collections.abc import Sequence

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk, Feedback, FeedbackAnswer, Question


class ToolChunkRepository:
    """
    Специфичные методы для работы с чанками в tools.

    Дополняет app.db.repositories.ChunkRepository методами,
    специфичными для утилит.

    Attributes:
        session: Асинхронная сессия БД.
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Инициализирует репозиторий.

        Args:
            session: Асинхронная сессия базы данных.
        """
        self.session = session

    async def get_all_without_embedding(self, limit: int = 1000) -> Sequence[Chunk]:
        """
        Получает чанки без эмбеддингов.

        Args:
            limit: Максимальное количество результатов.

        Returns:
            Sequence[Chunk]: Список чанков без эмбеддингов.
        """
        result = await self.session.execute(
            select(Chunk).where(Chunk.embedding.is_(None)).limit(limit)
        )
        return result.scalars().all()

    async def clear_all_embeddings(self) -> int:
        """
        Очищает все эмбеддинги в чанках.

        Returns:
            int: Количество обновлённых записей.
        """
        result = await self.session.execute(update(Chunk).values(embedding=None))
        await self.session.commit()
        return result.rowcount  # type: ignore[attr-defined]

    async def replace_topic_in_chunks(self, old_topic: str, new_topic: str) -> int:
        """
        Заменяет указанную тему на новую во всех чанках.

        Args:
            old_topic: Тема для замены.
            new_topic: Новая тема.

        Returns:
            int: Количество обновлённых чанков.
        """
        result = await self.session.execute(select(Chunk).where(Chunk.topics.contains([old_topic])))
        chunks = result.scalars().all()
        count = 0
        for chunk in chunks:
            if old_topic in chunk.topics:
                chunk.topics = [new_topic if t == old_topic else t for t in chunk.topics]
                count += 1
        await self.session.commit()
        return count

    async def count_all(self) -> int:
        """
        Подсчитывает общее количество чанков.

        Returns:
            int: Количество чанков.
        """
        result = await self.session.execute(select(func.count(Chunk.id)))
        return result.scalar() or 0

    async def count_without_embedding(self) -> int:
        """
        Подсчитывает количество чанков без эмбеддингов.

        Returns:
            int: Количество чанков без эмбеддингов.
        """
        result = await self.session.execute(
            select(func.count(Chunk.id)).where(Chunk.embedding.is_(None))
        )
        return result.scalar() or 0


class ToolQuestionRepository:
    """
    Специфичные методы для работы с вопросами в tools.

    Дополняет app.db.repositories.QuestionRepository методами,
    специфичными для утилит.

    Attributes:
        session: Асинхронная сессия БД.
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Инициализирует репозиторий.

        Args:
            session: Асинхронная сессия базы данных.
        """
        self.session = session

    async def get_all_without_embedding(self, limit: int = 1000) -> Sequence[Question]:
        """
        Получает вопросы без эмбеддингов.

        Args:
            limit: Максимальное количество результатов.

        Returns:
            Sequence[Question]: Список вопросов без эмбеддингов.
        """
        result = await self.session.execute(
            select(Question).where(Question.embedding.is_(None)).limit(limit)
        )
        return result.scalars().all()

    async def clear_all_embeddings(self) -> int:
        """
        Очищает все эмбеддинги в вопросах.

        Returns:
            int: Количество обновлённых записей.
        """
        result = await self.session.execute(update(Question).values(embedding=None))
        await self.session.commit()
        return result.rowcount  # type: ignore[attr-defined]

    async def count_all(self) -> int:
        """
        Подсчитывает общее количество вопросов.

        Returns:
            int: Количество вопросов.
        """
        result = await self.session.execute(select(func.count(Question.id)))
        return result.scalar() or 0

    async def count_without_embedding(self) -> int:
        """
        Подсчитывает количество вопросов без эмбеддингов.

        Returns:
            int: Количество вопросов без эмбеддингов.
        """
        result = await self.session.execute(
            select(func.count(Question.id)).where(Question.embedding.is_(None))
        )
        return result.scalar() or 0


class ToolFeedbackAnswerRepository:
    """
    Специфичные методы для работы с ответами в tools.

    Предоставляет удобные методы для получения данных об ответах
    в формате, готовом для использования в утилитах.

    Attributes:
        session: Асинхронная сессия БД.
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Инициализирует репозиторий.

        Args:
            session: Асинхронная сессия базы данных.
        """
        self.session = session

    async def get_by_feedback_id(self, feedback_id: int) -> Sequence[FeedbackAnswer]:
        """
        Получает все ответы для указанного отзыва.

        Args:
            feedback_id: ID отзыва.

        Returns:
            Sequence[FeedbackAnswer]: Список ответов.
        """
        result = await self.session.execute(
            select(FeedbackAnswer)
            .where(FeedbackAnswer.feedback_id == feedback_id)
            .order_by(FeedbackAnswer.question_type)
        )
        return result.scalars().all()

    async def get_all_texts_for_feedback(self, feedback_id: int) -> dict[str, str]:
        """
        Получает тексты ответов в формате {question_type: text}.

        Args:
            feedback_id: ID отзыва.

        Returns:
            dict[str, str]: Словарь {тип_ответа: текст_ответа}.
        """
        answers = await self.get_by_feedback_id(feedback_id)
        return {a.question_type: a.answer_text for a in answers if a.answer_text}

    async def get_feedback_data_for_prompt(self, feedback_id: int, feedback: Feedback) -> dict:
        """
        Получает полные данные отзыва в формате для генерации промпта.

        Args:
            feedback_id: ID отзыва.
            feedback: Объект Feedback из БД.

        Returns:
            dict: Данные в формате для ChunkingService.
        """
        answers = await self.get_all_texts_for_feedback(feedback_id)

        return {
            "feedback_id": feedback.id,
            "year": feedback.year,
            "age": feedback.age,
            "occupation": feedback.occupation,
            "answers": answers,
        }
