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

    async def _get_feedback_ids_for_year(self, year: int) -> list[int]:
        """
        Получает список ID отзывов для указанного года.

        Args:
            year: Год для фильтрации.

        Returns:
            list[int]: Список ID отзывов.
        """
        result = await self.session.execute(select(Feedback.id).where(Feedback.year == year))
        return [row[0] for row in result.fetchall()]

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
            base_query = select(FeedbackChunkingStats)

            if year is not None:
                feedback_ids = await self._get_feedback_ids_for_year(year)
                if feedback_ids:
                    base_query = base_query.where(
                        FeedbackChunkingStats.feedback_ids.overlap(feedback_ids)
                    )
                else:
                    return [], 0

            if stage is not None:
                base_query = base_query.where(FeedbackChunkingStats.stage == stage)

            count_query = select(func.count(FeedbackChunkingStats.id))
            if year is not None and feedback_ids:
                count_query = count_query.where(
                    FeedbackChunkingStats.feedback_ids.overlap(feedback_ids)
                )
            if stage is not None:
                count_query = count_query.where(FeedbackChunkingStats.stage == stage)

            total_result = await self.session.execute(count_query)
            total = total_result.scalar() or 0

            base_query = (
                base_query.order_by(FeedbackChunkingStats.created_at.desc())
                .limit(limit)
                .offset(offset)
            )

            result = await self.session.execute(base_query)
            rows = result.scalars().all()

            if not rows:
                return [], total

            all_feedback_ids = {fid for stats in rows for fid in (stats.feedback_ids or [])}

            chunks_query = (
                select(
                    Chunk.feedback_id,
                    func.count(Chunk.id).label("chunks_count"),
                )
                .where(Chunk.feedback_id.in_(all_feedback_ids))
                .group_by(Chunk.feedback_id)
            )
            chunks_result = await self.session.execute(chunks_query)
            chunks_per_feedback = {
                row.feedback_id: row.chunks_count for row in chunks_result.fetchall()
            }

            batches = []
            for stats in rows:
                total_chunks = sum(
                    chunks_per_feedback.get(fid, 0) for fid in (stats.feedback_ids or [])
                )
                batches.append(
                    BatchStatsDTO(
                        id=stats.id,
                        batch_count=stats.batch_count,
                        total_chunks=total_chunks,
                        total_tokens=stats.total_tokens,
                        prompt_tokens=stats.prompt_tokens,
                        reasoning_tokens=stats.reasoning_tokens,
                        completion_tokens=stats.completion_tokens,
                        duration_ms=stats.duration_ms,
                        cost=stats.cost,
                        created_at=stats.created_at,
                        stage=stats.stage,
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
            base_query = select(FeedbackChunkingStats)

            if year is not None:
                feedback_ids = await self._get_feedback_ids_for_year(year)
                if feedback_ids:
                    base_query = base_query.where(
                        FeedbackChunkingStats.feedback_ids.overlap(feedback_ids)
                    )
                else:
                    return None

            if stage is not None:
                base_query = base_query.where(FeedbackChunkingStats.stage == stage)

            result = await self.session.execute(base_query)
            rows = result.scalars().all()

            if not rows:
                return None

            total_chunks = 0
            tokens_list = []
            prompt_list = []
            reasoning_list = []
            completion_list = []
            cost_list = []
            duration_list = []

            all_feedback_ids = set()
            for stats in rows:
                if stats.feedback_ids:
                    all_feedback_ids.update(stats.feedback_ids)
                if stats.total_tokens is not None:
                    tokens_list.append(stats.total_tokens)
                if stats.prompt_tokens is not None:
                    prompt_list.append(stats.prompt_tokens)
                if stats.reasoning_tokens is not None:
                    reasoning_list.append(stats.reasoning_tokens)
                if stats.completion_tokens is not None:
                    completion_list.append(stats.completion_tokens)
                if stats.cost is not None:
                    cost_list.append(stats.cost)
                if stats.duration_ms is not None:
                    duration_list.append(stats.duration_ms)

            if all_feedback_ids:
                chunks_count_query = select(func.count(Chunk.id)).where(
                    Chunk.feedback_id.in_(all_feedback_ids)
                )
                chunks_result = await self.session.execute(chunks_count_query)
                total_chunks = chunks_result.scalar() or 0

            total_feedbacks = sum(row.batch_count or 0 for row in rows)

            return BatchSummaryDTO(
                batches_count=len(rows),
                total_feedbacks=total_feedbacks,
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

    async def get_batch_by_id(self, stats_id: int) -> BatchStatsDTO | None:
        """
        Получает батч по ID.

        Args:
            stats_id: ID записи статистики.

        Returns:
            BatchStatsDTO | None: Данные батча или None если не найден.
        """
        try:
            result = await self.session.execute(
                select(FeedbackChunkingStats).where(FeedbackChunkingStats.id == stats_id)
            )
            stats = result.scalar_one_or_none()
            if not stats:
                return None

            chunks_count_query = select(func.count(Chunk.id)).where(
                Chunk.feedback_id.in_(stats.feedback_ids or [])
            )
            chunks_result = await self.session.execute(chunks_count_query)
            chunks_count = chunks_result.scalar() or 0

            return BatchStatsDTO(
                id=stats.id,
                batch_count=stats.batch_count,
                total_chunks=chunks_count,
                total_tokens=stats.total_tokens,
                prompt_tokens=stats.prompt_tokens,
                reasoning_tokens=stats.reasoning_tokens,
                completion_tokens=stats.completion_tokens,
                duration_ms=stats.duration_ms,
                cost=stats.cost,
                created_at=stats.created_at,
                stage=stats.stage,
            )
        except Exception as e:
            logger.error(
                "batch_by_id_failed",
                operation="get_batch_by_id",
                stats_id=stats_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить батч по ID",
                operation="get_batch_by_id",
                original_error=e,
            ) from e
