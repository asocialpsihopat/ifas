from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.dto import BatchStatsDTO, BatchSummaryDTO
from app.db.exceptions import DatabaseOperationError
from app.db.models import Chunk, Feedback, FeedbackChunkingStats
from app.core.logging import get_logger

logger = get_logger(__name__)


def _calc_stats(values: list[float | int]) -> dict:
    """Calculate aggregate statistics for a list of values."""
    if not values:
        return {"sum": None, "avg": None, "median": None, "min": None, "max": None}
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    median = (
        sorted_vals[n // 2] if n % 2 == 1 else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2
    )
    return {
        "sum": sum(values),
        "avg": sum(values) / n,
        "median": median,
        "min": sorted_vals[0],
        "max": sorted_vals[-1],
    }


class BatchStatsRepository:
    """
    Репозиторий для работы со статистикой обработки батчей отзывов.

    Предоставляет методы для получения агрегированной информации
    о батчах из таблицы feedback_chunking_stats.

    Attributes:
        session: Асинхронная сессия SQLAlchemy.
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Инициализирует репозиторий.

        Args:
            session: Асинхронная сессия базы данных.
        """
        self.session = session

    async def get_batches(
        self,
        year: int | None = None,
        limit: int = 100,
        offset: int = 0,
        stage: str | None = None,
    ) -> tuple[list[BatchStatsDTO], int]:
        """
        Получает список батчей с их статистикой.

        Args:
            year: Год для фильтрации отзывов в батчах (опционально).
            limit: Максимальное количество результатов.
            offset: Смещение для пагинации.
            stage: Фильтр по этапу обработки (stage1, stage2, или None для всех).

        Returns:
            tuple[list[BatchStatsDTO], int]: Список батчей и общее количество.
        """
        try:
            unnested_feedback_ids = select(
                func.unnest(FeedbackChunkingStats.feedback_ids).label("feedback_id"),
                FeedbackChunkingStats.id.label("stats_id"),
            )

            if year is not None:
                unnested_feedback_ids = unnested_feedback_ids.join(
                    Feedback,
                    Feedback.id == func.unnest(FeedbackChunkingStats.feedback_ids),
                ).where(Feedback.year == year)

            unnested_subquery = unnested_feedback_ids.subquery()

            chunks_per_feedback = (
                select(
                    Chunk.feedback_id.label("feedback_id"),
                    func.count(Chunk.id).label("chunks_count"),
                )
                .group_by(Chunk.feedback_id)
                .subquery()
            )

            stats_with_chunks = (
                select(
                    FeedbackChunkingStats.id,
                    FeedbackChunkingStats.batch_count,
                    FeedbackChunkingStats.total_tokens,
                    FeedbackChunkingStats.prompt_tokens,
                    FeedbackChunkingStats.reasoning_tokens,
                    FeedbackChunkingStats.completion_tokens,
                    FeedbackChunkingStats.duration_ms,
                    FeedbackChunkingStats.cost,
                    FeedbackChunkingStats.created_at,
                    FeedbackChunkingStats.stage,
                    func.coalesce(func.sum(chunks_per_feedback.c.chunks_count), 0).label(
                        "total_chunks"
                    ),
                )
                .outerjoin(
                    unnested_subquery,
                    unnested_subquery.c.stats_id == FeedbackChunkingStats.id,
                )
                .outerjoin(
                    chunks_per_feedback,
                    chunks_per_feedback.c.feedback_id == unnested_subquery.c.feedback_id,
                )
            )

            if stage is not None:
                stats_with_chunks = stats_with_chunks.where(FeedbackChunkingStats.stage == stage)

            count_stmt = select(func.count(FeedbackChunkingStats.id))
            if stage is not None:
                count_stmt = count_stmt.where(FeedbackChunkingStats.stage == stage)
            total_result = await self.session.execute(count_stmt)
            total = total_result.scalar() or 0

            stats_with_chunks = (
                stats_with_chunks.group_by(FeedbackChunkingStats.id)
                .order_by(FeedbackChunkingStats.created_at.desc())
                .limit(limit)
                .offset(offset)
            )

            result = await self.session.execute(stats_with_chunks)
            rows = result.all()

            batches = []
            for row in rows:
                batches.append(
                    BatchStatsDTO(
                        id=row.id,
                        batch_count=row.batch_count,
                        total_chunks=row.total_chunks or 0,
                        total_tokens=row.total_tokens,
                        prompt_tokens=row.prompt_tokens,
                        reasoning_tokens=row.reasoning_tokens,
                        completion_tokens=row.completion_tokens,
                        duration_ms=row.duration_ms,
                        cost=row.cost,
                        created_at=row.created_at,
                        stage=row.stage,
                    )
                )

            return batches, total
        except Exception as e:
            logger.error(
                "batches_list_failed",
                operation="get_batches",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить список батчей",
                operation="get_batches",
                original_error=e,
            ) from e

    async def get_batches_summary(
        self,
        year: int | None = None,
        stage: str | None = None,
    ) -> BatchSummaryDTO | None:
        """
        Получает агрегированную статистику по всем батчам.

        Args:
            year: Год для фильтрации (опционально).
            stage: Фильтр по этапу обработки (опционально).

        Returns:
            BatchSummaryDTO | None: Агрегированная статистика или None если данных нет.
        """
        try:
            unnested_feedback_ids = select(
                func.unnest(FeedbackChunkingStats.feedback_ids).label("feedback_id"),
                FeedbackChunkingStats.id.label("stats_id"),
                FeedbackChunkingStats.batch_count,
            )

            if year is not None:
                unnested_feedback_ids = unnested_feedback_ids.join(
                    Feedback,
                    Feedback.id == func.unnest(FeedbackChunkingStats.feedback_ids),
                ).where(Feedback.year == year)

            unnested_subquery = unnested_feedback_ids.subquery()

            query = select(
                func.count(FeedbackChunkingStats.id).label("batches_count"),
                func.sum(FeedbackChunkingStats.batch_count).label("total_feedbacks"),
                func.sum(FeedbackChunkingStats.total_tokens).label("total_tokens"),
                func.sum(FeedbackChunkingStats.prompt_tokens).label("prompt_tokens"),
                func.sum(FeedbackChunkingStats.reasoning_tokens).label("reasoning_tokens"),
                func.sum(FeedbackChunkingStats.completion_tokens).label("completion_tokens"),
                func.sum(FeedbackChunkingStats.cost).label("total_cost"),
                func.sum(FeedbackChunkingStats.duration_ms).label("total_duration"),
            )

            if stage is not None:
                query = query.where(FeedbackChunkingStats.stage == stage)

            chunks_join = select(
                func.unnest(FeedbackChunkingStats.feedback_ids).label("feedback_id"),
            )
            if year is not None:
                chunks_join = chunks_join.join(
                    Feedback,
                    Feedback.id == func.unnest(FeedbackChunkingStats.feedback_ids),
                ).where(Feedback.year == year)
            chunks_subquery = chunks_join.subquery()

            chunks_count_query = select(func.count(Chunk.id)).where(
                Chunk.feedback_id.in_(select(chunks_subquery))
            )
            total_chunks_result = await self.session.execute(chunks_count_query)
            total_chunks = total_chunks_result.scalar() or 0

            result = await self.session.execute(query)
            row = result.one()

            if row.batches_count == 0:
                return None

            tokens_list = []
            prompt_list = []
            reasoning_list = []
            completion_list = []
            cost_list = []
            duration_list = []

            tokens_query = select(FeedbackChunkingStats.total_tokens)
            prompt_query = select(FeedbackChunkingStats.prompt_tokens)
            reasoning_query = select(FeedbackChunkingStats.reasoning_tokens)
            completion_query = select(FeedbackChunkingStats.completion_tokens)
            cost_query = select(FeedbackChunkingStats.cost)
            duration_query = select(FeedbackChunkingStats.duration_ms)

            if stage is not None:
                tokens_query = tokens_query.where(FeedbackChunkingStats.stage == stage)
                prompt_query = prompt_query.where(FeedbackChunkingStats.stage == stage)
                reasoning_query = reasoning_query.where(FeedbackChunkingStats.stage == stage)
                completion_query = completion_query.where(FeedbackChunkingStats.stage == stage)
                cost_query = cost_query.where(FeedbackChunkingStats.stage == stage)
                duration_query = duration_query.where(FeedbackChunkingStats.stage == stage)

            for res in await self.session.execute(tokens_query):
                if res[0] is not None:
                    tokens_list.append(res[0])
            for res in await self.session.execute(prompt_query):
                if res[0] is not None:
                    prompt_list.append(res[0])
            for res in await self.session.execute(reasoning_query):
                if res[0] is not None:
                    reasoning_list.append(res[0])
            for res in await self.session.execute(completion_query):
                if res[0] is not None:
                    completion_list.append(res[0])
            for res in await self.session.execute(cost_query):
                if res[0] is not None:
                    cost_list.append(res[0])
            for res in await self.session.execute(duration_query):
                if res[0] is not None:
                    duration_list.append(res[0])

            return BatchSummaryDTO(
                batches_count=row.batches_count or 0,
                total_feedbacks=row.total_feedbacks or 0,
                total_chunks=total_chunks,
                tokens_stats=_calc_stats(tokens_list),
                prompt_tokens_stats=_calc_stats(prompt_list),
                reasoning_tokens_stats=_calc_stats(reasoning_list),
                completion_tokens_stats=_calc_stats(completion_list),
                cost_stats=_calc_stats(cost_list),
                duration_stats=_calc_stats(duration_list),
            )
        except Exception as e:
            logger.error(
                "batches_summary_failed",
                operation="get_batches_summary",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить сводку по батчам",
                operation="get_batches_summary",
                original_error=e,
            ) from e
