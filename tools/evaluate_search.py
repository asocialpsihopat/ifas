#!/usr/bin/env python3
"""
Инструмент для ручной оценки качества гибридного поиска.

Usage:
    python tools/evaluate_search.py --query "ваш запрос" [опции]

Options:
    --query TEXT        Текст запроса (обязательно)
    --mode MODE        analytics или quick (по умолчанию analytics)
    --type TYPE       Тип чанка: praise, problem, solution, proposal, personal
    --sentiment-min MIN  Минимальный сентимент (-1..1)
    --sentiment-max MAX  Максимальный сентимент (-1..1)
    --year YEAR       Год отзыва
    --verbose        Выводить полный текст чанка
    --output FILE     Сохранить результаты в JSON

Examples:
    python tools/evaluate_search.py --query "атмосфера на фестивале"
    python tools/evaluate_search.py --query "проблемы с организацией" --type problem
    python tools/evaluate_search.py --query "музыка" --verbose --output results.json
"""

import argparse
import asyncio
import json
from pathlib import Path

from app.core.config import get_app_settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.db.database import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
    get_session_maker,
)
from app.db.repositories.repositories import ChunkRepository
from app.services.bm25_index import BM25Index
from app.services.chunking import EmbeddingService


async def main():  # noqa: PLR0915
    parser = argparse.ArgumentParser(description="Инструмент для оценки качества гибридного поиска")
    parser.add_argument("--query", required=True, help="Текст запроса")
    parser.add_argument(
        "--mode", default="analytics", choices=["analytics", "quick"], help="Режим поиска"
    )
    parser.add_argument("--type", help="Тип чанка (praise/problem/solution/proposal/personal)")
    parser.add_argument("--sentiment-min", type=float, help="Минимальный сентимент")
    parser.add_argument("--sentiment-max", type=float, help="Максимальный сентимент")
    parser.add_argument("--year", type=int, help="Год отзыва")
    parser.add_argument("--verbose", action="store_true", help="Выводить полный текст")
    parser.add_argument("--output", help="Путь для сохранения JSON")
    parser.add_argument("--db-host", help="Хост PostgreSQL (переопределяет настройки)")
    parser.add_argument("--db-port", type=int, help="Порт PostgreSQL (переопределяет настройки)")

    args = parser.parse_args()

    configure_logging()
    logger = get_logger(__name__)

    # Создание session_maker с возможностью переопределения хоста/порта
    if args.db_host or args.db_port:
        # Получаем настройки для user/password/db
        settings = get_settings()

        # Используем переопределённые значения или из настроек
        host = args.db_host if args.db_host else settings.postgres_host
        port = args.db_port if args.db_port else settings.postgres_port

        # Конструируем кастомный URL
        database_url = f"postgresql+asyncpg://{settings.postgres_user}:{settings.postgres_password}@{host}:{port}/{settings.postgres_db}"

        # Получаем конфигурацию движка
        app_settings = get_app_settings()
        db_config = app_settings.database

        # Создаём кастомный движок
        engine = create_async_engine(
            database_url,
            pool_size=db_config.get("pool_size", 10),
            max_overflow=db_config.get("max_overflow", 20),
            pool_timeout=db_config.get("pool_timeout", 30),
            pool_recycle=db_config.get("pool_recycle", 3600),
            echo=db_config.get("echo", False),
        )
        session_maker = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        logger.info("using_custom_db_connection", host=host, port=port)
    else:
        session_maker = get_session_maker()

    bm25_index = BM25Index(session_maker)

    # Строим индекс если ещё не готов
    if not bm25_index.corpus:
        await bm25_index.build_index()

    async with session_maker() as session:
        chunk_repo = ChunkRepository(session)
        embedding_service = EmbeddingService()

        from app.services.search_service import SearchService

        search_service = SearchService(
            chunk_repository=chunk_repo,
            bm25_index=bm25_index,
            embedding_service=embedding_service,
        )

        filters = {}
        if args.type:
            filters["chunk_type"] = args.type
        if args.sentiment_min is not None:
            filters["sentiment_min"] = args.sentiment_min
        if args.sentiment_max is not None:
            filters["sentiment_max"] = args.sentiment_max
        if args.year:
            filters["year"] = args.year

        result = await search_service.search(
            query=args.query,
            session=session,
            mode=args.mode,
            top_k=20,
            filters=filters,
        )

    # Вывод результатов
    print(f"\nЗапрос: {args.query}")
    print(f"Режим: {args.mode}")
    if filters:
        print(f"Фильтры: {filters}")
    print(f"Всего найдено: {result.total_count}")
    print("-" * 80)

    output_data = {
        "query": args.query,
        "mode": args.mode,
        "filters": filters,
        "total_count": result.total_count,
        "items": [],
    }

    for i, item in enumerate(result.items[:20], 1):
        text_preview = item["text"] if args.verbose else item["text"][:100] + "..."
        print(
            f"{i:2}. score={item['score']:.4f} | {item['chunk_type']:8} | "
            f"sent={item['sentiment']:+.2f} | {item['feedback_id']}"
        )
        print(f"    {text_preview}")
        if item["topics"]:
            print(f"    темы: {', '.join(item['topics'])}")
        print()

        output_data["items"].append(
            {
                "rank": i,
                "score": item["score"],
                "chunk_type": item["chunk_type"],
                "sentiment": item["sentiment"],
                "text": item["text"],
                "topics": item["topics"],
                "feedback_id": item["feedback_id"],
            }
        )

    # Сохранение в JSON
    if args.output:
        output_path = Path(args.output)
        output_path.write_text(json.dumps(output_data, ensure_ascii=False, indent=2))
        print(f"Результаты сохранены: {output_path}")

    logger.info("search_evaluation_completed", query=args.query, total=result.total_count)


if __name__ == "__main__":
    asyncio.run(main())
