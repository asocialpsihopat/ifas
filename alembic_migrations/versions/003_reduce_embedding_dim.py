"""Уменьшение размерности embeddings до 1024 и добавление HNSW индексов

Revision ID: 003_reduce_embedding_dim
Revises: 002_initial_schema
Create Date: 2026-03-17 18:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "003_reduce_embedding_dim"
down_revision: str | None = "002_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Очистить данные - удалить старые 4096-мерные векторы
    # pgvector не позволяет изменить размерность непустой колонки
    op.execute("UPDATE chunks SET embedding = NULL")
    op.execute("UPDATE questions SET embedding = NULL")

    # Изменить размерность колонки embedding с 4096 до 1024
    op.execute("ALTER TABLE chunks ALTER COLUMN embedding TYPE VECTOR(1024)")
    op.execute("ALTER TABLE questions ALTER COLUMN embedding TYPE VECTOR(1024)")

    # Удалить старые индексы если существуют (были закомментированы)
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding")
    op.execute("DROP INDEX IF EXISTS ix_questions_embedding")

    # Создать HNSW индексы для vector search (1024 < 2000, теперь поддерживается)
    op.execute("""
        CREATE INDEX ix_chunks_embedding ON chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    op.execute("""
        CREATE INDEX ix_questions_embedding ON questions
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)


def downgrade() -> None:
    # Удалить HNSW индексы
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding")
    op.execute("DROP INDEX IF EXISTS ix_questions_embedding")

    # Вернуть размерность обратно к 4096
    op.execute("ALTER TABLE chunks ALTER COLUMN embedding TYPE VECTOR(4096)")
    op.execute("ALTER TABLE questions ALTER COLUMN embedding TYPE VECTOR(4096)")
