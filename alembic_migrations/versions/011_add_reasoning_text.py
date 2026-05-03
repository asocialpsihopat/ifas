"""Add reasoning_text to feedback_chunking_stats.

Revision ID: 011_add_reasoning_text
Revises: 010
Create Date: 2026-04-09

"""

import sqlalchemy as sa
from alembic import op

revision = "011_add_reasoning_text"
down_revision = "010_rename_is_coherent_to_is_detailed"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "feedback_chunking_stats",
        sa.Column("reasoning_text", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("feedback_chunking_stats", "reasoning_text")
