"""Добавить таблицу feedback_chunking_stats для хранения статистики LLM запросов

Revision ID: 007_add_feedback_chunking_stats
Revises: 006_add_answer_text_and_processed
Create Date: 2026-03-21 00:00:00.000000

Эта миграция создаёт таблицу для хранения статистики обработки отзывов:
- feedback_ids: массив ID отзывов в батче
- batch_count: количество отзывов в батче
- provider: провайдер LLM (OpenRouter)
- Токены (prompt, completion, reasoning, total)
- Стоимость и время выполнения
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "007_add_feedback_chunking_stats"
down_revision: str | None = "006_add_answer_text_and_processed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feedback_chunking_stats",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "feedback_ids",
            ARRAY(sa.Integer()),
            nullable=True,
        ),
        sa.Column(
            "batch_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column("llm_request_id", sa.String(length=100), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("provider", sa.String(length=100), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_feedback_chunking_stats_created_at",
        "feedback_chunking_stats",
        ["created_at"],
    )

    op.execute(
        "CREATE INDEX ix_feedback_chunking_stats_feedback_ids "
        "ON feedback_chunking_stats USING GIN (feedback_ids)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_feedback_chunking_stats_feedback_ids")
    op.drop_index(
        "ix_feedback_chunking_stats_created_at",
        table_name="feedback_chunking_stats",
    )
    op.drop_table("feedback_chunking_stats")
