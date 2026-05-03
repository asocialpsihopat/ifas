"""Удалить таблицу feedback_chunking_stats после миграции данных.

Revision ID: 014_drop_feedback_chunking_stats
Revises: 013_create_feedback_batches
Create Date: 2026-04-18

"""

from alembic import op

revision = "014_drop_feedback_chunking_stats"
down_revision = "013_create_feedback_batches"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Удаляем старую таблицу статистики
    op.drop_table("feedback_chunking_stats")


def downgrade() -> None:
    # Восстановление невозможно - данные уже должны быть мигрированы
    # Этот downgrade оставлен для совместимости Alembic
    pass
