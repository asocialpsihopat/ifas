"""
Анализ проблем гостей фестиваля «Бессонница».

Собирает топ-N проблемных тем из чанков, для топ-3 проводит
кластеризацию на подпроблемы через co-occurring topics.

Использование:
    python -m tools.analysis.analyze_problems
    python -m tools.analysis.analyze_problems --db-host localhost
    python -m tools.analysis.analyze_problems --limit 15 --top-cluster 3
"""

import argparse
import asyncio
from collections import Counter, defaultdict

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import joinedload, join

from app.db.models import Chunk, ChunkTopic, Feedback, Topic
from tools.common import create_tool_session_maker

# ── Helpers ──────────────────────────────────────────────────────────────


def _cache_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    if not hasattr(_cache_maker, "_cache"):
        _cache_maker._cache = create_tool_session_maker(db_host)
    return _cache_maker._cache


def _fmt(val: float | None, digits: int = 2) -> str:
    if val is None:
        return "—"
    return f"{val:.{digits}f}"


# ── Queries ──────────────────────────────────────────────────────────────


async def get_top_problems(
    session: AsyncSession,
    limit: int = 15,
) -> list[dict]:
    """Возвращает топ-N проблемных тем по количеству чанков."""
    topic_chunk_join = (
        select(
            Topic.display_name.label("topic"),
            Chunk.id,
            Chunk.feedback_id,
            Chunk.sentiment,
        )
        .select_from(
            join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id).join(
                Topic, ChunkTopic.topic_id == Topic.id
            )
        )
        .where(Chunk.chunk_type == "problem")
        .subquery()
    )

    rows = await session.execute(
        select(
            topic_chunk_join.c.topic,
            func.count(topic_chunk_join.c.id).label("count"),
            func.avg(topic_chunk_join.c.sentiment).label("avg_sentiment"),
            func.array_agg(topic_chunk_join.c.feedback_id).label("feedback_ids"),
        )
        .group_by(topic_chunk_join.c.topic)
        .order_by(func.count(topic_chunk_join.c.id).desc())
        .limit(limit)
    )

    result = []
    for row in rows:
        fb_ids = [f for f in row.feedback_ids if f is not None]
        result.append(
            {
                "topic": row.topic,
                "count": row.count,
                "avg_sentiment": float(row.avg_sentiment) if row.avg_sentiment else None,
                "unique_feedbacks": len(set(fb_ids)),
            }
        )
    return result


async def get_problem_chunks_for_topic(
    session: AsyncSession,
    topic_name: str,
    limit: int = 200,
) -> list[dict]:
    """Возвращает все проблемные чанки для указанной темы."""
    stmt = (
        select(Chunk)
        .options(
            joinedload(Chunk.chunk_topics).joinedload(ChunkTopic.topic),
        )
        .select_from(
            join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id).join(
                Topic, ChunkTopic.topic_id == Topic.id
            )
        )
        .where(and_(Topic.display_name == topic_name, Chunk.chunk_type == "problem"))
        .order_by(Chunk.sentiment.asc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    chunks = result.scalars().unique().all()

    out = []
    for c in chunks:
        all_topics = [ct.topic.display_name for ct in c.chunk_topics if ct.topic]
        out.append(
            {
                "id": c.id,
                "feedback_id": c.feedback_id,
                "text": c.text,
                "sentiment": c.sentiment,
                "topics": all_topics,
            }
        )
    return out


async def get_chunk_count_per_topic(session: AsyncSession) -> dict[str, int]:
    """Общее количество проблемных чанков по каждой теме."""
    topic_chunk_join = (
        select(
            Topic.display_name.label("topic"),
            Chunk.id,
        )
        .select_from(
            join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id).join(
                Topic, ChunkTopic.topic_id == Topic.id
            )
        )
        .where(Chunk.chunk_type == "problem")
        .subquery()
    )
    rows = await session.execute(
        select(
            topic_chunk_join.c.topic,
            func.count(topic_chunk_join.c.id).label("count"),
        )
        .group_by(topic_chunk_join.c.topic)
        .order_by(func.count(topic_chunk_join.c.id).desc())
    )
    return {row.topic: row.count for row in rows}


# ── Clustering ───────────────────────────────────────────────────────────


def cluster_into_subproblems(chunks: list[dict]) -> list[dict]:
    """
    Кластеризует чанки внутри одной темы в подпроблемы
    на основе co-occurring topics.

    Returns:
        list[dict]: [{sub_topic, count, chunks: [...]}]
    """
    # Собираем все co-occurring topics (кроме самой основной темы)
    topic_groups: dict[str, list[dict]] = defaultdict(list)
    other_counter: Counter = Counter()

    for ch in chunks:
        main_topic_lower = None
        # Первая тема — основная (та, по которой мы запрашивали)
        # Остальные — co-occurring
        other_topics = []
        for t in ch["topics"]:
            if main_topic_lower is None:
                main_topic_lower = t.lower()
            else:
                other_topics.append(t)

        if not other_topics:
            topic_groups["(без дополнительных тем)"].append(ch)
        else:
            key = ", ".join(sorted(other_topics))
            topic_groups[key].append(ch)
            other_counter.update(other_topics)

    # Сортируем группы по размеру
    sorted_groups = sorted(topic_groups.items(), key=lambda x: len(x[1]), reverse=True)

    # Топ co-occurring тем (для сводки)
    top_other = other_counter.most_common(10)

    result = []
    for sub_topic, ch_list in sorted_groups:
        sentiments = [c["sentiment"] for c in ch_list if c["sentiment"] is not None]
        avg_sent = sum(sentiments) / len(sentiments) if sentiments else None

        # Берём до 3 самых характерных цитат (наиболее негативные — самые проблемные)
        sorted_by_sentiment = sorted(ch_list, key=lambda x: x["sentiment"] if x["sentiment"] is not None else 0)
        quotes = [c["text"] for c in sorted_by_sentiment[:3]]

        result.append(
            {
                "sub_topic": sub_topic,
                "count": len(ch_list),
                "avg_sentiment": avg_sent,
                "quotes": quotes,
            }
        )

    return result


# ── Report ───────────────────────────────────────────────────────────────


def print_report(
    top_problems: list[dict],
    per_topic_total: dict[str, int],
    clusters: dict[str, list[dict]],
) -> None:
    """Печатает форматированный отчёт."""

    total_problem_chunks = sum(per_topic_total.values())

    print("=" * 78)
    print("  АНАЛИЗ ПРОБЛЕМ ГОСТЕЙ ФЕСТИВАЛЯ «БЕССОННИЦА»")
    print("=" * 78)
    print()
    print(f"Всего проблемных чанков (тем): {total_problem_chunks}")
    print(f"Всего уникальных тем: {len(per_topic_total)}")
    print()

    # ── Топ-15 ──────────────────────────────────────────────────────
    print("=" * 78)
    print("  ТОП-15 ПРОБЛЕМ")
    print("=" * 78)
    print()
    header = f"{'№':>3}  {'Тема':<35} {'Чанки':>7} {'Отзывы':>7} {'Сентимент':>10}"
    print(header)
    print("-" * len(header))
    for i, p in enumerate(top_problems, 1):
        print(
            f"{i:>3}  {p['topic']:<35} {p['count']:>7} {p['unique_feedbacks']:>7} {_fmt(p['avg_sentiment']):>10}"
        )
    print()

    # ── Топ-3 детально ─────────────────────────────────────────────
    print("=" * 78)
    print("  ДЕТАЛЬНЫЙ АНАЛИЗ ТОП-3 ПРОБЛЕМ")
    print("=" * 78)
    print()

    for i, p in enumerate(top_problems[:3], 1):
        topic_name = p["topic"]
        sub_problems = clusters.get(topic_name, [])

        print(f"─── {i}. {topic_name.upper()} ───")
        print(f"    Всего чанков: {p['count']}, в {p['unique_feedbacks']} отзывах")
        print(f"    Средний сентимент: {_fmt(p['avg_sentiment'])}")
        print()

        if not sub_problems:
            print("    (нет данных для кластеризации)")
            print()
            continue

        for j, sp in enumerate(sub_problems, 1):
            print(f"  {j}. {sp['sub_topic']}")
            print(f"     Чанков: {sp['count']}, сентимент: {_fmt(sp['avg_sentiment'])}")
            for q in sp["quotes"]:
                # Обрезаем длинные цитаты
                if len(q) > 120:
                    q = q[:117] + "..."
                print(f"     > {q}")
            print()

        print()


# ── Main ─────────────────────────────────────────────────────────────────


async def analyze_problems(
    db_host: str | None = None,
    limit: int = 15,
    top_cluster: int = 3,
) -> None:
    session_maker = _cache_maker(db_host)

    async with session_maker() as session:
        # 1. Общая статистика
        per_topic_total = await get_chunk_count_per_topic(session)

        # 2. Топ-N проблем
        top_problems = await get_top_problems(session, limit=limit)

        # 3. Кластеризация топ-3
        clusters: dict[str, list[dict]] = {}
        for p in top_problems[:top_cluster]:
            chunks = await get_problem_chunks_for_topic(session, p["topic"])
            clusters[p["topic"]] = cluster_into_subproblems(chunks)

    # 4. Печать отчёта
    print_report(top_problems, per_topic_total, clusters)


async def main():
    parser = argparse.ArgumentParser(
        description="Анализирует проблемы гостей фестиваля «Бессонница»",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default="localhost",
        help="Хост БД (по умолчанию: localhost)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=15,
        help="Количество проблем в топе (по умолчанию: 15)",
    )
    parser.add_argument(
        "--top-cluster",
        type=int,
        default=3,
        help="Сколько топ-проблем кластеризовать детально (по умолчанию: 3)",
    )

    args = parser.parse_args()
    await analyze_problems(
        db_host=args.db_host,
        limit=args.limit,
        top_cluster=args.top_cluster,
    )


if __name__ == "__main__":
    asyncio.run(main())
