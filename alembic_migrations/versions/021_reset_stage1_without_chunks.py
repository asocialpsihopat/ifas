"""reset feedbacks stuck in stage1 without chunks

Revision ID: 021
Revises: 020
Create Date: 2026-05-22
"""

from alembic import op

revision = "021"
down_revision = "020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE feedbacks
        SET processing_stage = NULL
        WHERE processing_stage = 'stage1'
          AND id NOT IN (SELECT DISTINCT feedback_id FROM chunks)
        """
    )


def downgrade() -> None:
    # Невозможно восстановить — не знаем, какие feedbacks были сброшены.
    # Миграция обратима только на уровне схемы (no-op).
    pass
