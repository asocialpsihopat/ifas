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

FEEDBACK_FUNCTION_SCHEMA = """Функция analyze_feedbacks для JSON tool calling:
{
  "name": "analyze_feedbacks",
  "description": "Анализирует массив отзывов, разбивает каждый на чанки и возвращает структурированные метаданные",
  "parameters": {
    "type": "object",
    "properties": {
      "feedbacks": {
        "type": "array",
        "description": "Массив результатов анализа — по одному объекту для каждого отзыва",
        "items": {
          "type": "object",
          "properties": {
            "feedback_id": {"type": "number", "description": "ID отзыва"},
            "chunks": {
              "type": "array",
              "description": "Массив чанков - смысловых фрагментов текста",
              "items": {
                "type": "object",
                "properties": {
                  "chunk_id": {"type": "string", "description": "Уникальный ID чанка (краткое описание, например: p1, s1)"},
                  "text": {"type": "string", "description": "Текст чанка"},
                  "sentiment": {"type": "number", "description": "Оценка от -1 (очень негативная) до 1 (очень позитивная)"},
                  "topics": {"type": "array", "items": {"type": "string"}, "description": "Темы чанка (до 3 на русском)"},
                  "chunk_type": {"type": "string", "description": "Тип: praise, problem, solution, proposal, vibe"},
                  "related_chunk_ids": {"type": "array", "items": {"type": "string"}, "description": "ID связанных чанков"},
                  "confidence": {"type": "number", "description": "Уверенность 0-1"}
                },
                "required": ["chunk_id", "text", "sentiment", "topics", "chunk_type", "related_chunk_ids", "confidence"]
              }
            },
            "answers_details": {
              "type": "object",
              "description": "Метаданные для каждого ответа",
              "additionalProperties": {
                "type": "object",
                "properties": {
                  "chunk_type": {"type": "string"},
                  "headline": {"type": "string", "description": "Эмоциональный заголовок"},
                  "sentiment": {"type": "number"},
                  "is_detailed": {"type": "boolean", "description": "True если ответ развёрнут с деталями"},
                  "detailed_topics": {"type": "array", "items": {"type": "string"}}
                }
              }
            },
            "feedback_summary": {
              "type": "object",
              "properties": {
                "overall_sentiment": {"type": "number"},
                "headline": {"type": "string"},
                "is_detailed": {"type": "boolean", "description": "True если отзыв развёрнут с деталями"},
                "main_topics": {"type": "array", "items": {"type": "string"}},
                "writing_style": {"type": "string"},
                "detailed_topics_overall": {"type": "array", "items": {"type": "string"}}
              }
            }
          },
          "required": ["feedback_id", "chunks", "answers_details", "feedback_summary"]
        }
      }
    },
    "required": ["feedbacks"]
  }
}"""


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
        "function_schema": FEEDBACK_FUNCTION_SCHEMA,
    }


async def main():
    parser = argparse.ArgumentParser(
        description="Генерирует промпты для LLM - обработка целых отзывов",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Экспорт 10 отзывов в JSONL
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10

  # Экспорт конкретных ID
  python -m tools.prompts.generate_chunk_prompt --ids 1,5,10

  # Сохранение в файл
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 -o prompts.jsonl

  # Режим для ручного копирования (--raw)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 3 --raw > prompts.txt

Важно: Новый подход передаёт ВСЕ 5 ответов одного отзыва в одном запросе к LLM.
Это позволяет LLM понимать связи между ответами.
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

    args = parser.parse_args()

    prompts = load_prompts()
    questions_map = load_questions_mapping()

    # Используем новый chunking_feedback промпт
    chunking_config = prompts.get("chunking_feedback", prompts.get("chunking", {}))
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
        output_parts.append("SYSTEM PROMPT:")
        output_parts.append("=" * 60)
        output_parts.append(system_prompt)
        output_parts.append("")
        output_parts.append("=" * 60)
        output_parts.append("FUNCTION SCHEMA:")
        output_parts.append("=" * 60)
        output_parts.append(FEEDBACK_FUNCTION_SCHEMA)
        output_parts.append("")
        output_parts.append("=" * 60)
        output_parts.append("ИНСТРУКЦИЯ:")
        output_parts.append("=" * 60)
        output_parts.append(
            "Верни результаты анализа для КАЖДОГО отзыва функцией analyze_feedbacks."
            "\nJSON должен содержать feedbacks — массив объектов с feedback_id, chunks, answers_details и feedback_summary."
        )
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
