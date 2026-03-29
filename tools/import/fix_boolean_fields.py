"""
Утилита для исправления булевых полей first_time и willing_to_help.

ИСПОЛЬЗУЕТ SourceFeedback ТОЛЬКО ДЛЯ МИГРАЦИИ.

ВНИМАНИЕ: SourceFeedback - архивная таблица. Этот tool предназначен
для разовой миграции данных из архива в Feedback.first_time и
Feedback.willing_to_help. После миграции этот tool не нужен.

Использование:
    python -m tools.import.fix_boolean_fields --dry-run
    python -m tools.import.fix_boolean_fields --apply
    python -m tools.import.fix_boolean_fields --apply --db-host localhost

По умолчанию выполняется в режиме dry-run (только показывает изменения).
"""

import argparse
import asyncio
import re
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Feedback, SourceFeedback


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


async def fix_boolean_fields(db_host: str | None = None, dry_run: bool = True) -> None:
    """
    Исправляет булевы поля first_time и willing_to_help в feedbacks.

    ВАЖНО: Этот tool читает из SourceFeedback - архивной таблицы.
    Предназначен только для разовой миграции данных.
    """
    print("ВНИМАНИЕ: Этот tool читает из архивной таблицы SourceFeedback.")
    print("Предназначен только для разовой миграции данных.\n")

    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        stmt = select(Feedback)
        result = await session.execute(stmt)
        feedbacks = result.scalars().all()

        print(f"Найдено записей feedbacks: {len(feedbacks)}")

        fixed_count = 0
        error_count = 0

        for feedback in feedbacks:
            raw_stmt = select(SourceFeedback).where(SourceFeedback.id == feedback.source_id)
            raw_result = await session.execute(raw_stmt)
            raw_feedback = raw_result.scalar_one_or_none()

            if not raw_feedback:
                print(
                    f"Ошибка: не найден source_feedback {feedback.source_id} для feedback {feedback.id}",
                    file=sys.stderr,
                )
                error_count += 1
                continue

            answers = raw_feedback.answers or {}

            first_time_str = answers.get("Вы были первый раз на «Бессоннице»?")
            new_first_time = None
            if first_time_str:
                new_first_time = first_time_str.strip().lower() == "да"

            willing_to_help_str = answers.get(
                "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?"
            )
            new_willing_to_help = None
            if willing_to_help_str:
                new_willing_to_help = willing_to_help_str.strip().lower() == "да"

            needs_update = (
                feedback.first_time != new_first_time
                or feedback.willing_to_help != new_willing_to_help
            )

            if needs_update:
                if dry_run:
                    print(
                        f"[DRY RUN] feedback {feedback.id}: "
                        f"first_time: {feedback.first_time} -> {new_first_time}, "
                        f"willing_to_help: {feedback.willing_to_help} -> {new_willing_to_help}"
                    )
                else:
                    feedback.first_time = new_first_time
                    feedback.willing_to_help = new_willing_to_help
                    print(
                        f"Исправлено feedback {feedback.id}: "
                        f"first_time={new_first_time}, willing_to_help={new_willing_to_help}"
                    )
                fixed_count += 1

        if not dry_run:
            await session.commit()

        mode = "DRY RUN" if dry_run else "ПРИМЕНЕНО"
        print(f"\n[{mode}] Исправлено: {fixed_count}, ошибок: {error_count}")


async def main():
    parser = argparse.ArgumentParser(
        description="Исправляет булевы поля first_time и willing_to_help в feedbacks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
ВНИМАНИЕ: Этот tool читает из архивной таблицы SourceFeedback.
Предназначен только для разовой миграции данных.

По умолчанию выполняется в режиме dry-run (только показывает изменения).
Для применения изменений используйте флаг --apply.

Примеры:
  # Проверить какие изменения будут сделаны (режим по умолчанию)
  python -m tools.import.fix_boolean_fields

  # То же самое, но явно
  python -m tools.import.fix_boolean_fields --dry-run

  # Применить изменения
  python -m tools.import.fix_boolean_fields --apply

  # Применить изменения с кастомным хостом БД
  python -m tools.import.fix_boolean_fields --apply --db-host localhost

Сценарии запуска:
  ----- Сценарий 1: Изнутри докер-контейнера -----
  docker-compose exec app python -m tools.import.fix_boolean_fields --apply

  ----- Сценарий 2: С хост-машины -----
  docker-compose up -d db
  pip install -e .
  python -m tools.import.fix_boolean_fields --apply --db-host localhost
  docker-compose down
""",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Показать изменения без записи в БД (по умолчанию)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Применить изменения в БД",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default=None,
        help="Хост БД (по умолчанию: из DATABASE_URL)",
    )

    args = parser.parse_args()

    dry_run = not args.apply

    await fix_boolean_fields(args.db_host, dry_run)


if __name__ == "__main__":
    asyncio.run(main())
