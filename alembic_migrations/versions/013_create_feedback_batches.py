"""Создать таблицу feedback_batches и удалить stats_id из feedbacks.

Revision ID: 013_create_feedback_batches
Revises: 012_add_stats_id
Create Date: 2026-04-18

"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "013_create_feedback_batches"
down_revision = "012_add_stats_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создаём новую таблицу feedback_batches
    op.create_table(
        "feedback_batches",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("feedback_ids", postgresql.ARRAY(sa.Integer()), nullable=True),
        sa.Column("batch_count", sa.Integer(), nullable=True),
        sa.Column("stage", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=True),
        sa.Column("llm_request_id", sa.String(length=100), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("provider", sa.String(length=100), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("reasoning_tokens", sa.Integer(), nullable=True),
        sa.Column("total_tokens", sa.Integer(), nullable=True),
        sa.Column("cost", sa.Float(), nullable=True),
        sa.Column("reasoning_text", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    # Индексы для feedback_batches
    op.create_index("ix_feedback_batches_stage", "feedback_batches", ["stage"])
    op.create_index("ix_feedback_batches_status", "feedback_batches", ["status"])
    op.create_index("ix_feedback_batches_created_at", "feedback_batches", ["created_at"])
    op.create_index(
        "ix_feedback_batches_feedback_ids",
        "feedback_batches",
        ["feedback_ids"],
        postgresql_using="gin",
    )

    # Удаляем колонку stats_id из feedbacks
    op.drop_column("feedbacks", "stats_id")


def downgrade() -> None:
    # Удаляем таблицу feedback_batches
    op.drop_index("ix_feedback_batches_feedback_ids", table_name="feedback_batches")
    op.drop_index("ix_feedback_batches_created_at", table_name="feedback_batches")
    op.drop_index("ix_feedback_batches_status", table_name="feedback_batches")
    op.drop_index("ix_feedback_batches_stage", table_name="feedback_batches")
    op.drop_table("feedback_batches")

    # Возвращаем колонку stats_id в feedbacks
    op.add_column(
        "feedbacks",
        sa.Column(
            "stats_id",
            sa.Integer(),
            sa.ForeignKey("feedback_chunking_stats.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
