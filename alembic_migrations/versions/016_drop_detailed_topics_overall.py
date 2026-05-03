"""drop detailed_topics_overall from feedbacks

Revision ID: 016_drop_detailed_topics_overall
Revises: 015_add_chunk_fields_and_chunk_topics
Create Date: 2026-05-03 06:15:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "016_drop_detailed_topics_overall"
down_revision = "015_add_chunk_fields_and_chunk_topics"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Дропает колонку detailed_topics_overall из таблицы feedbacks."""
    op.drop_column("feedbacks", "detailed_topics_overall")


def downgrade() -> None:
    """Восстанавливает колонку detailed_topics_overall."""
    op.add_column(
        "feedbacks",
        sa.Column("detailed_topics_overall", sa.ARRAY(sa.Text()), nullable=True),
    )
