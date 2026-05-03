"""Начальная схема базы данных

Revision ID: 002_initial_schema
Revises:
Create Date: 2026-03-17 00:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "002_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Создаём расширение pgvector
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Таблица raw_feedbacks (архив сырых отзывов)
    op.execute("""
        CREATE TABLE raw_feedbacks (
            id SERIAL PRIMARY KEY,
            year INTEGER NOT NULL,
            answers JSONB NOT NULL,
            uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_raw_feedbacks_year", "raw_feedbacks", ["year"])
    op.create_index("ix_raw_feedbacks_year_uploaded", "raw_feedbacks", ["year", "uploaded_at"])

    # Таблица feedbacks (нормализованные данные)
    op.execute("""
        CREATE TABLE feedbacks (
            id SERIAL PRIMARY KEY,
            raw_feedback_id INTEGER NOT NULL REFERENCES raw_feedbacks(id) ON DELETE CASCADE,
            year INTEGER NOT NULL,
            interview_date TIMESTAMP WITH TIME ZONE,
            answers JSONB,
            age VARCHAR(50),
            job_field TEXT,
            position TEXT,
            first_time BOOLEAN,
            willing_to_help BOOLEAN,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
            UNIQUE (raw_feedback_id)
        )
    """)
    op.create_index("ix_feedbacks_year", "feedbacks", ["year"])
    op.create_index("ix_feedbacks_created_at", "feedbacks", ["created_at"])
    op.create_index("ix_feedbacks_interview_date", "feedbacks", ["interview_date"])

    # Таблица chunks (семантические чанки с векторами)
    op.execute("""
        CREATE TABLE chunks (
            id SERIAL PRIMARY KEY,
            raw_feedback_id INTEGER REFERENCES raw_feedbacks(id) ON DELETE CASCADE,
            feedback_id INTEGER NOT NULL REFERENCES feedbacks(id) ON DELETE CASCADE,
            text TEXT NOT NULL,
            embedding VECTOR(4096),
            sentiment FLOAT NOT NULL DEFAULT 0.0,
            topics TEXT[] NOT NULL DEFAULT '{}',
            chunk_type VARCHAR(20) NOT NULL DEFAULT 'general',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_chunks_feedback_id", "chunks", ["feedback_id"])
    op.create_index("ix_chunks_sentiment", "chunks", ["sentiment"])
    op.create_index("ix_chunks_chunk_type", "chunks", ["chunk_type"])
    op.create_index("ix_chunks_topics", "chunks", ["topics"], postgresql_using="gin")
    op.create_index("ix_chunks_created_at", "chunks", ["created_at"])
    # Примечание: pgvector 0.8.x не поддерживает индексы для >2000 измерений
    # Для qwen3-embedding-8B (4096 dim) используется brute-force поиск
    # При необходимости можно обновить pgvector до версии с поддержкой >2000 измерений
    # и раскомментировать:
    # op.execute("""
    #     CREATE INDEX ix_chunks_embedding ON chunks
    #     USING hnsw (embedding vector_cosine_ops)
    #     WITH (m = 16, ef_construction = 64)
    # """)

    # Таблица problem_solution_mappings (связи проблем и решений)
    op.execute("""
        CREATE TABLE problem_solution_mappings (
            id SERIAL PRIMARY KEY,
            problem_chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            solution_chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            confidence FLOAT,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_psm_problem", "problem_solution_mappings", ["problem_chunk_id"])
    op.create_index("ix_psm_solution", "problem_solution_mappings", ["solution_chunk_id"])

    # Таблица questions (вопросы пользователей с векторами)
    op.execute("""
        CREATE TABLE questions (
            id SERIAL PRIMARY KEY,
            text TEXT NOT NULL,
            embedding VECTOR(4096),
            cache_hits INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.create_index("ix_questions_created_at", "questions", ["created_at"])
    op.create_index("ix_questions_cache_hits", "questions", ["cache_hits"])
    # Примечание: pgvector 0.8.x не поддерживает индексы для >2000 измерений
    # Для qwen3-embedding-8B (4096 dim) используется brute-force поиск


def downgrade() -> None:
    op.drop_table("questions")
    op.drop_table("problem_solution_mappings")
    op.drop_table("chunks")
    op.drop_table("feedbacks")
    op.drop_table("raw_feedbacks")
    op.execute("DROP EXTENSION IF EXISTS vector CASCADE")
