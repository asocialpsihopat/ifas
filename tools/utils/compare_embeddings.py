"""
Утилита для сравнения эмбеддингов вопроса и ближайших чанков.

Выводит векторы эмбеддингов в 4 столбца для визуального сравнения.
"""

import argparse
import asyncio

from sqlalchemy import select

from app.db.models import Chunk, Question
from tools.common import cosine_similarity, create_tool_session_maker
from tools.config import get_rag_top_k


async def compare_embeddings(
    question_id: int,
    db_host: str | None = None,
    top_k: int | None = None,
) -> None:
    if top_k is None:
        top_k = get_rag_top_k()

    session_maker = create_tool_session_maker(db_host)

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
