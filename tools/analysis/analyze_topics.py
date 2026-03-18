"""
Утилита для анализа topics в чанках.

Выводит списки topics:
- Содержащие букву "ё"
- Содержащие заглавную букву или дефис
- Содержащие пробел

Использование:
    python -m tools.analysis.analyze_topics
    python -m tools.analysis.analyze_topics --db-host localhost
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


async def analyze_topics(db_host: str | None = None) -> None:
    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        # Получаем все topics
        stmt = select(Chunk.topics).where(Chunk.topics.isnot(None))
        result = await session.execute(stmt)
        all_topics = []
        for row in result:
            all_topics.extend(row[0] or [])

    # Уникальные topics
    unique_topics = sorted(set(all_topics))

    print(f"Всего topics: {len(all_topics)}")
    print(f"Уникальных topics: {len(unique_topics)}")
    print()

    # 1. Topics с буквой "ё"
    topics_with_yo = sorted([t for t in unique_topics if "ё" in t.lower()])

    # 2. Topics с заглавной буквой или дефисом
    topics_with_upper_or_hyphen = sorted(
        [t for t in unique_topics if any(c.isupper() for c in t) or "-" in t]
    )

    # 3. Topics с пробелом
    topics_with_space = sorted([t for t in unique_topics if " " in t])

    # Вывод
    print("=== Topics с буквой 'ё' ===")
    for t in topics_with_yo:
        print(f"  {t}")
    print(f"Всего: {len(topics_with_yo)}")
    print()

    print("=== Topics с заглавной буквой или дефисом ===")
    for t in topics_with_upper_or_hyphen:
        print(f"  {t}")
    print(f"Всего: {len(topics_with_upper_or_hyphen)}")
    print()

    print("=== Topics с пробелом ===")
    for t in topics_with_space:
        print(f"  {t}")
    print(f"Всего: {len(topics_with_space)}")


async def main():
    parser = argparse.ArgumentParser(
        description="Анализирует topics в чанках",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )

    args = parser.parse_args()
    await analyze_topics(args.db_host)


if __name__ == "__main__":
    asyncio.run(main())
