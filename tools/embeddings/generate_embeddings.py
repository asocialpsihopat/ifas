"""
Утилита для генерации эмбеддингов для чанков и вопросов без эмбеддингов.

Использование:
    python -m tools.embeddings.generate_embeddings
    python -m tools.embeddings.generate_embeddings --db-host localhost
    python -m tools.embeddings.generate_embeddings --batch-size 50 --db-host localhost
"""

import argparse
import asyncio
import re
import sys

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk, Question
from app.services.chunking import ChunkData, EmbeddingService
from tools.config import get_embedding_batch_size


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


async def process_chunks(session_maker, batch_size: int, dry_run: bool) -> tuple[int, int]:
    """Обрабатывает чанки без эмбеддингов."""
    chunks_without_embedding = []

    try:
        async with session_maker() as session:
            count_stmt = select(func.count(Chunk.id)).where(Chunk.embedding.isnot(None))
            result = await session.execute(count_stmt)
            total_with_embedding = result.scalar() or 0

            count_stmt = select(func.count(Chunk.id))
            result = await session.execute(count_stmt)
            total_chunks = result.scalar() or 0

            total_missing = total_chunks - total_with_embedding
            print(f"Чанки: всего {total_chunks}, без эмбеддингов {total_missing}")

            if total_missing == 0:
                return 0, 0

            if dry_run:
                print(
                    f"[DRY RUN] Чанки: было бы обработано {total_missing} в батчах по {batch_size}"
                )
                return total_missing, 0

            all_chunks_stmt = select(Chunk)
            result = await session.execute(all_chunks_stmt)
            all_chunks = list(result.scalars().all())
            chunks_without_embedding = [c for c in all_chunks if c.embedding is None]
    except Exception as e:
        error_msg = str(e)
        if "relation" in error_msg and "does not exist" in error_msg:
            print("Чанки: таблица не существует (возможно, миграция не запущена)")
            return 0, 0
        raise

    if not chunks_without_embedding:
        return 0, 0

    print(f"Чанки: загружено {len(chunks_without_embedding)}")

    embedding_service = EmbeddingService()
    processed = 0
    errors = 0

    for i in range(0, len(chunks_without_embedding), batch_size):
        batch = chunks_without_embedding[i : i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(chunks_without_embedding) + batch_size - 1) // batch_size

        chunks_data: list[ChunkData] = [
            {
                "text": chunk.text,
                "chunk_type": chunk.chunk_type,
                "topics": chunk.topics or [],
            }
            for chunk in batch
        ]

        try:
            embeddings = await embedding_service.embed_texts(chunks_data)

            if embeddings is None:
                print(f"Чанки. Батч {batch_num}: embed_texts вернул None")
                continue

            async with session_maker() as session:
                for chunk, embedding in zip(batch, embeddings, strict=True):
                    if embedding is not None:
                        stmt = select(Chunk).where(Chunk.id == chunk.id)
                        result = await session.execute(stmt)
                        db_chunk = result.scalar_one_or_none()
                        if db_chunk:
                            db_chunk.embedding = embedding

                await session.commit()

            processed += len(batch)
            print(f"Чанки. Батч {batch_num}/{total_batches}: обработано {len(batch)}")

        except Exception as e:
            errors += len(batch)
            print(f"Чанки. Ошибка в батче {batch_num}: {e}", file=sys.stderr)

    return processed, errors


async def process_questions(session_maker, batch_size: int, dry_run: bool) -> tuple[int, int]:
    """Обрабатывает вопросы без эмбеддингов."""
    questions_without_embedding = []

    try:
        async with session_maker() as session:
            count_stmt = select(func.count(Question.id)).where(Question.embedding.isnot(None))
            result = await session.execute(count_stmt)
            total_with_embedding = result.scalar() or 0

            count_stmt = select(func.count(Question.id))
            result = await session.execute(count_stmt)
            total_questions = result.scalar() or 0

            total_missing = total_questions - total_with_embedding
            print(f"Вопросы: всего {total_questions}, без эмбеддингов {total_missing}")

            if total_missing == 0:
                return 0, 0

            if dry_run:
                print(
                    f"[DRY RUN] Вопросы: было бы обработано {total_missing} в батчах по {batch_size}"
                )
                return total_missing, 0

            all_questions_stmt = select(Question)
            result = await session.execute(all_questions_stmt)
            all_questions = list(result.scalars().all())
            questions_without_embedding = [q for q in all_questions if q.embedding is None]
    except Exception as e:
        error_msg = str(e)
        if "relation" in error_msg and "does not exist" in error_msg:
            print("Вопросы: таблица не существует (возможно, миграция не запущена)")
            return 0, 0
        raise

    if not questions_without_embedding:
        return 0, 0

    print(f"Вопросы: загружено {len(questions_without_embedding)}")

    embedding_service = EmbeddingService()
    processed = 0
    errors = 0

    for i in range(0, len(questions_without_embedding), batch_size):
        batch = questions_without_embedding[i : i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(questions_without_embedding) + batch_size - 1) // batch_size

        texts = [question.text for question in batch]

        try:
            embeddings = await embedding_service.embed_texts(texts)

            if embeddings is None:
                print(f"Вопросы. Батч {batch_num}: embed_texts вернул None")
                continue

            async with session_maker() as session:
                for question, embedding in zip(batch, embeddings, strict=True):
                    if embedding is not None:
                        stmt = select(Question).where(Question.id == question.id)
                        result = await session.execute(stmt)
                        db_question = result.scalar_one_or_none()
                        if db_question:
                            db_question.embedding = embedding

                await session.commit()

            processed += len(batch)
            print(f"Вопросы. Батч {batch_num}/{total_batches}: обработано {len(batch)}")

        except Exception as e:
            errors += len(batch)
            print(f"Вопросы. Ошибка в батче {batch_num}: {e}", file=sys.stderr)

    return processed, errors


async def generate_embeddings(
    db_host: str | None = None,
    batch_size: int | None = None,
    dry_run: bool = False,
) -> None:
    if batch_size is None:
        batch_size = get_embedding_batch_size()

    session_maker = create_session_maker(db_host)

    print("=== Генерация эмбеддингов ===")
    print()

    print("--- Обработка чанков ---")
    chunks_processed, chunks_errors = await process_chunks(session_maker, batch_size, dry_run)

    print()
    print("--- Обработка вопросов ---")
    questions_processed, questions_errors = await process_questions(
        session_maker, batch_size, dry_run
    )
    print()

    if dry_run:
        print("[DRY RUN] Изменения не применены")
    else:
        print("Готово:")
        print(f"  Чанки: обработано {chunks_processed}, ошибок {chunks_errors}")
        print(f"  Вопросы: обработано {questions_processed}, ошибок {questions_errors}")


async def main():
    parser = argparse.ArgumentParser(
        description="Генерирует эмбеддинги для чанков и вопросов без эмбеддингов",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  # Показать сколько записей без эмбеддингов
  python -m tools.embeddings.generate_embeddings --dry-run

  # Сгенерировать эмбеддинги (батч из конфига)
  python -m tools.embeddings.generate_embeddings

  # Сгенерировать с кастомным размером батча
  python -m tools.embeddings.generate_embeddings --batch-size 50

  # С кастомным хостом БД
  python -m tools.embeddings.generate_embeddings --db-host localhost
""",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Размер батча (по умолчанию: из config/settings.yaml)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Только показать количество записей без эмбеддингов",
    )

    args = parser.parse_args()
    await generate_embeddings(args.db_host, args.batch_size, args.dry_run)


if __name__ == "__main__":
    asyncio.run(main())
