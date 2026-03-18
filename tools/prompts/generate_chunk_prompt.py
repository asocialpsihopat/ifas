"""
Утилита для генерации промптов для LLM из базы данных.

Использование:
    python -m tools.prompts.generate_chunk_prompt --first-id 1
    python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10
    python -m tools.prompts.generate_chunk_prompt --ids 1,5,10,15

Вывод в JSONL формате (stdout), каждый вопрос - отдельная строка.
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
from app.db.models import Feedback

FUNCTION_SCHEMA = """Определение функции analyze_chunks:
{
  "name": "analyze_chunks",
  "description": "Анализирует текст и разбивает на смысловые чанки",
  "parameters": {
    "type": "object",
    "properties": {
      "chunks": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "feedback_id": {"type": "number", "description": "ID отзыва из таблицы feedbacks"},
            "chunk_type": {"type": "string", "description": "Тип чанка: vibe, praises, problems, proposals, solutions"},
            "text": {"type": "string"},
            "sentiment": {"type": "number", "description": "Оценка от -1 (очень негативная) до 1 (очень позитивная)"},
            "topics": {"type": "array", "items": {"type": "string"}, "description": "До 3 тем на русском языке"}
          },
          "required": ["feedback_id", "chunk_type", "text", "sentiment", "topics"]
        }
      }
    },
    "required": ["chunks"]
  }
}

Вызови функцию analyze_chunks с результатами анализа."""


def load_questions_mapping() -> dict:
    """Загружает маппинг вопросов из конфига.

    Returns:
        dict: {chunk_type: question_text}, например:
              {"vibe": "Что такое «Бессонница» для вас?",
               "praises": "Что на «Бессоннице—2025» было сделано особенно круто? ...",
               ...}
    """
    settings_path = Path("config/settings.yaml")
    with open(settings_path, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    questions = config.get("csv", {}).get("questions", {})
    # Возвращаем как есть: {chunk_type: question_text}
    return questions


def load_prompts() -> dict:
    prompts_path = Path("config/prompts.yaml")
    if prompts_path.exists():
        with open(prompts_path) as f:
            return yaml.safe_load(f) or {}
    return {}


def create_session_maker(db_host: str | None = None) -> async_sessionmaker[AsyncSession]:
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
    feedback_ids: list[int], db_host: str | None = None
) -> list[Feedback]:
    """Получает feedbacks по списку ID."""
    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        stmt = select(Feedback).where(Feedback.id.in_(feedback_ids)).order_by(Feedback.id)
        result = await session.execute(stmt)
        return list(result.scalars().all())


async def fetch_feedbacks(
    first_id: int, last_id: int | None, db_host: str | None = None
) -> list[Feedback]:
    session_maker = create_session_maker(db_host)

    if last_id is None:
        last_id = first_id + 19

    async with session_maker() as session:
        stmt = (
            select(Feedback)
            .where(Feedback.id >= first_id, Feedback.id <= last_id)
            .order_by(Feedback.id)
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())


def build_output(feedbacks: list, questions_map: dict, chunking_config: dict) -> list[dict]:
    all_outputs = []

    for feedback in feedbacks:
        answers = feedback.answers or {}

        for chunk_type, question in questions_map.items():
            answer = answers.get(chunk_type, "")

            if not answer or not answer.strip():
                continue

            user_template = chunking_config.get("user_template", "")
            user_prompt = user_template.format(question=question, answer=answer)

            output = {
                "feedback_id": feedback.id,
                "chunk_type": chunk_type,
                "question": question,
                "answer": answer,
                "user_prompt": user_prompt,
            }
            all_outputs.append(output)

    return all_outputs


async def main():
    parser = argparse.ArgumentParser(
        description="Генерирует промпты для LLM из базы данных",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Экспорт 20 отзывов (с 1 по 20) в JSONL (вывод в stdout)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 > prompts.jsonl

  # Экспорт 10 отзывов (с 5 по 14) и сохранение в файл
  python -m tools.prompts.generate_chunk_prompt --first-id 5 --last-id 14 -o prompts.jsonl

  # Экспорт конкретных ID (через запятую)
  python -m tools.prompts.generate_chunk_prompt --ids 1,5,10,15 -o prompts.jsonl

  # Режим для ручного копирования в LLM (удобно для браузера)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 5 --raw > prompts.txt

Сценарии запуска:
  ----- Сценарий 1: Изнутри докер-контейнера -----
  # Поднять контейнер с базой данных
  docker-compose up -d db

  # Зайти в контейнер app
  docker-compose exec app bash

  # Сгенерировать промпты (результат в stdout)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 -o /app/test_data/prompts.jsonl

  # Скопировать файл на хост (из другого терминала)
  docker-compose cp app:/app/test_data/prompts.jsonl ./test_data/

  # После обработки в DeepSeek, положить response.jsonl в ./test_data/

  # Импортировать (проверить в dry-run режиме)
  docker-compose exec app python -m tools.import.import_chunks /app/test_data/response.jsonl --dry-run
  docker-compose exec app python -m tools.import.import_chunks /app/test_data/response.jsonl

  ----- Сценарий 2: С хост-машины (только БД в контейнере) -----
  # Поднять только БД
  docker-compose up -d db

  # Установить зависимости локально (требуется Python 3.13+)
  pip install -e .

  # Сгенерировать промпты (с --db-host localhost)
  python -m tools.prompts.generate_chunk_prompt --first-id 1 --last-id 10 --db-host localhost -o prompts.jsonl

  # Обработать в DeepSeek (через браузер)

  # Импортировать (с --db-host localhost)
  python -m tools.import.import_chunks response.jsonl --dry-run --db-host localhost
  python -m tools.import.import_chunks response.jsonl --db-host localhost

  # Остановить БД
  docker-compose down

Подробнее см. в docs/chunking_manual.md
""",
    )
    parser.add_argument("--first-id", type=int, help="Первый ID feedback для экспорта (диапазон)")
    parser.add_argument(
        "--last-id",
        type=int,
        default=None,
        help="Последний ID feedback (по умолчанию: first-id + 19)",
    )
    parser.add_argument(
        "--ids",
        type=str,
        default=None,
        help="Список ID через запятую (например: 1,5,10,15)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Путь для сохранения JSONL файла (по умолчанию: вывод в stdout)",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Выводить только user_prompt (для ручного копирования)",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL, для запуска с хост-машины использовать localhost)",
    )

    args = parser.parse_args()

    # Определяем режим работы: либо --ids, либо --first-id
    use_ids = args.ids is not None

    if use_ids:
        # Режим: конкретные ID
        try:
            feedback_ids = [int(x.strip()) for x in args.ids.split(",") if x.strip()]
        except ValueError:
            print("Ошибка: некорректный формат --ids. Используйте: 1,5,10,15", file=sys.stderr)
            sys.exit(1)

        feedbacks = await fetch_feedbacks_by_ids(feedback_ids, args.db_host)

        # Проверяем какие ID не найдены
        found_ids = {fb.id for fb in feedbacks}
        missing_ids = set(feedback_ids) - found_ids
        if missing_ids:
            print(
                f"Предупреждение: не найдены feedbacks с ID: {sorted(missing_ids)}", file=sys.stderr
            )
    elif args.first_id is not None:
        # Режим: диапазон
        feedbacks = await fetch_feedbacks(args.first_id, args.last_id, args.db_host)
    else:
        print("Ошибка: укажите либо --first-id, либо --ids", file=sys.stderr)
        sys.exit(1)
    prompts = load_prompts()
    questions_map = load_questions_mapping()

    chunking_config = prompts.get("chunking", {})
    system_prompt = chunking_config.get("system", "")

    if not feedbacks:
        print("Не найдены отзывы в указанном диапазоне ID", file=sys.stderr)
        return

    print(f"Найдено отзывов: {len(feedbacks)}")

    all_outputs = build_output(feedbacks, questions_map, chunking_config)

    print(f"Сгенерировано промптов: {len(all_outputs)}")

    if args.raw:
        output = []
        output.append("=== SYSTEM PROMPT ===")
        output.append(system_prompt)
        output.append("\n=== FUNCTION SCHEMA ===")
        output.append(FUNCTION_SCHEMA)
        output.append("\n=== ИНСТРУКЦИЯ ===")
        output.append(
            "Верни результаты анализа для ВСЕХ указанных отзывов одним JSONL-файлом (по одной строке на каждый feedback_id и chunk_type)."
        )
        output.append(
            "Каждая строка должна содержать JSON с feedback_id, chunk_type и массивом chunks."
        )
        output.append("\n")
        output.append("=== JSONL ДАННЫЕ ===\n")

        for o in all_outputs:
            output.append(f"=== FEEDBACK_ID: {o['feedback_id']}, CHUNK_TYPE: {o['chunk_type']} ===")
            output.append("=== USER PROMPT ===")
            output.append(o["user_prompt"])
            output.append("\n" + "=" * 50 + "\n")

        result = "\n".join(output)
    else:
        output = []
        output.append("=== SYSTEM PROMPT ===")
        output.append(system_prompt)
        output.append("\n=== FUNCTION SCHEMA ===")
        output.append(FUNCTION_SCHEMA)
        output.append("\n=== ИНСТРУКЦИЯ ===")
        output.append(
            "Верни результаты анализа для ВСЕХ указанных отзывов одним JSONL-файлом (по одной строке на каждый feedback_id и chunk_type)."
        )
        output.append(
            "Каждая строка должна содержать JSON с feedback_id, chunk_type и массивом chunks."
        )
        output.append("\n=== JSONL ===\n")

        for o in all_outputs:
            output.append(json.dumps(o, ensure_ascii=False))

        result = "\n".join(output)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result)
        print(f"Сохранено в файл: {args.output}")
    else:
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
