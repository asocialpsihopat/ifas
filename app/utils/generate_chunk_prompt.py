"""
Утилита для генерации промптов для LLM из базы данных.

Использование:
    python -m app.utils.generate_chunk_prompt --first-id 1
    python -m app.utils.generate_chunk_prompt --first-id 1 --last-id 10

Вывод в JSONL формате (stdout), каждый вопрос - отдельная строка.
"""

import argparse
import asyncio
import json
from pathlib import Path

import yaml
from sqlalchemy import select

from app.db.database import create_session_maker_for_worker
from app.db.models import RawFeedback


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
            "feedback_id": {"type": "number", "description": "ID отзыва из raw_feedbacks"},
            "chunk_type": {"type": "string", "description": "Тип чанка: похвала, проблема, предложение, решение, философия"},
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


def get_questions_mapping() -> dict:
    return {
        "Что такое «Бессонница» для вас?": "философия",
        "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?": "похвала",
        "Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?": "проблема",
        "Есть ли у вас новые идеи для фестиваля на следующий год?": "предложение",
        "Есть ли у вас понимание, как именно можно решить обозначенные вами проблемы или претворить в жизнь новую идею?": "решение",
    }


def load_prompts() -> dict:
    prompts_path = Path("config/prompts.yaml")
    if prompts_path.exists():
        with open(prompts_path) as f:
            return yaml.safe_load(f) or {}
    return {}


async def fetch_feedbacks(first_id: int, last_id: int | None) -> list[RawFeedback]:
    session_maker = create_session_maker_for_worker()

    if last_id is None:
        last_id = first_id + 19

    async with session_maker() as session:
        stmt = (
            select(RawFeedback)
            .where(RawFeedback.id >= first_id, RawFeedback.id <= last_id)
            .order_by(RawFeedback.id)
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())


async def main():
    parser = argparse.ArgumentParser(description="Генерирует промпты для LLM из базы данных")
    parser.add_argument(
        "--first-id", type=int, required=True, help="Первый ID feedback для экспорта"
    )
    parser.add_argument(
        "--last-id",
        type=int,
        default=None,
        help="Последний ID feedback (по умолчанию: first-id + 19)",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Выводить только user_prompt (для ручного копирования)",
    )

    args = parser.parse_args()

    prompts = load_prompts()
    questions_map = get_questions_mapping()

    chunking_config = prompts.get("chunking", {})
    system_prompt = chunking_config.get("system", "")

    feedbacks = await fetch_feedbacks(args.first_id, args.last_id)
    if not feedbacks:
        print("Не найдены отзывы в указанном диапазоне ID", file=__import__("sys").stderr)
        return

    print(f"Найдено отзывов: {len(feedbacks)}")

    all_outputs = []

    for feedback in feedbacks:
        answers = feedback.answers

        for question, chunk_type in questions_map.items():
            answer = answers.get(question, "")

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

    print(f"Сгенерировано промптов: {len(all_outputs)}")

    if args.raw:
        print("=== SYSTEM PROMPT ===")
        print(system_prompt)
        print("\n=== FUNCTION SCHEMA ===")
        print(FUNCTION_SCHEMA)
        print("\n=== ИНСТРУКЦИЯ ===")
        print(
            "Верни результаты анализа для ВСЕХ указанных отзывов одним JSONL-файлом (по одной строке на каждый feedback_id и chunk_type)."
        )
        print("Каждая строка должна содержать JSON с feedback_id, chunk_type и массивом chunks.")
        print("\n")
        print("=== JSONL ДАННЫЕ ===\n")

        for output in all_outputs:
            print(
                f"=== FEEDBACK_ID: {output['feedback_id']}, CHUNK_TYPE: {output['chunk_type']} ==="
            )
            print("=== USER PROMPT ===")
            print(output["user_prompt"])
            print("\n" + "=" * 50 + "\n")
    else:
        print("=== SYSTEM PROMPT ===")
        print(system_prompt)
        print("\n=== FUNCTION SCHEMA ===")
        print(FUNCTION_SCHEMA)
        print("\n=== ИНСТРУКЦИЯ ===")
        print(
            "Верни результаты анализа для ВСЕХ указанных отзывов одним JSONL-файлом (по одной строке на каждый feedback_id и chunk_type)."
        )
        print("Каждая строка должна содержать JSON с feedback_id, chunk_type и массивом chunks.")
        print("\n=== JSONL ===\n")

        for output in all_outputs:
            print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
