"""Исполнитель LLM-запросов для анализа отзывов.

Отвечает за:
- Разрешение настроек stage1/stage2
- Вызов LLM через LLMCaller (с retry)
- Сохранение debug ДО вызова LLM (prompt)
- Сохранение debug ПОСЛЕ вызова LLM (response, stats)
- Парсинг результатов
"""

import time
from pathlib import Path
from typing import Any

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.llm.base import (
    TOOL_STAGE1_CHUNKING,
)
from app.llm.deepseek.llm_caller import LLMCaller

logger = get_logger(__name__)


def resolve_stage_settings(
    stage: str | None,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_completion_tokens: int | None = None,
    reasoning_effort: str | None = None,
    provider: str | None = None,
) -> dict:
    """
    Разрешает настройки для конкретного stage.

    Args:
        stage: Этап обработки (stage1/stage2).
        model: Модель (переопределение).
        temperature: Температура (переопределение).
        max_tokens: Макс. токены (переопределение).
        max_completion_tokens: Макс. токены для completion (переопределение).
        reasoning_effort: Уровень reasoning (переопределение).
        provider: Провайдер (переопределение).

    Returns:
        dict: resolved settings.
    """
    app_settings = get_app_settings()
    llm = app_settings.llm

    if stage == "stage1":
        return {
            "model": model or llm.stage1.model,
            "provider": provider or llm.stage1.provider,
            "temperature": temperature or llm.stage1.temperature,
            "max_tokens": max_tokens or llm.stage1.max_completion_tokens,
            "max_completion_tokens": max_completion_tokens or llm.stage1.max_completion_tokens,
            "reasoning_effort": reasoning_effort or llm.stage1.reasoning_effort,
        }
    elif stage == "stage2":
        return {
            "model": model or llm.stage2.model,
            "provider": provider or llm.stage2.provider,
            "temperature": temperature or llm.stage2.temperature,
            "max_tokens": max_tokens or llm.stage2.max_completion_tokens,
            "max_completion_tokens": max_completion_tokens or llm.stage2.max_completion_tokens,
            "reasoning_effort": reasoning_effort or llm.stage2.reasoning_effort,
        }
    else:
        return {
            "model": model or llm.stage1.model,
            "provider": provider or llm.stage1.provider,
            "temperature": temperature or llm.stage1.temperature,
            "max_tokens": max_tokens or llm.stage1.max_completion_tokens,
            "max_completion_tokens": max_completion_tokens or llm.stage1.max_completion_tokens,
            "reasoning_effort": reasoning_effort or llm.stage1.reasoning_effort,
        }


async def execute_and_parse(
    caller: LLMCaller,
    messages: list[dict],
    tool_schema: dict | None,
    stage: str | None,
    model: str,
    temperature: float,
    max_tokens: int | None,
    extra_body: dict | None,
    feedbacks: list[FeedbackInput],
    settings,
    prompt_num: int,
    timestamp: int,
    save_debug_fn,
    tool_name: str | None = None,
) -> Any:
    """
    Выполняет LLM-запрос и сохраняет debug/статистику.

    Порядок операций:
    1. Вызов LLM (с retry)
    2. Сохранение debug и статистики (внутри save_debug_fn)
    3. Возвращает сообщение от LLM для дальнейшего парсинга

    Args:
        caller: Исполнитель LLM-запросов (с retry).
        messages: Сообщения для LLM.
        tool_schema: Схема tool calling.
        stage: Этап обработки.
        model: Модель.
        temperature: Температура.
        max_tokens: Макс. токены.
        extra_body: Дополнительные параметры.
        feedbacks: Входные данные отзывов (FeedbackInput).
        settings: Настройки приложения.
        prompt_num: Номер промпта.
        timestamp: Временная метка.
        save_debug_fn: Async callable для сохранения debug и статистики.

    Returns:
        tuple[ChatMessage | None, dict | None, str | None]: Сообщение от LLM, usage и reasoning_text.
    """
    start_time = time.time()

    # 1. Сохраняем prompt в debug ДО вызова LLM
    debug_dir = Path(settings.llm_debug_dir)
    if stage:
        debug_dir = debug_dir / stage

    if settings.llm_debug:
        debug_dir.mkdir(parents=True, exist_ok=True)
        from app.llm.deepseek.debug_manager import save_debug_prompt

        tool_name = None
        if tool_schema and "function" in tool_schema:
            tool_name = tool_schema["function"].get("name")

        await save_debug_prompt(
            debug_dir=debug_dir,
            messages=messages,
            feedbacks=feedbacks,
            prompt_num=prompt_num,
            timestamp=timestamp,
            stage=stage,
            tool_name=tool_name,
        )

    # 2. Вызов LLM (с retry при 429)
    raw_response, usage = await caller.call(
        model=model,
        messages=messages,
        tools=[tool_schema or TOOL_STAGE1_CHUNKING],
        temperature=temperature,
        max_tokens=max_tokens,
        extra_body=extra_body,
    )

    # 2b. Extract response message for parsing
    response_message = raw_response.choices[0].message if raw_response.choices else None

    # 2c. Extract reasoning_text from response message (independent of debug mode)
    reasoning_text = None
    if response_message and hasattr(response_message, "reasoning"):
        reasoning_text = response_message.reasoning

    # 3. Parse JSON from response for debug save
    from app.llm.deepseek.response_parser import parse_json_from_response

    parsed_json = None
    if response_message:
        parsed_json = parse_json_from_response(response_message)

    duration = time.time() - start_time
    measured_duration_ms = duration * 1000

    # 4. Сохранение debug и статистики ПОСЛЕ вызова LLM
    await save_debug_fn(
        settings=settings,
        raw_response=raw_response,
        feedbacks=feedbacks,
        feedbacks_results=[],
        duration=duration,
        measured_duration_ms=measured_duration_ms,
        parsed_result=parsed_json,
        prompt_num=prompt_num,
        timestamp=timestamp,
        stage=stage,
        messages=messages,
        tool_name=tool_name,
    )

    # 5. Возвращаем сообщение, usage и reasoning_text для сохранения метрик
    return response_message, usage, reasoning_text
