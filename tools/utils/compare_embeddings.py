"""
Утилита для сравнения эмбеддингов вопроса и ближайших чанков.

Выводит векторы эмбеддингов в 4 столбца для визуального сравнения.
"""

import argparse
import asyncio
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk, Question
from tools.config import get_rag_top_k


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


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Вычисляет косинусное сходство между двумя векторами."""
    dot_product = sum(a * b for a, b in zip(v1, v2, strict=True))
    norm1 = sum(a * a for a in v1) ** 0.5
    norm2 = sum(b * b for b in v2) ** 0.5
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot_product / (norm1 * norm2)


async def compare_embeddings(
    question_id: int,
    db_host: str | None = None,
    top_k: int | None = None,
) -> None:
    if top_k is None:
        top_k = get_rag_top_k()

    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        stmt = select(Question).where(Question.id == question_id)
        result = await session.execute(stmt)
        question = result.scalar_one_or_none()

        if not question:
            print(f"Вопрос с ID={question_id} не найден")
            return

        if question.embedding is None:
            print(f"Вопрос с ID={question_id} не имеет эмбеддинга")
            return

        print(f"Вопрос ID={question_id}: {question.text[:80]}...")
        print()

        stmt = select(Chunk).where(Chunk.embedding.isnot(None))
        result = await session.execute(stmt)
        chunks = list(result.scalars().all())

        similarities = []
        for chunk in chunks:
            sim = cosine_similarity(question.embedding, chunk.embedding)
            similarities.append((sim, chunk))

        similarities.sort(key=lambda x: x[0], reverse=True)
        top_chunks = [chunk for sim, chunk in similarities[:top_k]]

        print(f"Найдено чанков: {len(chunks)}, показано ближайших: {top_k}")
        print()

        for i, (sim, chunk) in enumerate(similarities[:top_k], 1):
            chunk_type_abbr = chunk.chunk_type[:5] if chunk.chunk_type else "none"
            print(f"[{i}] similarity={sim:.6f} type={chunk_type_abbr} id={chunk.id}")
            print(f"    {chunk.text[:60]}...")
        print()

        q_emb = question.embedding
        chunk_embs = [chunk.embedding for chunk in top_chunks]

        header = f"{'idx':>4} | {'question':>15} | {'chunk1':>15} | {'chunk2':>15} | {'chunk3':>15}"
        print(header)
        print("-" * len(header))

        for i in range(min(len(q_emb), 50)):
            row = f"{i:>4} | {q_emb[i]:15.8f}"
            for j in range(top_k):
                if j < len(chunk_embs):
                    row += f" | {chunk_embs[j][i]:15.8f}"
                else:
                    row += f" | {'-':>15}"
            print(row)


async def main():
    parser = argparse.ArgumentParser(
        description="Сравнивает эмбеддинг вопроса с ближайшими чанками",
    )
    parser.add_argument(
        "question_id",
        type=int,
        help="ID вопроса",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=None,
        help="Количество ближайших чанков (по умолчанию: из конфига)",
    )
    args = parser.parse_args()
    await compare_embeddings(args.question_id, args.db_host, args.top_k)


if __name__ == "__main__":
    asyncio.run(main())
