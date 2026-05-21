"""rename vibe to personal in feedback_answers and chunks

Revision ID: 020
Revises: 019
Create Date: 2026-05-21
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "020"
down_revision = "019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE feedback_answers SET question_type = 'personal' WHERE question_type = 'vibe'"
    )
    op.execute(
        "UPDATE chunks SET chunk_type = 'personal' WHERE chunk_type = 'vibe'"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE feedback_answers SET question_type = 'vibe' WHERE question_type = 'personal'"
    )
    op.execute(
        "UPDATE chunks SET chunk_type = 'vibe' WHERE chunk_type = 'personal'"
    )
