from sqlalchemy import ARRAY, Integer, Text, asc, cast, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.exceptions import DatabaseOperationError
from app.db.models import Chunk

logger = get_logger(__name__)


def _calculate_median(values: list[float]) -> float | None:
    """Calculate median of a list of values."""
    if not values:
        return None
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    if n % 2 == 1:
        return sorted_vals[n // 2]
    return (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2


def _validate_sort_by(sort_by: str) -> str:
    """Validate and normalize sort_by parameter."""
    aliases = {
        "median": "median_sentiment",
        "total": "count",
    }
    sort_by = aliases.get(sort_by, sort_by)
    allowed = {
        "topic",
        "count",
        "median_sentiment",
        "praise",
        "problem",
        "proposal",
        "solution",
        "vibe",
    }
    if sort_by not in allowed:
        return "count"
    return sort_by


class TopicRepository:
    """
    Репозиторий для работы с темами чанков.

    Предоставляет методы для получения агрегированной информации
    о темах из таблицы chunks.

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

    async def get_topics_summary(
        self,
        limit: int = 100,
        offset: int = 0,
        sort_by: str = "count",
        sort_order: str = "desc",
    ) -> tuple[list[dict], int]:
        """
        Получает сводку по всем темам.

        Args:
            limit: Максимальное количество результатов.
            offset: Смещение для пагинации.
            sort_by: Поле для сортировки (topic, count, median_sentiment).
            sort_order: Направление сортировки (asc, desc).

        Returns:
            tuple[list[dict], int]: Список тем с агрегированными данными и общее количество уникальных тем.
        """
        try:
            sort_by = _validate_sort_by(sort_by)
            sort_order = sort_order.lower()
            sort_direction = desc if sort_order == "desc" else asc

            unnested_topics = select(
                func.unnest(Chunk.topics).label("topic"),
                Chunk.id,
                Chunk.feedback_id,
                Chunk.sentiment,
                Chunk.chunk_type,
            ).subquery()

            count_stmt = select(
                unnested_topics.c.topic,
                func.count(unnested_topics.c.id).label("total"),
                func.sum(func.cast(unnested_topics.c.chunk_type == "praise", Integer)).label(
                    "praise"
                ),
                func.sum(func.cast(unnested_topics.c.chunk_type == "problem", Integer)).label(
                    "problem"
                ),
                func.sum(func.cast(unnested_topics.c.chunk_type == "proposal", Integer)).label(
                    "proposal"
                ),
                func.sum(func.cast(unnested_topics.c.chunk_type == "solution", Integer)).label(
                    "solution"
                ),
                func.sum(func.cast(unnested_topics.c.chunk_type == "vibe", Integer)).label("vibe"),
                func.array_agg(unnested_topics.c.sentiment).label("sentiments"),
                func.array_agg(unnested_topics.c.chunk_type).label("chunk_types"),
            ).group_by(unnested_topics.c.topic)

            ORDER_BY_FACTORIES = {
                "topic": lambda: func.lower(unnested_topics.c.topic),
                "count": lambda: func.count(unnested_topics.c.id),
                "median_sentiment": lambda: func.avg(unnested_topics.c.sentiment),
                "praise": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "praise", Integer)
                ),
                "problem": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "problem", Integer)
                ),
                "proposal": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "proposal", Integer)
                ),
                "solution": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "solution", Integer)
                ),
                "vibe": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "vibe", Integer)
                ),
            }

            if sort_by in ORDER_BY_FACTORIES:
                count_stmt = count_stmt.order_by(sort_direction(ORDER_BY_FACTORIES[sort_by]()))

            total_stmt = select(func.count()).select_from(
                select(unnested_topics.c.topic).distinct().subquery()
            )
            total_result = await self.session.execute(total_stmt)
            total = total_result.scalar() or 0

            count_stmt = count_stmt.limit(limit).offset(offset)
            result = await self.session.execute(count_stmt)
            rows = result.all()

            topics = []
            for row in rows:
                sentiments: list[float] = []
                chunk_types = row.chunk_types or []
                raw_sentiments = row.sentiments or []
                sentiment_by_type: dict[str, list[float]] = {
                    "praise": [],
                    "problem": [],
                    "proposal": [],
                    "solution": [],
                    "vibe": [],
                }
                for s, ct in zip(raw_sentiments, chunk_types):
                    if s is not None:
                        sentiment = float(s)
                        sentiments.append(sentiment)
                        if ct in sentiment_by_type:
                            sentiment_by_type[ct].append(sentiment)
                topics.append(
                    {
                        "topic": row.topic,
                        "total": row.total or 0,
                        "praise": row.praise or 0,
                        "problem": row.problem or 0,
                        "proposal": row.proposal or 0,
                        "solution": row.solution or 0,
                        "vibe": row.vibe or 0,
                        "total_median_sentiment": _calculate_median(sentiments),
                        "praise_median_sentiment": _calculate_median(sentiment_by_type["praise"]),
                        "problem_median_sentiment": _calculate_median(sentiment_by_type["problem"]),
                        "proposal_median_sentiment": _calculate_median(
                            sentiment_by_type["proposal"]
                        ),
                        "solution_median_sentiment": _calculate_median(
                            sentiment_by_type["solution"]
                        ),
                        "vibe_median_sentiment": _calculate_median(sentiment_by_type["vibe"]),
                    }
                )

            return topics, total
        except Exception as e:
            logger.error(
                "topics_summary_failed",
                operation="get_topics_summary",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить сводку по темам",
                operation="get_topics_summary",
                original_error=e,
            ) from e

    async def get_topics_totals(self) -> dict[str, int]:
        """
        Возвращает агрегированные суммы по всем типам чанков.

        Выполняет один SQL-запрос с SUM() вместо загрузки всех данных.

        Returns:
            dict[str, int]: {praise: N, problem: N, solution: N, proposal: N, vibe: N, total: N}
        """
        try:
            unnested = (
                select(
                    func.unnest(Chunk.topics).label("topic"),
                    func.sum(func.cast(Chunk.chunk_type == "praise", Integer)).label("praise"),
                    func.sum(func.cast(Chunk.chunk_type == "problem", Integer)).label("problem"),
                    func.sum(func.cast(Chunk.chunk_type == "solution", Integer)).label("solution"),
                    func.sum(func.cast(Chunk.chunk_type == "proposal", Integer)).label("proposal"),
                    func.sum(func.cast(Chunk.chunk_type == "vibe", Integer)).label("vibe"),
                )
                .group_by(func.unnest(Chunk.topics))
                .subquery()
            )

            result = await self.session.execute(
                select(
                    func.sum(unnested.c.praise).label("praise"),
                    func.sum(unnested.c.problem).label("problem"),
                    func.sum(unnested.c.solution).label("solution"),
                    func.sum(unnested.c.proposal).label("proposal"),
                    func.sum(unnested.c.vibe).label("vibe"),
                    func.sum(
                        unnested.c.praise
                        + unnested.c.problem
                        + unnested.c.solution
                        + unnested.c.proposal
                        + unnested.c.vibe
                    ).label("total"),
                )
            )
            row = result.one()
            return {
                "praise": int(row.praise or 0),
                "problem": int(row.problem or 0),
                "solution": int(row.solution or 0),
                "proposal": int(row.proposal or 0),
                "vibe": int(row.vibe or 0),
                "total": int(row.total or 0),
            }
        except Exception as e:
            logger.error(
                "topics_totals_failed",
                operation="get_topics_totals",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить суммы по темам",
                operation="get_topics_totals",
                original_error=e,
            ) from e

    async def get_topics_by_chunk_type(
        self,
        chunk_type: str,
        limit: int = 100,
        offset: int = 0,
        sort_by: str = "count",
        sort_order: str = "desc",
    ) -> tuple[list[dict], int]:
        """
        Получает темы для конкретного типа чанка.

        Args:
            chunk_type: Тип чанка (praise, problem, proposal, solution, vibe).
            limit: Максимальное количество результатов.
            offset: Смещение для пагинации.
            sort_by: Поле для сортировки (topic, count, median_sentiment).
            sort_order: Направление сортировки (asc, desc).

        Returns:
            tuple[list[dict], int]: Список тем с агрегированными данными и общее количество.
        """
        try:
            sort_by = _validate_sort_by(sort_by)
            sort_order = sort_order.lower()
            sort_direction = desc if sort_order == "desc" else asc

            unnested_topics = (
                select(
                    func.unnest(Chunk.topics).label("topic"),
                    Chunk.id,
                    Chunk.feedback_id,
                    Chunk.sentiment,
                )
                .where(Chunk.chunk_type == chunk_type)
                .subquery()
            )

            count_stmt = select(
                unnested_topics.c.topic,
                func.count(unnested_topics.c.id).label("count"),
                func.array_agg(unnested_topics.c.sentiment).label("sentiments"),
                func.array_agg(unnested_topics.c.feedback_id).label("feedback_ids"),
            ).group_by(unnested_topics.c.topic)

            ORDER_BY_FACTORIES = {
                "topic": lambda: func.lower(unnested_topics.c.topic),
                "count": lambda: func.count(unnested_topics.c.id),
                "median_sentiment": lambda: func.avg(unnested_topics.c.sentiment),
                "praise": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "praise", Integer)
                ),
                "problem": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "problem", Integer)
                ),
                "proposal": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "proposal", Integer)
                ),
                "solution": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "solution", Integer)
                ),
                "vibe": lambda: func.sum(
                    func.cast(unnested_topics.c.chunk_type == "vibe", Integer)
                ),
            }

            if sort_by in ORDER_BY_FACTORIES:
                count_stmt = count_stmt.order_by(sort_direction(ORDER_BY_FACTORIES[sort_by]()))

            total_stmt = select(func.count()).select_from(
                select(unnested_topics.c.topic).distinct().subquery()
            )
            total_result = await self.session.execute(total_stmt)
            total = total_result.scalar() or 0

            count_stmt = count_stmt.limit(limit).offset(offset)
            result = await self.session.execute(count_stmt)
            rows = result.all()

            topics = []
            for row in rows:
                sentiments = [float(s) for s in row.sentiments if s is not None]
                unique_feedbacks = len([f for f in row.feedback_ids if f is not None])
                topics.append(
                    {
                        "topic": row.topic,
                        "count": row.count,
                        "median_sentiment": _calculate_median(sentiments),
                        "unique_feedbacks": unique_feedbacks,
                    }
                )

            return topics, total
        except Exception as e:
            logger.error(
                "topics_by_chunk_type_failed",
                operation="get_topics_by_chunk_type",
                chunk_type=chunk_type,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить темы по типу чанка",
                operation="get_topics_by_chunk_type",
                original_error=e,
            ) from e

    async def get_topic_details(
        self,
        topic_name: str,
        chunk_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict:
        """
        Получает детальную информацию о конкретной теме.

        Args:
            topic_name: Название темы.
            chunk_type: Опциональный фильтр по типу чанка.
            limit: Максимальное количество чанков.
            offset: Смещение для пагинации.

        Returns:
            dict: Информация о теме включая список чанков.
        """
        try:
            topic_filter = cast([topic_name], Chunk.topics.type)

            stmt = select(Chunk).where(Chunk.topics.contains(topic_filter))

            if chunk_type:
                stmt = stmt.where(Chunk.chunk_type == chunk_type)

            count_stmt = select(func.count(Chunk.id)).where(Chunk.topics.contains(topic_filter))
            if chunk_type:
                count_stmt = count_stmt.where(Chunk.chunk_type == chunk_type)

            total_result = await self.session.execute(count_stmt)
            total = total_result.scalar() or 0

            unique_feedbacks_stmt = select(func.count(func.distinct(Chunk.feedback_id))).where(
                Chunk.topics.contains(topic_filter)
            )
            if chunk_type:
                unique_feedbacks_stmt = unique_feedbacks_stmt.where(Chunk.chunk_type == chunk_type)
            unique_result = await self.session.execute(unique_feedbacks_stmt)
            unique_feedbacks = unique_result.scalar() or 0

            sentiment_stmt = select(
                func.avg(Chunk.sentiment).label("avg"),
                func.min(Chunk.sentiment).label("min"),
                func.max(Chunk.sentiment).label("max"),
            ).where(Chunk.topics.contains(topic_filter))
            if chunk_type:
                sentiment_stmt = sentiment_stmt.where(Chunk.chunk_type == chunk_type)
            sentiment_result = await self.session.execute(sentiment_stmt)
            sentiment_row = sentiment_result.one()

            stmt = stmt.order_by(Chunk.sentiment.desc()).limit(limit).offset(offset)
            result = await self.session.execute(stmt)
            chunks = result.scalars().all()

            chunk_data = []
            for chunk in chunks:
                chunk_data.append(
                    {
                        "id": chunk.id,
                        "text": chunk.text,
                        "sentiment": chunk.sentiment,
                        "chunk_type": chunk.chunk_type,
                        "feedback_id": chunk.feedback_id,
                        "created_at": chunk.created_at.isoformat() if chunk.created_at else None,
                    }
                )

            # Подсчёт чанков по типам для данной темы
            counts_stmt = (
                select(Chunk.chunk_type, func.count(Chunk.id))
                .where(Chunk.topics.contains(cast([topic_name], ARRAY(Text))))
                .group_by(Chunk.chunk_type)
            )
            counts_result = await self.session.execute(counts_stmt)
            counts_by_type = {
                "praise": 0,
                "problem": 0,
                "solution": 0,
                "proposal": 0,
                "vibe": 0,
            }
            for row in counts_result.all():
                counts_by_type[row.chunk_type] = row.count

            return {
                "topic": topic_name,
                "total_count": total,
                "total_chunks": total,
                "unique_feedbacks": unique_feedbacks,
                "avg_sentiment": float(sentiment_row.avg) if sentiment_row.avg else None,
                "min_sentiment": float(sentiment_row.min) if sentiment_row.min else None,
                "max_sentiment": float(sentiment_row.max) if sentiment_row.max else None,
                "counts_by_type": counts_by_type,
                "chunks": chunk_data,
            }
        except Exception as e:
            logger.error(
                "topic_details_failed",
                operation="get_topic_details",
                topic_name=topic_name,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить детали темы",
                operation="get_topic_details",
                original_error=e,
            ) from e
