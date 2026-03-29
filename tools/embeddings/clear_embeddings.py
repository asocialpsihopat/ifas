"""
Утилита для очистки всех эмбеддингов из чанков и вопросов.

Использование:
    python -m tools.embeddings.clear_embeddings
    python -m tools.embeddings.clear_embeddings --db-host localhost
"""

import argparse
import asyncio
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from tools.repositories import ToolChunkRepository, ToolQuestionRepository


def create_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    settings = get_settings()
    url = settings.database_url

    if db_host:
        if ":" in db_host:
            host, port = db_host.rsplit(":", 1)
            url = re.sub(r"@[^:/]+(?::\d+)?/", f"@{host}:{port}/", url)
        else:
            url = re.sub(r"@([^:]+):", f"@{db_host}:", url)

    engine = create_async_engine(url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def clear_embeddings(session_maker, dry_run: bool) -> tuple[int, int]:
    """Очищает эмбеддинги из чанков и вопросов."""
    async with session_maker() as session:
        chunk_repo = ToolChunkRepository(session)
        question_repo = ToolQuestionRepository(session)

        from app.db.models import Chunk, Question

        stmt = select(Chunk).where(Chunk.embedding.isnot(None))
        result = await session.execute(stmt)
        chunks_with_emb = len(list(result.scalars().all()))

        stmt = select(Question).where(Question.embedding.isnot(None))
        result = await session.execute(stmt)
        questions_with_emb = len(list(result.scalars().all()))

        print(f"Чанки с эмбеддингами: {chunks_with_emb}")
        print(f"Вопросы с эмбеддингами: {questions_with_emb}")

        if dry_run:
            print("[DRY RUN] Изменения не будут применены")
            return chunks_with_emb, questions_with_emb

        chunks_updated = await chunk_repo.clear_all_embeddings()
        questions_updated = await question_repo.clear_all_embeddings()

    return chunks_updated, questions_updated


async def main():
    parser = argparse.ArgumentParser(description="Очищает все эмбеддинги из БД")
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Только показать количество записей",
    )

    args = parser.parse_args()
    session_maker = create_session_maker(args.db_host)

    print("=== Очистка эмбеддингов ===")
    chunks, questions = await clear_embeddings(session_maker, args.dry_run)

    if not args.dry_run:
        print(f"Очищено: {chunks} чанков, {questions} вопросов")
    else:
        print(f"Будет очищено: {chunks} чанков, {questions} вопросов")


if __name__ == "__main__":
    asyncio.run(main())
