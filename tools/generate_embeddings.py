#!/usr/bin/env python3
"""
Скрипт для генерации эмбеддингов для чанков без векторных представлений.

Используется для заполнения поля embedding в таблице chunks.
Полезно для тестовых баз данных, где эмбеддинги не были сгенерированы автоматически.

Usage:
    python tools/generate_embeddings.py [опции]

Options:
    --db-host HOST      Хост PostgreSQL (переопределяет настройки)
    --db-port PORT      Порт PostgreSQL (переопределяет настройки)
    --batch-size INT   Размер батча для обработки (по умолчанию 32)
    --limit INT        Ограничение количества чанков (для тестов)
    --verbose           Подробный вывод
"""

import asyncio
import time

from sqlalchemy import select

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.database import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from app.db.models import Chunk
from app.services.chunking import EmbeddingService

logger = get_logger(__name__)


async def main() -> None:  # noqa: PLR0912, PLR0915
    """Основная функция скрипта."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Генерация эмбеддингов для чанков без векторных представлений"
    )
    parser.add_argument("--db-host", help="Хост PostgreSQL (переопределяет настройки)")
    parser.add_argument("--db-port", type=int, help="Порт PostgreSQL (переопределяет настройки)")
    parser.add_argument("--batch-size", type=int, default=32, help="Размер батча для обработки")
    parser.add_argument("--limit", type=int, help="Ограничение количества чанков (для тестов)")
    parser.add_argument("--verbose", action="store_true", help="Подробный вывод")

    args = parser.parse_args()

    configure_logging()

    # Создание session_maker
    settings = get_settings()

    if args.db_host or args.db_port:
        host = args.db_host if args.db_host else settings.postgres_host
        port = args.db_port if args.db_port else settings.postgres_port
        database_url = f"postgresql+asyncpg://{settings.postgres_user}:{settings.postgres_password}@{host}:{port}/{settings.postgres_db}"
        engine = create_async_engine(database_url, echo=False)
        session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        logger.info("using_custom_db_connection", host=host, port=port)
    else:
        from app.db.database import get_session_maker

        session_maker = get_session_maker()

    # Получаем список чанков без эмбеддингов
    async with session_maker() as session:
        query = (
            select(Chunk.id, Chunk.text)
            .where(Chunk.embedding.is_(None))
            .limit(args.limit if args.limit else 999999)
        )
        result = await session.execute(query)
        chunks_to_process = result.all()

    total_chunks = len(chunks_to_process)
    print(f"Найдено чанков без эмбеддингов: {total_chunks}")

    if total_chunks == 0:
        print("Все чанки уже имеют эмбеддинги!")
        return

    # Обрабатываем чанки
    embedding_service = EmbeddingService()
    updated_count = 0
    failed_count = 0
    commit_interval = 100  # Коммитим каждые 100 чанков

    start_time = time.time()

    async with session_maker() as session:
        for i, chunk_data in enumerate(chunks_to_process, 1):
            chunk_id = chunk_data.id
            chunk_text = chunk_data.text

            if args.verbose:
                print(f"Обработка {i}/{total_chunks}: chunk_id={chunk_id}")

            try:
                # Генерируем эмбеддинг
                embedding = await embedding_service.embed_text(chunk_text)

                if embedding:
                    # Получаем свежий чанк в текущей сессии
                    chunk = await session.get(Chunk, chunk_id)
                    if chunk:
                        chunk.embedding = embedding
                        await session.flush()
                        updated_count += 1
                    else:
                        logger.warning("chunk_not_found", chunk_id=chunk_id)
                        failed_count += 1
                else:
                    logger.warning("embedding_is_none", chunk_id=chunk_id)
                    failed_count += 1

            except Exception as e:
                logger.error("chunk_processing_failed", chunk_id=chunk_id, error=str(e))
                failed_count += 1

            # Коммитим каждые commit_interval чанков
            if i % commit_interval == 0:
                await session.commit()
                if not args.verbose:
                    print(f"Прогресс: {i}/{total_chunks}")

    # Финальный коммит
    try:
        await session.commit()
        logger.info("final_commit_completed")
    except Exception as commit_err:
        logger.error("final_commit_failed", error=str(commit_err))
        await session.rollback()

    elapsed_time = time.time() - start_time

    elapsed_time = time.time() - start_time

    print(f"\nГенерация завершена за {elapsed_time:.1f} сек")
    print(f"Обновлено: {updated_count}")
    print(f"Ошибок: {failed_count}")
    print(f"Пропущено (уже есть): {total_chunks - updated_count - failed_count}")


if __name__ == "__main__":
    asyncio.run(main())
