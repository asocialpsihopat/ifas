"""
Утилита для генерации промптов для LLM из базы данных.

Новый подход: обработка целого отзыва (все 5 ответов) за один LLM вызов.
Это позволяет LLM понимать связи между ответами на разные вопросы.

Использование:
    python -m tools.prompts.generate_chunk_prompt --first-id 1
    python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10
    python -m tools.prompts.generate_chunk_prompt --ids 1,5,10,15

Вывод в JSONL формате (stdout), каждый отзыв - отдельная строка.
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Feedback, SourceFeedback
from app.llm.base import TOOL_STAGE1_CHUNKING, TOOL_STAGE2_ANALYSIS


def get_function_schema(stage: str = "stage1") -> str:
    """
    Возвращает JSON-схему функции для указанного этапа обработки.

    Args:
        stage: Этап обработки ("stage1" или "stage2")

    Returns:
        JSON-строка со схемой функции
    """
    schema = TOOL_STAGE2_ANALYSIS if stage == "stage2" else TOOL_STAGE1_CHUNKING
    import json

    return json.dumps(schema, ensure_ascii=False, indent=2)


def load_prompts() -> dict:
    """Загружает промпты из config/prompts.yaml."""
    prompts_path = Path("config/prompts.yaml")
    if prompts_path.exists():
        with open(prompts_path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def load_questions_mapping() -> dict:
    """Загружает маппинг вопросов из конфига."""
    settings_path = Path("config/settings.yaml")
    with open(settings_path, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    return config.get("csv", {}).get("questions", {})


def create_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
    """Создаёт session maker для асинхронных операций."""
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


async def fetch_feedbacks_with_source(
    first_id: int,
    last_id: int | None,
    db_host: str | None = None,
) -> list[tuple[Feedback, dict]]:
    """Получает feedbacks вместе с source_feedbacks."""
    session_maker = create_session_maker(db_host)

    if last_id is None:
        last_id = first_id + 9  # По умолчанию 10 отзывов

    async with session_maker() as session:
        # Получаем feedbacks
        stmt = (
            select(Feedback)
            .where(Feedback.id >= first_id, Feedback.id <= last_id)
            .order_by(Feedback.id)
        )
        result = await session.execute(stmt)
        feedbacks = list(result.scalars().all())

        if not feedbacks:
            return []

        # Получаем source_feedbacks
        source_ids = [fb.source_id for fb in feedbacks]
        source_stmt = select(SourceFeedback).where(SourceFeedback.id.in_(source_ids))
        source_result = await session.execute(source_stmt)
        source_feedbacks = {sf.id: sf.answers or {} for sf in source_result.scalars().all()}

        return [(fb, source_feedbacks.get(fb.source_id, {})) for fb in feedbacks]


async def fetch_feedbacks_by_ids_with_source(
    feedback_ids: list[int],
    db_host: str | None = None,
) -> list[tuple[Feedback, dict]]:
    """Получает feedbacks по ID вместе с source_feedbacks."""
    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        stmt = select(Feedback).where(Feedback.id.in_(feedback_ids)).order_by(Feedback.id)
        result = await session.execute(stmt)
        feedbacks = list(result.scalars().all())

        if not feedbacks:
            return []

        source_ids = [fb.source_id for fb in feedbacks]
        source_stmt = select(SourceFeedback).where(SourceFeedback.id.in_(source_ids))
        source_result = await session.execute(source_stmt)
        source_feedbacks = {sf.id: sf.answers or {} for sf in source_result.scalars().all()}

        return [(fb, source_feedbacks.get(fb.source_id, {})) for fb in feedbacks]


def build_feedback_prompt(
    feedback: Feedback,
    answers: dict,
    questions_map: dict,
    chunking_config: dict,
) -> dict:
    """Строит промпт для одного отзыва (все 5 ответов)."""
    system_prompt = chunking_config.get("system", "")
    user_template = chunking_config.get("user_template", "")

    # Формируем текст со всеми ответами
    answers_text = []
    for qtype, question_text in questions_map.items():
        answer = answers.get(qtype, "")
        if answer:
            answers_text.append(f"ВОПРОС: {question_text}\nОТВЕТ: {answer}")

    full_answers_text = "\n\n".join(answers_text)

    user_prompt = user_template.format(feedbacks=full_answers_text)

    return {
        "feedback_id": feedback.id,
        "year": feedback.year,
        "age": feedback.age,
        "occupation": feedback.occupation,
        "source_id": feedback.source_id,
        "answers": answers,
        "user_prompt": user_prompt,
        "system_prompt": system_prompt,
    }


def generate_jsonl_for_feedback(
    feedback: Feedback,
    answers: dict,
    questions_map: dict,
    chunking_config: dict,
) -> dict:
    """Генерирует данные для JSONL вывода."""
    answers_text = []
    for qtype, question_text in questions_map.items():
        answer = answers.get(qtype, "")
        if answer:
            answers_text.append(f"ВОПРОС: {question_text}\nОТВЕТ: {answer}")

    full_answers_text = "\n\n".join(answers_text)
    user_template = chunking_config.get("user_template", "")
    user_prompt = user_template.format(feedbacks=full_answers_text)

    return {
        "feedback_id": feedback.id,
        "source_feedback_id": feedback.source_id,
        "year": feedback.year,
        "age": feedback.age or "не указан",
        "occupation": feedback.occupation or "не указана",
        "question_texts": questions_map,
        "answers": answers,
        "user_prompt": user_prompt,
        "system_prompt": chunking_config.get("system", ""),
        "function_schema": get_function_schema(stage="stage1"),
    }


async def main():
    parser = argparse.ArgumentParser(
        description="Генерирует промпты для LLM - обработка целых отзывов",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Экспорт 10 отзывов в JSONL (stage1 по умолчанию)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10

  # Экспорт для stage2 (детальный анализ)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 --stage stage2

  # Экспорт конкретных ID
  python -m tools.prompts.generate_chunk_prompt --ids 1,5,10

  # Сохранение в файл
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 -o prompts.jsonl

  # Режим для ручного копирования (--raw)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 3 --raw --stage stage1 > prompts.txt

Важно: Система использует двухэтапную обработку:
  - stage1: базовый чанкинг (chunk_type, text, sentiment, topics)
  - stage2: детальный анализ (headline, detailed_topics, feedback_summary)
        """,
    )
    parser.add_argument("--first-id", type=int, help="Первый ID feedback для экспорта")
    parser.add_argument(
        "--last-id",
        type=int,
        default=None,
        help="Последний ID (по умолчанию: first-id + 9)",
    )
    parser.add_argument(
        "--ids",
        type=str,
        default=None,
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

    args = parser.parse_args()

    prompts = load_prompts()
    questions_map = load_questions_mapping()

    # Выбираем конфиг промпта на основе этапа
    stage = args.stage
    if stage == "stage2":
        chunking_config = prompts.get("chunking_stage2", prompts.get("chunking_feedback", {}))
    else:
        chunking_config = prompts.get(
            "chunking_stage1", prompts.get("chunking_feedback", prompts.get("chunking", {}))
        )
    system_prompt = chunking_config.get("system", "")

    # Получаем feedbacks
    if args.ids:
        try:
            feedback_ids = [int(x.strip()) for x in args.ids.split(",") if x.strip()]
        except ValueError:
            print("Ошибка: некорректный формат --ids. Используйте: 1,5,10", file=sys.stderr)
            sys.exit(1)
        feedbacks_with_source = await fetch_feedbacks_by_ids_with_source(feedback_ids, args.db_host)
    elif args.first_id is not None:
        feedbacks_with_source = await fetch_feedbacks_with_source(
            args.first_id, args.last_id, args.db_host
        )
    else:
        print("Ошибка: укажите --first-id или --ids", file=sys.stderr)
        sys.exit(1)

    if not feedbacks_with_source:
        print("Отзывы не найдены", file=sys.stderr)
        return

    print(f"Найдено отзывов: {len(feedbacks_with_source)}")

    # Генерируем промпты
    jsonl_data = []
    for feedback, answers in feedbacks_with_source:
        prompt_data = generate_jsonl_for_feedback(feedback, answers, questions_map, chunking_config)
        jsonl_data.append(prompt_data)

    print(f"Сгенерировано записей: {len(jsonl_data)}")

    if args.raw:
        # Режим для ручного копирования
        output_parts = []
        output_parts.append("=" * 60)
        output_parts.append(f"STAGE: {stage.upper()}")
        output_parts.append("=" * 60)
        output_parts.append("")
        output_parts.append("SYSTEM PROMPT:")
        output_parts.append("=" * 60)
        output_parts.append(system_prompt)
        output_parts.append("")
        output_parts.append("=" * 60)
        output_parts.append("FUNCTION SCHEMA:")
        output_parts.append("=" * 60)
        output_parts.append(get_function_schema(stage=stage))
        output_parts.append("")
        output_parts.append("=" * 60)
        output_parts.append("ДАННЫЕ ДЛЯ АНАЛИЗА:")
        output_parts.append("=" * 60)

        for data in jsonl_data:
            output_parts.append("")
            output_parts.append("-" * 40)
            output_parts.append(f"FEEDBACK ID: {data['feedback_id']}")
            output_parts.append(
                f"Год: {data['year']}, Возраст: {data['age']}, Сфера: {data['occupation']}"
            )
            output_parts.append("-" * 40)
            output_parts.append("")
            output_parts.append(data["user_prompt"])
            output_parts.append("")

        result = "\n".join(output_parts)
    else:
        # JSONL режим
        result = "\n".join(json.dumps(d, ensure_ascii=False) for d in jsonl_data)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result)
        print(f"Сохранено в файл: {args.output}")
    else:
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
