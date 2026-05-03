"""
SQUASH: Полная схема базы данных (объединяет миграции 002-008)

Revision ID: 009_squash_initial
Revises: 008_add_multistage_fields
Create Date: 2026-03-29 00:00:00.000000

Эта миграция объединяет все предыдущие миграции в одну для упрощения истории миграций.

ВНИМАНИЕ: Откат ниже этой миграции невозможен.
Для отката необходимо восстановить базу данных из резервной копии.

История миграций:
- 002: Начальная схема (raw_feedbacks, feedbacks, chunks, problem_solution_mappings, questions)
- 003: Уменьшение размерности embeddings до 1024 и добавление HNSW индексов
- 004: Нормализация chunk_type значений
- 005: Новая схема отзывов (source_feedbacks, feedback_answers, chunk_relations)
- 006: Добавление answer_text и is_processed
- 007: Таблица feedback_chunking_stats для статистики LLM
- 008: Поля stage и processing_stage для многоэтапной обработки

Итоговая схема:
- source_feedbacks: Сырые отзывы из CSV (архив)
- feedbacks: Нормализованные данные с метаданными обработки
- feedback_answers: Ответы на вопросы с метаданными от LLM
- chunks: Семантические чанки с 1024-мерными эмбеддингами
- chunk_relations: Связи между чанками
- questions: Кэш вопросов пользователей
- feedback_chunking_stats: Статистика LLM-запросов
"""

from collections.abc import Sequence

from alembic import op

revision: str = "009_squash_initial"
down_revision: str | None = "008_add_multistage_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Расширение pgvector
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 2. source_feedbacks (переименован из raw_feedbacks)
    op.execute("""
        CREATE TABLE IF NOT EXISTS source_feedbacks (
            id SERIAL PRIMARY KEY,
            year INTEGER NOT NULL,
            answers JSONB NOT NULL,
            uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_source_feedbacks_year ON source_feedbacks (year)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_source_feedbacks_year_uploaded "
        "ON source_feedbacks (year, uploaded_at)"
    )

    # 3. feedbacks (расширенная схема)
    op.execute("""
        CREATE TABLE IF NOT EXISTS feedbacks (
            id SERIAL PRIMARY KEY,
            source_id INTEGER NOT NULL REFERENCES source_feedbacks(id) ON DELETE CASCADE,
            year INTEGER NOT NULL,
            answered_at TIMESTAMP WITH TIME ZONE,
            age VARCHAR(50),
            occupation TEXT,
            position TEXT,
            first_time BOOLEAN,
            willing_to_help BOOLEAN,
            headline VARCHAR(200),
            overall_sentiment FLOAT,
            is_coherent BOOLEAN,
            main_topics TEXT[],
            writing_style VARCHAR(50),
            detailed_topics_overall TEXT[],
            response_length INTEGER NOT NULL DEFAULT 0,
            is_processed BOOLEAN NOT NULL DEFAULT FALSE,
            processing_stage VARCHAR(20),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_feedbacks_year ON feedbacks (year)")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_feedbacks_source_id ON feedbacks (source_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_feedbacks_created_at ON feedbacks (created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_feedbacks_answered_at ON feedbacks (answered_at)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_feedbacks_overall_sentiment ON feedbacks (overall_sentiment)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_feedbacks_processing_stage ON feedbacks (processing_stage)"
    )

    # 4. feedback_answers
    op.execute("""
        CREATE TABLE IF NOT EXISTS feedback_answers (
            id SERIAL PRIMARY KEY,
            feedback_id INTEGER NOT NULL,
            question_type VARCHAR(20) NOT NULL,
            answer_text TEXT,
            headline VARCHAR(200),
            sentiment FLOAT,
            is_coherent BOOLEAN,
            detailed_topics TEXT[],
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
            FOREIGN KEY (feedback_id) REFERENCES feedbacks(id) ON DELETE CASCADE,
            CONSTRAINT uq_feedback_answer_type UNIQUE (feedback_id, question_type)
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_feedback_answers_question_type ON feedback_answers (question_type)"
    )

    # 5. chunks (с 1024-мерными эмбеддингами)
    op.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id SERIAL PRIMARY KEY,
            feedback_id INTEGER NOT NULL REFERENCES feedbacks(id) ON DELETE CASCADE,
            text TEXT NOT NULL,
            embedding VECTOR(1024),
            sentiment FLOAT NOT NULL DEFAULT 0.0,
            topics TEXT[] NOT NULL DEFAULT '{}',
            chunk_type VARCHAR(20) NOT NULL DEFAULT 'общее',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_chunks_feedback_id ON chunks (feedback_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_chunks_sentiment ON chunks (sentiment)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_chunks_chunk_type ON chunks (chunk_type)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_chunks_topics ON chunks USING gin (topics)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_chunks_created_at ON chunks (created_at)")

    # HNSW индекс для векторного поиска
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_chunks_embedding ON chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    # 6. chunk_relations
    op.execute("""
        CREATE TABLE IF NOT EXISTS chunk_relations (
            id SERIAL PRIMARY KEY,
            source_chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            target_chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            confidence FLOAT,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_chunk_relations_source ON chunk_relations (source_chunk_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_chunk_relations_target ON chunk_relations (target_chunk_id)"
    )

    # 7. questions (с 1024-мерными эмбеддингами)
    op.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id SERIAL PRIMARY KEY,
            text TEXT NOT NULL,
            embedding VECTOR(1024),
            cache_hits INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_questions_created_at ON questions (created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_questions_cache_hits ON questions (cache_hits)")

    # HNSW индекс для вопросов
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_questions_embedding ON questions
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    # 8. feedback_chunking_stats
    op.execute("""
        CREATE TABLE IF NOT EXISTS feedback_chunking_stats (
            id SERIAL PRIMARY KEY,
            feedback_ids INTEGER[],
            batch_count INTEGER,
            llm_request_id VARCHAR(100),
            model VARCHAR(100),
            provider VARCHAR(100),
            duration_ms FLOAT,
            prompt_tokens INTEGER,
            completion_tokens INTEGER,
            reasoning_tokens INTEGER,
            total_tokens INTEGER,
            cost FLOAT,
            stage VARCHAR(20),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_feedback_chunking_stats_created_at "
        "ON feedback_chunking_stats (created_at)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_feedback_chunking_stats_stage ON feedback_chunking_stats (stage)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_feedback_chunking_stats_feedback_ids "
        "ON feedback_chunking_stats USING GIN (feedback_ids)"
    )


def downgrade() -> None:
    raise NotImplementedError(
        "Откат squash-миграции 009 невозможен. "
        "Для отката восстановите базу данных из резервной копии."
    )
