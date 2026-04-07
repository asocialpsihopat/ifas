"""Парсер ответов LLM для анализа отзывов.

Отвечает за:
- Извлечение JSON из ответа LLM (tool_call, content, reasoning)
- Валидация через Pydantic v2 модели
- Построение FeedbackResult из сырого JSON
"""

import json
import re

from pydantic import ValidationError

from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.llm.base import (
    AnswerDetail,
    ChunkResult,
    FeedbackResult,
    FeedbackSummary,
)

from .schemas import (
    AnswerDetailResponse,
    BatchResponse,
    ChunkResponse,
    FeedbackResponse,
    FeedbackSummaryResponse,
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
        try:
            args = tool_calls[0].function.arguments
            if args:
                return json.loads(args)
            logger.info("parsed_json_from_tool_call")
            return None
        except json.JSONDecodeError as e:
            # Попытка восстановить обрезанный JSON
            args = tool_calls[0].function.arguments or ""
            try:
                last_brace = args.rfind("}")
                if last_brace > 0:
                    truncated = args[: last_brace + 1]
                    result = json.loads(truncated)
                    logger.info("parsed_json_from_truncated", original_error=str(e))
                    return result
            except json.JSONDecodeError:
                pass
            logger.error(
                "feedback_parsing_failed",
                source="tool_call",
                error=str(e),
                raw_arguments=args[:500] if args else None,
            )
        except (AttributeError, TypeError) as e:
            logger.error(
                "feedback_parsing_failed",
                source="tool_call",
                error=str(e),
            )
        return None

    # Стратегия 2: JSON в content
    if content:
        json_match = re.search(r"\[.*\]|\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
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
    try:
        return BatchResponse.model_validate(raw_data)
    except ValidationError as e:
        logger.error(
            "pydantic_validation_failed",
            error=str(e),
            raw_data_preview=str(raw_data)[:500] if raw_data else None,
        )
        return None
    if content is None:
        content = getattr(message, "content", "") or ""

    # Стратегия 1: tool_call arguments
    tool_calls = getattr(message, "tool_calls", None) or []
    if tool_calls:
        try:
            args = tool_calls[0].function.arguments
            if args:
                return json.loads(args)
            logger.info("parsed_json_from_tool_call")
            return None
        except json.JSONDecodeError as e:
            # Попытка восстановить обрезанный JSON
            args = tool_calls[0].function.arguments or ""
            try:
                last_brace = args.rfind("}")
                if last_brace > 0:
                    truncated = args[: last_brace + 1]
                    result = json.loads(truncated)
                    logger.info("parsed_json_from_truncated", original_error=str(e))
                    return result
            except json.JSONDecodeError:
                pass
            logger.error(
                "feedback_parsing_failed",
                source="tool_call",
                error=str(e),
                raw_arguments=args[:500] if args else None,
            )
        except (AttributeError, TypeError) as e:
            logger.error(
                "feedback_parsing_failed",
                source="tool_call",
                error=str(e),
            )
        return None

    # Стратегия 2: JSON в content
    if content:
        json_match = re.search(r"\[.*\]|\{.*\}", content, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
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
    validated_fb: FeedbackResponse,
    fb_input: FeedbackInput | dict,
) -> FeedbackResult:
    """
    Строит FeedbackResult из валидированной Pydantic модели.

    Args:
        validated_fb: Валидированная модель FeedbackResponse.
        fb_input: Входные данные отзыва (для answers_basics).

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
            confidence=chunk.confidence,
        )
        for chunk in validated_fb.chunks
    ]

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
    feedback_summary = FeedbackSummary(
        overall_sentiment=summary.overall_sentiment,
        headline=summary.headline,
        is_detailed=summary.is_detailed,
        main_topics=summary.main_topics,
        writing_style=summary.writing_style,
        detailed_topics_overall=summary.detailed_topics_overall,
    )

    if isinstance(fb_input, FeedbackInput):
        answers_basics_input = fb_input.answers_basics or {}
    else:
        answers_basics_input = fb_input.get("answers_basics", {})

    return FeedbackResult(
        feedback_id=validated_fb.feedback_id,
        chunks=chunks,
        answers_basics=answers_basics_input,
        answers_details=answers_details,
        feedback_summary=feedback_summary,
    )


def build_feedback_result_from_validated(
    validated_fb: FeedbackResponse,
    fb_input: FeedbackInput | dict,
) -> FeedbackResult:
    """
    Строит FeedbackResult из валидированной Pydantic модели.

    Args:
        validated_fb: Валидированная модель FeedbackResponse.
        fb_input: Входные данные отзыва (для answers_basics).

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
            confidence=chunk.confidence,
        )
        for chunk in validated_fb.chunks
    ]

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
    feedback_summary = FeedbackSummary(
        overall_sentiment=summary.overall_sentiment,
        headline=summary.headline,
        is_detailed=summary.is_detailed,
        main_topics=summary.main_topics,
        writing_style=summary.writing_style,
        detailed_topics_overall=summary.detailed_topics_overall,
    )

    if isinstance(fb_input, FeedbackInput):
        answers_basics_input = fb_input.answers_basics or {}
    else:
        answers_basics_input = fb_input.get("answers_basics", {})

    return FeedbackResult(
        feedback_id=validated_fb.feedback_id,
        chunks=chunks,
        answers_basics=answers_basics_input,
        answers_details=answers_details,
        feedback_summary=feedback_summary,
    )


def build_feedback_result(
    feedback_id: int,
    fb_result: dict,
    fb_input: FeedbackInput | dict,
) -> FeedbackResult:
    """
    Строит FeedbackResult из сырого JSON ответа LLM.

    Args:
        feedback_id: ID отзыва.
        fb_result: Сырой JSON результат для одного отзыва.
        fb_input: Входные данные отзыва (для answers_basics).

    Returns:
        FeedbackResult: Результат анализа.
    """
    # Чанки
    chunks_data = fb_result.get("chunks", [])
    chunks = [
        ChunkResult(
            chunk_id=chunk.get("chunk_id", ""),
            text=chunk.get("text", ""),
            sentiment=float(chunk.get("sentiment", 0)),
            topics=chunk.get("topics", [])[:3],
            chunk_type=chunk.get("chunk_type", "общее"),
            related_chunk_ids=chunk.get("related_chunk_ids", []),
            confidence=float(chunk.get("confidence", 1.0)),
        )
        for chunk in chunks_data
    ]

    # Answers details
    answers_details_raw = fb_result.get("answers_details", {})
    answers_details = {}
    for qt, detail in answers_details_raw.items():
        headline = detail.get("headline")
        answers_details[qt] = AnswerDetail(
            chunk_type=qt,
            headline=headline,
            sentiment=float(detail.get("sentiment", 0)),
            is_detailed=bool(detail.get("is_detailed", True)),
            detailed_topics=detail.get("detailed_topics", []),
        )

    # Summary
    summary_raw = fb_result.get("feedback_summary", {})
    feedback_summary = FeedbackSummary(
        overall_sentiment=float(summary_raw.get("overall_sentiment", 0)),
        headline=summary_raw.get("headline", ""),
        is_detailed=bool(summary_raw.get("is_detailed", True)),
        main_topics=summary_raw.get("main_topics", [])[:2],
        writing_style=summary_raw.get("writing_style"),
        detailed_topics_overall=summary_raw.get("detailed_topics_overall", []),
    )

    # Answers basics из входных данных
    if isinstance(fb_input, FeedbackInput):
        answers_basics_input = fb_input.answers_basics or {}
    else:
        answers_basics_input = fb_input.get("answers_basics", {})

    return FeedbackResult(
        feedback_id=int(feedback_id),
        chunks=chunks,
        answers_basics=answers_basics_input,
        answers_details=answers_details,
        feedback_summary=feedback_summary,
    )


def parse_feedbacks_results(
    parsed_result: dict | None,
    feedbacks_input: list[FeedbackInput],
    use_pydantic_validation: bool = True,
) -> list[FeedbackResult]:
    """
    Парсит результаты LLM в список FeedbackResult.

    Args:
        parsed_result: Распарсенный JSON от LLM.
        feedbacks_input: Входные данные отзывов (для answers_basics).
        use_pydantic_validation: Использовать ли Pydantic валидацию.

    Returns:
        list[FeedbackResult]: Список результатов.
    """
    if not parsed_result:
        return []

    feedbacks_results = parsed_result.get("feedbacks", [])
    if not isinstance(feedbacks_results, list):
        logger.error(
            "feedbacks_not_array",
            feedbacks_type=type(feedbacks_results).__name__,
            feedbacks_preview=str(feedbacks_results)[:500] if feedbacks_results else None,
        )
        return []

    # Индекс входных данных по feedback_id
    input_by_id = {}
    for fb in feedbacks_input:
        if isinstance(fb, FeedbackInput):
            input_by_id[fb.feedback_id] = fb
        else:
            fid = fb.get("feedback_id") or fb.get("id")
            if fid is not None:
                input_by_id[fid] = fb

    results = []

    # Попытка Pydantic валидации
    if use_pydantic_validation:
        validated = validate_batch_response(parsed_result)
        if validated:
            logger.info(
                "pydantic_validation_success",
                feedbacks_count=len(validated.feedbacks),
            )
            for validated_fb in validated.feedbacks:
                fb_input = input_by_id.get(validated_fb.feedback_id, {})
                result = build_feedback_result_from_validated(validated_fb, fb_input)
                results.append(result)
            return results

    # Fallback: парсинг без валидации
    logger.warning("pydantic_validation_fallback_to_raw_parsing")
    for fb_result in feedbacks_results:
        feedback_id = fb_result.get("feedback_id")
        if feedback_id is None:
            continue

        fb_input = input_by_id.get(feedback_id, {})
        result = build_feedback_result(int(feedback_id), fb_result, fb_input)
        results.append(result)

    return results
