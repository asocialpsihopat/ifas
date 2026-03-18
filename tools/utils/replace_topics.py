"""
Утилита для замены текста в topics.

Ищет topics содержащие строку search и заменяет её на replace.

Использование:
    # Dry-run (по умолчанию)
    python -m tools.utils.replace_topics --search волонтер --replace волонтёр

    # Применить изменения
    python -m tools.utils.replace_topics --search волонтер --replace волонтёр --apply

    # С кастомным хостом БД
    python -m tools.utils.replace_topics --search TEXT --replace TEXT --apply --db-host localhost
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


async def replace_topics(
    search: str,
    replace: str,
    db_host: str | None = None,
    dry_run: bool = True,
) -> None:
    session_maker = create_session_maker(db_host)

    changed_chunks = []
    topics_modified = set()

    async with session_maker() as session:
        # Получаем все чанки с topics
        stmt = select(Chunk).where(Chunk.topics.isnot(None))
        result = await session.execute(stmt)
        chunks = result.scalars().all()

        for chunk in chunks:
            original_topics = chunk.topics or []
            new_topics = []

            for topic in original_topics:
                if search in topic:
                    new_topic = topic.replace(search, replace)
                    new_topics.append(new_topic)
                    topics_modified.add((topic, new_topic))
                else:
                    new_topics.append(topic)

            if new_topics != original_topics:
                chunk.topics = new_topics
                changed_chunks.append(chunk)

    # Вывод и коммит после закрытия сессии
    if dry_run:
        print(f"[DRY RUN] Найдено чанков для изменения: {len(changed_chunks)}")
        print(f"Найдено уникальных замен: {len(topics_modified)}")
        print()
        print("Будут выполнены замены:")
        for old, new in sorted(topics_modified):
            print(f"  '{old}' -> '{new}'")
    else:
        # Применяем изменения
        async with session_maker() as session:
            for chunk in changed_chunks:
                stmt = select(Chunk).where(Chunk.id == chunk.id)
                result = await session.execute(stmt)
                db_chunk = result.scalar_one_or_none()
                if db_chunk:
                    # Находим топики которые нужно заменить
                    original = db_chunk.topics or []
                    new_topics = [t.replace(search, replace) for t in original]
                    db_chunk.topics = new_topics
            await session.commit()
        print(f"[ПРИМЕНЕНО] Изменено чанков: {len(changed_chunks)}")
        print(f"Уникальных замен: {len(topics_modified)}")


async def main():
    parser = argparse.ArgumentParser(
        description="Заменяет текст в topics",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  # Проверить замену (dry-run по умолчанию)
  python -m tools.utils.replace_topics --search волонтер --replace волонтёр

  # Применить замену
  python -m tools.utils.replace_topics --search волонтер --replace волонтёр --apply

  # С кастомным хостом БД
  python -m tools.utils.replace_topics --search TEXT --replace TEXT --apply --db-host localhost
""",
    )
    parser.add_argument(
        "--search",
        type=str,
        required=True,
        help="Текст для поиска в topics",
    )
    parser.add_argument(
        "--replace",
        type=str,
        required=True,
        help="Текст для замены",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Показать изменения без записи в БД (по умолчанию)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Применить изменения в БД",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )

    args = parser.parse_args()

    dry_run = not args.apply
    await replace_topics(args.search, args.replace, args.db_host, dry_run)


if __name__ == "__main__":
    asyncio.run(main())
