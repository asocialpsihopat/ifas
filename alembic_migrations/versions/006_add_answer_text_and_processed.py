"""Добавить answer_text в feedback_answers и is_processed в feedbacks

Revision ID: 006_add_answer_text_and_processed
Revises: 005_new_feedback_schema
Create Date: 2026-03-21 00:00:00.000000

Эта миграция:
- Добавляет поле answer_text в таблицу feedback_answers (текст ответа)
- Добавляет поле is_processed в таблицу feedbacks (признак обработки)
- Копирует данные из source_feedbacks.answers в feedback_answers.answer_text

Примечание: source_feedbacks считается устаревшим источником данных.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "006_add_answer_text_and_processed"
down_revision: str | None = "005_new_feedback_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "feedback_answers",
        sa.Column("answer_text", sa.Text(), nullable=True),
    )

    op.add_column(
        "feedbacks",
        sa.Column("is_processed", sa.Boolean(), nullable=False, server_default="false"),
    )

    op.execute("""
        INSERT INTO feedback_answers (feedback_id, question_type, answer_text, created_at)
        SELECT 
            f.id as feedback_id,
            key as question_type,
            value as answer_text,
            NOW()
        FROM feedbacks f
        JOIN source_feedbacks sf ON sf.id = f.source_id,
        LATERAL jsonb_each_text(sf.answers) AS j(key, value)
        WHERE key IN ('vibe', 'praise', 'problem', 'solution', 'proposal')
        ON CONFLICT (feedback_id, question_type) DO NOTHING
    """)


def downgrade() -> None:
    op.drop_column("feedbacks", "is_processed")
    op.drop_column("feedback_answers", "answer_text")
