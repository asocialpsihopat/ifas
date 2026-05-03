"""Нормализация chunk_type значений в единственное число

Revision ID: 004_normalize_chunk_type
Revises: 003_reduce_embedding_dim
Create Date: 2026-03-17 20:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

revision: str = "004_normalize_chunk_type"
down_revision: str | None = "003_reduce_embedding_dim"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Нормализация значений chunk_type: множественное число -> единственное
    op.execute("UPDATE chunks SET chunk_type = 'praise' WHERE chunk_type = 'praises'")
    op.execute("UPDATE chunks SET chunk_type = 'problem' WHERE chunk_type = 'problems'")
    op.execute("UPDATE chunks SET chunk_type = 'proposal' WHERE chunk_type = 'proposals'")
    op.execute("UPDATE chunks SET chunk_type = 'solution' WHERE chunk_type = 'solutions'")

    # Нормализация ключей answers в feedbacks: вопрос -> тип (singular)
    # Примечание: это JSONB колонка, используем -> для переименования ключей
    op.execute("""
        UPDATE feedbacks
        SET answers = (
            SELECT jsonb_object_agg(
                CASE
                    WHEN key = 'Что такое «Бессонница» для вас?' THEN 'vibe'
                    WHEN key = 'Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?' THEN 'praise'
                    WHEN key = 'Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?' THEN 'problem'
                    WHEN key = 'Есть ли у вас понимание, как именно можно решить обозначенные вами проблемы или претворить в жизнь новую идею?' THEN 'solution'
                    WHEN key = 'Есть ли у вас новые идеи для фестиваля на следующий год?' THEN 'proposal'
                    ELSE key
                END,
                value
            )
            FROM jsonb_each(answers)
        )
        WHERE answers IS NOT NULL
    """)


def downgrade() -> None:
    # Откат: единственное число -> множественное
    op.execute("UPDATE chunks SET chunk_type = 'praises' WHERE chunk_type = 'praise'")
    op.execute("UPDATE chunks SET chunk_type = 'problems' WHERE chunk_type = 'problem'")
    op.execute("UPDATE chunks SET chunk_type = 'proposals' WHERE chunk_type = 'proposal'")
    op.execute("UPDATE chunks SET chunk_type = 'solutions' WHERE chunk_type = 'solution'")

    # Откат ключей answers
    op.execute("""
        UPDATE feedbacks
        SET answers = (
            SELECT jsonb_object_agg(
                CASE
                    WHEN key = 'vibe' THEN 'Что такое «Бессонница» для вас?'
                    WHEN key = 'praise' THEN 'Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?'
                    WHEN key = 'problem' THEN 'Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?'
                    WHEN key = 'solution' THEN 'Есть ли у вас понимание, как именно можно решить обозначенные вами проблемы или претворить в жизнь новую идею?'
                    WHEN key = 'proposal' THEN 'Есть ли у вас новые идеи для фестиваля на следующий год?'
                    ELSE key
                END,
                value
            )
            FROM jsonb_each(answers)
        )
        WHERE answers IS NOT NULL
    """)
