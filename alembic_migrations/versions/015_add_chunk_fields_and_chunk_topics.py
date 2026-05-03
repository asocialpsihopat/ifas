"""Добавить поля позиции, нормализации и лемматизации в chunks, создать chunk_topics.

Revision ID: 015_add_chunk_fields_and_chunk_topics
Revises: 014_drop_feedback_chunking_stats
Create Date: 2026-05-03

"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers
revision = "015_add_chunk_fields_and_chunk_topics"
down_revision = "014_drop_feedback_chunking_stats"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Добавляем новые поля в таблицу chunks
    op.add_column("chunks", sa.Column("position", sa.Integer(), nullable=True))
    op.add_column("chunks", sa.Column("start_char", sa.Integer(), nullable=True))
    op.add_column("chunks", sa.Column("end_char", sa.Integer(), nullable=True))
    op.add_column("chunks", sa.Column("normalized_text", sa.Text(), nullable=True))
    op.add_column("chunks", sa.Column("lemma_text", sa.Text(), nullable=True))

    # Создаём таблицу chunk_topics
    op.create_table(
        "chunk_topics",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("chunk_id", sa.Integer(), nullable=False),
        sa.Column("topic_text", sa.Text(), nullable=False),
        sa.Column("topic_normalized", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["chunk_id"], ["chunks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    # Создаём индексы для chunk_topics
    op.create_index("ix_chunk_topics_chunk_id", "chunk_topics", ["chunk_id"])
    op.create_index("ix_chunk_topics_topic_normalized", "chunk_topics", ["topic_normalized"])


def downgrade() -> None:
    # Удаляем индексы и таблицу chunk_topics
    op.drop_index("ix_chunk_topics_topic_normalized", table_name="chunk_topics")
    op.drop_index("ix_chunk_topics_chunk_id", table_name="chunk_topics")
    op.drop_table("chunk_topics")

    # Удаляем добавленные поля из chunks
    op.drop_column("chunks", "lemma_text")
    op.drop_column("chunks", "normalized_text")
    op.drop_column("chunks", "end_char")
    op.drop_column("chunks", "start_char")
    op.drop_column("chunks", "position")
