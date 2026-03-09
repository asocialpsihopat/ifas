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

                if args.raw:
                    if row_count == 1 and list(questions_map.keys()).index(question) == 0:
                        print("=== FUNCTION SCHEMA ===")
                        print(FUNCTION_SCHEMA)
                        print("\n")
                    print("=== USER PROMPT ===")
                    print(user_prompt)
                    print("\n" + "=" * 50 + "\n")
                else:
                    combined_system = system_prompt + "\n\n" + FUNCTION_SCHEMA
                    output = {
                        "row": row_count,
                        "question_type": qtype,
                        "question": question,
                        "answer": answer,
                        "system_prompt": combined_system,
                        "user_prompt": user_prompt,
                    }
                    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
