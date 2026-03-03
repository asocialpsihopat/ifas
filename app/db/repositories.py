"""
Репозитории для работы с базой данных.

Содержит классы для выполнения CRUD операций над моделями
RawFeedback и Chunk. Использует асинхронный SQLAlchemy.

Classes:
    RawFeedbackRepository: Репозиторий для работы с сырыми отзывами.
    ChunkRepository: Репозиторий для работы с чанками.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RawFeedback, Chunk


class RawFeedbackRepository:
    """
    Репозиторий для работы с сырыми отзывами.
    
    Предоставляет методы для создания, чтения, обновления и удаления
    записей в таблице raw_feedbacks.
    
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

    async def create(
        self,
        year: int,
        answers: dict,
        age: Optional[str] = None,
        job_field: Optional[str] = None,
        position: Optional[str] = None,
    ) -> RawFeedback:
        """
        Создает новую запись отзыва.
        
        Args:
            year: Год фестиваля.
            answers: Словарь с ответами на вопросы.
            age: Возрастная группа (опционально).
            job_field: Сфера деятельности (опционально).
            position: Позиция/должность (опционально).
            
        Returns:
            RawFeedback: Созданная запись с заполненным id.
        """
        feedback = RawFeedback(
            year=year,
            age=age,
            job_field=job_field,
            position=position,
            answers=answers,
            created_at=datetime.utcnow(),
        )
        self.session.add(feedback)
        await self.session.flush()
        await self.session.refresh(feedback)
        return feedback

    async def get_by_id(self, feedback_id: int) -> Optional[RawFeedback]:
        """
        Получает отзыв по идентификатору.
        
        Args:
            feedback_id: ID отзыва.
            
        Returns:
            Optional[RawFeedback]: Найденный отзыв или None.
        """
        result = await self.session.execute(
            select(RawFeedback).where(RawFeedback.id == feedback_id)
        )
        return result.scalar_one_or_none()

    async def list_(
        self,
        year: Optional[int] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[RawFeedback]:
        """
        Получает список отзывов с пагинацией и фильтрацией.
        
        Args:
            year: Год для фильтрации (опционально).
            limit: Максимальное количество записей.
            offset: Смещение для пагинации.
            
        Returns:
            list[RawFeedback]: Список отзывов.
        """
        query = select(RawFeedback).order_by(RawFeedback.created_at.desc())
        if year is not None:
            query = query.where(RawFeedback.year == year)
        query = query.limit(limit).offset(offset)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def count(self, year: Optional[int] = None) -> int:
        """
        Подсчитывает количество отзывов.
        
        Args:
            year: Год для фильтрации (опционально).
            
        Returns:
            int: Количество отзывов.
        """
        query = select(func.count(RawFeedback.id))
        if year is not None:
            query = query.where(RawFeedback.year == year)
        result = await self.session.execute(query)
        return result.scalar_one()

    async def delete(self, feedback_id: int) -> bool:
        """
        Удаляет отзыв по ID.
        
        Args:
            feedback_id: ID отзыва для удаления.
            
        Returns:
            bool: True если отзыв был удален, False если не найден.
        """
        feedback = await self.get_by_id(feedback_id)
        if feedback:
            await self.session.delete(feedback)
            await self.session.flush()
            return True
        return False


class ChunkRepository:
    """
    Репозиторий для работы с чанками отзывов.
    
    Предоставляет методы для создания, чтения и поиска чанков,
    включая векторный поиск через pgvector.
    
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

    async def create(
        self,
        raw_feedback_id: int,
        text: str,
        embedding: Optional[list[float]] = None,
        sentiment: str = "neutral",
        topics: Optional[list[str]] = None,
        chunk_type: str = "general",
        chunk_metadata: Optional[dict] = None,
    ) -> Chunk:
        """
        Создает новый чанк.
        
        Args:
            raw_feedback_id: ID связанного сырого отзыва.
            text: Текст чанка.
            embedding: Векторное представление (опционально).
            sentiment: Сентимент (positive/neutral/negative).
            topics: Список тем.
            chunk_type: Тип чанка.
            chunk_metadata: Дополнительные метаданные.
            
        Returns:
            Chunk: Созданный чанк.
        """
        chunk = Chunk(
            raw_feedback_id=raw_feedback_id,
            text=text,
            embedding=embedding,
            sentiment=sentiment,
            topics=topics or [],
            chunk_type=chunk_type,
            chunk_metadata=chunk_metadata or {},
            created_at=datetime.utcnow(),
        )
        self.session.add(chunk)
        await self.session.flush()
        await self.session.refresh(chunk)
        return chunk

    async def create_batch(
        self,
        chunks_data: list[dict],
    ) -> list[Chunk]:
        """
        Создает несколько чанков за один запрос.
        
        Args:
            chunks_data: Список словарей с данными чанков.
            
        Returns:
            list[Chunk]: Созданные чанки.
        """
        chunks = []
        for data in chunks_data:
            chunk = Chunk(
                raw_feedback_id=data["raw_feedback_id"],
                text=data["text"],
                embedding=data.get("embedding"),
                sentiment=data.get("sentiment", "neutral"),
                topics=data.get("topics", []),
                chunk_type=data.get("chunk_type", "general"),
                chunk_metadata=data.get("chunk_metadata", {}),
                created_at=datetime.utcnow(),
            )
            chunks.append(chunk)
        self.session.add_all(chunks)
        await self.session.flush()
        for chunk in chunks:
            await self.session.refresh(chunk)
        return chunks

    async def get_by_id(self, chunk_id: int) -> Optional[Chunk]:
        """
        Получает чанк по ID.
        
        Args:
            chunk_id: ID чанка.
            
        Returns:
            Optional[Chunk]: Найденный чанк или None.
        """
        result = await self.session.execute(
            select(Chunk).where(Chunk.id == chunk_id)
        )
        return result.scalar_one_or_none()

    async def get_by_feedback_id(self, feedback_id: int) -> list[Chunk]:
        """
        Получает все чанки для конкретного отзыва.
        
        Args:
            feedback_id: ID сырого отзыва.
            
        Returns:
            list[Chunk]: Список чанков.
        """
        result = await self.session.execute(
            select(Chunk)
            .where(Chunk.raw_feedback_id == feedback_id)
            .order_by(Chunk.created_at)
        )
        return list(result.scalars().all())

    async def search_by_embedding(
        self,
        embedding: list[float],
        top_k: int = 10,
        sentiment_filter: Optional[str] = None,
        chunk_type_filter: Optional[str] = None,
    ) -> list[Chunk]:
        """
        Выполняет векторный поиск чанков по косинусному сходству.
        
        Использует pgvector для эффективного поиска похожих векторов.
        
        Args:
            embedding: Вектор для поиска.
            top_k: Количество результатов.
            sentiment_filter: Фильтр по сентименту (опционально).
            chunk_type_filter: Фильтр по типу чанка (опционально).
            
        Returns:
            list[Chunk]: Найденные чанки, отсортированные по релевантности.
        """
        query = (
            select(Chunk)
            .order_by(Chunk.embedding.cosine_distance(embedding))
            .limit(top_k)
        )
        
        if sentiment_filter:
            query = query.where(Chunk.sentiment == sentiment_filter)
        if chunk_type_filter:
            query = query.where(Chunk.chunk_type == chunk_type_filter)
        
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def delete_by_feedback_id(self, feedback_id: int) -> int:
        """
        Удаляет все чанки связанные с отзывом.
        
        Args:
            feedback_id: ID сырого отзыва.
            
        Returns:
            int: Количество удаленных чанков.
        """
        result = await self.session.execute(
            delete(Chunk).where(Chunk.raw_feedback_id == feedback_id)
        )
        await self.session.flush()
        # SQLAlchemy 2.0 использует row_count
        return result.row_count if hasattr(result, 'row_count') else result.rowcount

    async def count(self) -> int:
        """
        Подсчитывает общее количество чанков.
        
        Returns:
            int: Количество чанков в базе.
        """
        result = await self.session.execute(select(func.count(Chunk.id)))
        return result.scalar_one()
