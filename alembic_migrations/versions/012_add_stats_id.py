"""Add stats_id to feedbacks.

Revision ID: 012_add_stats_id
Revises: 011_add_reasoning_text
Create Date: 2026-04-10

"""

import sqlalchemy as sa
from alembic import op

revision = "012_add_stats_id"
down_revision = "011_add_reasoning_text"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "feedbacks",
        sa.Column("stats_id", sa.Integer(), nullable=True),
    )
    op.create_index("ix_feedbacks_stats_id", "feedbacks", ["stats_id"])


def downgrade() -> None:
    op.drop_index("ix_feedbacks_stats_id", "feedbacks")
    op.drop_column("feedbacks", "stats_id")