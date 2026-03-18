"""
Утилита для исправления булевых полей first_time и willing_to_help из CSV.

Использование:
    python -m tools.import.import_boolean_from_csv sample.csv --dry-run
    python -m tools.import.import_boolean_from_csv sample.csv --apply
    python -m tools.import.import_boolean_from_csv sample.csv --apply --db-host localhost

По умолчанию выполняется в режиме dry-run (только показывает изменения).
"""

import argparse
import asyncio
import csv
import re
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import Feedback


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


def parse_csv(csv_path: str) -> list[dict]:
    """Читает CSV и возвращает список записей с first_time и willing_to_help."""
    results = []

    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Колонка: "Вы были первый раз на «Бессоннице»?"
            first_time_str = row.get("Вы были первый раз на «Бессоннице»?", "")
            first_time = None
            if first_time_str and first_time_str.strip():
                first_time = first_time_str.strip().lower() == "да"

            # Колонка: "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?"
            willing_to_help_str = row.get(
                "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?",
                "",
            )
            willing_to_help = None
            if willing_to_help_str and willing_to_help_str.strip():
                willing_to_help = willing_to_help_str.strip().lower() == "да"

            results.append(
                {
                    "first_time": first_time,
                    "willing_to_help": willing_to_help,
                }
            )

    return results


async def import_boolean_from_csv(
    csv_path: str,
    db_host: str | None = None,
    dry_run: bool = True,
) -> None:
    csv_records = parse_csv(csv_path)
    print(f"Прочитано записей из CSV: {len(csv_records)}")

    session_maker = create_session_maker(db_host)

    async with session_maker() as session:
        # Получаем все feedbacks, отсортированные по id
        stmt = select(Feedback).order_by(Feedback.id)
        result = await session.execute(stmt)
        feedbacks = result.scalars().all()

        print(f"Найдено записей в БД: {len(feedbacks)}")

        if len(csv_records) != len(feedbacks):
            print(
                f"ВНИМАНИЕ: количество записей в CSV ({len(csv_records)}) != количеству в БД ({len(feedbacks)})",
                file=sys.stderr,
            )

        fixed_count = 0

        for i, feedback in enumerate(feedbacks):
            if i >= len(csv_records):
                break

            csv_record = csv_records[i]
            new_first_time = csv_record["first_time"]
            new_willing_to_help = csv_record["willing_to_help"]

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
        print(f"\n[{mode}] Исправлено: {fixed_count}")


async def main():
    parser = argparse.ArgumentParser(
        description="Импортирует булевы поля first_time и willing_to_help из CSV в feedbacks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
По умолчанию выполняется в режиме dry-run (только показывает изменения).
Для применения изменений используйте флаг --apply.

Примеры:
  # Проверить какие изменения будут сделаны (режим по умолчанию)
  python -m tools.import.import_boolean_from_csv sample.csv

  # То же самое, но явно
  python -m tools.import.import_boolean_from_csv sample.csv --dry-run

  # Применить изменения
  python -m tools.import.import_boolean_from_csv sample.csv --apply

  # Применить изменения с кастомным хостом БД
  python -m tools.import.import_boolean_from_csv sample.csv --apply --db-host localhost

Сценарии запуска:
  ----- Сценарий 1: Изнутри докер-контейнера -----
  docker-compose exec app python -m tools.import.import_boolean_from_csv /app/config/sample.csv --apply

  ----- Сценарий 2: С хост-машины -----
  docker-compose up -d db
  pip install -e .
  python -m tools.import.import_boolean_from_csv sample.csv --apply --db-host localhost
  docker-compose down
""",
    )
    parser.add_argument("csv_file", help="Путь к CSV файлу")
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

    if not Path(args.csv_file).exists():
        print(f"Файл не найден: {args.csv_file}", file=sys.stderr)
        sys.exit(1)

    dry_run = not args.apply
    await import_boolean_from_csv(args.csv_file, args.db_host, dry_run)


if __name__ == "__main__":
    asyncio.run(main())
