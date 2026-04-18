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
    ChunkResult,
    FeedbackResult,
    FeedbackSummary,
)

from app.llm.schemas import (
    BatchResponse,
    FeedbackResponse,
)

logger = get_logger(__name__)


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
    if content is None:
        content = getattr(message, "content", "") or ""

    # Стратегия 1: tool_call arguments
    tool_calls = getattr(message, "tool_calls", None) or []
    if tool_calls:
        args = tool_calls[0].function.arguments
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


def validate_batch_response(raw_data: dict) -> BatchResponse | None:
    """
    Валидирует сырой JSON через Pydantic модели.

    Args:
        raw_data: Сырой JSON от LLM.

    Returns:
        BatchResponse | None: Валидированный ответ или None при ошибке.
    """
    # Fallback: LLM может вернуть feedbacks как строку вместо массива
    if isinstance(raw_data.get("feedbacks"), str):
        try:
            raw_data["feedbacks"] = json.loads(raw_data["feedbacks"])
            logger.warning("feedbacks_string_parsed_in_validation")
        except json.JSONDecodeError:
            pass

    try:
        return BatchResponse.model_validate(raw_data)
    except ValidationError as e:
        logger.error(
            "pydantic_validation_failed",
            error=str(e),
            raw_data_preview=str(raw_data)[:500] if raw_data else None,
        )
        return None


def build_feedback_result_from_validated(
    validated_fb: FeedbackResponse,
    fb_input: FeedbackInput | dict,
) -> FeedbackResult:
    """
    Строит FeedbackResult из валидированной Pydantic модели.

    Args:
        validated_fb: Валидированная модель FeedbackResponse.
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
            related_chunk_ids=chunk.related_chunk_ids,
        )
        for chunk in validated_fb.chunks
    ]

    # Parse answers_basics from LLM response if present
    answers_basics = {}
    if validated_fb.answers_basics:
        for qt, basic in validated_fb.answers_basics.items():
            answers_basics[qt] = {
                "sentiment": basic.sentiment,
                "is_detailed": basic.is_detailed,
            }
    # Fallback to input data if not in LLM response
    elif isinstance(fb_input, FeedbackInput):
        answers_basics = fb_input.answers_basics or {}
    elif isinstance(fb_input, dict):
        answers_basics = fb_input.get("answers_basics", {})

    answers_details = {}
    for qt, detail in validated_fb.answers_details.items():
        answers_details[qt] = AnswerDetail(
            chunk_type=qt,
            headline=detail.headline,
            sentiment=detail.sentiment,
            is_detailed=detail.is_detailed,
            detailed_topics=detail.detailed_topics,
        )

    summary = validated_fb.feedback_summary
    if summary:
        feedback_summary = FeedbackSummary(
            overall_sentiment=summary.overall_sentiment,
            headline=summary.headline,
            is_detailed=summary.is_detailed,
            main_topics=summary.main_topics,
            writing_style=summary.writing_style,
            detailed_topics_overall=summary.detailed_topics_overall,
        )
    else:
        feedback_summary = FeedbackSummary(
            overall_sentiment=0.0,
            headline=None,
            is_detailed=False,
            main_topics=[],
            writing_style=None,
            detailed_topics_overall=[],
        )

    return FeedbackResult(
        feedback_id=validated_fb.feedback_id,
        chunks=chunks,
        answers_basics=answers_basics,
        answers_details=answers_details,
        feedback_summary=feedback_summary,
    )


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
) -> tuple[list[FeedbackResult], list[int]]:
    """
    Парсит результаты LLM с пообъектной валидацией и поддержкой частичных сбоев.

    Args:
        parsed_result: Распарсенный JSON от LLM.
        feedbacks_input: Входные данные отзывов.

    Returns:
        tuple: (список успешных FeedbackResult, список ID отзывов, не прошедших валидацию).
    """
    if not parsed_result:
        return [], [fb.feedback_id for fb in feedbacks_input]

    raw_feedbacks = parsed_result.get("feedbacks", [])
    if not isinstance(raw_feedbacks, list):
        logger.error("feedbacks_not_array", type=type(raw_feedbacks).__name__)
        return [], [fb.feedback_id for fb in feedbacks_input]

    # Индекс входных данных по feedback_id
    input_by_id = {fb.feedback_id: fb for fb in feedbacks_input}
    
    success_results = []
    failed_ids = []
    
    # Пытаемся валидировать каждый отзыв отдельно
    for fb_data in raw_feedbacks:
        feedback_id = fb_data.get("feedback_id")
        if feedback_id is None:
            logger.warning("feedback_id_missing_in_llm_response", data=str(fb_data)[:200])
            continue
            
        try:
            validated_fb = FeedbackResponse.model_validate(fb_data)
            fb_input = input_by_id.get(validated_fb.feedback_id, {})
            result = build_feedback_result_from_validated(validated_fb, fb_input)
            success_results.append(result)
        except ValidationError as e:
            logger.error(
                "feedback_validation_failed",
                feedback_id=feedback_id,
                error=str(e),
                data_preview=str(fb_data)[:500]
            )
            failed_ids.append(feedback_id)

    # Добавляем в failed те ID, которые LLM вообще не вернула
    returned_ids = {fb.feedback_id for fb in success_results} | set(failed_ids)
    for fb in feedbacks_input:
        if fb.feedback_id not in returned_ids:
            logger.warning("feedback_missing_in_llm_response", feedback_id=fb.feedback_id)
            failed_ids.append(fb.feedback_id)

    return success_results, list(set(failed_ids))
