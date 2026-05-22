"""Обновление параметров HNSW индексов (m: 16→32, ef_construction: 64→128)

Revision ID: 022
Revises: 021
Create Date: 2026-05-22
"""

from alembic import op

revision = "022"
down_revision = "021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding")
    op.execute("""
        CREATE INDEX ix_chunks_embedding ON chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 32, ef_construction = 128)
    """)
    op.execute("DROP INDEX IF EXISTS ix_questions_embedding")
    op.execute("""
        CREATE INDEX ix_questions_embedding ON questions
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 32, ef_construction = 128)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding")
    op.execute("""
        CREATE INDEX ix_chunks_embedding ON chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)
    op.execute("DROP INDEX IF EXISTS ix_questions_embedding")
    op.execute("""
        CREATE INDEX ix_questions_embedding ON questions
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)
