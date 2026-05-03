"""Увеличить размер колонки version_num до VARCHAR(64)

Revision ID: 019_expand_version_num_length
Revises: 018_normalize_topics
Create Date: 2026-05-04

Причина: предыдущие revision ID были 3-значными (002-018),
теперь используются полные имена (002_initial_schema, 010_rename_is_coherent_to_is_detailed),
которые длиннее 32 символов.
"""

from collections.abc import Sequence

from alembic import op

revision = "019_expand_version_num_length"
down_revision = "018_normalize_topics"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "alembic_version",
        "version_num",
        existing_type=op.sa.String(32),
        type_=op.sa.String(64),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "alembic_version",
        "version_num",
        existing_type=op.sa.String(64),
        type_=op.sa.String(32),
        existing_nullable=False,
    )