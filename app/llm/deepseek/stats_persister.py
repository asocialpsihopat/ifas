"""Сохранение статистики LLM в БД.

Отвечает за:
- Сохранение статистики батча в feedback_chunking_stats
- Сохранение упрощённой статистики при отсутствии полных данных
"""

from app.core.logging import get_logger
from app.db.dto import FeedbackInput

logger = get_logger(__name__)


async def save_stats_to_db(
    feedbacks: list[FeedbackInput],
    feedbacks_results: list[dict],
    raw_response,
    duration: float,
    reasoning_tokens: int | None,
    cost: float | None,
    stage: str | None = None,
) -> None:
    """
    Сохраняет статистику в таблицу БД feedback_chunking_stats.

    Args:
        feedbacks: Исходные данные отзывов.
        feedbacks_results: Результаты парсинга от LLM.
        raw_response: Полный ответ от LLM API.
        duration: Время выполнения запроса в секундах.
        reasoning_tokens: Количество токенов в reasoning.
        cost: Стоимость запроса.
        stage: Этап обработки.
    """
    try:
        from app.db.database import worker_session
        from app.db.repositories import FeedbackChunkingStatsRepository

        async with worker_session() as session:
            stats_repo = FeedbackChunkingStatsRepository(session)
            usage = raw_response.usage

            feedback_ids = [
                int(fb.get("feedback_id", fb.get("id")))
                for fb in feedbacks_results
                if fb.get("feedback_id")
            ]

            provider = None
            if usage and hasattr(usage, "provider") and usage.provider:
                provider = str(usage.provider)

            reasoning_text = None
            if raw_response.choices:
                first_choice = raw_response.choices[0]
                reasoning_text = getattr(first_choice.message, "reasoning", None)

            await stats_repo.create(
                feedback_ids=feedback_ids,
                llm_request_id=raw_response.id,
                model=raw_response.model,
                provider=provider,
                duration_ms=duration * 1000,
                prompt_tokens=usage.prompt_tokens if usage else None,
                completion_tokens=usage.completion_tokens if usage else None,
                reasoning_tokens=reasoning_tokens,
                total_tokens=usage.total_tokens if usage else None,
                cost=cost,
                stage=stage,
                reasoning_text=reasoning_text,
            )

            await session.commit()

    except Exception as e:
        logger.error("failed_to_save_chunking_stats_to_db", error=str(e))


async def save_chunking_stats_simple(
    feedback_ids: list,
    stage: str | None,
    duration: float,
    raw_response,
) -> None:
    """
    Сохраняет упрощённую статистику чанкинга в БД.

    Используется когда нет доступа к полным данным feedbacks_results.

    Args:
        feedback_ids: IDs обработанных отзывов.
        stage: Этап обработки.
        duration: Время выполнения в секундах.
        raw_response: Ответ от LLM API.
    """
    try:
        from app.db.database import worker_session
        from app.db.repositories import FeedbackChunkingStatsRepository

        async with worker_session() as session:
            stats_repo = FeedbackChunkingStatsRepository(session)
            usage = raw_response.usage if raw_response else None

            provider = None
            if usage and hasattr(usage, "provider") and usage.provider:
                provider = str(usage.provider)

            await stats_repo.create(
                feedback_ids=[int(fid) for fid in feedback_ids if fid],
                llm_request_id=raw_response.id if raw_response else None,
                model=raw_response.model if raw_response else None,
                provider=provider,
                duration_ms=duration * 1000,
                prompt_tokens=usage.prompt_tokens if usage else None,
                completion_tokens=usage.completion_tokens if usage else None,
                reasoning_tokens=None,
                total_tokens=usage.total_tokens if usage else None,
                cost=getattr(usage, "cost", None) if usage else None,
                stage=stage,
            )

            await session.commit()

    except Exception as e:
        logger.error("failed_to_save_chunking_stats_maybe", error=str(e))
