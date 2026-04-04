"""
Утилита для генерации промптов для LLM из базы данных.

Режимы работы:
  1. Auto-batch (по умолчанию): автоматически находит все отзывы без чанков,
     разбивает на батчи по токенам, сохраняет каждый батч в отдельный файл.
  2. Manual (--ids, --first-id/--last-id): ручной выбор конкретных отзывов,
     один файл на выходе.

Использует централизованную логику из основной кодовой базы:
- ChunkingService.build_batch_prompt() — построение промптов
- count_feedback_tokens() — подсчёт токенов
- create_token_batches() — динамический батчинг

Использование:
    # Auto-batch (по умолчанию)
    python -m tools.prompts.generate_chunk_prompt
    python -m tools.prompts.generate_chunk_prompt --stage stage2
    python -m tools.prompts.generate_chunk_prompt --limit 50
    python -m tools.prompts.generate_chunk_prompt --force

    # Manual режим
    python -m tools.prompts.generate_chunk_prompt --ids 1,2,3
    python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10
"""

import argparse
import asyncio
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk, Feedback
from app.llm.token_counter import count_feedback_tokens
from app.services.batch_batcher import create_token_batches
from app.services.chunking import ChunkingService
from tools.config import get_question_mapping
from tools.repositories import ToolFeedbackAnswerRepository


@dataclass
class VerificationResult:
    """Результат верификации согласованности processing_stage и чанков."""

    ok_ids: list[int]
    mismatch_ids: list[int]
    details: dict[int, str]


def create_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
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


async def fetch_unprocessed_feedbacks(
    session_maker: async_sessionmaker[AsyncSession],
    stage: str = "stage1",
    limit: int | None = None,
) -> list[dict]:
    """
    Получает все отзывы, которые ещё не имеют чанков.

    Критерии: processing_stage IS NULL или processing_stage = 'stage1'
    (только для stage1; для stage2 — processing_stage = 'stage1' или 'stage2')

    Args:
        session_maker: Фабрика сессий БД.
        stage: Этап обработки.
        limit: Максимальное количество отзывов.

    Returns:
        Список словарей с данными отзывов.
    """
    async with session_maker() as session:
        if stage == "stage2":
            criteria = or_(
                Feedback.processing_stage == "stage1",
                Feedback.processing_stage == "stage2",
            )
        else:
            criteria = or_(
                Feedback.processing_stage.is_(None),
                Feedback.processing_stage == "stage1",
            )

        stmt = select(Feedback).where(criteria).order_by(Feedback.id)

        if limit:
            stmt = stmt.limit(limit)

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
                    "answers": answers_data,
                }
            )

        return results


async def fetch_feedbacks_by_ids(
    feedback_ids: list[int],
    session_maker: async_sessionmaker[AsyncSession],
) -> list[dict]:
    """
    Получает feedbacks по ID вместе с ответами.

    Args:
        feedback_ids: Список ID отзывов.
        session_maker: Фабрика сессий БД.

    Returns:
        Список словарей с данными отзывов.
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
                    "answers": answers_data,
                }
            )

        return results


async def verify_chunks_consistency(
    feedback_ids: list[int],
    session_maker: async_sessionmaker[AsyncSession],
) -> VerificationResult:
    """
    Проверяет согласованность processing_stage и фактического наличия чанков.

    Ожидаемое состояние для отзывов в батче:
    - processing_stage IN (NULL, 'stage1') → чанков быть НЕ должно
    - Если чанки уже есть → несоответствие (ERROR)

    Args:
        feedback_ids: ID отзывов для проверки.
        session_maker: Фабрика сессий БД.

    Returns:
        VerificationResult с результатами проверки.
    """
    async with session_maker() as session:
        stmt = select(Chunk.feedback_id).where(Chunk.feedback_id.in_(feedback_ids))
        result = await session.execute(stmt)
        ids_with_chunks = {row[0] for row in result.fetchall()}

        ok_ids = []
        mismatch_ids = []
        details = {}

        for fb_id in feedback_ids:
            if fb_id in ids_with_chunks:
                mismatch_ids.append(fb_id)
                details[fb_id] = (
                    "processing_stage указывает на отсутствие чанков, но чанки уже есть в БД"
                )
            else:
                ok_ids.append(fb_id)

        return VerificationResult(
            ok_ids=ok_ids,
            mismatch_ids=mismatch_ids,
            details=details,
        )


async def update_processing_stage(
    feedback_ids: list[int],
    stage: str,
    session_maker: async_sessionmaker[AsyncSession],
) -> int:
    """
    Обновляет processing_stage для указанных отзывов.

    Args:
        feedback_ids: ID отзывов.
        stage: Новый этап обработки.
        session_maker: Фабрика сессий БД.

    Returns:
        Количество обновлённых записей.
    """
    async with session_maker() as session:
        stmt = select(Feedback).where(Feedback.id.in_(feedback_ids))
        result = await session.execute(stmt)
        feedbacks = list(result.scalars().all())

        for fb in feedbacks:
            fb.processing_stage = stage

        await session.commit()
        return len(feedbacks)


async def get_answers_basics(
    feedback_id: int,
    session_maker: async_sessionmaker[AsyncSession],
) -> dict:
    """
    Получает answers_basics из существующих ответов для stage2.

    Args:
        feedback_id: ID отзыва.
        session_maker: Фабрика сессий БД.

    Returns:
        Словарь {question_type: {sentiment, is_detailed}}.
    """
    from app.db.models import FeedbackAnswer

    async with session_maker() as session:
        stmt = select(FeedbackAnswer).where(FeedbackAnswer.feedback_id == feedback_id)
        result = await session.execute(stmt)
        answers = list(result.scalars().all())

        if not answers:
            return {}

        return {
            answer.question_type: {
                "sentiment": answer.sentiment,
                "is_detailed": answer.is_coherent,
            }
            for answer in answers
        }


def build_feedback_dict_for_prompt(fb_data: dict, stage: str, answers_basics: dict | None) -> dict:
    """
    Строит словарь отзыва для передачи в ChunkingService.build_batch_prompt().

    Формат идентичен тому, что используется в production (app/workers/tasks.py).

    Args:
        fb_data: Данные отзыва из БД.
        stage: Этап обработки.
        answers_basics: Базовые метаданные ответов (для stage2).

    Returns:
        Словарь для ChunkingService.
    """
    result = {
        "feedback_id": fb_data["feedback_id"],
        "year": fb_data["year"],
        "answers": fb_data["answers"],
    }
    if answers_basics:
        result["answers_basics"] = answers_basics
    return result


def build_output_record(
    fb_data: dict,
    prompt_output: dict,
    questions_map: dict,
) -> dict:
    """
    Строит запись для вывода в JSONL файл.

    Включает метаданные отзыва и данные промпта.

    Args:
        fb_data: Данные отзыва из БД.
        prompt_output: Отформатированные данные промпта.
        questions_map: Маппинг типов вопросов.

    Returns:
        Словарь для JSONL вывода.
    """
    return {
        "feedback_id": fb_data["feedback_id"],
        "source_feedback_id": fb_data["source_feedback_id"],
        "year": fb_data["year"],
        "answers": fb_data["answers"],
        "question_texts": questions_map,
        **prompt_output,
    }


def format_prompt_output(llm_prompt) -> dict:
    """
    Форматирует LlmPrompt в данные для вывода.

    Args:
        llm_prompt: Объект LlmPrompt от ChunkingService.

    Returns:
        Словарь с данными промпта.
    """
    if not llm_prompt.messages:
        return {}

    system_prompt = ""
    user_content = ""
    for msg in llm_prompt.messages:
        if msg.get("role") == "system":
            system_prompt = msg["content"]
        elif msg.get("role") == "user":
            user_content = msg["content"]

    return {
        "system_prompt": system_prompt,
        "user_prompt": user_content,
        "function_schema": (
            json.dumps(llm_prompt.tool_schema, ensure_ascii=False, indent=2)
            if llm_prompt.tool_schema
            else ""
        ),
    }


async def generate_auto_batches(
    session_maker: async_sessionmaker[AsyncSession],
    stage: str,
    force: bool,
    limit: int | None,
    output_dir: Path,
) -> list[str]:
    """
    Генерирует промпты в режиме auto-batch.

    Автоматически находит все отзывы без чанков, проверяет согласованность,
    разбивает на батчи по токенам, сохраняет каждый батч в отдельный файл.

    Args:
        session_maker: Фабрика сессий БД.
        stage: Этап обработки.
        force: Игнорировать ошибки верификации.
        limit: Максимальное количество отзывов.
        output_dir: Директория для сохранения файлов.

    Returns:
        Список имён созданных файлов.

    Raises:
        SystemExit: При ошибках верификации (без --force).
    """
    feedbacks_data = await fetch_unprocessed_feedbacks(session_maker, stage, limit)

    if not feedbacks_data:
        print("Отзывы для обработки не найдены")
        return []

    feedback_ids = [fb["feedback_id"] for fb in feedbacks_data]
    print(f"Найдено отзывов для обработки: {len(feedback_ids)}")

    verification = await verify_chunks_consistency(feedback_ids, session_maker)

    if verification.mismatch_ids:
        print(
            "Ошибка: следующие отзывы имеют несоответствие processing_stage и чанков:",
            file=sys.stderr,
        )
        for fb_id in verification.mismatch_ids:
            print(f"  ID {fb_id}: {verification.details[fb_id]}", file=sys.stderr)

        if not force:
            print("Используйте --force для принудительной генерации.", file=sys.stderr)
            sys.exit(1)

        print("Продолжаем с --force...", file=sys.stderr)

    ok_ids = verification.ok_ids
    if not ok_ids:
        print("Нет отзывов для генерации после верификации", file=sys.stderr)
        return []

    tokens_map = {}
    for fb_data in feedbacks_data:
        if fb_data["feedback_id"] in ok_ids:
            tokens_map[fb_data["feedback_id"]] = count_feedback_tokens(fb_data["answers"])

    batches = create_token_batches(list(tokens_map.items()), stage)
    print(f"Сформировано батчей: {len(batches)}")

    output_dir.mkdir(parents=True, exist_ok=True)

    updated_count = await update_processing_stage(ok_ids, stage, session_maker)
    print(f"processing_stage обновлён для {updated_count} отзывов")

    created_files = []
    questions_map = get_question_mapping()
    chunking_service = ChunkingService()

    for batch_idx, batch_feedback_ids in enumerate(batches, 1):
        batch_feedbacks = [fb for fb in feedbacks_data if fb["feedback_id"] in batch_feedback_ids]

        feedback_dicts = []
        for fb_data in batch_feedbacks:
            answers_basics = None
            if stage == "stage2":
                answers_basics = await get_answers_basics(fb_data["feedback_id"], session_maker)
            feedback_dicts.append(build_feedback_dict_for_prompt(fb_data, stage, answers_basics))

        llm_prompt = chunking_service.build_batch_prompt(feedback_dicts, stage)
        prompt_output = format_prompt_output(llm_prompt)

        records = []
        for fb_data in batch_feedbacks:
            records.append(build_output_record(fb_data, prompt_output, questions_map))

        filename = f"prompts_batch_{batch_idx:03d}.jsonl"
        filepath = output_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

        created_files.append(filename)
        print(f"  {filename}: {len(records)} отзывов")

    return created_files


async def generate_manual_prompts(
    feedback_ids: list[int],
    stage: str,
    force: bool,
    db_host: str | None,
) -> tuple[list[dict], list[int]]:
    """
    Генерирует промпты в ручном режиме (по конкретным ID).

    Args:
        feedback_ids: Список ID отзывов.
        stage: Этап обработки.
        force: Игнорировать ошибки верификации.
        db_host: Хост БД.

    Returns:
        Кортеж (prompts_data, processed_ids).
    """
    session_maker = create_session_maker(db_host)

    verification = await verify_chunks_consistency(feedback_ids, session_maker)

    if verification.mismatch_ids and not force:
        print(
            f"Ошибка: следующие отзывы уже имеют чанки: {verification.mismatch_ids}",
            file=sys.stderr,
        )
        print("Используйте --force для принудительной генерации.", file=sys.stderr)
        return [], []

    feedbacks_data = await fetch_feedbacks_by_ids(feedback_ids, session_maker)

    if not feedbacks_data:
        return [], []

    chunking_service = ChunkingService()
    questions_map = get_question_mapping()

    feedback_dicts = []
    for fb_data in feedbacks_data:
        answers_basics = None
        if stage == "stage2":
            answers_basics = await get_answers_basics(fb_data["feedback_id"], session_maker)
        feedback_dicts.append(build_feedback_dict_for_prompt(fb_data, stage, answers_basics))

    llm_prompt = chunking_service.build_batch_prompt(feedback_dicts, stage)
    prompt_output = format_prompt_output(llm_prompt)

    prompts_data = []
    processed_ids = []
    for fb_data in feedbacks_data:
        prompts_data.append(build_output_record(fb_data, prompt_output, questions_map))
        processed_ids.append(fb_data["feedback_id"])

    if processed_ids:
        await update_processing_stage(processed_ids, stage, session_maker)

    return prompts_data, processed_ids


def format_raw_output(prompts_data: list[dict], stage: str) -> str:
    """Форматирует промпты в текстовый вид для ручного копирования."""
    output_parts = []
    output_parts.append("=" * 60)
    output_parts.append(f"STAGE: {stage.upper()}")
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
            output_parts.append("-" * 40)
            output_parts.append("")
            output_parts.append(item["user_prompt"])
            output_parts.append("")

    return "\n".join(output_parts)


def _parse_manual_ids(args) -> list[int] | None:
    """Парсит ID из аргументов ручного режима. Возвращает None если не manual."""
    if args.ids:
        try:
            return [int(x.strip()) for x in args.ids.split(",") if x.strip()]
        except ValueError:
            print("Ошибка: некорректный формат --ids. Используйте: 1,5,10", file=sys.stderr)
            sys.exit(1)
    if args.first_id is not None:
        last_id = args.last_id if args.last_id is not None else args.first_id + 9
        return list(range(args.first_id, last_id + 1))
    return None


def _run_manual_mode(args) -> None:
    """Запускает генерацию в ручном режиме."""
    feedback_ids = _parse_manual_ids(args)
    if not feedback_ids:
        print("Ошибка: укажите хотя бы один ID", file=sys.stderr)
        sys.exit(1)

    prompts_data, processed_ids = asyncio.run(
        generate_manual_prompts(feedback_ids, args.stage, args.force, args.db_host)
    )

    if not prompts_data:
        sys.exit(1)

    print(f"Найдено отзывов: {len(prompts_data)}")

    result = (
        format_raw_output(prompts_data, args.stage)
        if args.raw
        else "\n".join(json.dumps(d, ensure_ascii=False) for d in prompts_data)
    )

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result)
        print(f"Сохранено в файл: {args.output}")
    else:
        print(result)

    print(f"\nОбработаны IDs: {processed_ids}")
    print(f"processing_stage обновлён на: {args.stage}")


def _run_auto_mode(args) -> None:
    """Запускает генерацию в режиме auto-batch."""
    session_maker = create_session_maker(args.db_host)
    output_dir = Path(args.output_dir) if args.output_dir else Path()

    created_files = asyncio.run(
        generate_auto_batches(session_maker, args.stage, args.force, args.limit, output_dir)
    )

    if created_files:
        print(f"\nСоздано файлов: {len(created_files)}")
        for filename in created_files:
            print(f"  {filename}")
    else:
        print("Файлы не созданы")


async def main():
    parser = argparse.ArgumentParser(
        description="Генерирует промпты для LLM из базы данных",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Auto-batch режим (по умолчанию)
  python -m tools.prompts.generate_chunk_prompt
  python -m tools.prompts.generate_chunk_prompt --stage stage2
  python -m tools.prompts.generate_chunk_prompt --limit 50
  python -m tools.prompts.generate_chunk_prompt --output-dir ./prompts

  # Manual режим (ручной выбор)
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10

  # Общие опции
  python -m tools.prompts.generate_chunk_prompt --force
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 --raw
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3 -o prompts.jsonl
        """,
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--ids",
        type=str,
        default=None,
        help="Список ID через запятую (например: 1,5,10) — manual режим",
    )
    group.add_argument(
        "--first-id",
        type=int,
        default=None,
        help="Первый ID feedback для диапазона — manual режим",
    )

    parser.add_argument(
        "--last-id",
        type=int,
        default=None,
        help="Последний ID (по умолчанию: first-id + 9)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Путь для сохранения JSONL файла (manual режим)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Директория для сохранения файлов (auto-batch режим, по умолчанию: .)",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Режим для ручного копирования в браузер (manual режим)",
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
        help="Игнорировать ошибки верификации",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Максимальное количество отзывов (auto-batch режим)",
    )

    args = parser.parse_args()

    if args.ids is not None or args.first_id is not None:
        _run_manual_mode(args)
    else:
        _run_auto_mode(args)


if __name__ == "__main__":
    asyncio.run(main())
