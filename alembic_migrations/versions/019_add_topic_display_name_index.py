"""add index on topic.display_name

Revision ID: 019
Revises: 018
Create Date: 2026-05-20
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "019"
down_revision = "018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_topics_display_name", "topics", ["display_name"])


def downgrade() -> None:
    op.drop_index("ix_topics_display_name", table_name="topics")
