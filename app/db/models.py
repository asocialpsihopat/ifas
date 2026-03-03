"""
Модели базы данных для системы анализа отзывов.

Содержит SQLAlchemy модели для хранения:
- raw_feedbacks: Сырые отзывы из CSV файлов
- chunks: Разбитые на смысловые части отзывы с эмбеддингами

Classes:
    RawFeedback: Модель для хранения сырых отзывов.
    Chunk: Модель для хранения обработанных чанков с векторами.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import Integer, String, DateTime, Index, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class RawFeedback(Base):
    """
    Модель для хранения сырых отзывов с фестиваля.
    
    Представляет одну запись из CSV файла с полными ответами респондента.
    
    Attributes:
        id: Уникальный идентификатор отзыва.
        year: Год проведения фестиваля.
        age: Возрастная группа респондента.
        job_field: Сфера деятельности.
        position: Позиция/должность.
        answers: JSON-объект с ответами на все вопросы.
        created_at: Дата и время создания записи.
        chunks: Связанные чанки (удаляются каскадом).
    """
    
    __tablename__ = "raw_feedbacks"

    # Поля таблицы
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        doc="Уникальный идентификатор отзыва"
    )
    year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        doc="Год фестиваля"
    )
    age: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Возрастная группа (например, '18—24')"
    )
    job_field: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Сфера деятельности респондента"
    )
    position: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Позиция/должность"
    )
    answers: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        doc="JSON-объект с ответами на все вопросы"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        doc="Дата и время создания записи"
    )
    
    # Связь с чанками - каскадное удаление
    chunks: Mapped[list["Chunk"]] = relationship(
        "Chunk",
        back_populates="raw_feedback",
        cascade="all, delete-orphan",
        doc="Связанные чанки этого отзыва"
    )
    
    # Индексы
    __table_args__ = (
        # Составной индекс по году и дате создания для быстрой фильтрации
        Index("ix_raw_feedbacks_year_created", "year", "created_at"),
    )


class Chunk(Base):
    """
    Модель для хранения смысловых частей отзывов.
    
    Представляет один семантический чанк с:
    - Текстом
    - Векторным представлением (эмбеддингом)
    - Сентиментом
    - Темами
    - Типом чанка
    
    Attributes:
        id: Уникальный идентификатор чанка.
        raw_feedback_id: ID связанного сырого отзыва.
        text: Текст чанка.
        embedding: Векторное представление (для поиска).
        sentiment: Сентимент (positive/neutral/negative).
        topics: Массив тем/тегов.
        chunk_type: Тип чанка (problem/praise/idea/philosophy/general).
        chunk_metadata: Дополнительные метаданные (JSON).
        created_at: Дата и время создания.
        raw_feedback: Связанный сырой отзыв.
    """
    
    __tablename__ = "chunks"

    # Поля таблицы
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        doc="Уникальный идентификатор чанка"
    )
    raw_feedback_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("raw_feedbacks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="ID связанного сырого отзыва"
    )
    text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        doc="Текстовое содержание чанка"
    )
    embedding: Mapped[Optional[list[float]]] = mapped_column(
        ARRAY(String),
        nullable=True,
        doc="Векторное представление для семантического поиска"
    )
    sentiment: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="neutral",
        doc="Сентимент: positive, neutral или negative"
    )
    topics: Mapped[list[str]] = mapped_column(
        ARRAY(String),
        nullable=False,
        default=list,
        doc="Массив тем/тегов (до 3)"
    )
    chunk_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="general",
        doc="Тип: problem, praise, idea, philosophy или general"
    )
    chunk_metadata: Mapped[dict] = mapped_column(
        "metadata",  # Имя колонки в БД
        JSONB,
        nullable=False,
        default=dict,
        doc="Дополнительные метаданные (год, возраст, вопрос и т.д.)"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        doc="Дата и время создания"
    )
    
    # Связь с сырым отзывом
    raw_feedback: Mapped["RawFeedback"] = relationship(
        "RawFeedback",
        back_populates="chunks",
        doc="Сырой отзыв, из которого получен этот чанк"
    )
    
    # Индексы
    __table_args__ = (
        # Индекс по сентименту для фильтрации
        Index("ix_chunks_sentiment", "sentiment"),
        # Индекс по типу чанка
        Index("ix_chunks_chunk_type", "chunk_type"),
        # GIN индекс для JSONB метаданных
        Index("ix_chunks_chunk_metadata", "metadata", postgresql_using="gin"),
        # GIN индекс для массива тем
        Index("ix_chunks_topics", "topics", postgresql_using="gin"),
    )
