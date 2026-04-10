"""
Репозиторий для работы со статистикой обработки батчей отзывов.

Предоставляет методы для получения агрегированной информации
о батчах из таблицы feedback_chunking_stats.
"""

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.dto import BatchStatsDTO, BatchSummaryDTO
from app.db.exceptions import DatabaseOperationError
from app.db.models import Chunk, Feedback, FeedbackAnswer, FeedbackChunkingStats

logger = get_logger(__name__)


@dataclass(frozen=True)
class StatsInput:
    """Входные данные для расчёта статистики батча."""

    total_tokens: int | None
    prompt_tokens: int | None
    reasoning_tokens: int | None
    completion_tokens: int | None
    cost: float | None
    duration_ms: float | None
    feedback_ids: list[int] | None
    batch_count: int | None


@dataclass
class CharsStatsResult:
    """Результат подсчёта символов по feedback ID."""

    feedback_id: int
    total_chars: int


@dataclass
class ChunksCountResult:
    """Результат подсчёта чанков по feedback ID."""

    feedback_id: int
    chunks_count: int


def _calc_stats(values: list[float | int]) -> dict[str, float | None]:
    """
    Вычисляет агрегированную статистику для списка значений.

    Args:
        values: Список числовых значений.

    Returns:
        dict: Словарь с sum, avg, median, min, max.
    """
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
        self._session = session

    @property
    def session(self) -> AsyncSession:
        """Асинхронная сессия базы данных."""
        return self._session

    async def create(
        self,
        feedback_ids: list[int],
        batch_count: int | None = None,
        stage: str | None = None,
        model: str | None = None,
        provider: str | None = None,
        duration_ms: float | None = None,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        reasoning_tokens: int | None = None,
        total_tokens: int | None = None,
        cost: float | None = None,
        llm_request_id: str | None = None,
        reasoning_text: str | None = None,
    ) -> FeedbackChunkingStats:
        """
        Создаёт новую запись статистики батча.

        Args:
            feedback_ids: Список ID отзывов в батче.
            batch_count: Количество отзывов в батче.
            stage: Этап обработки (stage1, stage2).
            model: Модель LLM.
            provider: Провайдер LLM.
            duration_ms: Время выполнения в миллисекундах.
            prompt_tokens: Токены промпта.
            completion_tokens: Токены ответа.
            reasoning_tokens: Токены reasoning.
            total_tokens: Всего токенов.
            cost: Стоимость в USD.
            llm_request_id: ID запроса к LLM.
            reasoning_text: Текст reasoning (для reasoning-моделей).

        Returns:
            FeedbackChunkingStats: Созданная запись.
        """
        try:
            stats = FeedbackChunkingStats(
                feedback_ids=feedback_ids,
                batch_count=batch_count or len(feedback_ids),
                stage=stage,
                model=model,
                provider=provider,
                duration_ms=duration_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                reasoning_tokens=reasoning_tokens,
                total_tokens=total_tokens,
                cost=cost,
                llm_request_id=llm_request_id,
                reasoning_text=reasoning_text,
            )
            self._session.add(stats)
            await self._session.flush()
            await self._session.refresh(stats)
            logger.info(
                "batch_stats_created",
                stats_id=stats.id,
                batch_count=batch_count,
                stage=stage,
            )
            return stats
        except Exception as e:
            logger.error(
                "batch_stats_creation_failed",
                operation="create",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать запись статистики батча",
                operation="create",
                original_error=e,
            ) from e

    async def _get_feedback_ids_for_year(self, year: int) -> list[int]:
        """
        Получает список ID отзывов для указанного года.

        Args:
            year: Год для фильтрации.

        Returns:
            list[int]: Список ID отзывов.
        """
        result = await self._session.execute(select(Feedback.id).where(Feedback.year == year))
        return [row[0] for row in result.fetchall()]

    async def _build_base_query(
        self,
        year: int | None = None,
        stage: str | None = None,
    ) -> select:
        """
        Строит базовый запрос для выборки батчей.

        Args:
            year: Год для фильтрации.
            stage: Фильтр по этапу обработки.

        Returns:
            select: SQLAlchemy запрос.
        """
        query = select(FeedbackChunkingStats)

        if year is not None:
            feedback_ids = await self._get_feedback_ids_for_year(year)
            if feedback_ids:
                query = query.where(FeedbackChunkingStats.feedback_ids.overlap(feedback_ids))
            else:
                return query.where(False)

        if stage is not None:
            query = query.where(FeedbackChunkingStats.stage == stage)

        return query

    async def _get_chunks_per_feedback(
        self,
        feedback_ids: set[int],
    ) -> dict[int, int]:
        """
        Получает количество чанков для каждого отзыва.

        Args:
            feedback_ids: Множество ID отзывов.

        Returns:
            dict[int, int]: Словарь feedback_id -> количество чанков.
        """
        if not feedback_ids:
            return {}

        query = (
            select(
                Chunk.feedback_id,
                func.count(Chunk.id).label("chunks_count"),
            )
            .where(Chunk.feedback_id.in_(feedback_ids))
            .group_by(Chunk.feedback_id)
        )
        result = await self._session.execute(query)
        return {row.feedback_id: row.chunks_count for row in result.fetchall()}

    async def _get_chars_per_feedback(
        self,
        feedback_ids: set[int],
    ) -> dict[int, int]:
        """
        Получает количество символов для каждого отзыва.

        Args:
            feedback_ids: Множество ID отзывов.

        Returns:
            dict[int, int]: Словарь feedback_id -> количество символов.
        """
        if not feedback_ids:
            return {}

        query = (
            select(
                FeedbackAnswer.feedback_id,
                func.sum(func.coalesce(func.length(FeedbackAnswer.answer_text), 0)).label(
                    "total_chars"
                ),
            )
            .where(FeedbackAnswer.feedback_id.in_(feedback_ids))
            .group_by(FeedbackAnswer.feedback_id)
        )
        result = await self._session.execute(query)
        return {row.feedback_id: row.total_chars for row in result.fetchall()}

    async def _get_total_chars(
        self,
        feedback_ids: set[int],
    ) -> int:
        """
        Получает общее количество символов для всех отзывов.

        Args:
            feedback_ids: Множество ID отзывов.

        Returns:
            int: Общее количество символов.
        """
        if not feedback_ids:
            return 0

        query = select(
            func.sum(func.coalesce(func.length(FeedbackAnswer.answer_text), 0)).label(
                "total_chars"
            ),
        ).where(FeedbackAnswer.feedback_id.in_(feedback_ids))
        result = await self._session.execute(query)
        return result.scalar() or 0

    async def _extract_stats_from_rows(
        self,
        rows: list[FeedbackChunkingStats],
    ) -> tuple[
        set[int],
        list[int],
        list[int],
        list[int],
        list[int],
        list[float],
        list[float],
    ]:
        """
        Извлекает статистические данные из списка батчей.

        Args:
            rows: Список записей FeedbackChunkingStats.

        Returns:
            Кортеж: (all_feedback_ids, tokens_list, prompt_list, reasoning_list, completion_list, cost_list, duration_list).
        """
        all_feedback_ids: set[int] = set()
        tokens_list: list[int] = []
        prompt_list: list[int] = []
        reasoning_list: list[int] = []
        completion_list: list[int] = []
        cost_list: list[float] = []
        duration_list: list[float] = []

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

        return (
            all_feedback_ids,
            tokens_list,
            prompt_list,
            reasoning_list,
            completion_list,
            cost_list,
            duration_list,
        )

    async def get_batches(
        self,
        year: int | None = None,
        stage: str | None = None,
    ) -> tuple[list[BatchStatsDTO], int]:
        """
        Получает список всех батчей.

        Args:
            year: Год для фильтрации (опционально).
            stage: Фильтр по этапу обработки (опционально).

        Returns:
            tuple[list[BatchStatsDTO], int]: Список батчей и общее количество.
        """
        try:
            base_query = await self._build_base_query(year, stage)
            if base_query is None:
                return [], 0

            count_query = select(func.count(FeedbackChunkingStats.id))
            if year is not None:
                feedback_ids = await self._get_feedback_ids_for_year(year)
                if feedback_ids:
                    count_query = count_query.where(
                        FeedbackChunkingStats.feedback_ids.overlap(feedback_ids)
                    )
                else:
                    return [], 0
            if stage is not None:
                count_query = count_query.where(FeedbackChunkingStats.stage == stage)

            total_result = await self._session.execute(count_query)
            total = total_result.scalar() or 0

            base_query = base_query.order_by(FeedbackChunkingStats.created_at.desc())
            result = await self._session.execute(base_query)
            rows = result.scalars().all()

            if not rows:
                return [], total

            all_feedback_ids = {fid for stats in rows for fid in (stats.feedback_ids or [])}
            chunks_per_feedback = await self._get_chunks_per_feedback(all_feedback_ids)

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
                        feedback_ids=stats.feedback_ids,
                        reasoning_text=stats.reasoning_text,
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
            base_query = await self._build_base_query(year, stage)
            if base_query is None:
                return None

            result = await self._session.execute(base_query)
            rows = result.scalars().all()

            if not rows:
                return None

            (
                all_feedback_ids,
                tokens_list,
                prompt_list,
                reasoning_list,
                completion_list,
                cost_list,
                duration_list,
            ) = await self._extract_stats_from_rows(rows)

            total_chunks = 0
            if all_feedback_ids:
                chunks_count_query = select(func.count(Chunk.id)).where(
                    Chunk.feedback_id.in_(all_feedback_ids)
                )
                chunks_result = await self._session.execute(chunks_count_query)
                total_chunks = chunks_result.scalar() or 0

            chunks_per_batch_list = [
                len(stats.feedback_ids) for stats in rows if stats.feedback_ids
            ]

            chunks_per_feedback = await self._get_chunks_per_feedback(all_feedback_ids)
            chunks_per_feedback_list = list(chunks_per_feedback.values())

            chars_per_feedback = await self._get_chars_per_feedback(all_feedback_ids)
            chars_per_feedback_list = list(chars_per_feedback.values())
            total_chars = sum(chars_per_feedback_list)

            total_feedbacks = sum(row.batch_count or 0 for row in rows)
            chars_per_batch_sum = total_chars
            chars_per_batch_avg = (
                total_chars / len(chars_per_feedback_list) if chars_per_feedback_list else 0
            )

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
                chunks_per_feedback_stats=_calc_stats(chunks_per_feedback_list),
                chunks_per_batch_stats=_calc_stats(chunks_per_batch_list),
                chars_per_feedback_stats=_calc_stats(chars_per_feedback_list),
                chars_per_batch_stats={
                    "sum": chars_per_batch_sum,
                    "avg": chars_per_batch_avg,
                    "median": None,
                    "min": None,
                    "max": None,
                },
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
            result = await self._session.execute(
                select(FeedbackChunkingStats).where(FeedbackChunkingStats.id == stats_id)
            )
            stats = result.scalar_one_or_none()
            if not stats:
                return None

            chunks_count_query = select(func.count(Chunk.id)).where(
                Chunk.feedback_id.in_(stats.feedback_ids or [])
            )
            chunks_result = await self._session.execute(chunks_count_query)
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
                feedback_ids=stats.feedback_ids,
                reasoning_text=stats.reasoning_text,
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

    async def update_reasoning_text(self, stats_id: int, reasoning_text: str) -> None:
        """
        Обновляет текст reasoning для батча.

        Args:
            stats_id: ID батча.
            reasoning_text: Текст reasoning.
        """
        try:
            result = await self._session.execute(
                select(FeedbackChunkingStats).where(FeedbackChunkingStats.id == stats_id)
            )
            stats = result.scalar_one_or_none()
            if stats:
                stats.reasoning_text = reasoning_text
                await self._session.flush()
                logger.info("reasoning_text_updated", stats_id=stats_id)
        except Exception as e:
            logger.error(
                "update_reasoning_text_failed",
                operation="update_reasoning_text",
                stats_id=stats_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось обновить reasoning_text",
                operation="update_reasoning_text",
                original_error=e,
            ) from e
