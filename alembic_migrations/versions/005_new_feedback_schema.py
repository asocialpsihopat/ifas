"""Новая схема отзывов: source_feedbacks, feedback_answers, chunk_relations

Revision ID: 005_new_feedback_schema
Revises: 004_normalize_chunk_type
Create Date: 2026-03-20 00:00:00.000000

Эта миграция создаёт новую схему для хранения отзывов:
- raw_feedbacks -> source_feedbacks (переименование)
- feedbacks получает новые поля (headline, overall_sentiment, etc.)
- feedbacks.raw_feedback_id -> feedbacks.source_id
- feedbacks.job_field -> feedbacks.occupation
- feedbacks.interview_date -> feedbacks.answered_at
- feedbacks.answers удаляется (перенесён в feedback_answers)
- feedbacks.raw_feedback_id UNIQUE constraint удаляется
- Создаётся таблица feedback_answers
- problem_solution_mappings -> chunk_relations (переименование)
- problem_chunk_id -> source_chunk_id
- solution_chunk_id -> target_chunk_id

Примечание: Старые данные считаются устаревшими, миграция не переносит данные.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "005_new_feedback_schema"
down_revision: str | None = "004_normalize_chunk_type"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.rename_table("raw_feedbacks", "source_feedbacks")

    op.alter_column("feedbacks", "raw_feedback_id", new_column_name="source_id")

    op.alter_column("feedbacks", "job_field", new_column_name="occupation")

    op.alter_column("feedbacks", "interview_date", new_column_name="answered_at")

    op.add_column("feedbacks", sa.Column("headline", sa.String(200), nullable=True))
    op.add_column("feedbacks", sa.Column("overall_sentiment", sa.Float(), nullable=True))
    op.add_column("feedbacks", sa.Column("is_coherent", sa.Boolean(), nullable=True))
    op.add_column("feedbacks", sa.Column("main_topics", sa.ARRAY(sa.String()), nullable=True))
    op.add_column("feedbacks", sa.Column("writing_style", sa.String(50), nullable=True))
    op.add_column(
        "feedbacks", sa.Column("detailed_topics_overall", sa.ARRAY(sa.String()), nullable=True)
    )
    op.add_column(
        "feedbacks",
        sa.Column("response_length", sa.Integer(), nullable=False, server_default="0"),
    )

    op.execute("ALTER TABLE feedbacks DROP CONSTRAINT IF EXISTS feedbacks_raw_feedback_id_key")
    op.drop_column("feedbacks", "answers")

    op.create_table(
        "feedback_answers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("feedback_id", sa.Integer(), nullable=False, index=True),
        sa.Column("question_type", sa.String(20), nullable=False),
        sa.Column("headline", sa.String(200), nullable=True),
        sa.Column("sentiment", sa.Float(), nullable=True),
        sa.Column("is_coherent", sa.Boolean(), nullable=True),
        sa.Column("detailed_topics", sa.ARRAY(sa.String()), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["feedback_id"], ["feedbacks.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("feedback_id", "question_type", name="uq_feedback_answer_type"),
    )

    op.create_index("ix_feedback_answers_question_type", "feedback_answers", ["question_type"])

    op.rename_table("problem_solution_mappings", "chunk_relations")

    op.execute("ALTER TABLE chunk_relations RENAME problem_chunk_id TO source_chunk_id")
    op.execute("ALTER TABLE chunk_relations RENAME solution_chunk_id TO target_chunk_id")


def downgrade() -> None:
    op.execute("ALTER TABLE chunk_relations RENAME source_chunk_id TO problem_chunk_id")
    op.execute("ALTER TABLE chunk_relations RENAME target_chunk_id TO solution_chunk_id")

    op.rename_table("chunk_relations", "problem_solution_mappings")

    op.drop_index("ix_feedback_answers_question_type", table_name="feedback_answers")
    op.drop_table("feedback_answers")

    op.add_column("feedbacks", sa.Column("answers", sa.JSON(), nullable=True))

    op.drop_column("feedbacks", "response_length")
    op.drop_column("feedbacks", "detailed_topics_overall")
    op.drop_column("feedbacks", "writing_style")
    op.drop_column("feedbacks", "main_topics")
    op.drop_column("feedbacks", "is_coherent")
    op.drop_column("feedbacks", "overall_sentiment")
    op.drop_column("feedbacks", "headline")

    op.alter_column("feedbacks", "answered_at", new_column_name="interview_date")
    op.alter_column("feedbacks", "occupation", new_column_name="job_field")
    op.alter_column("feedbacks", "source_id", new_column_name="raw_feedback_id")

    op.execute(
        "ALTER TABLE feedbacks ADD CONSTRAINT feedbacks_raw_feedback_id_key UNIQUE (raw_feedback_id)"
    )

    op.rename_table("source_feedbacks", "raw_feedbacks")
