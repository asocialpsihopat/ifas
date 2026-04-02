"""
Утилита для генерации промптов для LLM из базы данных.

Использует централизованную логику из ChunkingService:
- Строит промпты через build_batch_prompt()
- Проверяет существующие чанки перед генерацией
- Обновляет processing_stage

Использование:
    python -m tools.prompts.generate_chunk_prompt --ids 1,2,3
    python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 --stage stage2
    python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 --force

Вывод в JSONL формате (stdout).
"""

import argparse
import asyncio
import json
import re
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk, Feedback
from app.services.chunking import ChunkingService
from tools.config import get_question_mapping
from tools.repositories import ToolFeedbackAnswerRepository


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


async def fetch_feedbacks_by_ids(
    feedback_ids: list[int],
    session_maker: async_sessionmaker,
) -> list[dict]:
    """
    Получает feedbacks по ID вместе с ответами.

    Returns:
        Список словарей с данными отзывов для ChunkingService.
    """
    async with session_maker() as session:
        stmt = select(Feedback).where(Feedback.id.in_(feedback_ids)).order_by(Feedback.id)
        result = await session.execute(stmt)
        feedbacks = list(result.scalars().all())

        if not feedbacks:
            return []

        answers_repo = ToolFeedbackAnswerRepository(session)

        results = []
        for fb in feedbacks:
            answers_data = await answers_repo.get_all_texts_for_feedback(fb.id)
            results.append(
                {
                    "feedback": fb,
                    "feedback_id": fb.id,
                    "source_feedback_id": fb.source_id,
                    "year": fb.year,
                    "age": fb.age,
                    "occupation": fb.occupation,
                    "answers": answers_data,
                }
            )

        return results


async def check_existing_chunks(
    feedback_ids: list[int],
    session_maker: async_sessionmaker,
) -> dict[int, int]:
    """
    Проверяет наличие существующих чанков для указанных отзывов.

    Returns:
        Словарь {feedback_id: chunk_count}.
    """
    async with session_maker() as session:
        stmt = select(Chunk.feedback_id).where(Chunk.feedback_id.in_(feedback_ids))
        result = await session.execute(stmt)
        existing_ids = [row[0] for row in result.fetchall()]

        counts = {}
        for fb_id in feedback_ids:
            counts[fb_id] = 1 if fb_id in existing_ids else 0

        return counts


async def update_processing_stage(
    feedback_ids: list[int],
    stage: str,
    session_maker: async_sessionmaker,
) -> None:
    """
    Обновляет processing_stage для указанных отзывов.
    """
    async with session_maker() as session:
        stmt = select(Feedback).where(Feedback.id.in_(feedback_ids))
        result = await session.execute(stmt)
        feedbacks = list(result.scalars().all())

        for fb in feedbacks:
            fb.processing_stage = stage

        await session.commit()


def format_prompt_output(llm_prompt, questions_map: dict) -> dict:
    """
    Форматирует LlmPrompt в данные для вывода.

    Args:
        llm_prompt: Объект LlmPrompt от ChunkingService.
        questions_map: Маппинг типов вопросов.

    Returns:
        Словарь с данными для JSONL вывода.
    """
    if not llm_prompt.messages:
        return {}

    user_content = llm_prompt.messages[0]["content"]

    return {
        "system_prompt": "",
        "user_prompt": user_content,
        "function_schema": (
            json.dumps(llm_prompt.tool_schema, ensure_ascii=False, indent=2)
            if llm_prompt.tool_schema
            else ""
        ),
    }


async def generate_prompts(
    feedback_ids: list[int],
    stage: str,
    force: bool,
    db_host: str | None,
) -> tuple[list[dict], list[dict], list[int]]:
    """
    Генерирует промпты для указанных отзывов.

    Returns:
        Кортеж (feedbacks_data, prompts_data, processed_ids).
        - feedbacks_data: Данные отзывов для вывода
        - prompts_data: Промпты для JSONL
        - processed_ids: ID успешно обработанных отзывов
    """
    session_maker = await create_session_maker(db_host)

    existing_counts = await check_existing_chunks(feedback_ids, session_maker)

    has_existing = [fb_id for fb_id, count in existing_counts.items() if count > 0]

    if has_existing and not force:
        print(
            f"Ошибка: следующие отзывы уже имеют чанки: {has_existing}",
            file=sys.stderr,
        )
        print("Используйте --force для принудительной генерации.", file=sys.stderr)
        return [], [], []

    feedbacks_data = await fetch_feedbacks_by_ids(feedback_ids, session_maker)

    if not feedbacks_data:
        return [], [], []

    chunking_service = ChunkingService()

    feedback_dicts = []
    for fb_data in feedbacks_data:
        feedback_dict = {
            "feedback_id": fb_data["feedback_id"],
            "year": fb_data["year"],
            "answers": fb_data["answers"],
        }
        if stage == "stage2":
            existing_chunks = await get_answers_basics(fb_data["feedback_id"], session_maker)
            if existing_chunks:
                feedback_dict["answers_basics"] = existing_chunks
        feedback_dicts.append(feedback_dict)

    llm_prompt = chunking_service.build_batch_prompt(feedback_dicts, stage)

    prompt_output = format_prompt_output(llm_prompt, get_question_mapping())

    questions_map = get_question_mapping()
    prompts_data = []
    processed_ids = []

    for fb_data in feedbacks_data:
        prompts_data.append(
            {
                "feedback_id": fb_data["feedback_id"],
                "source_feedback_id": fb_data["source_feedback_id"],
                "year": fb_data["year"],
                "age": fb_data["age"] or "не указан",
                "occupation": fb_data["occupation"] or "не указана",
                "answers": fb_data["answers"],
                "question_texts": questions_map,
                **prompt_output,
            }
        )
        processed_ids.append(fb_data["feedback_id"])

    if processed_ids:
        await update_processing_stage(processed_ids, stage, session_maker)

    return feedbacks_data, prompts_data, processed_ids


async def get_answers_basics(feedback_id: int, session_maker: async_sessionmaker) -> dict:
    """
    Получает answers_basics из существующих чанков для stage2.
    """
    async with session_maker() as session:
        from app.db.models import FeedbackAnswer

        stmt = select(FeedbackAnswer).where(FeedbackAnswer.feedback_id == feedback_id)
        result = await session.execute(stmt)
        answers = list(result.scalars().all())

        if not answers:
            return {}

        answers_basics = {}
        for answer in answers:
            answers_basics[answer.question_type] = {
                "sentiment": answer.sentiment,
                "is_detailed": answer.is_coherent,
            }

        return answers_basics


async def main():
    parser = argparse.ArgumentParser(
        description="Генерирует промпты для LLM из базы данных",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Генерация промптов для stage1
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3

  # Генерация для stage2 (детальный анализ)
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 --stage stage2

  # Принудительная генерация (перезапись существующих)
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 --force

  # Сохранение в файл
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 -o prompts.jsonl

  # Режим для ручного копирования
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 --raw

Важно:
  - Система использует двухэтапную обработку
  - stage1: базовый чанкинг (chunk_type, text, sentiment, topics)
  - stage2: детальный анализ (headline, detailed_topics, feedback_summary)
  - processing_stage обновляется после генерации промпта
        """,
    )
    parser.add_argument(
        "--ids",
        type=str,
        required=True,
        help="Список ID через запятую (например: 1,5,10)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Путь для сохранения JSONL файла",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Режим для ручного копирования в браузер",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (для запуска с хост-машины использовать localhost)",
    )
    parser.add_argument(
        "--stage",
        type=str,
        default="stage1",
        choices=["stage1", "stage2"],
        help="Этап обработки: stage1 (базовый чанкинг) или stage2 (детальный анализ)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Игнорировать ошибку о существующих чанках",
    )

    args = parser.parse_args()

    try:
        feedback_ids = [int(x.strip()) for x in args.ids.split(",") if x.strip()]
    except ValueError:
        print("Ошибка: некорректный формат --ids. Используйте: 1,5,10", file=sys.stderr)
        sys.exit(1)

    if not feedback_ids:
        print("Ошибка: укажите хотя бы один ID", file=sys.stderr)
        sys.exit(1)

    _, prompts_data, processed_ids = await generate_prompts(
        feedback_ids,
        args.stage,
        args.force,
        args.db_host,
    )

    if not prompts_data:
        sys.exit(1)

    print(f"Найдено отзывов: {len(prompts_data)}")
    print(f"Сгенерировано промптов: {len(prompts_data)}")

    if args.raw:
        output_parts = []
        output_parts.append("=" * 60)
        output_parts.append(f"STAGE: {args.stage.upper()}")
        output_parts.append("=" * 60)

        if prompts_data:
            data = prompts_data[0]
            output_parts.append("")
            output_parts.append("SYSTEM PROMPT:")
            output_parts.append("=" * 60)
            output_parts.append(data.get("system_prompt", ""))
            output_parts.append("")
            output_parts.append("FUNCTION SCHEMA:")
            output_parts.append("=" * 60)
            output_parts.append(data.get("function_schema", ""))
            output_parts.append("")
            output_parts.append("=" * 60)
            output_parts.append("ДАННЫЕ ДЛЯ АНАЛИЗА:")
            output_parts.append("=" * 60)

            for item in prompts_data:
                output_parts.append("")
                output_parts.append("-" * 40)
                output_parts.append(f"FEEDBACK ID: {item['feedback_id']}")
                output_parts.append(
                    f"Год: {item['year']}, Возраст: {item['age']}, Сфера: {item['occupation']}"
                )
                output_parts.append("-" * 40)
                output_parts.append("")
                output_parts.append(item["user_prompt"])
                output_parts.append("")

        result = "\n".join(output_parts)
    else:
        result = "\n".join(json.dumps(d, ensure_ascii=False) for d in prompts_data)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result)
        print(f"Сохранено в файл: {args.output}")
    else:
        print(result)

    print(f"\nОбработаны IDs: {processed_ids}")
    print(f"processing_stage обновлён на: {args.stage}")


if __name__ == "__main__":
    asyncio.run(main())
