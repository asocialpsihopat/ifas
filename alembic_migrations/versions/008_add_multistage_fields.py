"""Добавить поля stage и processing_stage для многоэтапной обработки

Revision ID: 008
Revises: 007
Create Date: 2026-03-27 00:00:00.000000

Эта миграция добавляет поддержку многоэтапной обработки отзывов:
- processing_stage в таблице feedbacks: текущий этап обработки (stage1, stage2, completed)
- stage в таблице feedback_chunking_stats: этап, для которого сохранена статистика
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "008_add_multistage_fields"
down_revision: str | None = "007_add_feedback_chunking_stats"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Add processing_stage to feedbacks table
    op.add_column(
        "feedbacks",
        sa.Column(
            "processing_stage",
            sa.String(length=20),
            nullable=True,
            comment="Текущий этап обработки: stage1, stage2, completed, или null если не обрабатывается",
        ),
    )
    op.create_index(
        "ix_feedbacks_processing_stage",
        "feedbacks",
        ["processing_stage"],
    )

    # Add stage to feedback_chunking_stats table
    op.add_column(
        "feedback_chunking_stats",
        sa.Column(
            "stage",
            sa.String(length=20),
            nullable=True,
            comment="Этап обработки: stage1, stage2, или null для старых записей",
        ),
    )
    op.create_index(
        "ix_feedback_chunking_stats_stage",
        "feedback_chunking_stats",
        ["stage"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_feedback_chunking_stats_stage",
        table_name="feedback_chunking_stats",
    )
    op.drop_column("feedback_chunking_stats", "stage")

    op.drop_index(
        "ix_feedbacks_processing_stage",
        table_name="feedbacks",
    )
    op.drop_column("feedbacks", "processing_stage")
