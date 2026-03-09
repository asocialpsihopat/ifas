"""
Утилита для генерации промптов для LLM из CSV файла.

Использование:
    python -m app.utils.generate_chunk_prompt sample.csv
    python -m app.utils.generate_chunk_prompt sample.csv --year 2025

Вывод в JSONL формате (stdout), каждый вопрос - отдельная строка.
"""

import argparse
import csv
import json
from pathlib import Path

import yaml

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
            "text": {"type": "string"},
            "sentiment": {"type": "number", "description": "Оценка от -1 (очень негативная) до 1 (очень позитивная)"},
            "topics": {"type": "array", "items": {"type": "string"}, "description": "До 3 тем на русском языке"}
          },
          "required": ["text", "sentiment", "topics"]
        }
      }
    },
    "required": ["chunks"]
  }
}

Вызови функцию analyze_chunks с результатами анализа."""


def get_csv_questions_mapping() -> dict:
    return {
        "Что такое «Бессонница» для вас?": "philosophy",
        "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?": "praise",
        "Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?": "problems",
        "Есть ли у вас новые идеи для фестиваля на следующий год?": "ideas",
    }


def load_prompts() -> dict:
    prompts_path = Path("config/prompts.yaml")
    if prompts_path.exists():
        with open(prompts_path) as f:
            return yaml.safe_load(f) or {}
    return {}


def generate_prompts(csv_file: str, year: int | None = None) -> None:
    """Генерирует промпты для всех вопросов из CSV файла."""
    prompts = load_prompts()
    questions_map = get_csv_questions_mapping()

    with open(csv_file, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row_num, row in enumerate(reader, start=1):
            if year and int(row.get(" год", year)) != year:
                continue

            answers = dict(row)

            for question, qtype in questions_map.items():
                answer = answers.get(question, "")

                if qtype == "philosophy":
                    config = prompts.get("philosophy", {})
                else:
                    config = prompts.get("chunking", {})

                system_prompt = config.get("system", "")
                user_template = config.get("user_template", "")

                if qtype == "philosophy":
                    user_prompt = user_template.format(answer=answer)
                else:
                    user_prompt = user_template.format(question=question, answer=answer)

                output = {
                    "row": row_num,
                    "question_type": qtype,
                    "question": question,
                    "answer": answer,
                    "system_prompt": system_prompt,
                    "user_prompt": user_prompt,
                }

                print(json.dumps(output, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="Генерирует промпты для LLM из CSV файла")
    parser.add_argument("csv_file", help="Путь к CSV файлу")
    parser.add_argument("--year", type=int, default=None, help="Фильтр по году")
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Выводить только user_prompt (для ручного копирования)",
    )

    args = parser.parse_args()

    prompts = load_prompts()
    questions_map = get_csv_questions_mapping()

    # Собираем все JSONL данные для вывода
    all_outputs = []
    first_system_prompt = None
    first_function_schema_printed = False
    first_user_prompt = None

    with open(args.csv_file, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        row_count = 0

        for row in reader:
            row_count += 1
            if args.year and int(row.get(" год", 0)) != args.year:
                continue

            answers = dict(row)

            for question, qtype in questions_map.items():
                answer = answers.get(question, "")

                if qtype == "philosophy":
                    config = prompts.get("philosophy", {})
                else:
                    config = prompts.get("chunking", {})

                system_prompt = config.get("system", "")
                user_template = config.get("user_template", "")

                if qtype == "philosophy":
                    user_prompt = user_template.format(answer=answer)
                else:
                    user_prompt = user_template.format(question=question, answer=answer)

                # Сохраняем первый system_prompt для --raw режима
                if first_system_prompt is None:
                    first_system_prompt = system_prompt
                    first_user_prompt = user_prompt

                # Для JSONL режима: только user_prompt (без system_prompt в JSON)
                output = {
                    "row": row_count,
                    "question_type": qtype,
                    "question": question,
                    "answer": answer,
                    "user_prompt": user_prompt,
                }
                all_outputs.append(output)

    # Вывод в зависимости от режима
    if args.raw:
        # --raw режим: system_prompt + function schema + user prompts
        print("=== SYSTEM PROMPT ===")
        print(first_system_prompt)
        print("\n=== FUNCTION SCHEMA ===")
        print(FUNCTION_SCHEMA)
        print("\n")

        for output in all_outputs:
            print("=== USER PROMPT ===")
            print(output["user_prompt"])
            print("\n" + "=" * 50 + "\n")
    else:
        # JSONL режим: function schema + JSONL данные
        print("=== FUNCTION SCHEMA ===")
        print(FUNCTION_SCHEMA)
        print("\n=== JSONL ===\n")

        for output in all_outputs:
            print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
