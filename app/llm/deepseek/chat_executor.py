"""Исполнитель LLM-запросов для анализа отзывов.

Отвечает за:
- Разрешение настроек stage1/stage2
- Вызов LLM с retry при 429
- Запись метрик
- Сохранение debug и статистики
- Парсинг результатов
"""

import time

from app.api import metrics as app_metrics
from app.core.config import get_app_settings, get_settings
from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.llm.base import (
    TOOL_ANALYZE_FEEDBACKS,
    FeedbackResult,
)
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
        dict: resolved settings (model, temperature, max_tokens, max_completion_tokens, reasoning_effort).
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


def record_metrics(stage: str | None, raw_response) -> None:
    """
    Записывает метрики LLM-запроса.

    Args:
        stage: Этап обработки.
        raw_response: Ответ от LLM API.
    """
    usage = raw_response.usage
    metric_type = stage or "chunking"

    if usage:
        app_metrics.increment_llm_tokens_prompt(metric_type, usage.prompt_tokens)
        app_metrics.increment_llm_tokens_completion(metric_type, usage.completion_tokens)
        if hasattr(usage, "completion_tokens_details") and usage.completion_tokens_details:
            reasoning_tokens = getattr(usage.completion_tokens_details, "reasoning_tokens", 0) or 0
            app_metrics.increment_llm_tokens_reasoning(metric_type, reasoning_tokens)
        if hasattr(usage, "cost") and usage.cost:
            app_metrics.increment_llm_cost(metric_type, usage.cost)

    app_metrics.increment_llm_requests(metric_type)


async def execute_and_parse(
    client,
    call_fn,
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

    Args:
        client: OpenAI client.
        call_fn: Async callable для вызова chat completions.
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

    raw_response = await call_fn(
        model=model,
        messages=messages,
        tools=[tool_schema or TOOL_ANALYZE_FEEDBACKS],
        temperature=temperature,
        max_tokens=max_tokens,
        extra_body=extra_body,
    )

    duration = time.time() - start_time
    record_metrics(stage, raw_response)
    app_metrics.observe_llm_duration(stage or "chunking", duration)

    # Parse JSON
    message = raw_response.choices[0].message if raw_response.choices else None
    parsed_result = parse_json_from_response(message) if message else None
    feedbacks_results = parsed_result.get("feedbacks", []) if parsed_result else []

    # Build results
    results = parse_feedbacks_results(parsed_result, feedbacks)

    # Save debug and stats
    await save_debug_fn(
        settings=settings,
        raw_response=raw_response,
        feedbacks=feedbacks,
        feedbacks_results=feedbacks_results,
        duration=duration,
        parsed_result=parsed_result,
        prompt_num=prompt_num,
        timestamp=timestamp,
        stage=stage,
    )

    return results
