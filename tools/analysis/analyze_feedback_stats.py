"""
Утилита для анализа статистики feedbacks.

Выводит:
- Топ-50 feedbacks по количеству символов в ответах
- Топ-20 feedbacks по количеству чанков
- Топ-20 самых длинных чанков по количеству символов (с цитированием топ-5)

Использование:
    python -m tools.analysis.analyze_feedback_stats
    python -m tools.analysis.analyze_feedback_stats --db-host localhost
"""

import argparse
import asyncio
import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk, Feedback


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


async def analyze_feedback_stats(db_host: str | None = None) -> None:
    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        # Получаем все feedbacks с ответами
        stmt = select(Feedback).where(Feedback.answers.isnot(None))
        result = await session.execute(stmt)
        feedbacks = result.scalars().all()

        # Получаем количество чанков для каждого feedback
        chunks_stmt = select(Chunk.feedback_id, func.count(Chunk.id)).group_by(Chunk.feedback_id)
        chunks_result = await session.execute(chunks_stmt)
        chunks_count = {row[0]: row[1] for row in chunks_result}

        # Получаем все чанки
        chunks_stmt = select(Chunk)
        chunks_result = await session.execute(chunks_stmt)
        all_chunks = list(chunks_result.scalars().all())

    # Считаем статистику по feedbacks
    stats = []

    for fb in feedbacks:
        # Считаем общее количество символов в ответах
        answers = fb.answers or {}
        total_chars = sum(len(str(v)) for v in answers.values() if v)

        chunk_count = chunks_count.get(fb.id, 0)

        stats.append(
            {
                "feedback_id": fb.id,
                "total_chars": total_chars,
                "chunks_count": chunk_count,
            }
        )

    # Сортируем по символам (убывание)
    by_chars = sorted(stats, key=lambda x: x["total_chars"], reverse=True)

    # Сортируем по чанкам (убывание)
    by_chunks = sorted(stats, key=lambda x: x["chunks_count"], reverse=True)

    # Вывод топ-50 по символам
    print("=== Топ-50 feedbacks по количеству символов ===")
    for i, item in enumerate(by_chars[:50], 1):
        print(f"{item['feedback_id']}: {item['total_chars']}")

    print()

    # Вывод топ-20 по чанкам
    print("=== Топ-20 feedbacks по количеству чанков ===")
    for i, item in enumerate(by_chunks[:20], 1):
        print(f"{item['feedback_id']}: {item['chunks_count']}")

    print()

    # Статистика по чанкам
    # Собираем данные о чанках
    chunk_data = []
    for chunk in all_chunks:
        text = chunk.text or ""
        chunk_data.append(
            {
                "id": chunk.id,
                "feedback_id": chunk.feedback_id,
                "chunk_type": chunk.chunk_type,
                "text": text,
                "length": len(text),
            }
        )

    # Сортируем по длине (убывание)
    by_length = sorted(chunk_data, key=lambda x: x["length"], reverse=True)

    print("=== Топ-20 самых длинных чанков ===")
    for i, item in enumerate(by_length[:20], 1):
        print(
            f"{i}. feedback_id={item['feedback_id']}, type={item['chunk_type']}, len={item['length']}"
        )

    print()

    # Топ-5 с полным текстом
    print("=== Топ-5 самых длинных чанков (полный текст) ===")
    for i, item in enumerate(by_length[:5], 1):
        print(
            f"\n--- Чанк {i} (id={item['id']}, feedback_id={item['feedback_id']}, type={item['chunk_type']}, len={item['length']}) ---"
        )
        print(item["text"])


async def main():
    parser = argparse.ArgumentParser(
        description="Анализирует статистику feedbacks",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )

    args = parser.parse_args()
    await analyze_feedback_stats(args.db_host)


if __name__ == "__main__":
    asyncio.run(main())
