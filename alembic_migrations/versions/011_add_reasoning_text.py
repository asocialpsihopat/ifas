"""Добавить поле reasoning_text в таблицу chunks

Revision ID: 011
Revises: 010
Create Date: 2026-04-05
"""

from alembic import op
import sqlalchemy as sa

revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "chunks",
        sa.Column("reasoning_text", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("chunks", "reasoning_text")
