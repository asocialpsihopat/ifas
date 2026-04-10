"""Add stats_id to feedbacks.

Revision ID: 012
Revises: 011
Create Date: 2026-04-10

"""

from alembic import op
import sqlalchemy as sa


revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "feedbacks",
        sa.Column(
            "stats_id",
            sa.Integer(),
            sa.ForeignKey("feedback_chunking_stats.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("feedbacks", "stats_id")
