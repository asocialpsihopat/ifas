"""
Скрипт миграции данных из таблицы feedback_chunking_stats в feedback_batches.

Переносит все существующие записи статистики в новую таблицу батчей.
Все записи помечаются как COMPLETED, так как это исторические данные.

Usage:
    # Dry run - показать что будет сделано
    python -m tools.migrate_batches --dry-run

    # Реальная миграция
    python -m tools.migrate_batches

    # С указанием БД
    python -m tools.migrate_batches --db-url postgresql://user:pass@localhost/ifas
"""

import argparse
import asyncio
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.logging import get_logger
from app.db.models import FeedbackBatch, FeedbackChunkingStats

logger = get_logger(__name__)


def parse_args() -> argparse.Namespace:
    """Парсит аргументы командной строки."""
    parser = argparse.ArgumentParser(
        description="Миграция данных из feedback_chunking_stats в feedback_batches",
    )
    parser.add_argument(
        "--db-url",
        type=str,
        default=None,
        help="URL подключения к БД (например, postgresql://user:pass@localhost/ifas)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать что будет сделано без реальных изменений",
    )
    return parser.parse_args()


def get_db_url(db_url: str | None) -> str:
    """Получает URL БД из аргумента или переменной окружения."""
    if db_url:
        return db_url

    import os

    db_url = os.environ.get("DATABASE_URL")
    if db_url:
        # Преобразуем в async URL если нужно
        if db_url.startswith("postgresql://"):
            db_url = db_url.replace("postgresql://", "postgresql+async://", 1)
        return db_url

    raise ValueError("Необходимо указать --db-url или установить DATABASE_URL")


async def migrate_batches(db_url: str, dry_run: bool) -> None:
    """Переносит данные из старой таблицы в новую."""
    engine = create_async_engine(db_url, echo=False)

    async with engine.begin() as conn:
        # Проверяем существование старой таблицы
        from sqlalchemy import text

        result = await conn.execute(
            text(
                "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'feedback_chunking_stats')"
            )
        )
        old_table_exists = result.scalar()

        if not old_table_exists:
            logger.warning("old_table_not_found", table="feedback_chunking_stats")
            return

        # Получаем все записи из старой таблицы
        result = await conn.execute(
            select(FeedbackChunkingStats).order_by(FeedbackChunkingStats.id)
        )
        old_batches = result.scalars().all()

        if not old_batches:
            logger.info("no_old_batches_to_migrate")
            return

        logger.info(
            "migration_started",
            total_batches=len(old_batches),
            dry_run=dry_run,
        )

        migrated_count = 0

        for old_batch in old_batches:
            # Создаём новую запись
            new_batch = FeedbackBatch(
                feedback_ids=old_batch.feedback_ids,
                batch_count=old_batch.batch_count,
                stage=old_batch.stage,
                status="COMPLETED",  # Исторические данные завершены
                llm_request_id=old_batch.llm_request_id,
                model=old_batch.model,
                provider=old_batch.provider,
                duration_ms=old_batch.duration_ms,
                prompt_tokens=old_batch.prompt_tokens,
                completion_tokens=old_batch.completion_tokens,
                reasoning_tokens=old_batch.reasoning_tokens,
                total_tokens=old_batch.total_tokens,
                cost=old_batch.cost,
                reasoning_text=old_batch.reasoning_text,
                created_at=old_batch.created_at,
                completed_at=old_batch.created_at,  # Для исторических данных
            )

            if not dry_run:
                conn.add(new_batch)

            migrated_count += 1

            if migrated_count % 100 == 0:
                logger.info(
                    "migration_progress",
                    migrated=migrated_count,
                    total=len(old_batches),
                )

        if not dry_run:
            await conn.commit()
            logger.info("migration_completed", migrated=migrated_count)
        else:
            logger.info(
                "dry_run_completed",
                would_migrate=migrated_count,
            )

    await engine.dispose()


async def main() -> None:
    """Точка входа."""
    args = parse_args()
    db_url = get_db_url(args.db_url)

    await migrate_batches(db_url, args.dry_run)


if __name__ == "__main__":
    asyncio.run(main())
