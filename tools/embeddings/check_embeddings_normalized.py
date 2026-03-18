"""
Утилита для проверки нормализации эмбеддингов.

Проверяет что все эмбеддинги в базе данных имеют L2-норму = 1.
"""

import argparse
import asyncio
import math
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk, Question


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


def calculate_l2_norm(embedding: list[float]) -> float:
    """Вычисляет L2-норму вектора."""
    return math.sqrt(sum(x * x for x in embedding))


def analyze_embedding(embedding: list[float] | None) -> dict[str, Any]:
    """Анализирует эмбеддинг и возвращает статистику."""
    if embedding is None:
        return {
            "norm": 0.0,
            "diff_from_1": -1.0,
            "multiplier_to_normalize": 0.0,
            "min_value": 0.0,
            "max_value": 0.0,
            "first_5_values": [],
            "last_5_values": [],
        }
    norm = calculate_l2_norm(embedding)
    return {
        "norm": norm,
        "diff_from_1": norm - 1.0,
        "multiplier_to_normalize": 1.0 / norm if norm > 0 else 0,
        "min_value": min(embedding),
        "max_value": max(embedding),
        "first_5_values": embedding[:5],
        "last_5_values": embedding[-5:],
    }


async def check_embeddings(
    db_host: str | None = None,
    tolerance: float = 0.001,
    limit: int = 20,
) -> None:
    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        stmt = select(Chunk).where(Chunk.embedding.isnot(None))
        result = await session.execute(stmt)
        chunks = list(result.scalars().all())

        print(f"Проверка чанков: всего {len(chunks)}")

        unnormalized_chunks = []
        for chunk in chunks:
            analysis = analyze_embedding(chunk.embedding)
            if abs(analysis["norm"] - 1.0) > tolerance:
                unnormalized_chunks.append(
                    {
                        "id": chunk.id,
                        "text": chunk.text[:50],
                        "analysis": analysis,
                    }
                )

        if unnormalized_chunks:
            print(f"\nНенормализованные чанки ({len(unnormalized_chunks)}):")
            for i, c in enumerate(unnormalized_chunks[:limit]):
                a = c["analysis"]
                print(f"\n[{i + 1}] ID={c['id']}")
                print(f"    norm={a['norm']:.10f}")
                print(f"    diff_from_1={a['diff_from_1']:+.10f}")
                print(f"    multiplier_to_normalize={a['multiplier_to_normalize']:.10f}")
                print(f"    min={a['min_value']:.6f}, max={a['max_value']:.6f}")
                print(f"    first_5: {[round(v, 6) for v in a['first_5_values']]}")
                print(f"    last_5:  {[round(v, 6) for v in a['last_5_values']]}")
                print(f"    text: {c['text']}...")

        stmt = select(Question).where(Question.embedding.isnot(None))
        result = await session.execute(stmt)
        questions = list(result.scalars().all())

        print(f"\nПроверка вопросов: всего {len(questions)}")

        unnormalized_questions = []
        for question in questions:
            analysis = analyze_embedding(question.embedding)
            if abs(analysis["norm"] - 1.0) > tolerance:
                unnormalized_questions.append(
                    {
                        "id": question.id,
                        "text": question.text[:50],
                        "analysis": analysis,
                    }
                )

        if unnormalized_questions:
            print(f"\nНенормализованные вопросы ({len(unnormalized_questions)}):")
            for i, q in enumerate(unnormalized_questions[:limit]):
                a = q["analysis"]
                print(f"\n[{i + 1}] ID={q['id']}")
                print(f"    norm={a['norm']:.10f}")
                print(f"    diff_from_1={a['diff_from_1']:+.10f}")
                print(f"    multiplier_to_normalize={a['multiplier_to_normalize']:.10f}")
                print(f"    min={a['min_value']:.6f}, max={a['max_value']:.6f}")
                print(f"    first_5: {[round(v, 6) for v in a['first_5_values']]}")
                print(f"    last_5:  {[round(v, 6) for v in a['last_5_values']]}")
                print(f"    text: {q['text']}...")

        print("\n=== Результат ===")
        print(f"Чанки: {len(unnormalized_chunks)}/{len(chunks)} ненормализованы")
        print(f"Вопросы: {len(unnormalized_questions)}/{len(questions)} ненормализованы")

        if unnormalized_chunks:
            norms = [c["analysis"]["norm"] for c in unnormalized_chunks]
            avg_norm = sum(norms) / len(norms)
            print("\nСтатистика по чанкам:")
            print(f"  avg_norm={avg_norm:.10f}")
            print(f"  min_norm={min(norms):.10f}")
            print(f"  max_norm={max(norms):.10f}")


async def main():
    parser = argparse.ArgumentParser(
        description="Проверяет нормализацию эмбеддингов в базе данных",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД",
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=0.001,
        help="Допуск для проверки нормализации (по умолчанию: 0.001)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Количество деталей для показа (по умолчанию: 20)",
    )
    args = parser.parse_args()
    await check_embeddings(args.db_host, args.tolerance, args.limit)


if __name__ == "__main__":
    asyncio.run(main())
