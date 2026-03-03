from datetime import datetime
from typing import Optional

from sqlalchemy import Integer, String, DateTime, Index, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class RawFeedback(Base):
    __tablename__ = "raw_feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    age: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    job_field: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    position: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    answers: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    chunks: Mapped[list["Chunk"]] = relationship(
        "Chunk", back_populates="raw_feedback", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_raw_feedbacks_year_created", "year", "created_at"),
    )


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    raw_feedback_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("raw_feedbacks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Optional[list[float]]] = mapped_column(ARRAY(String), nullable=True)
    sentiment: Mapped[str] = mapped_column(
        String(20), nullable=False, default="neutral"
    )
    topics: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False, default=list)
    chunk_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="general"
    )
    chunk_metadata: Mapped[dict] = mapped_column("metadata", JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    raw_feedback: Mapped["RawFeedback"] = relationship(
        "RawFeedback", back_populates="chunks"
    )

    __table_args__ = (
        Index("ix_chunks_sentiment", "sentiment"),
        Index("ix_chunks_chunk_type", "chunk_type"),
        Index("ix_chunks_chunk_metadata", "metadata", postgresql_using="gin"),
        Index("ix_chunks_topics", "topics", postgresql_using="gin"),
    )
