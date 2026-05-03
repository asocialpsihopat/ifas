"""
Нормализация тем: создание таблицы topics и рефакторинг chunk_topics.

Revision ID: 018_normalize_topics
Revises: 017_drop_chunks_topics_column
Create Date: 2026-05-03 13:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import TEXT

# Revision identifiers
revision = "018_normalize_topics"
down_revision = "017_drop_chunks_topics_column"
branch_labels = None
depends_on = None


def upgrade():
    """
    Создает таблицу topics, добавляет topic_id в chunk_topics,
    заполняет данные и удаляет старые колонки.
    """
    # 1. Создание таблицы topics
    op.create_table(
        "topics",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("normalized_name", TEXT(), nullable=False, unique=True),
        sa.Column("display_name", TEXT(), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    # 2. Добавление колонки topic_id в chunk_topics
    op.add_column("chunk_topics", sa.Column("topic_id", sa.Integer(), nullable=True))
    op.create_index("ix_chunk_topics_topic_id", "chunk_topics", ["topic_id"], unique=False)

    # 3. Заполнение topics уникальными normalized_name из chunk_topics
    op.execute(
        """
        INSERT INTO topics (normalized_name, display_name)
        SELECT DISTINCT topic_normalized, topic_normalized
        FROM chunk_topics
        ON CONFLICT (normalized_name) DO NOTHING;
        """
    )

    # 4. Обновление chunk_topics: проставляем topic_id по соответствию
    op.execute(
        """
        UPDATE chunk_topics ct
        SET topic_id = t.id
        FROM topics t
        WHERE ct.topic_normalized = t.normalized_name;
        """
    )

    # 5. Сделать topic_id NOT NULL
    op.alter_column("chunk_topics", "topic_id", nullable=False)

    # 6. Внешний ключ
    op.create_foreign_key(
        "fk_chunk_topics_topic_id",
        "chunk_topics",
        "topics",
        ["topic_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # 7. Удаление старых колонок
    op.drop_column("chunk_topics", "topic_text")
    op.drop_column("chunk_topics", "topic_normalized")

    # 8. Уникальность (chunk_id, topic_id)
    op.create_unique_constraint(
        "uq_chunk_topics_chunk_id_topic_id", "chunk_topics", ["chunk_id", "topic_id"]
    )


def downgrade():
    """
    Откат изменений: возврат старых колонок, удаление topics.
    """
    # 1. Удаление уникального ограничения
    op.drop_constraint("uq_chunk_topics_chunk_id_topic_id", "chunk_topics", type_="unique")

    # 2. Возврат колонок topic_text и topic_normalized
    op.add_column(
        "chunk_topics",
        sa.Column("topic_text", TEXT(), nullable=False, server_default=""),
    )
    op.add_column(
        "chunk_topics",
        sa.Column("topic_normalized", TEXT(), nullable=False, server_default=""),
    )

    # 3. Заполнение возвращенных колонок из topics (если данные доступны)
    op.execute(
        """
        UPDATE chunk_topics ct
        SET topic_normalized = t.normalized_name, topic_text = t.display_name
        FROM topics t
        WHERE ct.topic_id = t.id;
        """
    )

    # 4. Удаление внешнего ключа
    op.drop_constraint("fk_chunk_topics_topic_id", "chunk_topics", type_="foreignkey")

    # 5. Удаление колонки topic_id
    op.drop_index("ix_chunk_topics_topic_id", "chunk_topics")
    op.drop_column("chunk_topics", "topic_id")

    # 6. Удаление таблицы topics
    op.drop_table("topics")
