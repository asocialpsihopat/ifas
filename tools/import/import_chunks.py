"""
Утилита для импорта чанков из ответа LLM в базу данных.

Использует централизованную логику из ChunkingService:
- Парсит ответы LLM в зависимости от stage
- Обновляет processing_stage

Использование:
    python -m tools.import.import_chunks response.json --stage stage1
    python -m tools.import.import_chunks response.json --stage stage2
    python -m tools.import.import_chunks response.json --stage stage1 --feedback-ids 1,2,3

Ожидаемый формат JSON:
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "chunks": [...],
      "answers_basics": {...}
    }
  ]
}
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk
from app.db.repositories import ChunkRepository, FeedbackAnswerRepository, FeedbackRepository
from app.services.chunking import EmbeddingService


async def create_session_maker(db_host: str | None = None):
    """Создаёт session maker для работы с БД."""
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


def parse_llm_response_stage1(content: str) -> list[dict]:
    """Парсит ответ LLM для stage1 (chunks + answers_basics)."""
    data = json.loads(content)

    if isinstance(data, dict) and "feedbacks" in data:
        return data["feedbacks"]

    if isinstance(data, list):
        return data

    raise ValueError("Invalid JSON format")


def parse_llm_response_stage2(content: str) -> list[dict]:
    """Парсит ответ LLM для stage2 (answers_details + feedback_summary)."""
    data = json.loads(content)

    if isinstance(data, dict) and "feedbacks" in data:
        return data["feedbacks"]

    if isinstance(data, list):
        return data

    raise ValueError("Invalid JSON format")


async def import_stage1(
    feedbacks_data: list[dict],
    feedback_ids: list[int] | None,
    session_maker: async_sessionmaker,
    generate_embeddings: bool,
) -> dict:
    """
    Импортирует данные stage1: chunks + answers_basics.

    Args:
        feedbacks_data: Список данных из JSON.
        feedback_ids: Фильтр по конкретным ID (None = все).
        session_maker: Фабрика сессий БД.
        generate_embeddings: Генерировать ли эмбеддинги.

    Returns:
        Статистика импорта.
    """
    stats = {
        "feedbacks_processed": 0,
        "chunks_created": 0,
        "chunks_deleted": 0,
        "answers_updated": 0,
    }

    new_chunk_ids: list[int] = []

    for fb in feedbacks_data:
        feedback_id = fb["feedback_id"]

        if feedback_ids and feedback_id not in feedback_ids:
            continue

        chunks = fb.get("chunks", [])
        answers_basics = fb.get("answers_basics", {})

        async with session_maker() as session:
            chunk_repo = ChunkRepository(session)
            feedback_answer_repo = FeedbackAnswerRepository(session)
            feedback_repo = FeedbackRepository(session)

            deleted = await chunk_repo.delete_by_feedback_id(feedback_id)
            stats["chunks_deleted"] += deleted

            if answers_basics:
                for question_type, data in answers_basics.items():
                    sentiment = data.get("sentiment")
                    is_coherent = data.get("is_detailed")
                    updated = await feedback_answer_repo.update_by_feedback_and_type(
                        feedback_id=feedback_id,
                        question_type=question_type,
                        sentiment=sentiment,
                        is_coherent=is_coherent,
                    )
                    if updated:
                        stats["answers_updated"] += 1

            chunks_data = []
            for chunk in chunks:
                sentiment = chunk.get("sentiment", 0.0)
                if isinstance(sentiment, str):
                    sentiment = float(sentiment)

                chunks_data.append(
                    {
                        "feedback_id": feedback_id,
                        "text": chunk.get("text", ""),
                        "embedding": None,
                        "sentiment": sentiment,
                        "topics": chunk.get("topics", []),
                        "chunk_type": chunk.get("chunk_type", "general"),
                    }
                )

            if chunks_data:
                created_chunks = await chunk_repo.create_batch(chunks_data)
                stats["chunks_created"] += len(created_chunks)
                new_chunk_ids.extend(c.id for c in created_chunks)

            feedback = await feedback_repo.get_by_id(feedback_id)
            if feedback:
                feedback.processing_stage = "completed"
                feedback.is_processed = True
                await session.flush()

            await session.commit()
            stats["feedbacks_processed"] += 1

        print(f"  feedback_id={feedback_id}: удалено {deleted}, создано {len(chunks_data)} чанков")

    if generate_embeddings and new_chunk_ids:
        await generate_embeddings_for_chunks(new_chunk_ids, session_maker)

    return stats


async def import_stage2(
    feedbacks_data: list[dict],
    feedback_ids: list[int] | None,
    session_maker: async_sessionmaker,
) -> dict:
    """
    Импортирует данные stage2: answers_details + feedback_summary.

    Args:
        feedbacks_data: Список данных из JSON.
        feedback_ids: Фильтр по конкретным ID (None = все).
        session_maker: Фабрика сессий БД.

    Returns:
        Статистика импорта.
    """
    stats = {
        "feedbacks_processed": 0,
        "answers_updated": 0,
        "summaries_updated": 0,
    }

    for fb in feedbacks_data:
        feedback_id = fb["feedback_id"]

        if feedback_ids and feedback_id not in feedback_ids:
            continue

        answers_details = fb.get("answers_details", {})
        feedback_summary = fb.get("feedback_summary", {})

        async with session_maker() as session:
            feedback_answer_repo = FeedbackAnswerRepository(session)
            feedback_repo = FeedbackRepository(session)

            if answers_details:
                for question_type, data in answers_details.items():
                    headline = data.get("headline")
                    detailed_topics = data.get("detailed_topics", [])

                    updated = await feedback_answer_repo.update_by_feedback_and_type(
                        feedback_id=feedback_id,
                        question_type=question_type,
                        headline=headline,
                        detailed_topics=detailed_topics,
                    )
                    if updated:
                        stats["answers_updated"] += 1

            feedback = await feedback_repo.get_by_id(feedback_id)
            if feedback and feedback_summary:
                feedback.headline = feedback_summary.get("headline")
                feedback.overall_sentiment = feedback_summary.get("overall_sentiment")
                feedback.is_coherent = feedback_summary.get("is_detailed")
                feedback.main_topics = feedback_summary.get("main_topics", [])
                feedback.writing_style = feedback_summary.get("writing_style")
                feedback.detailed_topics_overall = feedback_summary.get(
                    "detailed_topics_overall", []
                )
                feedback.processing_stage = "completed"
                feedback.is_processed = True
                stats["summaries_updated"] += 1

                await session.commit()
                stats["feedbacks_processed"] += 1

        print(
            f"  feedback_id={feedback_id}: "
            f"обновлено ответов {stats['answers_updated']}, "
            f"обновлена сводка {stats['summaries_updated']}"
        )

    return stats


async def generate_embeddings_for_chunks(
    chunk_ids: list[int],
    session_maker: async_sessionmaker,
) -> None:
    """Генерирует эмбеддинги для указанных чанков."""
    embedding_service = EmbeddingService()

    for chunk_id in chunk_ids:
        async with session_maker() as session:
            result = await session.execute(select(Chunk).where(Chunk.id == chunk_id))
            chunk = result.scalar_one_or_none()

            if not chunk:
                print(f"  Чанк {chunk_id} не найден", file=sys.stderr)
                continue

            embedding = await embedding_service.embed_text(chunk.text)

            if embedding:
                chunk.embedding = embedding
                await session.commit()
                print(f"  Чанк {chunk_id}: эмбеддинг сгенерирован")
            else:
                print(
                    f"  Чанк {chunk_id}: LLM отключён, эмбеддинг не сгенерирован",
                    file=sys.stderr,
                )


async def main():
    parser = argparse.ArgumentParser(
        description="Импортирует чанки из ответа LLM в базу данных",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Импорт stage1
  python -m tools.import.import_chunks response.json --stage stage1

  # Импорт stage2
  python -m tools.import.import_chunks response.json --stage stage2

  # Импорт только конкретных ID
  python -m tools.import.import_chunks response.json --stage stage1 --feedback-ids 1,2,3

  # Проверка без записи в БД
  python -m tools.import.import_chunks response.json --stage stage1 --dry-run

  # Импорт с генерацией эмбеддингов
  python -m tools.import.import_chunks response.json --stage stage1 --generate-embeddings

Формат JSON для stage1:
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "chunks": [
        {"chunk_type": "praise", "text": "...", "sentiment": 0.8, "topics": ["атмосфера"]}
      ],
      "answers_basics": {
        "praise": {"sentiment": 0.8, "is_detailed": true}
      }
    }
  ]
}

Формат JSON для stage2:
{
  "feedbacks": [
    {
      "feedback_id": 1,
      "answers_details": {
        "praise": {"headline": "...", "detailed_topics": ["атмосфера"]}
      },
      "feedback_summary": {
        "headline": "...",
        "main_topics": ["атмосфера"],
        "writing_style": "эмоциональный",
        "overall_sentiment": 0.8
      }
    }
  ]
}
        """,
    )
    parser.add_argument("json_file", help="Путь к JSON файлу с ответом LLM")
    parser.add_argument(
        "--stage",
        type=str,
        required=True,
        choices=["stage1", "stage2"],
        help="Этап обработки: stage1 (chunks+answers_basics) или stage2 (answers_details+feedback_summary)",
    )
    parser.add_argument(
        "--feedback-ids",
        type=str,
        default=None,
        help="Фильтр по конкретным ID (через запятую)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать данные без записи в БД",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )
    parser.add_argument(
        "--generate-embeddings",
        action="store_true",
        help="Генерировать эмбеддинги после импорта чанков (только для stage1)",
    )

    args = parser.parse_args()

    if not Path(args.json_file).exists():
        print(f"Файл не найден: {args.json_file}", file=sys.stderr)
        sys.exit(1)

    with open(args.json_file, encoding="utf-8") as f:
        content = f.read().strip()

    if not content:
        print("Файл пустой", file=sys.stderr)
        sys.exit(1)

    try:
        if args.stage == "stage1":
            feedbacks_data = parse_llm_response_stage1(content)
        else:
            feedbacks_data = parse_llm_response_stage2(content)
    except (json.JSONDecodeError, ValueError) as e:
        print(f"Ошибка парсинга JSON: {e}", file=sys.stderr)
        sys.exit(1)

    if not feedbacks_data:
        print("Не удалось распарсить feedbacks из файла", file=sys.stderr)
        sys.exit(1)

    feedback_ids = None
    if args.feedback_ids:
        try:
            feedback_ids = [int(x.strip()) for x in args.feedback_ids.split(",") if x.strip()]
        except ValueError:
            print(
                "Ошибка: некорректный формат --feedback-ids. Используйте: 1,2,3",
                file=sys.stderr,
            )
            sys.exit(1)

    print(f"Найдено feedbacks для импорта: {len(feedbacks_data)}")
    if feedback_ids:
        print(f"Фильтр по ID: {feedback_ids}")

    if args.dry_run:
        print("\n[DRY RUN] Данные для импорта:")
        for fb in feedbacks_data:
            if feedback_ids and fb["feedback_id"] not in feedback_ids:
                continue
            print(f"\n=== feedback_id: {fb['feedback_id']} ===")
            chunks = fb.get("chunks", [])
            for i, chunk in enumerate(chunks, 1):
                print(f"  Чанк {i}: {chunk.get('text', '')[:80]}...")
                print(
                    f"    chunk_type: {chunk.get('chunk_type')}, "
                    f"sentiment: {chunk.get('sentiment', 0.0)}, "
                    f"topics: {chunk.get('topics', [])}"
                )
        return

    session_maker = await create_session_maker(args.db_host)

    if args.stage == "stage1":
        stats = await import_stage1(
            feedbacks_data,
            feedback_ids,
            session_maker,
            args.generate_embeddings,
        )
    else:
        stats = await import_stage2(
            feedbacks_data,
            feedback_ids,
            session_maker,
        )

    print("\nИтого:")
    print(f"  feedbacks обработано: {stats['feedbacks_processed']}")
    if "chunks_created" in stats:
        print(f"  чанков создано: {stats['chunks_created']}")
        print(f"  чанков удалено: {stats['chunks_deleted']}")
    print(f"  answers обновлено: {stats['answers_updated']}")
    if "summaries_updated" in stats:
        print(f"  сводок обновлено: {stats['summaries_updated']}")


if __name__ == "__main__":
    asyncio.run(main())
