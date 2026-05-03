"""
Модели базы данных для системы анализа отзывов.

Содержит SQLAlchemy модели для хранения:
- source_feedbacks: Сырые отзывы из CSV файлов (архив)
- feedbacks: Нормализованные данные отзывов
- feedback_answers: Ответы на вопросы с метаданными
- chunks: Разбитые на смысловые части отзывы с эмбеддингами
- chunk_topics: Темы чанков с лемматизацией
- feedback_batches: Батчи отзывов для LLM обработки
- questions: Кэш вопросов пользователей для RAG

Classes:
    SourceFeedback: Модель для хранения сырых отзывов (архив).
    Feedback: Модель для хранения нормализованных данных отзывов.
    FeedbackAnswer: Модель для хранения ответов с метаданными.
    Chunk: Модель для хранения обработанных чанков с векторами.
    ChunkTopic: Модель для хранения тем чанков с лемматизацией.
    FeedbackBatch: Модель для хранения батчей отзывов.
    Question: Модель для кэширования вопросов.
"""

import uuid
from datetime import UTC, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class SourceFeedback(Base):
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

    __tablename__ = "source_feedbacks"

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
        default=lambda: datetime.now(UTC),
        doc="Дата и время загрузки в систему",
    )

    __table_args__ = (Index("ix_source_feedbacks_year_uploaded", "year", "uploaded_at"),)


class Feedback(Base):
    """
    Модель для хранения нормализованных данных отзывов.

    Содержит обработанные и типизированные данные из CSV:
    - демографическая информация
    - технические поля (год, дата)
    - бинарные флаги
    - метаданные отзыва (headline, sentiment, etc.)

    Attributes:
        id: Уникальный идентификатор.
        source_id: Ссылка на архивную запись source_feedbacks.
        year: Год проведения фестиваля.
        answered_at: Дата и время ответа из CSV (Москва).
        age: Возрастная группа респондента.
        occupation: Сфера деятельности.
        position: Позиция/должность.
        first_time: Первый раз на фестивале?
        willing_to_help: Готов помочь?
        headline: Эмоциональный заголовок отзыва.
        overall_sentiment: Общая тональность отзыва (-1.0 до 1.0).
        is_detailed: Развёрнутый ответ с деталями или краткий список (True = развёрнуто, False = кратко).
        main_topics: 1-2 главные темы отзыва.
        writing_style: Стиль написания.
        response_length: Общая длина ответа (сумма символов).
    """

    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор"
    )
    source_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("source_feedbacks.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        doc="Ссылка на архивную запись source_feedbacks",
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True, doc="Год фестиваля")
    answered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Дата и время интервью/ответа из CSV (часовой пояс: Europe/Moscow)",
    )
    age: Mapped[str | None] = mapped_column(
        String(50), nullable=True, doc="Возрастная группа (например, '18—24')"
    )
    occupation: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Сфера деятельности респондента"
    )
    position: Mapped[str | None] = mapped_column(Text, nullable=True, doc="Позиция/должность")
    first_time: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, doc="Первый раз на фестивале?"
    )
    willing_to_help: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, doc="Готов помочь?"
    )
    headline: Mapped[str | None] = mapped_column(
        String(200), nullable=True, doc="Эмоциональный заголовок отзыва (до 10 слов)"
    )
    overall_sentiment: Mapped[float | None] = mapped_column(
        Float, nullable=True, doc="Общая тональность отзыва (-1.0 до 1.0)"
    )
    is_detailed: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, doc="Развёрнутый ответ (True) или краткий список (False)"
    )
    main_topics: Mapped[list[str] | None] = mapped_column(
        ARRAY(Text), nullable=True, doc="1-2 главные темы отзыва"
    )
    writing_style: Mapped[str | None] = mapped_column(
        String(50), nullable=True, doc="Стиль написания отзыва"
    )
    response_length: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, doc="Общая длина ответа (сумма символов)"
    )
    is_processed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        doc="Признак полной обработки анкеты (все чанки и связи созданы)",
    )
    processing_stage: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        doc="Текущий этап обработки: stage1, stage2, completed, или null если не обрабатывается",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        doc="Дата и время создания записи",
    )

    source: Mapped["SourceFeedback"] = relationship(
        "SourceFeedback", doc="Связанная архивная запись"
    )
    answers: Mapped[list["FeedbackAnswer"]] = relationship(
        "FeedbackAnswer",
        back_populates="feedback",
        cascade="all, delete-orphan",
        doc="Ответы на вопросы этого отзыва",
    )
    chunks: Mapped[list["Chunk"]] = relationship(
        "Chunk",
        back_populates="feedback",
        cascade="all, delete-orphan",
        doc="Связанные чанки этого отзыва",
    )

    __table_args__ = (
        Index("ix_feedbacks_year", "year"),
        Index("ix_feedbacks_source_id", "source_id", unique=True),
        Index("ix_feedbacks_created_at", "created_at"),
        Index("ix_feedbacks_answered_at", "answered_at"),
        Index("ix_feedbacks_overall_sentiment", "overall_sentiment"),
        Index("ix_feedbacks_processing_stage", "processing_stage"),
    )


class FeedbackAnswer(Base):
    """
    Модель для хранения ответов на вопросы с метаданными.

    Каждый отзыв содержит 5 ответов на вопросы (vibe, praise, problem, solution, proposal).
    Для каждого ответа хранятся метаданные от LLM.

    Attributes:
        id: Уникальный идентификатор.
        feedback_id: Ссылка на отзыв.
        question_type: Тип вопроса (vibe/praise/problem/solution/proposal).
        headline: Эмоциональный заголовок ответа.
        sentiment: Тональность ответа (-1.0 до 1.0).
        is_detailed: Развёрнутый ответ с деталями или краткий список (True = развёрнуто, False = кратко).
        detailed_topics: Темы, подробно раскрытые в ответе.
        created_at: Дата создания записи.
    """

    __tablename__ = "feedback_answers"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор"
    )
    feedback_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("feedbacks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="ID связанного отзыва",
    )
    question_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Тип вопроса: vibe, praise, problem, solution, proposal",
    )
    answer_text: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Текст ответа респондента"
    )
    headline: Mapped[str | None] = mapped_column(
        String(200), nullable=True, doc="Эмоциональный заголовок ответа (до 10 слов)"
    )
    sentiment: Mapped[float | None] = mapped_column(
        Float, nullable=True, doc="Тональность ответа (-1.0 до 1.0)"
    )
    is_detailed: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, doc="Развёрнутый ответ (True) или краткий список (False)"
    )
    detailed_topics: Mapped[list[str] | None] = mapped_column(
        ARRAY(Text), nullable=True, doc="Темы, подробно раскрытые в ответе"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        doc="Дата и время создания",
    )

    feedback: Mapped["Feedback"] = relationship(
        "Feedback", back_populates="answers", doc="Отзыв, которому принадлежит ответ"
    )

    __table_args__ = (
        UniqueConstraint("feedback_id", "question_type", name="uq_feedback_answer_type"),
        Index("ix_feedback_answers_question_type", "question_type"),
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
    chunk_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="общее",
        doc="Тип: похвала, проблема, предложение, решение, вайб или общее",
    )
    position: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Порядок чанка внутри ответа"
    )
    start_char: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Позиция начала чанка в исходном ответе"
    )
    end_char: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Позиция конца чанка в исходном ответе"
    )
    normalized_text: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Текст с нормализованными пробелами и регистром"
    )
    lemma_text: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Лемматизированный текст без стоп-слов"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        doc="Дата и время создания",
    )

    feedback: Mapped["Feedback"] = relationship(
        "Feedback", back_populates="chunks", doc="Отзыв, из которого получен этот чанк"
    )
    chunk_topics: Mapped[list["ChunkTopic"]] = relationship(
        "ChunkTopic",
        back_populates="chunk",
        cascade="all, delete-orphan",
        doc="Темы чанка",
    )

    @property
    def topics(self) -> list[str]:
        """
        Возвращает список тем чанка.

        Property для обратной совместимости: извлекает темы
        из связанных объектов chunk_topics через Topic.

        Returns:
            list[str]: Список тем (display_name).
        """
        if not self.chunk_topics:
            return []
        return [ct.topic.display_name for ct in self.chunk_topics if ct.topic]

    @topics.setter
    def topics(self, value: list[str]) -> None:
        """
        Устанавливает темы чанка.

        Создаёт объекты ChunkTopic из списка строк.
        Используется при создании чанка через конструктор.

        Args:
            value: Список тем (строк).
        """
        from app.core.logging import get_logger
        logger = get_logger(__name__)
        logger.warning(
            "Direct assignment to chunk.topics is deprecated. "
            "Use ChunkTopicRepository instead."
        )
        # Не создаём объекты здесь, так как нужен chunk.id (после flush)
        # Темы должны сохраняться через репозиторий

    __table_args__ = (
        Index("ix_chunks_sentiment", "sentiment"),
        Index("ix_chunks_chunk_type", "chunk_type"),
        Index("ix_chunks_created_at", "created_at"),
    )


class Topic(Base):
    """
    Справочник нормализованных тем.

    Хранит уникальные темы, чтобы избежать дублирования
    в таблице chunk_topics.

    Attributes:
        id: Суррогатный первичный ключ.
        normalized_name: Нормализованное имя (лемма, уникальное).
        display_name: Имя для отображения (может быть леммой или исходным текстом).
        created_at: Дата и время создания.
    """

    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Суррогатный ключ"
    )
    normalized_name: Mapped[str] = mapped_column(
        Text, unique=True, nullable=False, doc="Нормализованное имя (лемма)"
    )
    display_name: Mapped[str] = mapped_column(
        Text, nullable=False, doc="Имя для отображения"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        doc="Дата и время создания",
    )

    chunk_topics: Mapped[list["ChunkTopic"]] = relationship(
        "ChunkTopic", back_populates="topic", doc="Связи с чанками"
    )

    __table_args__ = (Index("ix_topics_normalized_name", "normalized_name"),)


class ChunkTopic(Base):
    """
    Связь многие-ко-многим между чанками и темами.

    Attributes:
        id: UUID идентификатор записи.
        chunk_id: Ссылка на чанк.
        topic_id: Ссылка на тему (topics.id).
        created_at: Дата и время создания.
    """

    __tablename__ = "chunk_topics"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
        doc="UUID идентификатор записи",
    )
    chunk_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("chunks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Ссылка на чанк",
    )
    topic_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Ссылка на тему",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        doc="Дата и время создания",
    )

    chunk: Mapped["Chunk"] = relationship(
        "Chunk", back_populates="chunk_topics", doc="Связанный чанк"
    )
    topic: Mapped["Topic"] = relationship(
        "Topic", back_populates="chunk_topics", doc="Связанная тема"
    )

    __table_args__ = (
        Index("ix_chunk_topics_chunk_id", "chunk_id"),
        Index("ix_chunk_topics_topic_id", "topic_id"),
        UniqueConstraint("chunk_id", "topic_id", name="uq_chunk_topics_chunk_id_topic_id"),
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
        default=lambda: datetime.now(UTC),
        doc="Дата и время создания вопроса",
    )

    __table_args__ = (
        Index("ix_questions_created_at", "created_at"),
        Index("ix_questions_cache_hits", "cache_hits"),
    )


class FeedbackBatch(Base):
    """
    Модель для хранения батчей отзывов, отправленных на обработку в LLM.

    Представляет собой единицу обработки — группу отзывов, которая
    отправляется в LLM за один запрос. Содержит как состав батча,
    так и метрики LLM взаимодействия.

    Attributes:
        id: Уникальный идентификатор батча.
        feedback_ids: Список ID отзывов в батче.
        batch_count: Количество отзывов в батче.
        stage: Этап обработки (stage1, stage2).
        status: Статус обработки (NEW, PROCESSING, COMPLETED, FAILED).
        llm_request_id: ID запроса к LLM.
        model: Название модели LLM.
        provider: Провайдер LLM.
        duration_ms: Время выполнения в миллисекундах.
        prompt_tokens: Токены в запросе.
        completion_tokens: Токены в ответе.
        reasoning_tokens: Токены в reasoning.
        total_tokens: Всего токенов.
        cost: Стоимость в USD.
        reasoning_text: Текст reasoning от LLM.
        created_at: Дата создания.
        completed_at: Дата завершения обработки.
    """

    __tablename__ = "feedback_batches"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор"
    )
    feedback_ids: Mapped[list[int] | None] = mapped_column(
        ARRAY(Integer),
        nullable=True,
        doc="Список ID отзывов в батче",
    )
    batch_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        doc="Количество отзывов в батче",
    )
    stage: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        doc="Этап обработки: stage1, stage2",
    )
    status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        doc="Статус: NEW, PROCESSING, COMPLETED, FAILED",
    )
    llm_request_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True, doc="ID запроса к LLM"
    )
    model: Mapped[str | None] = mapped_column(String(100), nullable=True, doc="Название модели LLM")
    provider: Mapped[str | None] = mapped_column(String(100), nullable=True, doc="Провайдер LLM")
    duration_ms: Mapped[float | None] = mapped_column(
        Float, nullable=True, doc="Время выполнения в миллисекундах"
    )
    prompt_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Токены в запросе"
    )
    completion_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Токены в ответе"
    )
    reasoning_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Токены в reasoning"
    )
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True, doc="Всего токенов")
    cost: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Стоимость в USD")
    reasoning_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        doc="Текст reasoning от LLM",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        doc="Дата создания",
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Дата завершения обработки",
    )

    __table_args__ = (
        Index("ix_feedback_batches_stage", "stage"),
        Index("ix_feedback_batches_status", "status"),
        Index("ix_feedback_batches_created_at", "created_at"),
        Index(
            "ix_feedback_batches_feedback_ids",
            "feedback_ids",
            postgresql_using="gin",
        ),
    )


class FeedbackChunkingStats(Base):
    """
    Модель для хранения статистики обработки отзывов через LLM.

    Фиксирует метрики каждого LLM запроса (батча): токены, стоимость, время.

    Attributes:
        id: Уникальный идентификатор записи.
        feedback_ids: Список ID отзывов в батче.
        batch_count: Количество отзывов в батче.
        llm_request_id: ID запроса к LLM (из raw_response.id).
        model: Название модели LLM.
        provider: Провайдер LLM (например, OpenRouter provider).
        duration_ms: Время выполнения запроса в миллисекундах.
        prompt_tokens: Количество токенов в запросе.
        completion_tokens: Количество токенов в ответе.
        reasoning_tokens: Количество токенов в reasoning (если есть).
        total_tokens: Общее количество токенов.
        cost: Стоимость запроса в USD.
        created_at: Дата и время создания записи.
    """

    __tablename__ = "feedback_chunking_stats"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, doc="Уникальный идентификатор"
    )
    feedback_ids: Mapped[list[int] | None] = mapped_column(
        ARRAY(Integer),
        nullable=True,
        doc="Список ID отзывов в батче",
    )
    batch_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        doc="Количество отзывов в батче",
    )
    llm_request_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True, doc="ID запроса к LLM"
    )
    model: Mapped[str | None] = mapped_column(String(100), nullable=True, doc="Название модели LLM")
    provider: Mapped[str | None] = mapped_column(
        String(100), nullable=True, doc="Провайдер LLM (например, OpenRouter)"
    )
    duration_ms: Mapped[float | None] = mapped_column(
        Float, nullable=True, doc="Время выполнения в миллисекундах"
    )
    prompt_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Токены в запросе"
    )
    completion_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Токены в ответе"
    )
    reasoning_tokens: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Токены в reasoning"
    )
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True, doc="Всего токенов")
    cost: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Стоимость в USD")
    stage: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        doc="Этап обработки: stage1, stage2, или null для старых записей",
    )
    reasoning_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        doc="Текст reasoning от LLM (если есть)",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        doc="Дата и время создания записи",
    )

    __table_args__ = (
        Index("ix_feedback_chunking_stats_created_at", "created_at"),
        Index("ix_feedback_chunking_stats_stage", "stage"),
        Index(
            "ix_feedback_chunking_stats_feedback_ids",
            "feedback_ids",
            postgresql_using="gin",
        ),
    )
