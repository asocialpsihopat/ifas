"""
Импорт ранее сохранённых LLM-ответов из debug директории.

Использует существующую кодовую базу для парсинга и сохранения данных.
Предполагается, что CSV уже загружен в БД с LLM_ENABLED=false.

Usage:
    python -m tools.import.import_from_debug --stage stage1
    python -m tools.import.import_from_debug --stage stage2
    python -m tools.import.import_from_debug --stage stage1 --db-host localhost
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from app.core.logging import get_logger
from app.db.repositories import (
    ChunkRepository,
    FeedbackAnswerRepository,
    FeedbackRepository,
)
from app.db.repositories.feedback_batch_repository import FeedbackBatchRepository
from app.llm.deepseek.response_parser import (
    parse_feedbacks_results,
    validate_batch_response,
)
from app.services.chunking import ChunkingService
from tools.common import create_tool_session_maker

logger = get_logger(__name__)

STAGES = ("stage1", "stage2")


def parse_args() -> argparse.Namespace:
    """Парсит аргументы командной строки."""
    parser = argparse.ArgumentParser(
        description="Импортирует ранее сохранённые LLM-ответы из debug/",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  # Импорт stage1
  python -m tools.import.import_from_debug --stage stage1

  # Импорт stage2
  python -m tools.import.import_from_debug --stage stage2

  # С указанием хоста БД
  python -m tools.import.import_from_debug --stage stage1 --db-host localhost:5432
        """,
    )
    parser.add_argument(
        "--stage",
        type=str,
        choices=STAGES,
        required=True,
        help="Этап обработки (stage1 или stage2)",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (например, localhost или localhost:5432)",
    )
    parser.add_argument(
        "--debug-dir",
        type=str,
        default="./debug",
        help="Директория с debug файлами",
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default="import_warnings.log",
        help="Файл для логирования предупреждений",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать что будет сделано без реальных изменений",
    )
    parser.add_argument(
        "--use-parsed-json",
        action="store_true",
        help="Использовать уже распарсенные данные из поля parsed_json вместо парсинга из tool_calls",
    )
    parser.add_argument(
        "--use-reasoning-file",
        action="store_true",
        help="Читать reasoning из отдельного reasoning_*.json файла вместо full_*.json",
    )
    return parser.parse_args()


def extract_usage_from_full(full_data: dict) -> dict | None:
    """
    Извлекает данные об использовании токенов из full_*.json файла.

    Args:
        full_data: Данные из full_*.json файла.

    Returns:
        dict | None: Словарь с prompt_tokens, completion_tokens, total_tokens, reasoning_tokens, model, provider, cost.
    """
    usage = full_data.get("usage")
    if not usage:
        return None

    result = {
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "reasoning_tokens": usage.get("reasoning_tokens"),
        "model": full_data.get("model"),
        "provider": usage.get("provider"),
        "cost": usage.get("cost"),
    }

    return result


def extract_measured_duration(full_data: dict) -> float | None:
    """
    Извлекает измеренное время выполнения из full_*.json файла.

    Args:
        full_data: Данные из full_*.json файла.

    Returns:
        float | None: Время в миллисекундах или None.
    """
    return full_data.get("measured_duration_ms")


def extract_reasoning_from_full(full_data: dict) -> str | None:
    """
    Извлекает текст reasoning из full_*.json файла.

    Args:
        full_data: Данные из full_*.json файла.

    Returns:
        str | None: Текст reasoning или None.
    """
    return full_data.get("choices", [{}])[0].get("message", {}).get("reasoning")


def load_stats_file(debug_dir: Path, stage: str, prompt_num: int, timestamp: int) -> dict | None:
    """
    Загружает stats_*.json файл для батча.

    Args:
        debug_dir: Директория с debug файлами.
        stage: Этап обработки (stage1, stage2).
        prompt_num: Номер промпта.
        timestamp: Временная метка.

    Returns:
        dict | None: Данные из stats файла или None.
    """
    stage_dir = debug_dir / stage
    stats_file = stage_dir / f"stats_{prompt_num}_{timestamp}.json"
    if not stats_file.exists():
        return None

    try:
        return json.loads(stats_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


async def extract_parsed_from_full(full_data: dict, use_parsed_json: bool = False) -> dict | None:
    """
    Извлекает parsed данные из full_*.json файла.

    По умолчанию парсит из tool_calls (полезно для отладки).
    Если use_parsed_json=True - использует уже распарсенные данные из поля parsed_json.

    Args:
        full_data: Данные из full_*.json файла.
        use_parsed_json: Использовать parsed_json поле.

    Returns:
        dict | None: Распарсенный JSON или None.
    """
    # Если явно указано использовать parsed_json
    if use_parsed_json:
        parsed = full_data.get("parsed_json")
        if parsed and isinstance(parsed.get("feedbacks"), str):
            # Fallback: LLM вернул feedbacks как строку - пробуем распарсить
            try:
                parsed["feedbacks"] = json.loads(parsed["feedbacks"])
                logger.warning(
                    "feedbacks_string_parsed_from_parsed_json",
                    feedback_id=parsed.get("feedbacks", [{}])[0].get("feedback_id")
                    if parsed.get("feedbacks")
                    else None,
                )
            except json.JSONDecodeError:
                return None
        return parsed

    # По умолчанию парсим из tool_calls
    tool_calls = full_data.get("choices", [{}])[0].get("message", {}).get("tool_calls", [])
    if tool_calls:
        args_str = tool_calls[0].get("function", {}).get("arguments", "{}")
        try:
            parsed = json.loads(args_str)

            # Fallback: LLM вернул feedbacks как строку вместо массива
            if isinstance(parsed.get("feedbacks"), str):
                try:
                    parsed["feedbacks"] = json.loads(parsed["feedbacks"])
                    logger.warning(
                        "feedbacks_string_parsed_from_tool_calls",
                        feedback_id=parsed.get("feedbacks", [{}])[0].get("feedback_id")
                        if isinstance(parsed.get("feedbacks"), list)
                        else None,
                    )
                except json.JSONDecodeError:
                    pass

            return parsed
        except json.JSONDecodeError:
            pass

    return None


async def load_full_files(debug_dir: Path, stage: str) -> list[tuple[dict, int, int]]:
    """
    Загружает все full_*.json файлы из директории этапа.

    Returns:
        list[tuple[dict, int, int]]: Список кортежей (данные, prompt_num, timestamp).
    """
    stage_dir = debug_dir / stage
    if not stage_dir.exists():
        logger.error("stage_dir_not_found", path=str(stage_dir))
        sys.exit(1)

    full_files = sorted(stage_dir.glob("full_*.json"))
    if not full_files:
        logger.warning("no_full_files_found", stage=stage, path=str(stage_dir))
        return []

    results = []
    for f in full_files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))

            # Извлекаем prompt_num и timestamp из имени файла
            filename = f.name
            parts = filename.replace("full_", "").replace(".json", "").split("_")
            prompt_num = int(parts[0]) if parts else 0
            timestamp = int(parts[1]) if len(parts) > 1 else 0

            results.append((data, prompt_num, timestamp))
        except json.JSONDecodeError as e:
            logger.error("failed_to_parse_file", path=str(f), error=str(e))

    return results


async def create_missing_debug_files(
    debug_dir: Path,
    stage: str,
    full_data: dict,
    prompt_num: int,
    timestamp: int,
) -> None:
    """Создаёт prompt/response/reasoning/parse файлы если не существуют."""
    stage_dir = debug_dir / stage

    # prompt
    prompt_file = stage_dir / f"prompt_{prompt_num}_{timestamp}.json"
    if not prompt_file.exists():
        # Не можем восстановить prompt без сохранённых данных
        logger.warning("prompt_file_not_exists", path=str(prompt_file))

    # response
    response_file = stage_dir / f"response_{prompt_num}_{timestamp}.json"
    if not response_file.exists():
        response_data = {
            "id": full_data.get("id"),
            "model": full_data.get("model"),
            "created": full_data.get("created"),
            "choices": full_data.get("choices"),
        }
        response_file.write_text(json.dumps(response_data, ensure_ascii=False, indent=2))
        logger.info("response_file_created", path=str(response_file))

    # reasoning
    reasoning_content = full_data.get("choices", [{}])[0].get("message", {}).get("reasoning")
    if reasoning_content:
        reasoning_file = stage_dir / f"reasoning_{prompt_num}_{timestamp}.json"
        if not reasoning_file.exists():
            reasoning_data = {"reasoning": reasoning_content}
            reasoning_file.write_text(json.dumps(reasoning_data, ensure_ascii=False, indent=2))
            logger.info("reasoning_file_created", path=str(reasoning_file))

    # parse
    parsed = full_data.get("parsed_json")
    if parsed:
        parse_file = stage_dir / f"parse_{prompt_num}_{timestamp}.json"
        if not parse_file.exists():
            parse_file.write_text(json.dumps(parsed, ensure_ascii=False, indent=2))
            logger.info("parse_file_created", path=str(parse_file))


async def extract_reasoning_from_file(
    debug_dir: Path, stage: str, prompt_num: int, timestamp: int
) -> str | None:
    """
    Извлекает reasoning из отдельного файла или из full_*.json.

    Args:
        debug_dir: Директория debug файлов.
        stage: Этап (stage1 или stage2).
        prompt_num: Номер промпта.
        timestamp: Временная метка.

    Returns:
        str | None: Текст reasoning или None.
    """
    stage_dir = debug_dir / stage
    reasoning_file = stage_dir / f"reasoning_{prompt_num}_{timestamp}.json"

    if reasoning_file.exists():
        try:
            data = json.loads(reasoning_file.read_text(encoding="utf-8"))
            return data.get("reasoning")
        except json.JSONDecodeError as e:
            logger.warning("failed_to_parse_reasoning_file", path=str(reasoning_file), error=str(e))

    # Fallback: из full_*.json
    full_file = stage_dir / f"full_{prompt_num}_{timestamp}.json"
    if full_file.exists():
        try:
            data = json.loads(full_file.read_text(encoding="utf-8"))
            return data.get("choices", [{}])[0].get("message", {}).get("reasoning")
        except json.JSONDecodeError:
            pass

    return None


async def import_stage1(
    session_maker,
    debug_dir: Path,
    stage: str,
    dry_run: bool,
    warnings_log_file: Path,
    use_parsed_json: bool = False,
    use_reasoning_file: bool = False,
) -> None:
    """Импорт данных stage1."""
    full_files = await load_full_files(debug_dir, stage)
    if not full_files:
        return

    chunking_service = ChunkingService()
    total_chunks = 0
    total_feedbacks = 0

    for full_data, prompt_num, timestamp in full_files:
        # Парсим через existing парсер
        parsed = await extract_parsed_from_full(full_data, use_parsed_json)
        if not parsed:
            logger.warning("no_parsed_json", path=f"full_{prompt_num}_{timestamp}.json")
            continue

        validated = validate_batch_response(parsed, stage=stage)
        if not validated:
            logger.warning("validation_failed", path=f"full_{prompt_num}_{timestamp}.json")
            continue

        # Извлекаем данные об использовании токенов
        usage_data = extract_usage_from_full(full_data)

        # Используем существующий парсер для FeedbackResult
        from app.db.dto import FeedbackInput

        feedbacks_input = []
        for fb in validated.feedbacks:
            feedbacks_input.append(
                FeedbackInput(
                    source_feedback_id=fb.feedback_id,
                    feedback_id=fb.feedback_id,
                    year=2025,
                    answers={},
                )
            )

        results = parse_feedbacks_results(parsed, feedbacks_input)
        if not results:
            logger.warning("no_results_parsed", path=f"full_{prompt_num}_{timestamp}.json")
            continue

        feedback_ids = [fb.feedback_id for fb in validated.feedbacks]

        async with session_maker() as session:
            chunk_repo = ChunkRepository(session)
            answer_repo = FeedbackAnswerRepository(session)
            feedback_repo = FeedbackRepository(session)
            batches_repo = FeedbackBatchRepository(session)

            # Создаём запись статистики батча
            stats_id = None
            if not dry_run and usage_data:
                reasoning_text = extract_reasoning_from_full(full_data)
                measured_duration = extract_measured_duration(full_data)

                batch = await batches_repo.create(
                    feedback_ids=feedback_ids,
                    stage=stage,
                    status="COMPLETED",
                )

                # Сохраняем метрики
                from app.db.dto import LLMMetrics

                await batches_repo.mark_completed(
                    batch_id=batch.id,
                    metrics=LLMMetrics(
                        prompt_tokens=usage_data.get("prompt_tokens"),
                        completion_tokens=usage_data.get("completion_tokens"),
                        reasoning_tokens=usage_data.get("reasoning_tokens"),
                        total_tokens=usage_data.get("total_tokens"),
                        llm_request_id=full_data.get("id"),
                        model=usage_data.get("model"),
                        provider=usage_data.get("provider"),
                        duration_ms=measured_duration,
                        cost=usage_data.get("cost"),
                        reasoning_text=reasoning_text,
                    ),
                )
                stats_id = batch.id

            for result in results:
                total_feedbacks += 1

                # Создаём чанки
                chunks_dict = chunking_service.extract_chunks_from_results([result])
                feedback_chunks = chunks_dict.get(result.feedback_id, [])

                for chunk in feedback_chunks:
                    if not dry_run:
                        await chunk_repo.create(
                            feedback_id=result.feedback_id,
                            text=chunk.text,
                            sentiment=chunk.sentiment,
                            topics=chunk.topics,
                            chunk_type=chunk.chunk_type,
                        )
                    total_chunks += 1

                # Обновляем answers_basics
                answers_basics = chunking_service.extract_answers_basics_from_results([result])
                if result.feedback_id in answers_basics:
                    for qtype, detail in answers_basics[result.feedback_id].items():
                        if not dry_run:
                            await answer_repo.update_by_feedback_and_type(
                                feedback_id=result.feedback_id,
                                question_type=qtype,
                                headline=None,
                                sentiment=detail.get("sentiment", 0),
                                is_detailed=detail.get("is_detailed", True),
                                detailed_topics=None,
                            )

                # Вычисляем is_detailed для отзыва
                is_detailed = any(
                    detail.get("is_detailed", True)
                    for detail in answers_basics.get(result.feedback_id, {}).values()
                )

                # Обновляем feedback напрямую
                feedback = await feedback_repo.get_by_id(result.feedback_id)
                if feedback and not dry_run:
                    feedback.processing_stage = "stage1"
                    feedback.is_detailed = is_detailed
                    if stats_id:
                        feedback.stats_id = stats_id

                await session.commit()

        # Создаём missing debug файлы (только если есть parsed данные)
        if parsed:
            await create_missing_debug_files(debug_dir, stage, full_data, prompt_num, timestamp)

    logger.info(
        "import_completed",
        stage=stage,
        feedbacks=total_feedbacks,
        chunks=total_chunks,
        dry_run=dry_run,
    )


async def import_stage2(
    session_maker,
    debug_dir: Path,
    stage: str,
    dry_run: bool,
    warnings_log_file: Path,
    use_parsed_json: bool = False,
    use_reasoning_file: bool = False,
) -> None:
    """Импорт данных stage2."""
    full_files = await load_full_files(debug_dir, stage)
    if not full_files:
        return

    chunking_service = ChunkingService()
    total_feedbacks = 0

    # Файл для логирования предупреждений
    warnings_log = []

    for full_data, prompt_num, timestamp in full_files:
        parsed = await extract_parsed_from_full(full_data, use_parsed_json)
        if not parsed:
            logger.warning("no_parsed_json", path=f"full_{prompt_num}_{timestamp}.json")
            continue

        validated = validate_batch_response(parsed, stage=stage)
        if not validated:
            logger.warning("validation_failed", path=f"full_{prompt_num}_{timestamp}.json")
            continue

        # Извлекаем данные об использовании токенов
        usage_data = extract_usage_from_full(full_data)

        from app.db.dto import FeedbackInput

        feedbacks_input = []
        for fb in validated.feedbacks:
            feedbacks_input.append(
                FeedbackInput(
                    source_feedback_id=fb.feedback_id,
                    feedback_id=fb.feedback_id,
                    year=2025,
                    answers={},
                )
            )

        results = parse_feedbacks_results(parsed, feedbacks_input)
        if not results:
            logger.warning("no_results_parsed", path=f"full_{prompt_num}_{timestamp}.json")
            continue

        feedback_ids = [fb.feedback_id for fb in validated.feedbacks]

        async with session_maker() as session:
            answer_repo = FeedbackAnswerRepository(session)
            feedback_repo = FeedbackRepository(session)
            batches_repo = FeedbackBatchRepository(session)

            # Создаём запись статистики батча
            stats_id = None
            if not dry_run and usage_data:
                reasoning_text = extract_reasoning_from_full(full_data)
                measured_duration = extract_measured_duration(full_data)

                batch = await batches_repo.create(
                    feedback_ids=feedback_ids,
                    stage=stage,
                    status="COMPLETED",
                )

                from app.db.dto import LLMMetrics

                await batches_repo.mark_completed(
                    batch_id=batch.id,
                    metrics=LLMMetrics(
                        prompt_tokens=usage_data.get("prompt_tokens"),
                        completion_tokens=usage_data.get("completion_tokens"),
                        reasoning_tokens=usage_data.get("reasoning_tokens"),
                        total_tokens=usage_data.get("total_tokens"),
                        llm_request_id=full_data.get("id"),
                        model=usage_data.get("model"),
                        provider=usage_data.get("provider"),
                        duration_ms=measured_duration,
                        cost=usage_data.get("cost"),
                    ),
                )
                stats_id = batch.id

            for result in results:
                total_feedbacks += 1

                # Получаем данные для проверки
                answers_basics = chunking_service.extract_answers_basics_from_results([result])
                answers_details = chunking_service.extract_answers_details_from_results([result])
                summaries = chunking_service.extract_summaries_from_results([result])

                # Проверяем несовпадения и обновляем answers
                if result.feedback_id in answers_details:
                    for qtype, detail in answers_details[result.feedback_id].items():
                        stage1_basics = answers_basics.get(result.feedback_id, {}).get(qtype, {})

                        # Проверка is_detailed
                        if stage1_basics:
                            stage1_is_detailed = stage1_basics.get("is_detailed", True)
                            stage2_is_detailed = detail.is_detailed

                            if stage1_is_detailed != stage2_is_detailed:
                                msg = f"is_detailed_mismatch: feedback_id={result.feedback_id}, question_type={qtype}, stage1={stage1_is_detailed}, stage2={stage2_is_detailed}"
                                warnings_log.append(msg)
                                logger.warning(
                                    "is_detailed_mismatch",
                                    feedback_id=result.feedback_id,
                                    question_type=qtype,
                                    stage1_is_detailed=stage1_is_detailed,
                                    stage2_is_detailed=stage2_is_detailed,
                                )

                        # Проверка sentiment
                        if stage1_basics:
                            stage1_sentiment = stage1_basics.get("sentiment", 0)
                            stage2_sentiment = detail.sentiment

                            if stage1_sentiment != stage2_sentiment:
                                msg = f"sentiment_mismatch: feedback_id={result.feedback_id}, question_type={qtype}, stage1={stage1_sentiment}, stage2={stage2_sentiment}, using_stage2"
                                warnings_log.append(msg)
                                logger.warning(
                                    "sentiment_mismatch",
                                    feedback_id=result.feedback_id,
                                    question_type=qtype,
                                    stage1_sentiment=stage1_sentiment,
                                    stage2_sentiment=stage2_sentiment,
                                    used="stage2",
                                )

                        # Обновляем answer
                        if not dry_run:
                            await answer_repo.update_by_feedback_and_type(
                                feedback_id=result.feedback_id,
                                question_type=qtype,
                                headline=detail.headline if detail.headline else None,
                                sentiment=detail.sentiment,
                                is_detailed=detail.is_detailed,
                                detailed_topics=detail.detailed_topics
                                if detail.detailed_topics
                                else None,
                            )

                # Вычисляем is_detailed для отзыва
                is_detailed = any(
                    detail.is_detailed
                    for detail in answers_details.get(result.feedback_id, {}).values()
                )

                # Обновляем feedback напрямую
                if result.feedback_id in summaries:
                    summary = summaries[result.feedback_id]
                    feedback = await feedback_repo.get_by_id(result.feedback_id)
                    if feedback and not dry_run:
                        feedback.processing_stage = "completed"
                        feedback.is_processed = True
                        feedback.headline = summary.headline
                        feedback.overall_sentiment = summary.overall_sentiment
                        feedback.is_detailed = is_detailed
                        feedback.main_topics = summary.main_topics
                        feedback.writing_style = summary.writing_style
                        feedback.detailed_topics_overall = summary.detailed_topics_overall
                        if stats_id:
                            feedback.stats_id = stats_id

                await session.commit()

        # Создаём missing debug файлы (только если есть parsed данные)
        if parsed:
            await create_missing_debug_files(debug_dir, stage, full_data, prompt_num, timestamp)

    # Записываем предупреждения в файл
    if warnings_log:
        warnings_log_file.write_text("\n".join(warnings_log) + "\n", append=True)
        logger.info("warnings_logged", count=len(warnings_log), file=str(warnings_log_file))

    logger.info(
        "import_completed",
        stage=stage,
        feedbacks=total_feedbacks,
        warnings=len(warnings_log),
        dry_run=dry_run,
    )


async def main() -> None:
    """Основная функция."""
    args = parse_args()

    debug_dir = Path(args.debug_dir)
    warnings_log_file = Path(args.log_file)

    session_maker = create_tool_session_maker(args.db_host)

    logger.info(
        "import_started",
        stage=args.stage,
        debug_dir=str(debug_dir),
        dry_run=args.dry_run,
        use_parsed_json=args.use_parsed_json,
    )

    if args.stage == "stage1":
        await import_stage1(
            session_maker,
            debug_dir,
            args.stage,
            args.dry_run,
            warnings_log_file,
            args.use_parsed_json,
            args.use_reasoning_file,
        )
    else:
        await import_stage2(
            session_maker,
            debug_dir,
            args.stage,
            args.dry_run,
            warnings_log_file,
            args.use_parsed_json,
            args.use_reasoning_file,
        )


if __name__ == "__main__":
    asyncio.run(main())
