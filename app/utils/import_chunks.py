"""
Утилита для импорта чанков из ответа LLM в базу данных.

Использование:
    python -m app.utils.import_chunks response.jsonl
    python -m app.utils.import_chunks response.jsonl --dry-run

Ожидаемый формат JSONL:
    {"feedback_id": 1, "chunk_type": "похвала", "chunks": [{"text": "...", "sentiment": 0.8, "topics": [...]}]}
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from sqlalchemy import select

from app.db.database import create_session_maker_for_worker
from app.db.models import Chunk, Feedback
from app.db.repositories import ChunkRepository


def parse_llm_response(response_json: str) -> tuple[list[dict], int | None, str | None]:
    """
    Парсит ответ LLM из function calling.

    Ожидает JSON объект с полями:
    - feedback_id: ID отзыва из raw_feedbacks
    - chunk_type: тип чанка (похвала, проблема, предложение, решение, философия)
    - chunks: массив чанков

    Поддерживает два формата:
    1. {"feedback_id": ..., "chunk_type": ..., "chunks": [...]}
    2. {"name": "analyze_chunks", "arguments": {"feedback_id": ..., "chunk_type": ..., "chunks": [...]}}
    """
    try:
        data = json.loads(response_json)
        if isinstance(data, dict):
            if "arguments" in data and isinstance(data["arguments"], dict):
                return (
                    data["arguments"].get("chunks", []),
                    data["arguments"].get("feedback_id"),
                    data["arguments"].get("chunk_type"),
                )
            return data.get("chunks", []), data.get("feedback_id"), data.get("chunk_type")
        if isinstance(data, list):
            return data, None, None
        return [], None, None
    except json.JSONDecodeError:
        return [], None, None


async def import_chunks(
    jsonl_file: str,
    dry_run: bool = False,
) -> None:
    """
    Импортирует чанки из JSON/JSONL файла в базу данных.

    Поддерживает:
    - JSONL формат (несколько объектов, по одному на строку)
    - Одиночный JSON объект
    """
    entries_data = []

    with open(jsonl_file, encoding="utf-8") as f:
        content = f.read().strip()
        if not content:
            print("Файл пустой", file=sys.stderr)
            return

        lines = content.split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            chunks, feedback_id, chunk_type = parse_llm_response(line)
            if chunks and feedback_id and chunk_type:
                entries_data.append(
                    {
                        "feedback_id": feedback_id,
                        "chunk_type": chunk_type,
                        "chunks": chunks,
                    }
                )

    if not entries_data:
        print("Не удалось распарсить чанки из файла", file=sys.stderr)
        return

    print(f"Найдено записей для импорта: {len(entries_data)}")
    total_chunks = sum(len(entry["chunks"]) for entry in entries_data)
    print(f"Всего чанков: {total_chunks}")

    if dry_run:
        print("\n[DRY RUN] Чанки, которые будут созданы:")
        for entry in entries_data:
            print(
                f"\n=== feedback_id: {entry['feedback_id']}, chunk_type: {entry['chunk_type']} ==="
            )
            for i, chunk in enumerate(entry["chunks"], 1):
                print(f"  Чанк {i}: {chunk.get('text', '')[:80]}...")
                print(
                    f"    sentiment: {chunk.get('sentiment', 0.0)}, topics: {chunk.get('topics', [])}"
                )
        return

    session_maker = create_session_maker_for_worker()

    async with session_maker() as session:
        chunk_repo = ChunkRepository(session)

        raw_to_feedback_map = {}
        all_raw_ids = set(entry["feedback_id"] for entry in entries_data)

        stmt = select(Feedback).where(Feedback.raw_feedback_id.in_(all_raw_ids))
        result = await session.execute(stmt)
        feedbacks = result.scalars().all()

        for fb in feedbacks:
            raw_to_feedback_map[fb.raw_feedback_id] = fb.id

        chunks_to_create = []

        for entry in entries_data:
            raw_feedback_id = entry["feedback_id"]
            chunk_type = entry["chunk_type"]

            feedback_id = raw_to_feedback_map.get(raw_feedback_id)
            if not feedback_id:
                print(
                    f"Предупреждение: не найден feedback для raw_feedback_id={raw_feedback_id}, пропускаем",
                    file=sys.stderr,
                )
                continue

            for chunk in entry["chunks"]:
                sentiment = chunk.get("sentiment", 0.0)
                if isinstance(sentiment, str):
                    sentiment = float(sentiment)

                chunks_to_create.append(
                    {
                        "feedback_id": feedback_id,
                        "text": chunk.get("text", ""),
                        "embedding": None,
                        "sentiment": sentiment,
                        "topics": chunk.get("topics", [])[:3],
                        "chunk_type": chunk_type,
                    }
                )

        if chunks_to_create:
            created = await chunk_repo.create_batch(chunks_to_create)
            await session.commit()
            print(f"Успешно создано чанков: {len(created)}")
        else:
            print("Нет чанков для создания", file=sys.stderr)


async def async_main():
    parser = argparse.ArgumentParser(description="Импортирует чанки из ответа LLM в базу данных")
    parser.add_argument("jsonl_file", help="Путь к JSONL файлу с ответами LLM")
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
        args.dry_run,
    )


def main():
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
