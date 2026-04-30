"""
Импорт результатов LLM-анализа в базу данных.

Использует централизованный парсер из response_parser.py с Pydantic валидацией.

Использование:
    python -m tools.import.import_chunks response.json --stage stage1
    python -m tools.import.import_chunks response.json --stage stage2 --dry-run
    python -m tools.import.import_chunks response.json --feedback-ids 1,2,3
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.db.models import Feedback
from app.db.repositories import ChunkRepository, FeedbackAnswerRepository, FeedbackRepository
from app.llm.base import FeedbackResult
from app.llm.deepseek.response_parser import parse_feedbacks_results_v2
from app.services.chunking import EmbeddingService
from tools.common import create_tool_session_maker

logger = get_logger(__name__)

STAGES = ("stage1", "stage2")


def parse_args() -> argparse.Namespace:
    """Парсит аргументы командной строки."""
    parser = argparse.ArgumentParser(
        description="Импортирует результаты LLM-анализа в базу данных",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  # Импорт результатов stage1
  python -m tools.import.import_chunks response.json --stage stage1

  # Импорт результатов stage2
  python -m tools.import.import_chunks response.json --stage stage2

  # Dry-run
  python -m tools.import.import_chunks response.json --dry-run

  # С фильтром по ID
  python -m tools.import.import_chunks response.json --feedback-ids 1,2,3

  # С генерацией эмбеддингов
  python -m tools.import.import_chunks response.json --generate-embeddings
        """,
    )
    parser.add_argument(
        "json_file",
        type=str,
        help="Путь к JSON файлу с результатами LLM",
    )
    parser.add_argument(
        "--stage",
        type=str,
        choices=STAGES,
        default="stage1",
        help="Этап обработки (по умолчанию: stage1)",
    )
    parser.add_argument(
        "--feedback-ids",
        type=str,
        default=None,
        help="Фильтр по ID через запятую (например: 1,2,3)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Показать без записи в БД",
    )
    parser.add_argument(
        "--generate-embeddings",
        action="store_true",
        default=False,
        help="Генерировать эмбеддинги для новых чанков",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )
    return parser.parse_args()


def load_llm_response(file_path: Path) -> dict[str, Any]:
    """
    Загружает JSON файл с ответом LLM.

    Args:
        file_path: Путь к файлу.

    Returns:
        dict: Распарсенный JSON.

    Raises:
        FileNotFoundError: Если файл не найден.
        json.JSONDecodeError: Если JSON невалиден.
    """
    with open(file_path, encoding="utf-8") as f:
        return json.load(f)


async def fetch_feedbacks_input(
    session_maker,
    feedback_ids: list[int] | None = None,
) -> list[FeedbackInput]:
    """
    Получает FeedbackInput для указанных feedbacks.

    Args:
        session_maker: Фабрика сессий.
        feedback_ids: Список ID для загрузки (None = все).

    Returns:
        list[FeedbackInput]: Список FeedbackInput.
    """
    async with session_maker() as session:
        query = select(Feedback).order_by(Feedback.id)
        if feedback_ids:
            query = query.where(Feedback.id.in_(feedback_ids))

        result = await session.execute(query)
        feedbacks = list(result.scalars().all())

        feedback_answer_repo = FeedbackAnswerRepository(session)
        feedback_inputs = []

        for fb in feedbacks:
            answers_data = await feedback_answer_repo.get_all_texts_for_feedback(fb.id)

            from app.db.dto import AnswerTexts

            feedback_inputs.append(
                FeedbackInput(
                    feedback_id=fb.id,
                    year=fb.year,
                    age=fb.age,
                    occupation=fb.occupation,
                    answers=AnswerTexts(**answers_data),
                )
            )

        return feedback_inputs


async def import_results(
    json_file: Path,
    stage: str,
    feedback_ids_filter: list[int] | None,
    dry_run: bool,
    generate_embeddings: bool,
    db_host: str | None,
) -> dict[str, Any]:
    """
    Импортирует результаты LLM в базу данных.

    Args:
        json_file: Путь к JSON файлу.
        stage: Этап обработки.
        feedback_ids_filter: Фильтр по ID.
        dry_run: Режим dry-run.
        generate_embeddings: Генерировать эмбеддинги.
        db_host: Хост БД.

    Returns:
        dict: Статистика импорта.
    """
    session_maker = create_tool_session_maker(db_host)

    print(f"Загрузка файла: {json_file}")
    data = load_llm_response(json_file)

    feedbacks_from_json = data.get("feedbacks", [])
    if not feedbacks_from_json:
        print("Ошибка: в файле нет ключа 'feedbacks'")
        return {"chunks_created": 0, "feedbacks_updated": 0, "errors": 1}

    feedback_ids_from_json = [fb.get("feedback_id") for fb in feedbacks_from_json]
    print(f"Найдено feedbacks в файле: {len(feedbacks_from_json)}")

    feedback_ids = feedback_ids_filter or feedback_ids_from_json
    print("Загрузка feedbacks из БД...")
    feedbacks_input = await fetch_feedbacks_input(session_maker, feedback_ids)
    print(f"Загружено feedbacks: {len(feedbacks_input)}")

    print("Парсинг и валидация...")
    success_results, failed_ids = parse_feedbacks_results_v2(
        parsed_result=data,
        feedbacks_input=feedbacks_input,
        stage=stage,
    )
    print(f"Распарсено результатов: {len(success_results)}, failed: {len(failed_ids)}")

    if not success_results:
        print("Предупреждение: не удалось распарсить результаты")
        return {"chunks_created": 0, "feedbacks_updated": 0, "errors": 1}

    results = success_results

    stats = {
        "chunks_created": 0,
        "chunks_skipped": 0,
        "feedbacks_updated": 0,
        "errors": 0,
    }

    async with session_maker() as session:
        chunk_repo = ChunkRepository(session)
        feedback_answer_repo = FeedbackAnswerRepository(session)
        feedback_repo = FeedbackRepository(session)
        embedding_service = EmbeddingService()

        for result in results:
            fb_id = result.feedback_id
            feedback = await feedback_repo.get_by_id(fb_id)

            if not feedback:
                logger.warning("feedback_not_found", feedback_id=fb_id)
                stats["errors"] += 1
                continue

            print(f"\n[{fb_id}] Обработка...")

            if stage == "stage1":
                chunks_created = await _import_stage1(
                    session=session,
                    result=result,
                    chunk_repo=chunk_repo,
                    feedback_answer_repo=feedback_answer_repo,
                    embedding_service=embedding_service,
                    generate_embeddings=generate_embeddings and not dry_run,
                    dry_run=dry_run,
                )
                stats["chunks_created"] += chunks_created

                if not dry_run:
                    feedback.processing_stage = "stage1"
                    await session.commit()

            else:
                await _import_stage2(
                    session=session,
                    result=result,
                    feedback_answer_repo=feedback_answer_repo,
                    feedback_repo=feedback_repo,
                    dry_run=dry_run,
                )

                if not dry_run:
                    feedback.processing_stage = "completed"
                    feedback.is_processed = True
                    await session.commit()

            stats["feedbacks_updated"] += 1

    return stats


async def _import_stage1(
    session,
    result: FeedbackResult,
    chunk_repo: ChunkRepository,
    feedback_answer_repo: FeedbackAnswerRepository,
    embedding_service: EmbeddingService,
    generate_embeddings: bool,
    dry_run: bool,
) -> int:
    """Импортирует результаты stage1."""
    fb_id = result.feedback_id

    await feedback_answer_repo.delete_by_feedback_id(fb_id)

    if result.answers_basics:
        for question_type, detail in result.answers_basics.items():
            await feedback_answer_repo.create(
                feedback_id=fb_id,
                question_type=question_type,
                answer_text="",
                sentiment=detail.get("sentiment", 0),
                is_detailed=detail.get("is_detailed", False),
            )

    chunks_created = 0
    chunks_data = []

    for chunk_result in result.chunks:
        chunk_data = {
            "feedback_id": fb_id,
            "text": chunk_result.text,
            "chunk_type": chunk_result.chunk_type,
            "sentiment": chunk_result.sentiment,
            "topics": chunk_result.topics,
            "embedding": None,
        }
        chunks_data.append(chunk_data)

    if generate_embeddings and chunks_data:
        print(f"  [{fb_id}] Генерация эмбеддингов для {len(chunks_data)} чанков...")
        texts = [c["text"] for c in chunks_data]
        chunks_meta = [
            {"text": c["text"], "chunk_type": c["chunk_type"], "topics": c["topics"]}
            for c in chunks_data
        ]
        embeddings = await embedding_service.embed_texts(chunks_meta)

        if embeddings:
            for chunk_data, embedding in zip(chunks_data, embeddings, strict=True):
                chunk_data["embedding"] = embedding
        else:
            print(f"  [{fb_id}] Предупреждение: не удалось сгенерировать эмбеддинги")

    if dry_run:
        print(f"  [{fb_id}] [DRY RUN] Создать чанков: {len(chunks_data)}")
    else:
        created = await chunk_repo.create_batch(chunks_data)
        chunks_created = len(created)
        print(f"  [{fb_id}] Создано чанков: {chunks_created}")

    return chunks_created


async def _import_stage2(
    session,
    result: FeedbackResult,
    feedback_answer_repo: FeedbackAnswerRepository,
    feedback_repo: FeedbackRepository,
    dry_run: bool,
) -> None:
    """Импортирует результаты stage2."""
    fb_id = result.feedback_id

    if result.answers_details:
        for question_type, detail in result.answers_details.items():
            if dry_run:
                print(
                    f"  [{fb_id}] [DRY RUN] Обновить ответ {question_type}: headline={detail.headline}"
                )
            else:
                await feedback_answer_repo.update_by_feedback_and_type(
                    feedback_id=fb_id,
                    question_type=question_type,
                    headline=detail.headline,
                    sentiment=detail.sentiment,
                    is_detailed=detail.is_detailed,
                    detailed_topics=detail.detailed_topics,
                )

    summary = result.feedback_summary
    if summary:
        if dry_run:
            print(f"  [{fb_id}] [DRY RUN] Обновить summary: headline={summary.headline}")
        else:
            feedback = await feedback_repo.get_by_id(fb_id)
            if feedback:
                feedback.headline = summary.headline
                feedback.overall_sentiment = summary.overall_sentiment
                feedback.is_detailed = summary.is_detailed
                feedback.main_topics = summary.main_topics
                feedback.writing_style = summary.writing_style
                feedback.detailed_topics_overall = summary.detailed_topics_overall


async def main() -> None:
    """Главная функция."""
    args = parse_args()

    json_file = Path(args.json_file)
    if not json_file.exists():
        print(f"Ошибка: файл не найден: {json_file}", file=sys.stderr)
        sys.exit(1)

    feedback_ids = None
    if args.feedback_ids:
        try:
            feedback_ids = [int(x.strip()) for x in args.feedback_ids.split(",")]
        except ValueError as e:
            print(f"Ошибка парсинга IDs: {e}", file=sys.stderr)
            sys.exit(1)

    print("=== Импорт результатов LLM ===")
    print(f"Stage: {args.stage}")
    print(f"Dry-run: {args.dry_run}")
    print(f"Генерация эмбеддингов: {args.generate_embeddings}")
    print()

    stats = await import_results(
        json_file=json_file,
        stage=args.stage,
        feedback_ids_filter=feedback_ids,
        dry_run=args.dry_run,
        generate_embeddings=args.generate_embeddings,
        db_host=args.db_host,
    )

    print()
    print("=== Результат ===")
    if args.dry_run:
        print("[DRY RUN] Изменения не применены")
    print(f"Feedbacks обновлено: {stats['feedbacks_updated']}")
    print(f"Чанков создано: {stats['chunks_created']}")
    if stats["errors"] > 0:
        print(f"Ошибок: {stats['errors']}")


if __name__ == "__main__":
    asyncio.run(main())
