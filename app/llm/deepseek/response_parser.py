"""Парсер ответов LLM для анализа отзывов.

Отвечает за:
- Извлечение JSON из ответа LLM (tool_call, content, reasoning)
- Валидация через Pydantic v2 модели
- Построение FeedbackResult из сырого JSON
"""

import json
import re

import json_repair
from pydantic import ValidationError

from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.llm.base import (
    AnswerDetail,
    ChatMessage,
    ChunkResult,
    FeedbackResult,
    FeedbackSummary,
)
from app.llm.schemas import (
    Stage1BatchResponse,
    Stage1FeedbackResponse,
    Stage2BatchResponse,
    Stage2FeedbackResponse,
)

logger = get_logger(__name__)


def _extract_feedback_ids_safe(feedbacks) -> list[int]:
    """
    Извлекает feedback_id из списка feedbacks.

    Поддерживает как объекты FeedbackInput, так и словари.

    Args:
        feedbacks: Список FeedbackInput или словарей с feedback_id.

    Returns:
        Список feedback_id.
    """
    if not feedbacks:
        return []
    failed_ids = []
    for fb in feedbacks:
        if isinstance(fb, dict):
            fb_id = fb.get("feedback_id")
            if fb_id is not None:
                failed_ids.append(fb_id)
        elif hasattr(fb, "feedback_id"):
            failed_ids.append(fb.feedback_id)
    return failed_ids


def parse_json_from_response(message, content: str | None = None) -> dict | None:
    """
    Извлекает JSON из ответа LLM.

    Пробует несколько стратегий:
    1. Tool call arguments (с восстановлением при обрезанном JSON)
    2. JSON в content
    3. JSON в reasoning

    Args:
        message: Сообщение от LLM API.
        content: Текст content (если уже извлечён).

    Returns:
        dict | None: Распарсенный JSON или None.
    """
    # Всегда извлекаем tool_calls, независимо от content
    if isinstance(message, dict):
        tool_calls = message.get("tool_calls") or []
    else:
        tool_calls = getattr(message, "tool_calls", None) or []

    if content is None:
        content = getattr(message, "content", "") or ""

    if tool_calls:
        # Поддержка как object, так и dict
        first_call = tool_calls[0]
        if isinstance(first_call, dict):
            args = first_call.get("function", {}).get("arguments") or ""
        else:
            args = first_call.function.arguments or ""
        if not args:
            return None
            
        try:
            # Используем json_repair для "мягкого" исправления
            return json_repair.loads(args)
        except Exception as e:
            logger.error(
                "feedback_parsing_failed",
                source="tool_call",
                error=str(e),
                raw_arguments=args[:500],
            )
        return None

    # Стратегия 2: JSON в content
    if content:
        try:
            return json_repair.loads(content)
        except Exception:
            # Если json_repair не справился со всем контентом, ищем блок JSON
            json_match = re.search(r"\[.*\]|\{.*\}", content, re.DOTALL)
            if json_match:
                try:
                    return json_repair.loads(json_match.group())
                except Exception:
                    pass

    # Стратегия 3: JSON в reasoning
    reasoning = getattr(message, "reasoning", "") or ""
    if reasoning:
        json_match = re.search(
            r"analyze_feedbacks\s*\(\s*(\{[\s\S]*?\})\s*\)"
            r"|"
            r'"feedbacks"\s*:\s*\[([\s\S]*?)\]',
            reasoning,
        )
        if not json_match:
            json_match = re.search(
                r'\{[^{}]*(?:"feedbacks"[\s\S]*?)\}',
                reasoning,
            )
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

    logger.error(
        "feedback_parsing_no_json_found",
        content_preview=content[:500],
        reasoning_preview=reasoning[:500],
    )
    return None


def build_feedback_result_from_validated(
    validated_fb: Stage1FeedbackResponse,
    fb_input: FeedbackInput | dict,
) -> FeedbackResult:
    """
    Строит FeedbackResult из валидированной Pydantic модели Stage1.

    Args:
        validated_fb: Валидированная модель Stage1FeedbackResponse.
        fb_input: Входные данные отзыва (fallback для answers_basics).

    Returns:
        FeedbackResult: Результат анализа.
    """
    chunks = [
        ChunkResult(
            chunk_id=chunk.chunk_id or "",
            text=chunk.text,
            sentiment=chunk.sentiment,
            topics=chunk.topics,
            chunk_type=chunk.chunk_type,
        )
        for chunk in validated_fb.chunks
    ]

    answers_basics = {}
    if validated_fb.answers_basics:
        for qt, basic in validated_fb.answers_basics.items():
            answers_basics[qt] = {
                "sentiment": basic.sentiment,
                "is_detailed": basic.is_detailed,
            }
    elif isinstance(fb_input, FeedbackInput):
        answers_basics = fb_input.answers_basics or {}
    elif isinstance(fb_input, dict):
        answers_basics = fb_input.get("answers_basics", {})

    return FeedbackResult(
        feedback_id=validated_fb.feedback_id,
        chunks=chunks,
        answers_basics=answers_basics,
        answers_details={},
        feedback_summary=FeedbackSummary(
            overall_sentiment=0.0,
            headline=None,
            is_detailed=False,
            main_topics=[],
            writing_style=None,
            detailed_topics_overall=[],
        ),
    )


def build_feedback_result_from_stage2(
    validated_fb: Stage2FeedbackResponse,
    fb_input: FeedbackInput | dict,
) -> FeedbackResult:
    """
    Строит FeedbackResult из валидированной Pydantic модели Stage2.

    Args:
        validated_fb: Валидированная модель Stage2FeedbackResponse.
        fb_input: Входные данные отзыва (fallback для answers_basics).

    Returns:
        FeedbackResult: Результат анализа.
    """
    answers_details: dict[str, AnswerDetail] = {}
    for qt, detail in validated_fb.answers_details.items():
        answers_details[qt] = AnswerDetail(
            chunk_type=qt,
            headline=detail.headline,
            sentiment=detail.sentiment,
            is_detailed=detail.is_detailed,
            detailed_topics=detail.detailed_topics,
        )

    summary = validated_fb.feedback_summary
    feedback_summary = FeedbackSummary(
        overall_sentiment=summary.overall_sentiment,
        headline=summary.headline,
        is_detailed=summary.is_detailed,
        main_topics=summary.main_topics,
        writing_style=summary.writing_style,
        detailed_topics_overall=summary.detailed_topics_overall,
    )

    # Fallback для answers_basics
    answers_basics = {}
    if isinstance(fb_input, FeedbackInput):
        answers_basics = fb_input.answers_basics or {}
    elif isinstance(fb_input, dict):
        answers_basics = fb_input.get("answers_basics", {})

    return FeedbackResult(
        feedback_id=validated_fb.feedback_id,
        chunks=[],  # Stage2 не возвращает chunks
        answers_basics=answers_basics,
        answers_details=answers_details,
        feedback_summary=feedback_summary,
    )


def validate_batch_response(
    parsed: dict,
    stage: str = "stage1",
) -> "Stage1BatchResponse | Stage2BatchResponse | None":
    """
    Валидирует распарсенный dict через Pydantic модели Stage1 или Stage2.

    Args:
        parsed: Распарсенный dict (из tool_calls.arguments).
        stage: Этап обработки (stage1 или stage2).

    Returns:
        Stage1BatchResponse | Stage2BatchResponse или None при ошибке валидации.
    """
    if stage == "stage1":
        try:
            return Stage1BatchResponse.model_validate(parsed)
        except ValidationError as e:
            logger.error("pydantic_validation_failed_stage1", error=str(e))
            return None
    else:
        try:
            return Stage2BatchResponse.model_validate(parsed)
        except ValidationError as e:
            logger.error("pydantic_validation_failed_stage2", error=str(e))
            return None


def parse_feedbacks_results(
    parsed_result: dict | None,
    feedbacks_input: list[FeedbackInput],
    use_pydantic_validation: bool = True,
) -> list[FeedbackResult]:
    """
    Устаревшая обертка для обратной совместимости.
    Возвращает только успешные результаты.
    """
    success, _ = parse_feedbacks_results_v2(parsed_result, feedbacks_input)
    return success


def parse_feedbacks_results_v2(
    parsed_result: dict | None,
    feedbacks_input: list[FeedbackInput],
    stage: str = "stage1",
) -> tuple[list[FeedbackResult], list[int]]:
    """
    Парсит результаты LLM с пообъектной валидацией и поддержкой частичных сбоев.

    Args:
        parsed_result: Распарсенный JSON от LLM.
        feedbacks_input: Входные данные отзывов.
        stage: Этап обработки (stage1 или stage2).

    Returns:
        tuple: (список успешных FeedbackResult, список ID отзывов, не прошедших валидацию).
    """
    if not parsed_result:
        return [], _extract_feedback_ids_safe(feedbacks_input)

    raw_feedbacks = parsed_result.get("feedbacks", [])
    if not isinstance(raw_feedbacks, list):
        logger.error("feedbacks_not_array", type=type(raw_feedbacks).__name__)
        return [], _extract_feedback_ids_safe(feedbacks_input)

    # Индекс входных данных по feedback_id с поддержкой dict
    input_by_id = {}
    for fb in feedbacks_input:
        if isinstance(fb, dict):
            fb_id = fb.get("feedback_id")
            if fb_id is not None:
                input_by_id[fb_id] = fb
        elif hasattr(fb, "feedback_id"):
            input_by_id[fb.feedback_id] = fb

    success_results = []
    failed_ids = []

    # Выбираем модель валидации в зависимости от этапа
    if stage == "stage2":
        validation_model = Stage2FeedbackResponse
        logger.debug("using_stage2_validation_model")
    else:
        validation_model = Stage1FeedbackResponse
        logger.debug("using_stage1_validation_model")

    # Пытаемся валидировать каждый отзыв отдельно
    for fb_data in raw_feedbacks:
        feedback_id = fb_data.get("feedback_id")
        if feedback_id is None:
            logger.warning("feedback_id_missing_in_llm_response", data=str(fb_data)[:200])
            continue

        try:
            validated_fb = validation_model.model_validate(fb_data)
            fb_input = input_by_id.get(validated_fb.feedback_id, {})

            if stage == "stage2":
                result = build_feedback_result_from_stage2(validated_fb, fb_input)
            else:
                result = build_feedback_result_from_validated(validated_fb, fb_input)

            success_results.append(result)
        except ValidationError as e:
            logger.error(
                "feedback_validation_failed",
                feedback_id=feedback_id,
                stage=stage,
                error=str(e),
                data_preview=str(fb_data)[:500]
            )
            failed_ids.append(feedback_id)

    # Добавляем в failed те ID, которые LLM вообще не вернула
    returned_ids = {fb.feedback_id for fb in success_results} | set(failed_ids)
    for fb in feedbacks_input:
        fb_id = fb.get("feedback_id") if isinstance(fb, dict) else fb.feedback_id
        if fb_id not in returned_ids:
            logger.warning("feedback_missing_in_llm_response", feedback_id=fb_id)
            failed_ids.append(fb_id)

    return success_results, list(set(failed_ids))
