"""
Утилита для импорта чанков из ответа LLM в базу данных.

Использование:
    python -m app.utils.import_chunks response.jsonl --feedback-id 1
    python -m app.utils.import_chunks response.jsonl --feedback-id 1 --dry-run

Ожидаемый формат JSONL (ответ от function calling):
    {"chunks": [{"text": "...", "sentiment": 0.8, "topics": [...], "chunk_type": "похвала"}]}
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from app.db.database import create_session_maker_for_worker
from app.db.repositories import ChunkRepository


def parse_llm_response(response_json: str) -> list[dict]:
    """
    Парсит ответ LLM из function calling.

    Ожидает JSON объект с полем "chunks":
    - text: текст чанка
    - sentiment: число от -1 до 1
    - topics: массив тем на русском языке

    Поддерживает два формата:
    1. {"chunks": [...]}
    2. {"name": "analyze_chunks", "arguments": {"chunks": [...]}}
    """
    try:
        data = json.loads(response_json)
        if isinstance(data, dict):
            # Формат DeepSeek function calling: {"name": "...", "arguments": {"chunks": [...]}}
            if "arguments" in data and isinstance(data["arguments"], dict):
                return data["arguments"].get("chunks", [])
            # Прямой формат: {"chunks": [...]}
            return data.get("chunks", [])
        if isinstance(data, list):
            return data
        return []
    except json.JSONDecodeError:
        return []


async def import_chunks(
    jsonl_file: str,
    feedback_id: int,
    question: str,
    question_type: str,
    dry_run: bool = False,
) -> None:
    """
    Импортирует чанки из JSON/JSONL файла в базу данных.

    Поддерживает:
    - JSONL формат (по одному JSON на строку)
    - Одиночный JSON объект
    """
    chunks_data = []

    with open(jsonl_file, encoding="utf-8") as f:
        content = f.read().strip()
        if not content:
            print("Файл пустой", file=sys.stderr)
            return

        # Пробуем JSONL формат (несколько объектов, по одному на строку)
        lines = content.split("\n")
        has_jsonl = False

        for line in lines:
            line = line.strip()
            if not line:
                continue

            parsed = parse_llm_response(line)
            if parsed:
                chunks_data.extend(parsed)
                has_jsonl = True

        # Если не удалось распарсить как JSONL, пробуем как одиночный JSON
        if not has_jsonl and not chunks_data:
            parsed = parse_llm_response(content)
            if parsed:
                chunks_data.extend(parsed)

    if not chunks_data:
        print("Не удалось распарсить чанки из файла", file=sys.stderr)
        return

    print(f"Найдено чанков: {len(chunks_data)}")

    if dry_run:
        print("\n[DRY RUN] Чанки, которые будут созданы:")
        for i, chunk in enumerate(chunks_data, 1):
            print(f"\n--- Чанк {i} ---")
            print(f"  text: {chunk.get('text', '')[:100]}...")
            print(f"  sentiment: {chunk.get('sentiment', 0.0)}")
            print(f"  topics: {chunk.get('topics', [])}")
            print(f"  type: {chunk.get('chunk_type', question_type)}")
        return

    session_maker = create_session_maker_for_worker()

    QUESTION_TYPE_TO_CHUNK_TYPE = {
        "philosophy": "философия",
        "praise": "похвала",
        "problems": "проблема",
        "ideas": "идея",
        "general": "общее",
    }

    async with session_maker() as session:
        chunk_repo = ChunkRepository(session)

        chunk_type = QUESTION_TYPE_TO_CHUNK_TYPE.get(question_type, "общее")

        chunks_to_create = []
        for chunk in chunks_data:
            sentiment = chunk.get("sentiment", 0.0)
            if isinstance(sentiment, str):
                sentiment = float(sentiment)

            chunks_to_create.append(
                {
                    "raw_feedback_id": feedback_id,
                    "text": chunk.get("text", ""),
                    "embedding": None,
                    "sentiment": sentiment,
                    "topics": chunk.get("topics", [])[:3],
                    "chunk_type": chunk_type,
                    "chunk_metadata": {
                        "question": question,
                        "question_type": question_type,
                    },
                }
            )

        created = await chunk_repo.create_batch(chunks_to_create)
        await session.commit()

        print(f"Успешно создано чанков: {len(created)}")


async def async_main():
    parser = argparse.ArgumentParser(description="Импортирует чанки из ответа LLM в базу данных")
    parser.add_argument("jsonl_file", help="Путь к JSONL файлу с ответами LLM")
    parser.add_argument(
        "--feedback-id",
        type=int,
        required=True,
        help="ID feedback для связки чанков",
    )
    parser.add_argument(
        "--question",
        type=str,
        default="",
        help="Вопрос (для метаданных)",
    )
    parser.add_argument(
        "--question-type",
        type=str,
        default="general",
        help="Тип вопроса (philosophy/praise/problems/ideas)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать чанки без записи в БД",
    )

    args = parser.parse_args()

    if not Path(args.jsonl_file).exists():
        print(f"Файл не найден: {args.jsonl_file}", file=sys.stderr)
        sys.exit(1)

    await import_chunks(
        args.jsonl_file,
        args.feedback_id,
        args.question,
        args.question_type,
        args.dry_run,
    )


def main():
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
