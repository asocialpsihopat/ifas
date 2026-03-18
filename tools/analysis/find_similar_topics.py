"""
Утилита для поиска похожих topics в чанках.

Выводит пары topics, отличающиеся на 1 символ (расстояние Левенштейна <= 1).

Использование:
    python -m tools.analysis.find_similar_topics
    python -m tools.analysis.find_similar_topics --db-host localhost
"""

import argparse
import asyncio
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk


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


def levenshtein_distance(s1: str, s2: str) -> int:
    """Вычисляет расстояние Левенштейна между двумя строками."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)

    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]


async def find_similar_topics(db_host: str | None = None) -> None:
    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        # Получаем все topics
        stmt = select(Chunk.topics).where(Chunk.topics.isnot(None))
        result = await session.execute(stmt)
        all_topics = []
        for row in result:
            all_topics.extend(row[0] or [])

    # Уникальные topics (нижний регистр для сравнения)
    unique_topics = list(set(all_topics))
    unique_topics_lower = [t.lower() for t in unique_topics]

    print(f"Уникальных topics: {len(unique_topics)}")

    # П_map: lower -> original
    lower_to_original = {}
    for t in unique_topics:
        lower_to_original[t.lower()] = t

    similar_pairs = []
    checked = set()

    for i, topic1 in enumerate(unique_topics_lower):
        for j, topic2 in enumerate(unique_topics_lower):
            if i >= j:
                continue

            key = tuple(sorted([topic1, topic2]))
            if key in checked:
                continue
            checked.add(key)

            dist = levenshtein_distance(topic1, topic2)
            if dist <= 1:
                orig1 = lower_to_original[topic1]
                orig2 = lower_to_original[topic2]
                similar_pairs.append((orig1, orig2, dist))

    if similar_pairs:
        print(f"\nНайдено пар, отличающихся на <= 1 символ: {len(similar_pairs)}")
        print()
        for t1, t2, dist in sorted(similar_pairs):
            print(f"  '{t1}' <-> '{t2}' (расстояние: {dist})")
    else:
        print("\nПохожих topics не найдено")


async def main():
    parser = argparse.ArgumentParser(
        description="Ищет похожие topics (расстояние Левенштейна <= 1)",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )

    args = parser.parse_args()
    await find_similar_topics(args.db_host)


if __name__ == "__main__":
    asyncio.run(main())
