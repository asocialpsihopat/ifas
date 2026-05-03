"""drop topics column from chunks table

Revision ID: 017_drop_chunks_topics_column
Revises: 016_drop_detailed_topics_overall
Create Date: 2026-05-03 07:30:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "017_drop_chunks_topics_column"
down_revision = "016_drop_detailed_topics_overall"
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
