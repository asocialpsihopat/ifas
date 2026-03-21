"""Добавить таблицу feedback_chunking_stats для хранения статистики LLM запросов

Revision ID: 007
Revises: 006
Create Date: 2026-03-21 00:00:00.000000

Эта миграция создаёт таблицу для хранения статистики обработки отзывов:
- Токены (prompt, completion, reasoning, total)
- Стоимость и время выполнения
- Связь с feedback_id для анализа
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "007"
down_revision: str | None = "006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feedback_chunking_stats",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("feedback_id", sa.Integer(), nullable=False),
        sa.Column(
            "feedback_created_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("llm_request_id", sa.String(length=100), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("reasoning_tokens", sa.Integer(), nullable=True),
        sa.Column("total_tokens", sa.Integer(), nullable=True),
        sa.Column("cost", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["feedback_id"],
            ["feedbacks.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_feedback_chunking_stats_feedback_id",
        "feedback_chunking_stats",
        ["feedback_id"],
    )
    op.create_index(
        "ix_feedback_chunking_stats_created_at",
        "feedback_chunking_stats",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_feedback_chunking_stats_created_at",
        table_name="feedback_chunking_stats",
    )
    op.drop_index(
        "ix_feedback_chunking_stats_feedback_id",
        table_name="feedback_chunking_stats",
    )
    op.drop_table("feedback_chunking_stats")
