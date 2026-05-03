"""
Переименование is_coherent → is_detailed

Revision ID: 010_rename_is_coherent_to_is_detailed
Revises: 009_squash_initial
Create Date: 2026-04-04

Поле было переименовано в LLM schema (is_detailed),
но колонка БД осталась is_coherent. Эта миграция
приводит имена колонок в соответствие с бизнес-логикой.
"""

from alembic import op

revision = "010_rename_is_coherent_to_is_detailed"
down_revision = "009_squash_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("feedbacks", "is_coherent", new_column_name="is_detailed")
    op.alter_column("feedback_answers", "is_coherent", new_column_name="is_detailed")


def downgrade() -> None:
    op.alter_column("feedback_answers", "is_detailed", new_column_name="is_coherent")
    op.alter_column("feedbacks", "is_detailed", new_column_name="is_coherent")
