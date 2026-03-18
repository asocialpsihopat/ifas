"""
Утилита для импорта чанков из ответа LLM в базу данных.

Использование:
    python -m tools.import.import_chunks response.jsonl
    python -m tools.import.import_chunks response.jsonl --dry-run

Ожидаемый формат JSONL:
    # Прямой формат:
    {"feedback_id": 1, "chunk_type": "praises", "chunks": [{"text": "...", "sentiment": 0.8, "topics": [...]}]}

    # Формат function calling:
    {"name": "analyze_chunks", "arguments": {"feedback_id": 1, "chunk_type": "praises", "chunks": [...]}}
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Chunk
from app.db.repositories import ChunkRepository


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


def parse_llm_response(response_json: str) -> tuple[list[dict], int | None, str | None]:
    """
    Парсит ответ LLM.

    Поддерживает два формата:
    1. Прямой формат:
       {"feedback_id": 1, "chunk_type": "praises", "chunks": [...]}

    2. Формат function calling:
       {"name": "analyze_chunks", "arguments": {"feedback_id": 1, "chunk_type": "praises", "chunks": [...]}}

    Returns:
        tuple: (chunks, feedback_id, chunk_type)
    """
    try:
        data = json.loads(response_json)
        if isinstance(data, dict):
            # Формат function calling: {"name": "...", "arguments": {...}}
            if "arguments" in data and isinstance(data["arguments"], dict):
                args = data["arguments"]
                return (
                    args.get("chunks", []),
                    args.get("feedback_id"),
                    args.get("chunk_type"),
                )
            # Прямой формат: {"feedback_id": ..., "chunk_type": ..., "chunks": ...}
            return data.get("chunks", []), data.get("feedback_id"), data.get("chunk_type")
        if isinstance(data, list):
            return data, None, None
        return [], None, None
    except json.JSONDecodeError:
        return [], None, None


async def import_chunks(
    jsonl_file: str,
    dry_run: bool = False,
    db_host: str | None = None,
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

        for raw_line in lines:
            line = raw_line.strip()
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

    session_maker = create_session_maker(db_host)

    chunks_created = 0
    chunks_deleted = 0

    for entry in entries_data:
        feedback_id = entry["feedback_id"]
        chunk_type = entry["chunk_type"]

        async with session_maker() as session:
            repo = ChunkRepository(session)

            existing_stmt = select(Chunk).where(
                Chunk.feedback_id == feedback_id, Chunk.chunk_type == chunk_type
            )
            result = await session.execute(existing_stmt)
            existing_chunks = result.scalars().all()

            for existing_chunk in existing_chunks:
                await session.delete(existing_chunk)
                chunks_deleted += 1

            await session.flush()

            chunks_data = []
            for chunk in entry["chunks"]:
                sentiment = chunk.get("sentiment", 0.0)
                if isinstance(sentiment, str):
                    sentiment = float(sentiment)

                chunks_data.append(
                    {
                        "feedback_id": feedback_id,
                        "text": chunk.get("text", ""),
                        "embedding": None,
                        "sentiment": sentiment,
                        "topics": chunk.get("topics", [])[:3],
                        "chunk_type": chunk_type,
                    }
                )

            if chunks_data:
                await repo.create_batch(chunks_data)
                chunks_created += len(chunks_data)

            await session.commit()

        print(
            f"Обработано feedback_id={feedback_id}, chunk_type={chunk_type}: создано {len(chunks_data)} чанков"
        )

    print(f"Удалено чанков: {chunks_deleted}")
    print(f"Создано чанков: {chunks_created}")


async def async_main():
    parser = argparse.ArgumentParser(
        description="Импортирует чанки из ответа LLM в базу данных",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Импорт чанков (сначала проверить в dry-run режиме)
  python -m tools.import.import_chunks response.jsonl --dry-run

  # Импорт в базу данных
  python -m tools.import.import_chunks response.jsonl

Ожидаемый формат JSONL:
  # Прямой формат:
  {"feedback_id": 1, "chunk_type": "praises", "chunks": [{"text": "...", "sentiment": 0.8, "topics": [...]}]}
  {"feedback_id": 1, "chunk_type": "problems", "chunks": [...]}
  {"feedback_id": 2, "chunk_type": "vibe", "chunks": [...]}

  # Формат function calling (также поддерживается):
  {"name": "analyze_chunks", "arguments": {"feedback_id": 1, "chunk_type": "praises", "chunks": [...]}}

Сценарии запуска:
  ----- Сценарий 1: Изнутри докер-контейнера -----
  # Поднять контейнер с базой данных
  docker-compose up -d db

  # Зайти в контейнер app
  docker-compose exec app bash

  # Сгенерировать промпты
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
    parser.add_argument("jsonl_file", help="Путь к JSONL файлу с ответами LLM")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать чанки без записи в БД",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL, для запуска с хост-машины использовать localhost)",
    )

    args = parser.parse_args()

    if not Path(args.jsonl_file).exists():
        print(f"Файл не найден: {args.jsonl_file}", file=sys.stderr)
        sys.exit(1)

    await import_chunks(
        args.jsonl_file,
        args.dry_run,
        args.db_host,
    )


def main():
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
