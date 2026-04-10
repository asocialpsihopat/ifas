"""Управление debug-файлами LLM.

Отвечает за:
- Сохранение prompt (messages) в JSON
- Сохранение response (raw response) в JSON
- Сохранение reasoning в JSON
- Сохранение parsed result в JSON
- Сохранение полного ответа LLM в JSON
- Сохранение статистики в JSON
- Нумерацию промптов
"""

import json
from pathlib import Path

from app.db.dto import FeedbackInput
from app.core.logging import get_logger

logger = get_logger(__name__)

_prompt_counter = 0


def get_next_prompt_number() -> int:
    """Возвращает следующий номер промпта (глобальный счётчик)."""
    global _prompt_counter
    _prompt_counter += 1
    return _prompt_counter


def load_prompt_counter() -> int:
    """Загружает текущий счётчик промптов из файла."""
    counter_file = Path("./debug/.prompt_counter")
    if counter_file.exists():
        try:
            return int(counter_file.read_text().strip())
        except ValueError:
            return 0
    return 0


def save_prompt_counter(counter: int) -> None:
    """Сохраняет счётчик промптов в файл."""
    counter_file = Path("./debug/.prompt_counter")
    counter_file.parent.mkdir(parents=True, exist_ok=True)
    counter_file.write_text(str(counter))


async def save_debug_full_and_stats(
    debug_dir: Path,
    raw_response,
    feedbacks: list[FeedbackInput],
    feedbacks_results: list[dict],
    duration: float,
    parsed_result: dict | None,
    prompt_num: int,
    timestamp: int,
    stage: str | None = None,
    save_stats_db=None,
    messages: list[dict] | None = None,
) -> None:
    """
    Сохраняет полный ответ LLM и статистику в debug файлы.

    Args:
        debug_dir: Директория для debug файлов.
        raw_response: Полный ответ от LLM API.
        feedbacks: Исходные данные отзывов.
        feedbacks_results: Результаты парсинга от LLM.
        duration: Время выполнения запроса в секундах.
        parsed_result: Распарсенный JSON из tool_call.
        prompt_num: Номер промпта для имени файла.
        timestamp: Временная метка.
        save_stats_db: Async callable для сохранения статистики в БД.
        messages: Список сообщений (system + user) для сохранения prompt.
    """
    usage = raw_response.usage if raw_response else None
    reasoning_tokens = None
    if usage and hasattr(usage, "completion_tokens_details") and usage.completion_tokens_details:
        reasoning_tokens = getattr(usage.completion_tokens_details, "reasoning_tokens", None)

    cost = None
    if usage and hasattr(usage, "cost") and usage.cost:
        cost = usage.cost

    provider = None
    if usage and hasattr(usage, "provider") and usage.provider:
        provider = str(usage.provider)

    # Сохраняем prompt (messages)
    if messages:
        prompt_file = debug_dir / f"prompt_{prompt_num}_{timestamp}.json"
        prompt_data = {
            "messages": messages,
            "feedbacks_count": len(feedbacks),
        }
        prompt_file.write_text(json.dumps(prompt_data, ensure_ascii=False, indent=2))
        logger.info("llm_debug_prompt_saved", path=str(prompt_file))

    # Сохраняем response (raw response)
    response_file = debug_dir / f"response_{prompt_num}_{timestamp}.json"
    response_data = {
        "id": raw_response.id,
        "model": raw_response.model,
        "created": raw_response.created,
        "choices": raw_response.choices,
    }
    response_file.write_text(json.dumps(response_data, ensure_ascii=False, indent=2))
    logger.info("llm_debug_response_saved", path=str(response_file))

    # Сохраняем reasoning
    if raw_response.choices:
        first_choice = raw_response.choices[0]
        reasoning_text = getattr(first_choice.message, "reasoning", None)
        if reasoning_text:
            reasoning_file = debug_dir / f"reasoning_{prompt_num}_{timestamp}.json"
            reasoning_data = {
                "reasoning": reasoning_text,
                "feedbacks_count": len(feedbacks),
            }
            reasoning_file.write_text(json.dumps(reasoning_data, ensure_ascii=False, indent=2))
            logger.info("llm_debug_reasoning_saved", path=str(reasoning_file))

    # Сохраняем parsed result
    if parsed_result:
        parse_file = debug_dir / f"parse_{prompt_num}_{timestamp}.json"
        parse_file.write_text(json.dumps(parsed_result, ensure_ascii=False, indent=2))
        logger.info("llm_debug_parse_saved", path=str(parse_file))

    # Сохраняем полный ответ
    full_file = debug_dir / f"full_{prompt_num}_{timestamp}.json"
    full_data = {
        "id": raw_response.id,
        "model": raw_response.model,
        "choices": [
            {
                "index": c.index,
                "message": {
                    "role": c.message.role,
                    "content": c.message.content,
                    "reasoning": getattr(c.message, "reasoning", "") or "",
                    "tool_calls": (
                        [
                            {
                                "id": tc.id,
                                "type": tc.type,
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in c.message.tool_calls
                        ]
                        if hasattr(c.message, "tool_calls") and c.message.tool_calls
                        else []
                    ),
                },
                "finish_reason": c.finish_reason,
            }
            for c in raw_response.choices
        ],
    }
    if usage:
        full_data["usage"] = {
            "completion_tokens": usage.completion_tokens,
            "prompt_tokens": usage.prompt_tokens,
            "total_tokens": usage.total_tokens,
            "provider": provider,
            "reasoning_tokens": reasoning_tokens,
        }
    full_data["duration_ms"] = duration * 1000
    full_data["cost"] = cost
    full_data["parsed_json"] = parsed_result
    full_file.write_text(json.dumps(full_data, ensure_ascii=False, indent=2))
    logger.info("llm_debug_full_saved", path=str(full_file))

    # Сохраняем статистику
    if feedbacks_results:
        stats_file = debug_dir / f"stats_{prompt_num}_{timestamp}.json"
        stats_data = {
            "timestamp": timestamp,
            "feedback_ids": [
                str(int(fb.get("feedback_id", 0)))
                for fb in feedbacks_results
                if fb.get("feedback_id")
            ],
            "batch_count": len(feedbacks_results),
            "model": raw_response.model,
            "provider": provider,
            "duration_ms": duration * 1000,
            "usage": {
                "prompt_tokens": usage.prompt_tokens if usage else None,
                "completion_tokens": usage.completion_tokens if usage else None,
                "reasoning_tokens": reasoning_tokens,
                "total_tokens": usage.total_tokens if usage else None,
            },
            "cost": cost,
        }
        stats_file.write_text(json.dumps(stats_data, ensure_ascii=False, indent=2))
        logger.info("llm_debug_stats_saved", path=str(stats_file))

    # Сохраняем в БД
    await save_stats_db(
        feedbacks=feedbacks,
        feedbacks_results=feedbacks_results,
        raw_response=raw_response,
        duration=duration,
        reasoning_tokens=reasoning_tokens,
        cost=cost,
        stage=stage,
    )
