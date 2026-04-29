"""
Генерация промптов для LLM из базы данных.

Использование основного кода:
- ChunkingService.build_batch_prompt() — построение промпта
- batch_batcher.create_token_batches() — динамический батчинг

Режимы работы:
    1. Auto (по умолчанию): все необработанные отзывы, динамический батчинг
    2. Manual: конкретные ID, --ids или --first-id/--last-id

Режимы батчинга:
    --batch-mode dynamic (по умолчанию): FFD-оптимизация из batch_batcher.py
    --batch-mode single: 1 отзыв = 1 батч
    --batch-mode all: все отзывы в одном батче

Использование:
    python -m tools.prompts.generate_chunk_prompt
    python -m tools.prompts.generate_chunk_prompt --batch-mode single
    python -m tools.prompts.generate_chunk_prompt --ids 1,2,3
    python -m tools.prompts.generate_chunk_prompt --stage stage2
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select

from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.db.models import Chunk, Feedback
from app.services.batch_batcher import create_token_batches
from app.services.chunking import ChunkingService
from tools.common import create_tool_session_maker

logger = get_logger(__name__)

BATCH_MODES = ("dynamic", "single", "all")
STAGES = ("stage1", "stage2")
DEFAULT_OUTPUT_DIR = Path("./prompts")


def parse_args() -> argparse.Namespace:
    """Парсит аргументы командной строки."""
    parser = argparse.ArgumentParser(
        description="Генерирует промпты для LLM из базы данных",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  # Auto: все необработанные, динамический батчинг
  python -m tools.prompts.generate_chunk_prompt

  # Все необработанные, каждый отдельно
  python -m tools.prompts.generate_chunk_prompt --batch-mode single

  # Все отзывы в одном батче
  python -m tools.prompts.generate_chunk_prompt --batch-mode all

  # Конкретные ID
  python -m tools.prompts.generate_chunk_prompt --ids 1,2,3

  # Диапазон
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10

  # Stage 2
  python -m tools.prompts.generate_chunk_prompt --stage stage2

  # Только показать (dry-run)
  python -m tools.prompts.generate_chunk_prompt --dry-run

  # С лимитом
  python -m tools.prompts.generate_chunk_prompt --limit 50
        """,
    )
    parser.add_argument(
        "--ids",
        type=str,
        default=None,
        help="Список ID через запятую (например: 1,2,3)",
    )
    parser.add_argument(
        "--first-id",
        type=int,
        default=None,
        help="Первый ID диапазона",
    )
    parser.add_argument(
        "--last-id",
        type=int,
        default=None,
        help="Последний ID диапазона",
    )
    parser.add_argument(
        "--batch-mode",
        type=str,
        choices=BATCH_MODES,
        default="dynamic",
        help="Режим батчинга (по умолчанию: dynamic)",
    )
    parser.add_argument(
        "--stage",
        type=str,
        choices=STAGES,
        default="stage1",
        help="Этап обработки (по умолчанию: stage1)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(DEFAULT_OUTPUT_DIR),
        help="Директория для файлов (по умолчанию: ./prompts)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Показать без сохранения",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Игнорировать ошибки верификации",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Макс. количество отзывов (auto only)",
    )
    return parser.parse_args()


async def fetch_feedbacks(
    session_maker,
    stage: str,
    feedback_ids: list[int] | None = None,
    limit: int | None = None,
) -> tuple[list[FeedbackInput], list[int]]:
    """
    Получает feedbacks из базы данных.

    Args:
        session_maker: Фабрика сессий.
        stage: Этап обработки.
        feedback_ids: Конкретные ID (None = auto).
        limit: Лимит для auto режима.

    Returns:
        tuple[list[FeedbackInput], list[int]]: feedbacks и их ID.
    """
    async with session_maker() as session:
        query = select(Feedback).order_by(Feedback.id)

        if feedback_ids:
            query = select(Feedback).where(Feedback.id.in_(feedback_ids)).order_by(Feedback.id)
        elif stage == "stage1":
            query = query.where(
                (Feedback.processing_stage.is_(None)) | (Feedback.processing_stage == "stage1")
            )
        else:
            query = query.where(
                (Feedback.processing_stage == "stage1") | (Feedback.processing_stage == "stage2")
            )

        if limit:
            query = query.limit(limit)

        result = await session.execute(query)
        feedbacks = list(result.scalars().all())

        if not feedbacks:
            return [], []

        feedback_ids = [fb.id for fb in feedbacks]
        chunks_stmt = select(Chunk.feedback_id, func.count(Chunk.id)).group_by(Chunk.feedback_id)
        await session.execute(chunks_stmt)

        from app.db.repositories import FeedbackAnswerRepository

        feedback_answer_repo = FeedbackAnswerRepository(session)
        feedback_inputs = []
        skipped = 0

        for fb in feedbacks:
            answers = await feedback_answer_repo.get_by_feedback_id(fb.id)
            answers_data = {answer.question_type: answer.answer_text or "" for answer in answers}

            if not any(answers_data.values()):
                skipped += 1
                continue

            from app.db.dto import AnswerTexts

            # For stage2, get answers_basics from DB using production method
            answers_basics = None
            if stage == "stage2":
                answers_basics = await feedback_answer_repo.get_answers_basics_for_stage2(fb.id)

            feedback_inputs.append(
                FeedbackInput(
                    feedback_id=fb.id,
                    year=fb.year,
                    answers=AnswerTexts(**answers_data),
                    answers_basics=answers_basics,
                )
            )

        if skipped > 0:
            logger.warning("skipped_feedbacks_without_answers", count=skipped)

        return feedback_inputs, [fi.feedback_id for fi in feedback_inputs]


def create_batches(
    feedbacks: list[FeedbackInput],
    mode: str,
    stage: str,
) -> list[list[FeedbackInput]]:
    """
    Создаёт батчи из списка feedbacks.

    Args:
        feedbacks: Список FeedbackInput.
        mode: Режим батчинга (dynamic/single/all).
        stage: Этап обработки.

    Returns:
        list[list[FeedbackInput]]: Список батчей.
    """
    if mode == "single":
        return [[fb] for fb in feedbacks]

    if mode == "all":
        return [feedbacks]

    feedback_tokens = [(fi.feedback_id, _estimate_tokens(fi)) for fi in feedbacks]
    batch_ids = create_token_batches(feedback_tokens, stage)

    batches = []
    feedback_by_id = {fi.feedback_id: fi for fi in feedbacks}
    for batch_id_list in batch_ids:
        batch = [feedback_by_id[fid] for fid in batch_id_list if fid in feedback_by_id]
        if batch:
            batches.append(batch)

    return batches


def _estimate_tokens(fb: FeedbackInput) -> int:
    """
    Оценивает количество токенов в feedback.

    Использует простое приближение: ~4 символа на токен.
    Точная оценка делается в create_token_batches.

    Args:
        fb: FeedbackInput.

    Returns:
        int: Приблизительное количество токенов.
    """
    from app.llm.token_counter import count_tokens

    total = 0
    answers = fb.answers
    for field in ("vibe", "praise", "problem", "solution", "proposal"):
        text = getattr(answers, field, "") or ""
        if text:
            total += count_tokens(text)
    return max(total, 1)


def build_prompt(
    feedbacks: list[FeedbackInput],
    stage: str,
) -> dict:
    """
    Строит структуру промпта для сохранения.

    Args:
        feedbacks: Список FeedbackInput.
        stage: Этап обработки.

    Returns:
        dict: Структура промпта для JSON.
    """
    chunking_service = ChunkingService()
    llm_prompt = chunking_service.build_batch_prompt(feedbacks, stage)

    return {
        "stage": stage,
        "feedback_count": len(feedbacks),
        "feedback_ids": [fi.feedback_id for fi in feedbacks],
        "system_prompt": next(
            (m["content"] for m in llm_prompt.messages if m["role"] == "system"), ""
        ),
        "user_content": next(
            (m["content"] for m in llm_prompt.messages if m["role"] == "user"), ""
        ),
        "function_schema": llm_prompt.tool_schema,
        "feedbacks": llm_prompt.metadata.get("prompt_feedbacks", []),
    }


async def generate_prompts(
    stage: str,
    batch_mode: str,
    output_dir: Path,
    dry_run: bool,
    force: bool,
    db_host: str | None = None,
    feedback_ids: list[int] | None = None,
    first_id: int | None = None,
    last_id: int | None = None,
    limit: int | None = None,
) -> dict:
    """
    Генерирует промпты для LLM.

    Args:
        stage: Этап обработки.
        batch_mode: Режим батчинга.
        output_dir: Директория для вывода.
        dry_run: Режим dry-run.
        force: Игнорировать ошибки.
        db_host: Хост БД.
        feedback_ids: Конкретные ID.
        first_id: Первый ID диапазона.
        last_id: Последний ID диапазона.
        limit: Лимит для auto.

    Returns:
        dict: Статистика генерации.
    """
    session_maker = create_tool_session_maker(db_host)

    if feedback_ids is None and first_id is not None and last_id is not None:
        feedback_ids = list(range(first_id, last_id + 1))

    print("Загрузка feedbacks...")
    feedbacks, loaded_ids = await fetch_feedbacks(session_maker, stage, feedback_ids, limit)

    if not feedbacks:
        print("Отзывы не найдены.")
        return {
            "total": 0,
            "batches": 0,
            "feedbacks_processed": 0,
        }

    print(f"Загружено feedbacks: {len(feedbacks)}")

    batches = create_batches(feedbacks, batch_mode, stage)

    if batch_mode == "dynamic":
        print(f"Создано батчей (FFD): {len(batches)}")
    elif batch_mode == "single":
        print(f"Режим single: {len(batches)} батчей")
    else:
        print("Режим all: 1 батч")

    print()

    total_feedbacks = 0
    batch_files = []

    for i, batch in enumerate(batches, 1):
        prompt_data = build_prompt(batch, stage)

        if dry_run:
            print(
                f"[DRY RUN] Батч {i}/{len(batches)}: {len(batch)} feedbacks, IDs: {[fi.feedback_id for fi in batch]}"
            )
            total_feedbacks += len(batch)
            continue

        output_dir.mkdir(parents=True, exist_ok=True)
        filename = output_dir / f"prompts_batch_{i:03d}.json"
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(prompt_data, f, ensure_ascii=False, indent=2)

        batch_files.append(
            {
                "file": filename.name,
                "feedback_ids": [fi.feedback_id for fi in batch],
                "feedback_count": len(batch),
            }
        )
        total_feedbacks += len(batch)

        print(f"  [{i}/{len(batches)}] Сохранено: {filename.name} ({len(batch)} feedbacks)")

    if dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    readme_data = {
        "generated_at": datetime.now().isoformat(),
        "stage": stage,
        "batch_mode": batch_mode,
        "total_feedbacks": total_feedbacks,
        "total_batches": len(batches),
        "feedback_ids": loaded_ids,
        "batches": batch_files,
    }

    readme_path = output_dir / "README.md"
    _write_readme(readme_path, readme_data)

    return {
        "total": len(batches),
        "batches": len(batches),
        "feedbacks_processed": total_feedbacks,
        "output_dir": str(output_dir),
    }


def _write_readme(readme_path: Path, data: dict) -> None:
    """Записывает README.md в директорию с промптами."""
    batches_md = ""
    for i, batch in enumerate(data["batches"], 1):
        fids = ", ".join(map(str, batch["feedback_ids"]))
        batches_md += f"| {i} | `{batch['file']}` | {batch['feedback_count']} | {fids} |\n"

    content = f"""# Сгенерированные промпты

## Метаданные

- **Дата генерации:** {data["generated_at"]}
- **Stage:** {data["stage"]}
- **Режим батчинга:** {data["batch_mode"]}
- **Всего feedbacks:** {data["total_feedbacks"]}
- **Всего батчей:** {data["total_batches"]}

## Файлы промптов

| # | Файл | feedbacks | IDs |
|---|------|-----------|-----|
{batches_md}

## Использование

1. Скопируйте содержимое файла `prompts_batch_XXX.json` в LLM-интерфейс
2. Для каждого файла:
   - `system_prompt` → системный промпт
   - `user_content` → пользовательское сообщение
   - `function_schema` → JSON schema для function calling
3. Сохраните ответ LLM в файл `response_batch_XXX.json`
4. Импортируйте результаты: `python -m tools.import.import_chunks response_batch_XXX.json --stage {data["stage"]}`

## IDs feedbacks

{data["feedback_ids"]}
"""
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(content)


async def main() -> None:
    """Главная функция."""
    args = parse_args()

    mode = "auto" if args.ids is None and args.first_id is None else "manual"
    feedback_ids = None

    if args.ids:
        try:
            feedback_ids = [int(x.strip()) for x in args.ids.split(",")]
        except ValueError as e:
            print(f"Ошибка парсинга IDs: {e}", file=sys.stderr)
            sys.exit(1)

    print("=== Генерация промптов ===")
    print(f"Stage: {args.stage}")
    print(f"Режим: {mode}")
    print(f"Батчинг: {args.batch_mode}")
    print(f"Dry-run: {args.dry_run}")
    print()

    stats = await generate_prompts(
        stage=args.stage,
        batch_mode=args.batch_mode,
        output_dir=Path(args.output_dir),
        dry_run=args.dry_run,
        force=args.force,
        db_host=args.db_host,
        feedback_ids=feedback_ids,
        first_id=args.first_id,
        last_id=args.last_id,
        limit=args.limit,
    )

    print()
    print("=== Результат ===")
    if args.dry_run:
        print(f"[DRY RUN] Показано батчей: {stats['batches']}")
        print(f"[DRY RUN] Показано feedbacks: {stats['feedbacks_processed']}")
    else:
        print(f"Сохранено батчей: {stats['batches']}")
        print(f"Сохранено feedbacks: {stats['feedbacks_processed']}")
        print(f"Директория: {stats['output_dir']}")


if __name__ == "__main__":
    asyncio.run(main())
