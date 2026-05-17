from sqlalchemy import Integer, and_, asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import join, joinedload

from app.core.logging import get_logger
from app.db.exceptions import DatabaseOperationError
from app.db.models import Chunk, ChunkTopic, Feedback, Topic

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


class AnalyticsRepository:
    """
    Аналитический репозиторий для работы с темами чанков.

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
        year: int | None = None,
        sentiment_min: float | None = None,
        sentiment_max: float | None = None,
    ) -> tuple[list[dict], int]:
        """
        Получает сводку по всем темам.

        Args:
            limit: Максимальное количество результатов.
            offset: Смещение для пагинации.
            sort_by: Поле для сортировки (topic, count, median_sentiment).
            sort_order: Направление сортировки (asc, desc).
            year: Фильтр по году (опционально).
            sentiment_min: Минимальный сентимент (опционально).
            sentiment_max: Максимальный сентимент (опционально).

        Returns:
            tuple[list[dict], int]: Список тем с агрегированными данными и общее количество уникальных тем.
        """
        try:
            sort_by = _validate_sort_by(sort_by)
            sort_order = sort_order.lower()
            sort_direction = desc if sort_order == "desc" else asc

            # Базовый JOIN с chunk_topics и topics
            base_join = (
                join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id).join(
                    Topic, ChunkTopic.topic_id == Topic.id
                ).join(Feedback, Chunk.feedback_id == Feedback.id)
            )

            # Применяем фильтры
            filters = []
            if year is not None:
                filters.append(Feedback.year == year)
            if sentiment_min is not None:
                filters.append(Chunk.sentiment >= sentiment_min)
            if sentiment_max is not None:
                filters.append(Chunk.sentiment <= sentiment_max)

            topic_chunk_join = (
                select(
                    Topic.display_name.label("topic"),
                    Chunk.id,
                    Chunk.feedback_id,
                    Chunk.sentiment,
                    Chunk.chunk_type,
                )
                .select_from(base_join)
                .where(and_(*filters) if filters else True)
                .subquery()
            )

            count_stmt = select(
                topic_chunk_join.c.topic,
                func.count(topic_chunk_join.c.id).label("total"),
                func.sum(func.cast(topic_chunk_join.c.chunk_type == "praise", Integer)).label(
                    "praise"
                ),
                func.sum(func.cast(topic_chunk_join.c.chunk_type == "problem", Integer)).label(
                    "problem"
                ),
                func.sum(func.cast(topic_chunk_join.c.chunk_type == "proposal", Integer)).label(
                    "proposal"
                ),
                func.sum(func.cast(topic_chunk_join.c.chunk_type == "solution", Integer)).label(
                    "solution"
                ),
                func.sum(func.cast(topic_chunk_join.c.chunk_type == "vibe", Integer)).label("vibe"),
                func.array_agg(topic_chunk_join.c.sentiment).label("sentiments"),
                func.array_agg(topic_chunk_join.c.chunk_type).label("chunk_types"),
            ).group_by(topic_chunk_join.c.topic)

            order_by_factories = {
                "topic": lambda: func.lower(topic_chunk_join.c.topic),
                "count": lambda: func.count(topic_chunk_join.c.id),
                "median_sentiment": lambda: func.avg(topic_chunk_join.c.sentiment),
                "praise": lambda: func.sum(
                    func.cast(topic_chunk_join.c.chunk_type == "praise", Integer)
                ),
                "problem": lambda: func.sum(
                    func.cast(topic_chunk_join.c.chunk_type == "problem", Integer)
                ),
                "proposal": lambda: func.sum(
                    func.cast(topic_chunk_join.c.chunk_type == "proposal", Integer)
                ),
                "solution": lambda: func.sum(
                    func.cast(topic_chunk_join.c.chunk_type == "solution", Integer)
                ),
                "vibe": lambda: func.sum(
                    func.cast(topic_chunk_join.c.chunk_type == "vibe", Integer)
                ),
            }

            if sort_by in order_by_factories:
                count_stmt = count_stmt.order_by(sort_direction(order_by_factories[sort_by]()))

            total_stmt = select(func.count()).select_from(
                select(topic_chunk_join.c.topic).distinct().subquery()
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
                for s, ct in zip(raw_sentiments, chunk_types, strict=True):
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
            # Используем JOIN с chunk_topics и topics
            topic_chunk_join = (
                select(
                    Topic.display_name.label("topic"),
                    func.sum(func.cast(Chunk.chunk_type == "praise", Integer)).label("praise"),
                    func.sum(func.cast(Chunk.chunk_type == "problem", Integer)).label("problem"),
                    func.sum(func.cast(Chunk.chunk_type == "solution", Integer)).label("solution"),
                    func.sum(func.cast(Chunk.chunk_type == "proposal", Integer)).label("proposal"),
                    func.sum(func.cast(Chunk.chunk_type == "vibe", Integer)).label("vibe"),
                )
                .select_from(
                    join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id).join(
                        Topic, ChunkTopic.topic_id == Topic.id
                    )
                )
                .group_by(Topic.display_name)
                .subquery()
            )

            result = await self.session.execute(
                select(
                    func.sum(topic_chunk_join.c.praise).label("praise"),
                    func.sum(topic_chunk_join.c.problem).label("problem"),
                    func.sum(topic_chunk_join.c.solution).label("solution"),
                    func.sum(topic_chunk_join.c.proposal).label("proposal"),
                    func.sum(topic_chunk_join.c.vibe).label("vibe"),
                    func.sum(
                        topic_chunk_join.c.praise
                        + topic_chunk_join.c.problem
                        + topic_chunk_join.c.solution
                        + topic_chunk_join.c.proposal
                        + topic_chunk_join.c.vibe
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
            # Валидация sort_by для фильтрованной таблицы (только topic, count, median_sentiment)
            valid_sort_fields = {"topic", "count", "median_sentiment"}
            if sort_by not in valid_sort_fields:
                sort_by = "count"  # Значение по умолчанию
            sort_order = sort_order.lower()
            sort_direction = desc if sort_order == "desc" else asc

            # Используем JOIN с chunk_topics и topics
            topic_chunk_join = (
                select(
                    Topic.display_name.label("topic"),
                    Chunk.id,
                    Chunk.feedback_id,
                    Chunk.sentiment,
                )
                .select_from(
                    join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id).join(
                        Topic, ChunkTopic.topic_id == Topic.id
                    )
                )
                .where(Chunk.chunk_type == chunk_type)
                .subquery()
            )

            count_stmt = select(
                topic_chunk_join.c.topic,
                func.count(topic_chunk_join.c.id).label("count"),
                func.array_agg(topic_chunk_join.c.sentiment).label("sentiments"),
                func.array_agg(topic_chunk_join.c.feedback_id).label("feedback_ids"),
            ).group_by(topic_chunk_join.c.topic)

            order_by_factories = {
                "topic": lambda: func.lower(topic_chunk_join.c.topic),
                "count": lambda: func.count(topic_chunk_join.c.id),
                "median_sentiment": lambda: func.avg(topic_chunk_join.c.sentiment),
            }

            if sort_by in order_by_factories:
                count_stmt = count_stmt.order_by(sort_direction(order_by_factories[sort_by]()))

            total_stmt = select(func.count()).select_from(
                select(topic_chunk_join.c.topic).distinct().subquery()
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
            # Используем JOIN с chunk_topics вместо Chunk.topics.contains
            topic_join = join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id).join(
                Topic, ChunkTopic.topic_id == Topic.id
            )
            base_filter = Topic.display_name == topic_name

            stmt = select(Chunk).select_from(topic_join).where(base_filter)

            if chunk_type:
                stmt = stmt.where(Chunk.chunk_type == chunk_type)

            count_stmt = select(func.count(Chunk.id)).select_from(topic_join).where(base_filter)
            if chunk_type:
                count_stmt = count_stmt.where(Chunk.chunk_type == chunk_type)

            total_result = await self.session.execute(count_stmt)
            total = total_result.scalar() or 0

            unique_feedbacks_stmt = (
                select(func.count(func.distinct(Chunk.feedback_id)))
                .select_from(topic_join)
                .where(base_filter)
            )
            if chunk_type:
                unique_feedbacks_stmt = unique_feedbacks_stmt.where(Chunk.chunk_type == chunk_type)
            unique_result = await self.session.execute(unique_feedbacks_stmt)
            unique_feedbacks = unique_result.scalar() or 0

            sentiment_stmt = (
                select(
                    func.avg(Chunk.sentiment).label("avg"),
                    func.min(Chunk.sentiment).label("min"),
                    func.max(Chunk.sentiment).label("max"),
                )
                .select_from(topic_join)
                .where(base_filter)
            )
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
                .select_from(topic_join)
                .where(base_filter)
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

    async def get_topics_by_cooccurrence(
        self,
        filter_topics: list[str],
        limit: int = 100,
        offset: int = 0,
        sort_by: str = "count",
        sort_order: str = "desc",
        year: int | None = None,
        sentiment_min: float | None = None,
        sentiment_max: float | None = None,
        types: list[str] | None = None,
    ) -> tuple[list[dict], int]:
        """
        Получает темы, которые встречаются в чанках вместе с заданными темами.

        Args:
            filter_topics: Список нормализованных имён тем для фильтрации.
            limit: Максимальное количество результатов.
            offset: Смещение для пагинации.
            sort_by: Поле для сортировки.
            sort_order: Направление сортировки (asc, desc).
            year: Фильтр по году (опционально).
            sentiment_min: Минимальный сентимент (опционально).
            sentiment_max: Максимальный сентимент (опционально).
            types: Фильтр по типам чанков (опционально).

        Returns:
            tuple[list[dict], int]: Список тем с агрегированными данными и общее количество.
        """
        try:
            sort_by = _validate_sort_by(sort_by)
            sort_order = sort_order.lower()
            sort_direction = desc if sort_order == "desc" else asc

            # Получаем chunk_id чанков, содержащих заданные темы
            selected_topics_join = (
                join(ChunkTopic, Topic, ChunkTopic.topic_id == Topic.id)
                .join(Chunk, ChunkTopic.chunk_id == Chunk.id)
            )
            selected_chunks_subq = (
                select(ChunkTopic.chunk_id)
                .select_from(selected_topics_join)
                .where(Topic.display_name.in_(filter_topics))
                .group_by(ChunkTopic.chunk_id)
                .having(func.count(ChunkTopic.id) >= len(filter_topics))
                .subquery()
            )

            # Теперь ищем чанки, которые связаны с найденными
            # и получаем их темы (исключая уже выбранные)
            base_join = (
                join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id)
                .join(Topic, ChunkTopic.topic_id == Topic.id)
                .join(Feedback, Chunk.feedback_id == Feedback.id)
            )

            # Фильтры для основного запроса
            filters = [
                ChunkTopic.chunk_id.in_(select(selected_chunks_subq)),
                ~Topic.display_name.in_(filter_topics),  # исключаем уже выбранные темы
            ]
            if year is not None:
                filters.append(Feedback.year == year)
            if sentiment_min is not None:
                filters.append(Chunk.sentiment >= sentiment_min)
            if sentiment_max is not None:
                filters.append(Chunk.sentiment <= sentiment_max)
            if types:
                filters.append(Chunk.chunk_type.in_(types))

            related_topics_join = (
                select(
                    Topic.display_name.label("topic"),
                    Chunk.id,
                    Chunk.sentiment,
                    Chunk.chunk_type,
                )
                .select_from(base_join)
                .where(and_(*filters))
                .subquery()
            )

            count_stmt = select(
                related_topics_join.c.topic,
                func.count(related_topics_join.c.id).label("total"),
                func.sum(
                    func.cast(related_topics_join.c.chunk_type == "praise", Integer)
                ).label("praise"),
                func.sum(
                    func.cast(related_topics_join.c.chunk_type == "problem", Integer)
                ).label("problem"),
                func.sum(
                    func.cast(related_topics_join.c.chunk_type == "proposal", Integer)
                ).label("proposal"),
                func.sum(
                    func.cast(related_topics_join.c.chunk_type == "solution", Integer)
                ).label("solution"),
                func.sum(
                    func.cast(related_topics_join.c.chunk_type == "vibe", Integer)
                ).label("vibe"),
                func.array_agg(related_topics_join.c.sentiment).label("sentiments"),
                func.array_agg(related_topics_join.c.chunk_type).label("chunk_types"),
            ).group_by(related_topics_join.c.topic)

            order_by_factories = {
                "topic": lambda: func.lower(related_topics_join.c.topic),
                "count": lambda: func.count(related_topics_join.c.id),
            }

            if sort_by in order_by_factories:
                count_stmt = count_stmt.order_by(sort_direction(order_by_factories[sort_by]()))

            total_stmt = select(func.count()).select_from(
                select(related_topics_join.c.topic).distinct().subquery()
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
                for s, ct in zip(raw_sentiments, chunk_types, strict=True):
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
                "topics_cooccurrence_failed",
                operation="get_topics_by_cooccurrence",
                filter_topics=filter_topics,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить связанные темы",
                operation="get_topics_by_cooccurrence",
                original_error=e,
            ) from e

    async def get_chunks_by_topics(
        self,
        topics: list[str],
        limit: int = 20,
        offset: int = 0,
        year: int | None = None,
        sentiment_min: float | None = None,
        sentiment_max: float | None = None,
        types: list[str] | None = None,
        sort_by: str = "sentiment",
        sort_order: str = "asc",
    ) -> tuple[list[dict], int]:
        """
        Получает чанки, отфильтрованные по тегам.

        Args:
            topics: Список нормализованных имён тем для фильтрации.
            limit: Максимальное количество результатов.
            offset: Смещение для пагинации.
            year: Фильтр по году (опционально).
            sentiment_min: Минимальный сентимент (опционально).
            sentiment_max: Максимальный сентимент (опционально).
            types: Фильтр по типам чанков (опционально).
            sort_by: Поле сортировки (sentiment, answered_at).
            sort_order: Направление сортировки (asc, desc).

        Returns:
            tuple[list[dict], int]: Список чанков с данными об ответах и общее количество.
        """
        try:
            base_join = (
                join(ChunkTopic, Chunk, ChunkTopic.chunk_id == Chunk.id)
                .join(Topic, ChunkTopic.topic_id == Topic.id)
                .join(Feedback, Chunk.feedback_id == Feedback.id)
            )

            matching_chunks = (
                select(ChunkTopic.chunk_id)
                .join(Topic, ChunkTopic.topic_id == Topic.id)
                .where(Topic.display_name.in_(topics))
                .group_by(ChunkTopic.chunk_id)
                .having(func.count(ChunkTopic.id) >= len(topics))
            )
            filters = [Chunk.id.in_(matching_chunks)]
            if year is not None:
                filters.append(Feedback.year == year)
            if sentiment_min is not None:
                filters.append(Chunk.sentiment >= sentiment_min)
            if sentiment_max is not None:
                filters.append(Chunk.sentiment <= sentiment_max)
            if types:
                filters.append(Chunk.chunk_type.in_(types))

            count_stmt = (
                select(func.count(Chunk.id))
                .select_from(base_join)
                .where(and_(*filters))
            )
            total_result = await self.session.execute(count_stmt)
            total = total_result.scalar() or 0

            # Для сортировки получаем достаточно чанков и сортируем в памяти
            chunks_stmt = (
                select(Chunk)
                .options(
                    joinedload(Chunk.chunk_topics).joinedload(ChunkTopic.topic),
                    joinedload(Chunk.feedback).joinedload(Feedback.answers),
                )
                .select_from(base_join)
                .where(and_(*filters))
                .order_by(Chunk.feedback_id, Chunk.position)
                .limit(limit * 3 + offset)
            )
            result = await self.session.execute(chunks_stmt)
            chunks = result.scalars().unique().all()

            # Группируем чанки по feedback_id
            feedback_groups: dict[int, list[dict]] = {}
            feedback_metadata: dict[int, dict] = {}

            for chunk in chunks:
                feedback = chunk.feedback

                # Определяем дату ответа (answered_at или fallback на created_at)
                if feedback and feedback.answered_at:
                    answered_at = feedback.answered_at
                else:
                    answered_at = chunk.created_at

                # Вычисляем агрегированный сентимент для группы (ещё не знаем всех чанков)
                item = {
                    "id": chunk.id,
                    "text": chunk.text,
                    "chunk_type": chunk.chunk_type,
                    "sentiment": chunk.sentiment,
                    "topics": [ct.topic.display_name for ct in chunk.chunk_topics if ct.topic],
                    "feedback_id": chunk.feedback_id,
                    "position": chunk.position or 0,
                    "start_char": chunk.start_char,
                    "end_char": chunk.end_char,
                    "answered_at": answered_at.isoformat() if answered_at else None,
                    "feedback_avg_sentiment": 0.0,  # будет вычислено
                }

                # Добавляем answer
                answer = None
                if feedback and feedback.answers:
                    matching_answer = next(
                        (a for a in feedback.answers if a.question_type == chunk.chunk_type),
                        feedback.answers[0],
                    )
                    if matching_answer:
                        answer = {
                            "answer_text": matching_answer.answer_text,
                            "headline": matching_answer.headline,
                            "sentiment": matching_answer.sentiment,
                            "detailed_topics": matching_answer.detailed_topics or [],
                        }
                item["answer"] = answer

                fb_id = chunk.feedback_id
                if fb_id not in feedback_groups:
                    feedback_groups[fb_id] = []
                    feedback_metadata[fb_id] = {
                        "answered_at": answered_at,
                        "sentiments": [],
                    }
                feedback_groups[fb_id].append(item)
                feedback_metadata[fb_id]["sentiments"].append(chunk.sentiment)

            # Вычисляем средний сентимент для каждой группы
            for fb_id in feedback_metadata:
                sentiments = feedback_metadata[fb_id]["sentiments"]
                feedback_metadata[fb_id]["avg_sentiment"] = sum(sentiments) / len(sentiments) if sentiments else 0.0

            # Сортируем группы
            is_desc = sort_order == "desc"

            def get_group_key(fb_id: int) -> tuple:
                if sort_by == "answered_at":
                    date = feedback_metadata[fb_id]["answered_at"]
                    # Для NULL дат используем минимальную дату
                    if date is None:
                        date_val = 0
                    else:
                        date_val = date.timestamp() if hasattr(date, 'timestamp') else 0
                    return (date_val if is_desc else -date_val, 0)
                else:  # sentiment
                    return (feedback_metadata[fb_id]["avg_sentiment"] if is_desc else -feedback_metadata[fb_id]["avg_sentiment"], 0)

            sorted_feedback_ids = sorted(feedback_groups.keys(), key=get_group_key, reverse=is_desc)

            # Формируем финальный список с учётом offset и limit
            all_items: list[dict] = []
            for fb_id in sorted_feedback_ids:
                chunks_in_group = sorted(feedback_groups[fb_id], key=lambda x: x["position"])
                for item in chunks_in_group:
                    del item["position"]  # удаляем служебное поле
                    del item["feedback_avg_sentiment"]  # удаляем служебное поле
                all_items.extend(chunks_in_group)

            total_count = total
            paginated_items = all_items[offset : offset + limit]

            return paginated_items, total_count
        except Exception as e:
            logger.error(
                "chunks_by_topic_failed",
                operation="get_chunks_by_topics",
                topics=topics,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить чанки по темам",
                operation="get_chunks_by_topics",
                original_error=e,
            ) from e
