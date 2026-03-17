"""
Утилита для генерации эмбеддингов для чанков без эмбеддингов.

Использование:
    python -m app.utils.generate_embeddings
    python -m app.utils.generate_embeddings --db-host localhost
    python -m app.utils.generate_embeddings --batch-size 50 --db-host localhost
"""

import argparse
import asyncio
import re
import sys

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk
from app.services.chunking import EmbeddingService


def create_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    settings = get_settings()
    url = settings.database_url

    if db_host:
        url = re.sub(r"@([^:]+):", f"@{db_host}:", url)

    engine = create_async_engine(url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def generate_embeddings(
    db_host: str | None = None,
    batch_size: int = 100,
    dry_run: bool = False,
) -> None:
    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        # Считаем чанки без эмбеддингов
        count_stmt = select(func.count(Chunk.id)).where(Chunk.embedding.is_(None))
        result = await session.execute(count_stmt)
        total_missing = result.scalar() or 0

        print(f"Всего чанков без эмбеддингов: {total_missing}")

        if total_missing == 0:
            print("Нет чанков для обработки.")
            return

        if dry_run:
            print(f"[DRY RUN] Было бы обработано {total_missing} чанков в батчах по {batch_size}")
            return

        # Получаем чанки без эмбеддингов
        fetch_stmt = select(Chunk).where(Chunk.embedding.is_(None))
        result = await session.execute(fetch_stmt)
        chunks = list(result.scalars().all())

    print(f"Загружено чанков: {len(chunks)}")

    # Обрабатываем батчами
    embedding_service = EmbeddingService()
    processed = 0
    errors = 0

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(chunks) + batch_size - 1) // batch_size

        texts = [chunk.text for chunk in batch]

        try:
            embeddings = await embedding_service.embed_texts(texts)

            # Обновляем чанки в базе
            async with session_maker() as session:
                for chunk, embedding in zip(batch, embeddings, strict=True):
                    if embedding:
                        stmt = select(Chunk).where(Chunk.id == chunk.id)
                        result = await session.execute(stmt)
                        db_chunk = result.scalar_one_or_none()
                        if db_chunk:
                            db_chunk.embedding = embedding

                await session.commit()

            processed += len(batch)
            print(f"Батч {batch_num}/{total_batches}: обработано {len(batch)} чанков")

        except Exception as e:
            errors += len(batch)
            print(f"Ошибка в батче {batch_num}: {e}", file=sys.stderr)

    print(f"\nГотово: обработано {processed}, ошибок {errors}")


async def main():
    parser = argparse.ArgumentParser(
        description="Генерирует эмбеддинги для чанков без эмбеддингов",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  # Показать сколько чанков без эмбеддингов
  python -m app.utils.generate_embeddings --dry-run

  # Сгенерировать эмбеддинги (батч по 100)
  python -m app.utils.generate_embeddings

  # Сгенерировать с кастомным размером батча
  python -m app.utils.generate_embeddings --batch-size 50

  # С кастомным хостом БД
  python -m app.utils.generate_embeddings --db-host localhost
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
        default=100,
        help="Размер батча (по умолчанию: 100)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Только показать количество чанков без эмбеддингов",
    )

    args = parser.parse_args()
    await generate_embeddings(args.db_host, args.batch_size, args.dry_run)


if __name__ == "__main__":
    asyncio.run(main())
