"""
SQUASH: Полная схема базы данных (объединяет миграции 002-008)

Revision ID: 009
Revises: 008
Create Date: 2026-03-29 00:00:00.000000

Эта миграция объединяет все предыдущие миграции в одну для упрощения истории миграций.

ВНИМАНИЕ: Откат ниже этой миграции невозможен.
Для отката необходимо восстановить базу данных из резервной копии.

История миграций:
- 002: Начальная схема (raw_feedbacks, feedbacks, chunks, problem_solution_mappings, questions)
- 003: Уменьшение размерности embeddings до 1024 и добавление HNSW индексов
- 004: Нормализация chunk_type значений
- 005: Новая схема отзывов (source_feedbacks, feedback_answers, chunk_relations)
- 006: Добавление answer_text и is_processed
- 007: Таблица feedback_chunking_stats для статистики LLM
- 008: Поля stage и processing_stage для многоэтапной обработки

Итоговая схема:
- source_feedbacks: Сырые отзывы из CSV (архив)
- feedbacks: Нормализованные данные с метаданными обработки
- feedback_answers: Ответы на вопросы с метаданными от LLM
- chunks: Семантические чанки с 1024-мерными эмбеддингами
- chunk_relations: Связи между чанками
- questions: Кэш вопросов пользователей
- feedback_chunking_stats: Статистика LLM-запросов
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision: str = "009"
down_revision: str | None = "008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Расширение pgvector
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 2. source_feedbacks (переименован из raw_feedbacks)
    op.execute("""
        CREATE TABLE source_feedbacks (
            id SERIAL PRIMARY KEY,
            year INTEGER NOT NULL,
            answers JSONB NOT NULL,
            uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_source_feedbacks_year", "source_feedbacks", ["year"])
    op.create_index(
        "ix_source_feedbacks_year_uploaded", "source_feedbacks", ["year", "uploaded_at"]
    )

    # 3. feedbacks (расширенная схема)
    op.execute("""
        CREATE TABLE feedbacks (
            id SERIAL PRIMARY KEY,
            source_id INTEGER NOT NULL REFERENCES source_feedbacks(id) ON DELETE CASCADE,
            year INTEGER NOT NULL,
            answered_at TIMESTAMP WITH TIME ZONE,
            age VARCHAR(50),
            occupation TEXT,
            position TEXT,
            first_time BOOLEAN,
            willing_to_help BOOLEAN,
            headline VARCHAR(200),
            overall_sentiment FLOAT,
            is_coherent BOOLEAN,
            main_topics TEXT[],
            writing_style VARCHAR(50),
            detailed_topics_overall TEXT[],
            response_length INTEGER NOT NULL DEFAULT 0,
            is_processed BOOLEAN NOT NULL DEFAULT FALSE,
            processing_stage VARCHAR(20),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_feedbacks_year", "feedbacks", ["year"])
    op.create_index("ix_feedbacks_source_id", "feedbacks", ["source_id"], unique=True)
    op.create_index("ix_feedbacks_created_at", "feedbacks", ["created_at"])
    op.create_index("ix_feedbacks_answered_at", "feedbacks", ["answered_at"])
    op.create_index("ix_feedbacks_overall_sentiment", "feedbacks", ["overall_sentiment"])
    op.create_index("ix_feedbacks_processing_stage", "feedbacks", ["processing_stage"])

    # 4. feedback_answers
    op.create_table(
        "feedback_answers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("feedback_id", sa.Integer(), nullable=False, index=True),
        sa.Column("question_type", sa.String(20), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("headline", sa.String(200), nullable=True),
        sa.Column("sentiment", sa.Float(), nullable=True),
        sa.Column("is_coherent", sa.Boolean(), nullable=True),
        sa.Column("detailed_topics", sa.ARRAY(sa.String()), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["feedback_id"], ["feedbacks.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("feedback_id", "question_type", name="uq_feedback_answer_type"),
    )
    op.create_index("ix_feedback_answers_question_type", "feedback_answers", ["question_type"])

    # 5. chunks (с 1024-мерными эмбеддингами)
    op.execute("""
        CREATE TABLE chunks (
            id SERIAL PRIMARY KEY,
            feedback_id INTEGER NOT NULL REFERENCES feedbacks(id) ON DELETE CASCADE,
            text TEXT NOT NULL,
            embedding VECTOR(1024),
            sentiment FLOAT NOT NULL DEFAULT 0.0,
            topics TEXT[] NOT NULL DEFAULT '{}',
            chunk_type VARCHAR(20) NOT NULL DEFAULT 'общее',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_chunks_feedback_id", "chunks", ["feedback_id"])
    op.create_index("ix_chunks_sentiment", "chunks", ["sentiment"])
    op.create_index("ix_chunks_chunk_type", "chunks", ["chunk_type"])
    op.create_index("ix_chunks_topics", "chunks", ["topics"], postgresql_using="gin")
    op.create_index("ix_chunks_created_at", "chunks", ["created_at"])

    # HNSW индекс для векторного поиска
    op.execute("""
        CREATE INDEX ix_chunks_embedding ON chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    # 6. chunk_relations
    op.execute("""
        CREATE TABLE chunk_relations (
            id SERIAL PRIMARY KEY,
            source_chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            target_chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            confidence FLOAT,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_chunk_relations_source", "chunk_relations", ["source_chunk_id"])
    op.create_index("ix_chunk_relations_target", "chunk_relations", ["target_chunk_id"])

    # 7. questions (с 1024-мерными эмбеддингами)
    op.execute("""
        CREATE TABLE questions (
            id SERIAL PRIMARY KEY,
            text TEXT NOT NULL,
            embedding VECTOR(1024),
            cache_hits INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_questions_created_at", "questions", ["created_at"])
    op.create_index("ix_questions_cache_hits", "questions", ["cache_hits"])

    # HNSW индекс для вопросов
    op.execute("""
        CREATE INDEX ix_questions_embedding ON questions
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    # 8. feedback_chunking_stats
    op.create_table(
        "feedback_chunking_stats",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("feedback_ids", ARRAY(sa.Integer()), nullable=True),
        sa.Column("batch_count", sa.Integer(), nullable=True),
        sa.Column("llm_request_id", sa.String(length=100), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("provider", sa.String(length=100), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("reasoning_tokens", sa.Integer(), nullable=True),
        sa.Column("total_tokens", sa.Integer(), nullable=True),
        sa.Column("cost", sa.Float(), nullable=True),
        sa.Column("stage", sa.String(length=20), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_feedback_chunking_stats_created_at", "feedback_chunking_stats", ["created_at"]
    )
    op.create_index("ix_feedback_chunking_stats_stage", "feedback_chunking_stats", ["stage"])
    op.execute(
        "CREATE INDEX ix_feedback_chunking_stats_feedback_ids "
        "ON feedback_chunking_stats USING GIN (feedback_ids)"
    )


def downgrade() -> None:
    raise NotImplementedError(
        "Откат squash-миграции 009 невозможен. "
        "Для отката восстановите базу данных из резервной копии."
    )
