"""
Тестирование батчинга эмбеддингов.

Скрипт для проверки консистентности эмбеддингов при разных размерах батчей.
Сравнивает similarity между одними и теми же чанками, обработанными в батчах разного размера.
"""

import argparse
import asyncio
import math
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk
from app.services.chunking import ChunkData, EmbeddingService
from tools.config import get_embedding_batch_size


def create_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    settings = get_settings()
    url = settings.database_url
    if db_host:
        url = re.sub(r"@([^:]+):", f"@{db_host}:", url)
    engine = create_async_engine(url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Вычисляет косинусную близость между двумя векторами."""
    dot_product = sum(a * b for a, b in zip(v1, v2, strict=True))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot_product / (norm1 * norm2)


async def get_chunks(session_maker, n: int = 32) -> list[Chunk]:
    """Получает n чанков из базы данных."""
    async with session_maker() as session:
        stmt = select(Chunk).where(Chunk.embedding.isnot(None)).limit(n)
        result = await session.execute(stmt)
        return list(result.scalars().all())


def generate_batches(items: list[Any], batch_size: int) -> list[list[Any]]:
    """Разбивает список на батчи указанного размера."""
    return [items[i : i + batch_size] for i in range(0, len(items), batch_size)]


async def get_embeddings_batched(
    embedding_service: EmbeddingService,
    chunks: list[Chunk],
    batch_size: int,
) -> list[list[float]]:
    """Получает эмбеддинги для чанков батчами указанного размера."""
    all_embeddings: list[list[float] | None] = [None] * len(chunks)

    batches = generate_batches(list(enumerate(chunks)), batch_size)

    for batch in batches:
        chunk_data: list[ChunkData] = [
            {
                "text": chunk.text,
                "chunk_type": chunk.chunk_type,
                "topics": chunk.topics or [],
            }
            for _, chunk in batch
        ]

        embeddings = await embedding_service.embed_texts(chunk_data)

        if embeddings:
            for (orig_idx, _), embedding in zip(batch, embeddings, strict=True):
                all_embeddings[orig_idx] = embedding

    return [e for e in all_embeddings if e is not None]


async def test_batching(
    db_host: str | None = None,
    limit: int | None = None,
    batch_sizes: list[int] | None = None,
) -> None:
    if batch_sizes is None:
        batch_sizes = [1, 2, 4, 8, 16, 32]

    if limit is None:
        limit = get_embedding_batch_size()

    session_maker = create_session_maker(db_host)
    embedding_service = EmbeddingService()

    chunks = await get_chunks(session_maker, limit)

    if len(chunks) < limit:
        print(f"Предупреждение: запрошено {limit} чанков, найдено {len(chunks)}")

    if len(chunks) < max(batch_sizes):
        print(
            f"Ошибка: недостаточно чанков для теста. Нужно минимум {max(batch_sizes)}, есть {len(chunks)}"
        )
        return

    print(f"Загружено чанков: {len(chunks)}")
    print(f"Размеры батчей: {batch_sizes}")
    print()

    results: dict[int, list[list[float]]] = {}

    for bsize in batch_sizes:
        print(f"Обработка батчей размером {bsize}...")
        embeddings = await get_embeddings_batched(embedding_service, chunks[:limit], bsize)
        results[bsize] = embeddings

    print()
    print("Вычисление similarity...")

    header = f"{'':>10} |"
    for bsize in batch_sizes:
        header += f" {bsize:>10} |"
    print(header)
    print("-" * len(header))

    for i in range(min(limit, len(chunks))):
        row = f"chunk_{i + 1:>2} |"
        for bsize in batch_sizes:
            if i < len(results[1]) and i < len(results[bsize]):
                sim = cosine_similarity(results[1][i], results[bsize][i])
                row += f" {sim:10.8f} |"
            else:
                row += f" {'N/A':>10} |"
        print(row)


async def main():
    parser = argparse.ArgumentParser(
        description="Тестирует батчинг эмбеддингов",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Количество чанков для теста (по умолчанию: из конфига)",
    )
    parser.add_argument(
        "--batch-sizes",
        type=str,
        default="1,2,4,8,16,32",
        help="Размеры батчей через запятую (по умолчанию: 1,2,4,8,16,32)",
    )
    args = parser.parse_args()

    batch_sizes = [int(x.strip()) for x in args.batch_sizes.split(",")]

    await test_batching(args.db_host, args.limit, batch_sizes)


if __name__ == "__main__":
    asyncio.run(main())
