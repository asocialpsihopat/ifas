"""Фабрики доменных событий."""

from app.events import ChunkCreated


def chunk_created_from_orm(chunk) -> ChunkCreated:
    """Создаёт ChunkCreated из ORM-модели Chunk."""
    return ChunkCreated(
        chunk_id=chunk.id,
        text=chunk.text,
        feedback_id=chunk.feedback_id,
        chunk_type=chunk.chunk_type,
        timestamp=chunk.created_at,
        lemma_text=chunk.lemma_text,
    )
