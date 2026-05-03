"""drop topics column from chunks table

Revision ID: 017
Revises: 016
Create Date: 2026-05-03 07:30:00.000000
"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "017"
down_revision = "016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Drops the topics column from chunks table."""
    op.drop_column("chunks", "topics")


def downgrade() -> None:
    """Adds back the topics column to chunks table."""
    op.add_column(
        "chunks",
        sa.Column("topics", sa.ARRAY(sa.Text()), nullable=False, server_default="{}"),
    )
