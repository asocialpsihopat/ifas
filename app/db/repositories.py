from typing import Optional
from datetime import datetime

from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RawFeedback, Chunk


class RawFeedbackRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        year: int,
        answers: dict,
        age: Optional[str] = None,
        job_field: Optional[str] = None,
        position: Optional[str] = None,
    ) -> RawFeedback:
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
        query = select(RawFeedback).order_by(RawFeedback.created_at.desc())
        if year is not None:
            query = query.where(RawFeedback.year == year)
        query = query.limit(limit).offset(offset)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def count(self, year: Optional[int] = None) -> int:
        query = select(func.count(RawFeedback.id))
        if year is not None:
            query = query.where(RawFeedback.year == year)
        result = await self.session.execute(query)
        return result.scalar_one()

    async def delete(self, feedback_id: int) -> bool:
        feedback = await self.get_by_id(feedback_id)
        if feedback:
            await self.session.delete(feedback)
            await self.session.flush()
            return True
        return False


class ChunkRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        raw_feedback_id: int,
        text: str,
        embedding: Optional[list[float]] = None,
        sentiment: str = "neutral",
        topics: list[str] | None = None,
        chunk_type: str = "general",
        chunk_metadata: dict | None = None,
    ) -> Chunk:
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
        result = await self.session.execute(
            select(Chunk).where(Chunk.id == chunk_id)
        )
        return result.scalar_one_or_none()

    async def get_by_feedback_id(self, feedback_id: int) -> list[Chunk]:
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
        from sqlalchemy import text
        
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
        result = await self.session.execute(
            delete(Chunk).where(Chunk.raw_feedback_id == feedback_id)
        )
        await self.session.flush()
        return result.rowcount if hasattr(result, 'rowcount') else result.row_count

    async def count(self) -> int:
        result = await self.session.execute(select(func.count(Chunk.id)))
        return result.scalar_one()
