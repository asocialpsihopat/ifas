"""
Скрипт восстановления sentiment и is_detailed из debug-файлов stage1.

Запускается из корня проекта:
    python scripts/backfill_feedback_answers_from_debug.py
"""

import json
from pathlib import Path

import asyncpg


async def backfill():
    """Восстанавливает sentiment и is_detailed из debug/stage1/*.json."""
    import os

    db_url = os.environ.get("DATABASE_URL", "postgresql://ifas:ifas@localhost:5432/ifas")

    # Собираем данные из всех debug-файлов
    debug_dir = Path("debug/stage1")
    if not debug_dir.exists():
        print("debug/stage1 не найден")
        return

    # {feedback_id: {question_type: {sentiment, is_detailed}}}
    answers_data: dict[int, dict[str, dict]] = {}

    for f in sorted(debug_dir.glob("parsed_*.json")):
        try:
            with open(f) as fh:
                data = json.load(fh)
            # Данные находятся в parsed_result.feedbacks
            parsed = data.get("parsed_result", {})
            for fb in parsed.get("feedbacks", []):
                fid = fb.get("feedback_id")
                if fid is None:
                    continue
                answers = fb.get("answers_basics", {})
                if not answers:
                    continue
                if fid not in answers_data:
                    answers_data[fid] = {}
                for qtype, detail in answers.items():
                    answers_data[fid][qtype] = {
                        "sentiment": detail.get("sentiment"),
                        "is_detailed": detail.get("is_detailed"),
                    }
        except Exception as e:
            print(f"Ошибка чтения {f}: {e}")

    print(f"Найдены данные для {len(answers_data)} отзывов")

    # Подключаемся к БД
    conn = await asyncpg.connect(db_url)
    try:
        updated = 0
        for fid, answers in answers_data.items():
            for qtype, detail in answers.items():
                sentiment = detail.get("sentiment")
                is_detailed = detail.get("is_detailed")
                if sentiment is None and is_detailed is None:
                    continue

                result = await conn.execute(
                    """
                    UPDATE feedback_answers
                    SET sentiment = COALESCE($1, sentiment),
                        is_detailed = COALESCE($2, is_detailed)
                    WHERE feedback_id = $3 AND question_type = $4
                      AND (sentiment IS NULL OR is_detailed IS NULL)
                    """,
                    sentiment,
                    is_detailed,
                    fid,
                    qtype,
                )
                if result != "UPDATE 0":
                    updated += 1

        print(f"Обновлено {updated} записей feedback_answers")
    finally:
        await conn.close()


if __name__ == "__main__":
    import asyncio

    asyncio.run(backfill())
