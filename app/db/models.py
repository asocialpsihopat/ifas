"""
Модели базы данных для системы анализа отзывов.

Содержит SQLAlchemy модели для хранения:
- raw_feedbacks: Сырые отзывы из CSV файлов (архив)
- feedbacks: Нормализованные данные отзывов
- chunks: Разбитые на смысловые части отзывы с эмбеддингами
- problem_solution_mappings: Связи между проблемами и решениями

Classes:
    RawFeedback: Модель для хранения сырых отзывов (архив).
    Feedback: Модель для хранения нормализованных данных отзывов.
    Chunk: Модель для хранения обработанных чанков с векторами.
    ProblemSolutionMapping: Модель для связи проблем и решений.
"""

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class RawFeedback(Base):
    """
    Модель для хранения сырых отзывов с фестиваля (архив).

    Представляет одну запись из CSV файла с полными ответами респондента.
    Хранит данные as-is без изменений для архивных целей.

    Attributes:
        id: Уникальный идентификатор отзыва.
        year: Год проведения фестиваля.
        answers: JSON-объект с ответами на все вопросы.
        uploaded_at: Дата и время загрузки в систему.
    """

    __tablename__ = "raw_feedbacks"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор отзыва"
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True, doc="Год фестиваля")
    answers: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, doc="JSON-объект с ответами на все вопросы"
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        doc="Дата и время загрузки в систему",
    )

    __table_args__ = (Index("ix_raw_feedbacks_year_uploaded", "year", "uploaded_at"),)


class Feedback(Base):
    """
    Модель для хранения нормализованных данных отзывов.

    Содержит обработанные и типизированные данные из CSV:
    - демографическая информация
    - технические поля (год, дата)
    - бинарные флаги

    Attributes:
        id: Уникальный идентификатор.
        raw_feedback_id: Ссылка на архивную запись raw_feedbacks.
        year: Год проведения фестиваля.
        feedback_datetime: Дата и время ответа из CSV (Москва).
        age: Возрастная группа респондента.
        job_field: Сфера деятельности.
        position: Позиция/должность.
        first_time: Первый раз на фестивале?
        willing_to_help: Готов помочь?
    """

    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор"
    )
    raw_feedback_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("raw_feedbacks.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        doc="Ссылка на архивную запись raw_feedbacks",
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True, doc="Год фестиваля")
    interview_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Дата и время интервью/ответа из CSV (часовой пояс: Europe/Moscow)",
    )
    answers: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        doc="Ответы на вопросы: {vibe: str, praises: str, problems: str, solutions: str, proposals: str}",
    )
    age: Mapped[str | None] = mapped_column(
        String(50), nullable=True, doc="Возрастная группа (например, '18—24')"
    )
    job_field: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Сфера деятельности респондента"
    )
    position: Mapped[str | None] = mapped_column(Text, nullable=True, doc="Позиция/должность")
    first_time: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, doc="Первый раз на фестивале?"
    )
    willing_to_help: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, doc="Готов помочь?"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        doc="Дата и время создания записи",
    )

    chunks: Mapped[list["Chunk"]] = relationship(
        "Chunk",
        back_populates="feedback",
        cascade="all, delete-orphan",
        doc="Связанные чанки этого отзыва",
    )

    __table_args__ = (
        Index("ix_feedbacks_year", "year"),
        Index("ix_feedbacks_raw_feedback_id", "raw_feedback_id", unique=True),
        Index("ix_feedbacks_created_at", "created_at"),
        Index("ix_feedbacks_interview_date", "interview_date"),
    )


class Chunk(Base):
    """
    Модель для хранения смысловых частей отзывов.

    Представляет один семантический чанк с:
    - Текстом
    - Векторным представлением (эмбеддингом)
    - Сентиментом (float от -1 до 1)
    - Темами
    - Типом чанка

    Типы чанков (chunk_type):
    - похвала (praise) - положительная обратная связь
    - проблема (problem) - отрицательная обратная связь
    - предложение (proposal) - идеи и предложения
    - решение (solution) - понимание как решить проблему
    - вайб (vibe) - философские размышления о фестивале
    - общее (general) - остальное

    Attributes:
        id: Уникальный идентификатор чанка.
        feedback_id: ID связанного отзыва (feedbacks).
        text: Текст чанка.
        embedding: Векторное представление (для поиска).
        sentiment: Сентимент (float от -1 до 1).
        topics: Массив тем/тегов.
        chunk_type: Тип чанка.
        created_at: Дата и время создания.
    """

    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор чанка"
    )
    feedback_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("feedbacks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="ID связанного отзыва",
    )
    text: Mapped[str] = mapped_column(Text, nullable=False, doc="Текстовое содержание чанка")
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(1024),
        nullable=True,
        doc="Векторное представление для семантического поиска (pgvector)",
    )
    sentiment: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
        doc="Сентимент: от -1 (очень негативный) до 1 (очень позитивный)",
    )
    topics: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, default=list, doc="Массив тем/тегов на русском языке (до 3)"
    )
    chunk_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="общее",
        doc="Тип: похвала, проблема, предложение, решение, вайб или общее",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        doc="Дата и время создания",
    )

    feedback: Mapped["Feedback"] = relationship(
        "Feedback", back_populates="chunks", doc="Отзыв, из которого получен этот чанк"
    )

    __table_args__ = (
        Index("ix_chunks_sentiment", "sentiment"),
        Index("ix_chunks_chunk_type", "chunk_type"),
        Index("ix_chunks_topics", "topics", postgresql_using="gin"),
        Index("ix_chunks_created_at", "created_at"),
    )


class ProblemSolutionMapping(Base):
    """
    Модель для связи проблем и решений.

    Позволяет сопоставить чанк-проблему с чанком-решением.
    Не все проблемы имеют решения - связывание используется для анализа.

    Attributes:
        id: Уникальный идентификатор.
        problem_chunk_id: ID чанка-проблемы.
        solution_chunk_id: ID чанка-решения.
        confidence: Уверенность в связи (опционально).
        created_at: Дата создания записи.
    """

    __tablename__ = "problem_solution_mappings"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор"
    )
    problem_chunk_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("chunks.id", ondelete="CASCADE"),
        nullable=False,
        doc="ID чанка-проблемы",
    )
    solution_chunk_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("chunks.id", ondelete="CASCADE"),
        nullable=False,
        doc="ID чанка-решения",
    )
    confidence: Mapped[float | None] = mapped_column(
        Float, nullable=True, doc="Уверенность в связи (0-1)"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        doc="Дата создания записи",
    )

    __table_args__ = (
        Index("ix_problem_solution_mappings_problem", "problem_chunk_id"),
        Index("ix_problem_solution_mappings_solution", "solution_chunk_id"),
    )


class Question(Base):
    """
    Модель для хранения вопросов пользователей.

    Используется для кэширования ответов - при обращении к вопросу
    ищутся похожие чанки и показываются пользователю.

    Attributes:
        id: Уникальный идентификатор вопроса.
        text: Текст вопроса.
        embedding: Векторное представление вопроса (для поиска).
        cache_hits: Количество обращений к вопросу.
        created_at: Дата и время создания вопроса.
    """

    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор вопроса"
    )
    text: Mapped[str] = mapped_column(Text, nullable=False, doc="Текст вопроса")
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(1024),
        nullable=True,
        doc="Векторное представление для семантического поиска (pgvector)",
    )
    cache_hits: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, doc="Количество обращений к вопросу"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        doc="Дата и время создания вопроса",
    )

    __table_args__ = (
        Index("ix_questions_created_at", "created_at"),
        Index("ix_questions_cache_hits", "cache_hits"),
    )
