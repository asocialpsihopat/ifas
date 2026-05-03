"""
Репозиторий для работы с батчами отзывов.

Предоставляет методы для CRUD операций с батчами отзывов,
включая создание, получение, обновление статуса и агрегацию статистики.

Classes:
    FeedbackBatchRepository: Репозиторий для работы с FeedbackBatch.
"""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.dto import BatchSummaryDTO, FeedbackBatchDTO, LLMMetrics
from app.db.exceptions import DatabaseOperationError
from app.db.models import Chunk, Feedback, FeedbackAnswer, FeedbackBatch

logger = get_logger(__name__)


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


class FeedbackBatchRepository:
    """
    Репозиторий для работы с батчами отзывов.

    Предоставляет методы для создания, получения, обновления
    батчей отзывов и агрегирования статистики.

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
        stage: str,
        status: str = "NEW",
    ) -> FeedbackBatch:
        """
        Создаёт новый батч отзывов.

        Args:
            feedback_ids: Список ID отзывов в батче.
            stage: Этап обработки (stage1, stage2).
            status: Статус батча (по умолчанию NEW).

        Returns:
            FeedbackBatch: Созданный батч.
        """
        try:
            batch = FeedbackBatch(
                feedback_ids=feedback_ids,
                batch_count=len(feedback_ids) if feedback_ids else None,
                stage=stage,
                status=status,
            )
            self._session.add(batch)
            await self._session.flush()
            await self._session.refresh(batch)
            logger.info(
                "feedback_batch_created",
                batch_id=batch.id,
                feedback_count=batch.batch_count,
                stage=stage,
            )
            return batch
        except Exception as e:
            logger.error(
                "feedback_batch_creation_failed",
                operation="create",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать батч отзывов",
                operation="create",
                original_error=e,
            ) from e

    async def get_by_id(self, batch_id: int) -> FeedbackBatchDTO | None:
        """
        Получает батч по ID.

        Args:
            batch_id: ID батча.

        Returns:
            FeedbackBatchDTO | None: Данные батча или None если не найден.
        """
        try:
            result = await self._session.execute(
                select(FeedbackBatch).where(FeedbackBatch.id == batch_id)
            )
            batch = result.scalar_one_or_none()
            if not batch:
                return None

            # Получаем количество чанков для этого батча
            chunks_count = 0
            if batch.feedback_ids:
                chunks_result = await self._session.execute(
                    select(func.count(Chunk.id)).where(Chunk.feedback_id.in_(batch.feedback_ids))
                )
                chunks_count = chunks_result.scalar() or 0

            return self._batch_to_dto(batch, chunks_count)
        except Exception as e:
            logger.error(
                "feedback_batch_get_by_id_failed",
                operation="get_by_id",
                batch_id=batch_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить батч по ID",
                operation="get_by_id",
                original_error=e,
            ) from e

    async def update_status(self, batch_id: int, status: str) -> bool:
        """
        Обновляет статус батча.

        Args:
            batch_id: ID батча.
            status: Новый статус.

        Returns:
            bool: True если обновлено, False если батч не найден.
        """
        try:
            result = await self._session.execute(
                select(FeedbackBatch).where(FeedbackBatch.id == batch_id)
            )
            batch = result.scalar_one_or_none()
            if not batch:
                return False

            batch.status = status
            await self._session.flush()
            logger.info(
                "feedback_batch_status_updated",
                batch_id=batch_id,
                status=status,
            )
            return True
        except Exception as e:
            logger.error(
                "feedback_batch_update_status_failed",
                operation="update_status",
                batch_id=batch_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось обновить статус батча",
                operation="update_status",
                original_error=e,
            ) from e

    async def mark_completed(self, batch_id: int, metrics: LLMMetrics) -> bool:
        """
        Помечает батч как завершённый и сохраняет метрики LLM.

        Args:
            batch_id: ID батча.
            metrics: Метрики LLM взаимодействия.

        Returns:
            bool: True если обновлено, False если батч не найден.
        """
        try:
            result = await self._session.execute(
                select(FeedbackBatch).where(FeedbackBatch.id == batch_id)
            )
            batch = result.scalar_one_or_none()
            if not batch:
                return False

            batch.status = "COMPLETED"
            batch.completed_at = datetime.now(UTC)

            # Сохраняем метрики
            batch.llm_request_id = metrics.llm_request_id
            batch.model = metrics.model
            batch.provider = metrics.provider
            batch.prompt_tokens = metrics.prompt_tokens
            batch.completion_tokens = metrics.completion_tokens
            batch.reasoning_tokens = metrics.reasoning_tokens
            batch.total_tokens = metrics.total_tokens
            batch.cost = metrics.cost
            batch.duration_ms = metrics.duration_ms
            batch.reasoning_text = metrics.reasoning_text

            await self._session.flush()
            logger.info(
                "feedback_batch_completed",
                batch_id=batch_id,
                cost=metrics.cost,
                duration_ms=metrics.duration_ms,
            )
            return True
        except Exception as e:
            logger.error(
                "feedback_batch_mark_completed_failed",
                operation="mark_completed",
                batch_id=batch_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось завершить батч",
                operation="mark_completed",
                original_error=e,
            ) from e

    async def mark_failed(self, batch_id: int, error_message: str) -> bool:
        """
        Помечает батч как неуспешный.

        Args:
            batch_id: ID батча.
            error_message: Сообщение об ошибке.

        Returns:
            bool: True если обновлено, False если батч не найден.
        """
        try:
            result = await self._session.execute(
                select(FeedbackBatch).where(FeedbackBatch.id == batch_id)
            )
            batch = result.scalar_one_or_none()
            if not batch:
                return False

            batch.status = "FAILED"
            batch.completed_at = datetime.now(UTC)
            await self._session.flush()
            logger.warning(
                "feedback_batch_failed",
                batch_id=batch_id,
                error=error_message,
            )
            return True
        except Exception as e:
            logger.error(
                "feedback_batch_mark_failed_failed",
                operation="mark_failed",
                batch_id=batch_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось пометить батч как неуспешный",
                operation="mark_failed",
                original_error=e,
            ) from e

    async def get_summary(
        self,
        year: int | None = None,
        stage: str | None = None,
    ) -> BatchSummaryDTO | None:
        """
        Получает агрегированную статистику по батчам.

        Args:
            year: Год для фильтрации (опционально).
            stage: Фильтр по этапу обработки (опционально).

        Returns:
            BatchSummaryDTO | None: Агрегированная статистика или None если данных нет.
        """
        try:
            query = select(FeedbackBatch).where(FeedbackBatch.status == "COMPLETED")

            if year is not None:
                feedback_ids_subquery = select(Feedback.id).where(Feedback.year == year).subquery()
                query = query.where(
                    FeedbackBatch.feedback_ids.overlap(
                        select(func.unnest(feedback_ids_subquery.c.id))
                    )
                )

            if stage is not None:
                query = query.where(FeedbackBatch.stage == stage)

            result = await self._session.execute(query)
            batches = result.scalars().all()

            if not batches:
                return None

            # Извлекаем статистику
            all_feedback_ids: set[int] = set()
            tokens_list: list[int] = []
            prompt_list: list[int] = []
            reasoning_list: list[int] = []
            completion_list: list[int] = []
            cost_list: list[float] = []
            duration_list: list[float] = []

            for batch in batches:
                if batch.feedback_ids:
                    all_feedback_ids.update(batch.feedback_ids)
                if batch.total_tokens is not None:
                    tokens_list.append(batch.total_tokens)
                if batch.prompt_tokens is not None:
                    prompt_list.append(batch.prompt_tokens)
                if batch.reasoning_tokens is not None:
                    reasoning_list.append(batch.reasoning_tokens)
                if batch.completion_tokens is not None:
                    completion_list.append(batch.completion_tokens)
                if batch.cost is not None:
                    cost_list.append(batch.cost)
                if batch.duration_ms is not None:
                    duration_list.append(batch.duration_ms)

            # Подсчёт чанков
            total_chunks = 0
            if all_feedback_ids:
                chunks_count_query = select(func.count(Chunk.id)).where(
                    Chunk.feedback_id.in_(all_feedback_ids)
                )
                chunks_result = await self._session.execute(chunks_count_query)
                total_chunks = chunks_result.scalar() or 0

            # chunks_per_batch: реальное количество чанков, а не batch_count
            # Считаем чанки для каждого батча отдельно
            chunks_per_batch_list = []
            if all_feedback_ids:
                chunks_per_batch_query = (
                    select(Chunk.feedback_id, func.count(Chunk.id).label("chunks_count"))
                    .where(Chunk.feedback_id.in_(all_feedback_ids))
                    .group_by(Chunk.feedback_id)
                )
                chunks_per_batch_result = await self._session.execute(chunks_per_batch_query)
                chunks_per_feedback = {
                    row.feedback_id: row.chunks_count for row in chunks_per_batch_result
                }

                # Группируем по батчам
                for batch in batches:
                    if batch.feedback_ids:
                        batch_chunks = sum(
                            chunks_per_feedback.get(fb_id, 0) for fb_id in batch.feedback_ids
                        )
                        chunks_per_batch_list.append(batch_chunks)
                    else:
                        chunks_per_batch_list.append(0)

            # Чанки на отзыв
            chunks_per_feedback: dict[int, int] = {}
            if all_feedback_ids:
                chunks_query = (
                    select(
                        Chunk.feedback_id,
                        func.count(Chunk.id).label("chunks_count"),
                    )
                    .where(Chunk.feedback_id.in_(all_feedback_ids))
                    .group_by(Chunk.feedback_id)
                )
                chunks_result = await self._session.execute(chunks_query)
                chunks_per_feedback = {
                    row.feedback_id: row.chunks_count for row in chunks_result.fetchall()
                }

            # Символы на отзыв
            chars_per_feedback: dict[int, int] = {}
            if all_feedback_ids:
                chars_query = (
                    select(
                        FeedbackAnswer.feedback_id,
                        func.sum(func.coalesce(func.length(FeedbackAnswer.answer_text), 0)).label(
                            "total_chars"
                        ),
                    )
                    .where(FeedbackAnswer.feedback_id.in_(all_feedback_ids))
                    .group_by(FeedbackAnswer.feedback_id)
                )
                chars_result = await self._session.execute(chars_query)
                chars_per_feedback = {
                    row.feedback_id: row.total_chars for row in chars_result.fetchall()
                }

            # Символы на батч (сумма символов всех отзывов в батче)
            chars_per_batch_list = []
            for batch in batches:
                if batch.feedback_ids:
                    batch_chars = sum(
                        chars_per_feedback.get(fb_id, 0) for fb_id in batch.feedback_ids
                    )
                    chars_per_batch_list.append(batch_chars)
                else:
                    chars_per_batch_list.append(0)

            total_feedbacks = sum(batch.batch_count or 0 for batch in batches)
            total_chars = sum(chars_per_batch_list)

            return BatchSummaryDTO(
                batches_count=len(batches),
                total_feedbacks=total_feedbacks,
                total_chunks=total_chunks,
                tokens_stats=_calc_stats(tokens_list),
                prompt_tokens_stats=_calc_stats(prompt_list),
                reasoning_tokens_stats=_calc_stats(reasoning_list),
                completion_tokens_stats=_calc_stats(completion_list),
                cost_stats=_calc_stats(cost_list),
                duration_stats=_calc_stats(duration_list),
                chunks_per_feedback_stats=_calc_stats(list(chunks_per_feedback.values())),
                chunks_per_batch_stats=_calc_stats(chunks_per_batch_list),
                chars_per_feedback_stats=_calc_stats(list(chars_per_feedback.values())),
                chars_per_batch_stats=_calc_stats(chars_per_batch_list),
            )
        except Exception as e:
            logger.error(
                "feedback_batch_summary_failed",
                operation="get_summary",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить сводку по батчам",
                operation="get_summary",
                original_error=e,
            ) from e

    def _batch_to_dto(self, batch: FeedbackBatch, chunks_count: int = 0) -> FeedbackBatchDTO:
        """Конвертирует модель в DTO."""
        return FeedbackBatchDTO(
            id=batch.id,
            feedback_ids=batch.feedback_ids,
            batch_count=batch.batch_count,
            total_chunks=chunks_count,
            stage=batch.stage,
            status=batch.status,
            llm_request_id=batch.llm_request_id,
            model=batch.model,
            provider=batch.provider,
            prompt_tokens=batch.prompt_tokens,
            completion_tokens=batch.completion_tokens,
            reasoning_tokens=batch.reasoning_tokens,
            total_tokens=batch.total_tokens,
            cost=batch.cost,
            duration_ms=batch.duration_ms,
            reasoning_text=batch.reasoning_text,
            created_at=batch.created_at,
            completed_at=batch.completed_at,
        )

    async def get_batches(
        self,
        year: int | None = None,
        stage: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[FeedbackBatchDTO], int]:
        """
        Получает список батчей с пагинацией.

        Args:
            year: Год для фильтрации (опционально).
            stage: Фильтр по этапу обработки (опционально).
            limit: Максимальное количество записей.
            offset: Смещение для пагинации.

        Returns:
            tuple: (список батчей, общее количество).
        """
        try:
            query = select(FeedbackBatch).order_by(FeedbackBatch.created_at.desc())

            if year is not None:
                feedback_ids_subquery = select(Feedback.id).where(Feedback.year == year).subquery()
                query = query.where(
                    FeedbackBatch.feedback_ids.overlap(
                        select(func.unnest(feedback_ids_subquery.c.id))
                    )
                )

            if stage is not None:
                query = query.where(FeedbackBatch.stage == stage)

            count_query = select(func.count()).select_from(query.subquery())
            total_result = await self._session.execute(count_query)
            total = total_result.scalar() or 0

            query = query.limit(limit).offset(offset)
            result = await self._session.execute(query)
            batches = result.scalars().all()

            batch_dtos = []
            for batch in batches:
                chunks_count = 0
                if batch.feedback_ids:
                    chunks_result = await self._session.execute(
                        select(func.count(Chunk.id)).where(
                            Chunk.feedback_id.in_(batch.feedback_ids)
                        )
                    )
                    chunks_count = chunks_result.scalar() or 0

                batch_dtos.append(self._batch_to_dto(batch, chunks_count))

            return batch_dtos, total
        except Exception as e:
            logger.error(
                "feedback_batch_list_failed",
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
        """Алиас для get_summary для совместимости."""
        return await self.get_summary(year=year, stage=stage)

    async def list_batches(
        self,
        year: int | None = None,
        stage: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[FeedbackBatchDTO], int]:
        """Алиас для get_batches для совместимости."""
        return await self.get_batches(year=year, stage=stage, limit=limit, offset=offset)
