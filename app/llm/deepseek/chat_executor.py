"""Исполнитель LLM-запросов для анализа отзывов.

Отвечает за:
- Разрешение настроек stage1/stage2
- Вызов LLM через LLMCaller (с retry)
- Сохранение debug ДО парсинга (чтобы raw ответ всегда был доступен)
- Парсинг результатов
- Сохранение статистики
"""

import time

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.llm.base import (
    TOOL_ANALYZE_FEEDBACKS,
    FeedbackResult,
)
from app.llm.deepseek.llm_caller import LLMCaller
from app.llm.deepseek.response_parser import (
    parse_feedbacks_results,
    parse_json_from_response,
)

logger = get_logger(__name__)


def resolve_stage_settings(
    stage: str | None,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_completion_tokens: int | None = None,
    reasoning_effort: str = "high",
) -> dict:
    """
    Разрешает настройки для конкретного stage.

    Args:
        stage: Этап обработки (stage1/stage2).
        model: Модель (переопределение).
        temperature: Температура (переопределение).
        max_tokens: Макс. токены (переопределение).
        max_completion_tokens: Макс. completion токены (переопределение).
        reasoning_effort: Уровень reasoning.

    Returns:
        dict: resolved settings.
    """
    app_settings = get_app_settings()

    if stage == "stage1":
        return {
            "model": model or app_settings.stage1_model,
            "temperature": temperature or app_settings.stage1_temperature,
            "max_tokens": max_tokens or app_settings.stage1_max_tokens,
            "max_completion_tokens": max_completion_tokens
            or app_settings.stage1_max_completion_tokens,
            "reasoning_effort": reasoning_effort or app_settings.stage1_reasoning_effort,
        }
    elif stage == "stage2":
        return {
            "model": model or app_settings.stage2_model,
            "temperature": temperature or app_settings.stage2_temperature,
            "max_tokens": max_tokens or app_settings.stage2_max_tokens,
            "max_completion_tokens": max_completion_tokens
            or app_settings.stage2_max_completion_tokens,
            "reasoning_effort": reasoning_effort or app_settings.stage2_reasoning_effort,
        }
    else:
        return {
            "model": model or app_settings.stage1_model,
            "temperature": temperature or app_settings.stage1_temperature,
            "max_tokens": max_tokens or app_settings.stage1_max_tokens,
            "max_completion_tokens": max_completion_tokens
            or app_settings.stage1_max_completion_tokens,
            "reasoning_effort": reasoning_effort or app_settings.stage1_reasoning_effort,
        }


async def execute_and_parse(
    caller: LLMCaller,
    messages: list[dict],
    tool_schema: dict | None,
    stage: str | None,
    model: str,
    temperature: float,
    max_tokens: int,
    max_completion_tokens: int,
    extra_body: dict | None,
    feedbacks: list[FeedbackInput],
    settings,
    prompt_num: int,
    timestamp: int,
    save_debug_fn,
    save_stats_fn,
) -> list[FeedbackResult]:
    """
    Выполняет LLM-запрос и парсит результаты.

    Порядок операций:
    1. Вызов LLM (с retry)
    2. Сохранение debug (ДО парсинга — raw ответ всегда доступен)
    3. Парсинг JSON
    4. Построение FeedbackResult
    5. Сохранение статистики в БД

    Args:
        caller: Исполнитель LLM-запросов (с retry).
        messages: Сообщения для LLM.
        tool_schema: Схема tool calling.
        stage: Этап обработки.
        model: Модель.
        temperature: Температура.
        max_tokens: Макс. токены.
        max_completion_tokens: Макс. completion токены.
        extra_body: Дополнительные параметры.
        feedbacks: Входные данные отзывов (FeedbackInput).
        settings: Настройки приложения.
        prompt_num: Номер промпта.
        timestamp: Временная метка.
        save_debug_fn: Async callable для сохранения debug.
        save_stats_fn: Async callable для сохранения статистики.

    Returns:
        list[FeedbackResult]: Результаты анализа.
    """
    start_time = time.time()

    # 1. Вызов LLM (с retry при 429)
    raw_response = await caller.call(
        model=model,
        messages=messages,
        tools=[tool_schema or TOOL_ANALYZE_FEEDBACKS],
        temperature=temperature,
        max_tokens=max_tokens,
        extra_body=extra_body,
    )

    duration = time.time() - start_time

    # 2. Сохранение debug ДО парсинга — raw ответ всегда доступен для отладки
    await save_debug_fn(
        settings=settings,
        raw_response=raw_response,
        feedbacks=feedbacks,
        feedbacks_results=[],
        duration=duration,
        parsed_result=None,
        prompt_num=prompt_num,
        timestamp=timestamp,
        stage=stage,
    )

    # 3. Парсинг JSON
    message = raw_response.choices[0].message if raw_response.choices else None
    parsed_result = parse_json_from_response(message) if message else None
    feedbacks_results = parsed_result.get("feedbacks", []) if parsed_result else []

    # 4. Построение FeedbackResult
    results = parse_feedbacks_results(parsed_result, feedbacks)

    # 5. Сохранение статистики в БД
    await save_stats_fn(
        feedbacks=feedbacks,
        feedbacks_results=feedbacks_results,
        raw_response=raw_response,
        duration=duration,
        reasoning_tokens=None,
        cost=None,
        stage=stage,
    )

    return results
