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

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Chunk, Feedback
from tools._repositories import ToolFeedbackAnswerRepository
from tools.common import create_tool_session_maker


def _get_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    """Возвращает кэшированную фабрику сессий."""
    if not hasattr(_get_maker, "_cache"):
        _get_maker._cache = create_tool_session_maker(db_host)  # type: ignore[attr-defined]
    return _get_maker._cache  # type: ignore[attr-defined]


async def analyze_feedback_stats(db_host: str | None = None) -> None:
    session_maker = _get_maker(db_host)

    async with session_maker() as session:
        stmt = select(Feedback)
        result = await session.execute(stmt)
        feedbacks = list(result.scalars().all())

        chunks_stmt = select(Chunk.feedback_id, func.count(Chunk.id)).group_by(Chunk.feedback_id)
        chunks_result = await session.execute(chunks_stmt)
        chunks_count = {row[0]: row[1] for row in chunks_result}

        chunks_stmt = select(Chunk)
        chunks_result = await session.execute(chunks_stmt)
        all_chunks = list(chunks_result.scalars().all())

    answers_repo = ToolFeedbackAnswerRepository(session_maker())
    async with session_maker() as session:
        answers_repo = ToolFeedbackAnswerRepository(session)

        stats = []

        for fb in feedbacks:
            answers_data = await answers_repo.get_all_texts_for_feedback(fb.id)
            total_chars = sum(len(str(v)) for v in answers_data.values() if v)

            chunk_count = chunks_count.get(fb.id, 0)

            stats.append(
                {
                    "feedback_id": fb.id,
                    "total_chars": total_chars,
                    "chunks_count": chunk_count,
                }
            )

    by_chars = sorted(stats, key=lambda x: x["total_chars"], reverse=True)
    by_chunks = sorted(stats, key=lambda x: x["chunks_count"], reverse=True)

    print("=== Топ-50 feedbacks по количеству символов ===")
    for item in by_chars[:50]:
        print(f"{item['feedback_id']}: {item['total_chars']}")

    print()

    print("=== Топ-20 feedbacks по количеству чанков ===")
    for item in by_chunks[:20]:
        print(f"{item['feedback_id']}: {item['chunks_count']}")

    print()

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

    by_length = sorted(chunk_data, key=lambda x: x["length"], reverse=True)

    print("=== Топ-20 самых длинных чанков ===")
    for i, item in enumerate(by_length[:20], 1):
        print(
            f"{i}. feedback_id={item['feedback_id']}, type={item['chunk_type']}, len={item['length']}"
        )

    print()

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
