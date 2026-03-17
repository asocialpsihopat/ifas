"""
Репозитории для работы с базой данных.

Содержит классы для выполнения CRUD операций над моделями
RawFeedback, Feedback и Chunk. Использует асинхронный SQLAlchemy.

Classes:
    RawFeedbackRepository: Репозиторий для работы с сырыми отзывами (архив).
    FeedbackRepository: Репозиторий для работы с нормализованными отзывами.
    ChunkRepository: Репозиторий для работы с чанками.
"""

from datetime import datetime
import time

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.exceptions import DatabaseOperationError
from app.db.models import Chunk, Feedback, Question, RawFeedback
from app.api import metrics as app_metrics

logger = get_logger(__name__)


class RawFeedbackRepository:
    """
    Репозиторий для работы с сырыми отзывами.

    Предоставляет методы для создания, чтения, обновления и удаления
    записей в таблице raw_feedbacks.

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

    async def create(
        self,
        year: int,
        answers: dict,
    ) -> RawFeedback:
        """
        Создает новую запись сырого отзыва (архив).

        Args:
            year: Год фестиваля.
            answers: JSON-строка с ответами на вопросы.

        Returns:
            RawFeedback: Созданная запись с заполненным id.

        Raises:
            DatabaseOperationError: При ошибке создания записи.
        """
        try:
            feedback = RawFeedback(
                year=year,
                answers=answers,
                uploaded_at=datetime.utcnow(),
            )
            self.session.add(feedback)
            await self.session.flush()
            await self.session.refresh(feedback)
            logger.debug("feedback_created", feedback_id=feedback.id, year=year)
            return feedback
        except Exception as e:
            logger.error(
                "feedback_creation_failed",
                operation="create_feedback",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось удалить отзыв",
                operation="delete_feedback",
                original_error=e,
            ) from e


class QuestionRepository:
    """
    Репозиторий для работы с вопросами пользователей.

    Позволяет создавать вопросы, искать дубликаты,
    получать список вопросов и увеличивать счётчик обращений.

    Attributes:
        session: Сессия базы данных.
    """

    def __init__(self, session: AsyncSession):
        """
        Инициализирует репозиторий.

        Args:
            session: Сессия базы данных.
        """
        self.session = session

    async def create(
        self,
        text: str,
        embedding: list[float] | None = None,
    ) -> Question:
        """
        Создаёт новый вопрос.

        Args:
            text: Текст вопроса.
            embedding: Векторное представление вопроса.

        Returns:
            Question: Созданный вопрос.
        """
        try:
            question = Question(
                text=text,
                embedding=embedding,
                cache_hits=0,
            )
            self.session.add(question)
            await self.session.flush()
            logger.debug("question_created", question_id=question.id, text=text[:50])
            return question
        except Exception as e:
            logger.error(
                "question_create_failed",
                operation="create_question",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать вопрос",
                operation="create_question",
                original_error=e,
            ) from e

    async def get_by_id(self, question_id: int) -> Question | None:
        """
        Получает вопрос по ID.

        Args:
            question_id: ID вопроса.

        Returns:
            Question | None: Вопрос или None если не найден.
        """
        try:
            result = await self.session.execute(select(Question).where(Question.id == question_id))
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "question_get_failed",
                operation="get_by_id",
                question_id=question_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить вопрос",
                operation="get_by_id",
                original_error=e,
            ) from e

    async def get_all(self, limit: int = 100, offset: int = 0) -> list[Question]:
        """
        Получает все вопросы с пагинацией.

        Args:
            limit: Максимальное количество результатов.
            offset: Смещение для пагинации.

        Returns:
            list[Question]: Список вопросов.
        """
        try:
            from sqlalchemy import select, desc

            stmt = select(Question).order_by(desc(Question.created_at)).limit(limit).offset(offset)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "question_list_failed",
                operation="get_all",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить список вопросов",
                operation="get_all",
                original_error=e,
            ) from e

    async def find_by_text(self, text: str) -> list[Question]:
        """
        Ищет вопросы с точным совпадением текста.

        Args:
            text: Текст для поиска.

        Returns:
            list[Question]: Список найденных вопросов.
        """
        try:
            from sqlalchemy import select, func

            stmt = select(Question).where(func.lower(Question.text) == text.lower())
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "question_find_failed",
                operation="find_by_text",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось найти вопросы",
                operation="find_by_text",
                original_error=e,
            ) from e

    async def increment_cache_hits(self, question_id: int) -> bool:
        """
        Увеличивает счётчик обращений к вопросу.

        Args:
            question_id: ID вопроса.

        Returns:
            bool: True если счётчик обновлён.
        """
        try:
            from sqlalchemy import update

            stmt = (
                update(Question)
                .where(Question.id == question_id)
                .values(cache_hits=Question.cache_hits + 1)
            )
            result = await self.session.execute(stmt)
            await self.session.flush()
            logger.debug("cache_hits_incremented", question_id=question_id)
            return result.rowcount > 0
        except Exception as e:
            logger.error(
                "cache_hits_increment_failed",
                operation="increment_cache_hits",
                question_id=question_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось обновить счётчик обращений",
                operation="increment_cache_hits",
                original_error=e,
            ) from e

    async def get_by_id(self, feedback_id: int) -> RawFeedback | None:
        """
        Получает отзыв по идентификатору.

        Args:
            feedback_id: ID отзыва.

        Returns:
            Optional[RawFeedback]: Найденный отзыв или None.
        """
        try:
            result = await self.session.execute(
                select(RawFeedback).where(RawFeedback.id == feedback_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "feedback_get_failed",
                operation="get_feedback_by_id",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить отзыв",
                operation="get_feedback_by_id",
                original_error=e,
            ) from e

    async def list_(
        self,
        year: int | None = None,
        limit: int = 50,
        offset: int = 0,
        sort_by: str = "id",
        sort_order: str = "asc",
    ) -> list[dict]:
        """
        Получает список отзывов.

        Args:
            year: Год для фильтрации (опционально).
            limit: Максимальное количество записей.
            offset: Смещение для пагинации.
            sort_by: Поле для сортировки (id, year, age, job_field, interview_date, created_at).
            sort_order: Направление сортировки (asc, desc).

        Returns:
            list[dict]: Список отзывов.
        """
        from sqlalchemy import func

        try:
            # Базовый запрос - только таблица feedbacks
            stmt = select(Feedback)

            # Применяем сортировку
            if sort_by == "created_at":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.created_at.desc())
                else:
                    stmt = stmt.order_by(Feedback.created_at.asc())
            elif sort_by == "interview_date":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.interview_date.desc())
                else:
                    stmt = stmt.order_by(Feedback.interview_date.asc())
            elif sort_by == "id":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.id.desc())
                else:
                    stmt = stmt.order_by(Feedback.id.asc())
            elif sort_by == "year":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.year.desc())
                else:
                    stmt = stmt.order_by(Feedback.year.asc())
            elif sort_by == "age":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.age.desc())
                else:
                    stmt = stmt.order_by(Feedback.age.asc())
            elif sort_by == "job_field":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.job_field.desc())
                else:
                    stmt = stmt.order_by(Feedback.job_field.asc())
            else:
                stmt = stmt.order_by(Feedback.id.asc())

            if year is not None:
                stmt = stmt.where(Feedback.year == year)

            # Сначала считаем общее количество
            count_stmt = select(func.count(Feedback.id))
            if year is not None:
                count_stmt = count_stmt.where(Feedback.year == year)

            total_result = await self.session.execute(count_stmt)
            total = total_result.scalar() or 0

            # Теперь получаем данные с пагинацией
            stmt = stmt.limit(limit).offset(offset)
            result = await self.session.execute(stmt)
            rows = result.scalars().all()

            feedbacks = []
            for feedback in rows:
                feedbacks.append(
                    {
                        "id": feedback.id,
                        "year": feedback.year,
                        "age": feedback.age,
                        "job_field": feedback.job_field,
                        "position": feedback.position,
                        "interview_date": feedback.interview_date,
                        "first_time": feedback.first_time,
                        "willing_to_help": feedback.willing_to_help,
                        "created_at": feedback.created_at,
                    }
                )

            return feedbacks, total
        except Exception as e:
            logger.error(
                "feedback_list_failed",
                operation="list_feedbacks",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить список отзывов",
                operation="list_feedbacks",
                original_error=e,
            ) from e

    async def count(self, year: int | None = None) -> int:
        """
        Подсчитывает количество отзывов.

        Args:
            year: Год для фильтрации (опционально).

        Returns:
            int: Количество отзывов.
        """
        try:
            query = select(func.count(RawFeedback.id))
            if year is not None:
                query = query.where(RawFeedback.year == year)
            result = await self.session.execute(query)
            return result.scalar_one()
        except Exception as e:
            logger.error(
                "feedback_count_failed",
                operation="count_feedbacks",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось подсчитать отзывы",
                operation="count_feedbacks",
                original_error=e,
            ) from e

    async def delete(self, feedback_id: int) -> bool:
        """
        Удаляет отзыв по ID.

        Args:
            feedback_id: ID отзыва для удаления.

        Returns:
            bool: True если отзыв был удален, False если не найден.
        """
        try:
            feedback = await self.get_by_id(feedback_id)
            if feedback:
                await self.session.delete(feedback)
                await self.session.flush()
                logger.info("feedback_deleted", feedback_id=feedback_id)
                return True
            return False
        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(
                "feedback_delete_failed",
                operation="delete_feedback",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось удалить отзыв",
                operation="delete_feedback",
                original_error=e,
            ) from e


class ChunkRepository:
    """
    Репозиторий для работы с чанками отзывов.

    Предоставляет методы для создания, чтения и поиска чанков,
    включая векторный поиск через pgvector.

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

    async def create(
        self,
        feedback_id: int,
        text: str,
        embedding: list[float] | None = None,
        sentiment: float = 0.0,
        topics: list[str] | None = None,
        chunk_type: str = "общее",
    ) -> Chunk:
        """
        Создает новый чанк.

        Args:
            feedback_id: ID связанного отзыва (из таблицы feedbacks).
            text: Текст чанка.
            embedding: Векторное представление (опционально).
            sentiment: Сентимент (от -1 до 1).
            topics: Список тем на русском языке.
            chunk_type: Тип чанка (praises/problems/proposals/solutions/vibe/general).

        Returns:
            Chunk: Созданный чанк.
        """
        try:
            chunk = Chunk(
                feedback_id=feedback_id,
                text=text,
                embedding=embedding,
                sentiment=sentiment,
                topics=topics or [],
                chunk_type=chunk_type,
                created_at=datetime.utcnow(),
            )
            self.session.add(chunk)
            await self.session.flush()
            await self.session.refresh(chunk)
            logger.debug("chunk_created", chunk_id=chunk.id, feedback_id=feedback_id)
            return chunk
        except Exception as e:
            logger.error(
                "chunk_creation_failed",
                operation="create_chunk",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать чанк",
                operation="create_chunk",
                original_error=e,
            ) from e

    async def create_batch(
        self,
        chunks_data: list[dict],
    ) -> list[Chunk]:
        """
        Создает несколько чанков за один запрос.

        Args:
            chunks_data: Список словарей с данными чанков.

        Returns:
            list[Chunk]: Созданные чанки.
        """
        try:
            chunks = []
            for data in chunks_data:
                chunk = Chunk(
                    feedback_id=data["feedback_id"],
                    text=data["text"],
                    embedding=data.get("embedding"),
                    sentiment=data.get("sentiment", 0.0),
                    topics=data.get("topics", []),
                    chunk_type=data.get("chunk_type", "общее"),
                    created_at=datetime.utcnow(),
                )
                chunks.append(chunk)
            self.session.add_all(chunks)
            await self.session.flush()
            for chunk in chunks:
                await self.session.refresh(chunk)
            logger.info("chunks_batch_created", count=len(chunks))
            return chunks
        except Exception as e:
            logger.error(
                "chunk_batch_creation_failed",
                operation="create_chunk_batch",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать чанки",
                operation="create_chunk_batch",
                original_error=e,
            ) from e

    async def get_by_id(self, chunk_id: int) -> Chunk | None:
        """
        Получает чанк по ID.

        Args:
            chunk_id: ID чанка.

        Returns:
            Optional[Chunk]: Найденный чанк или None.
        """
        try:
            result = await self.session.execute(select(Chunk).where(Chunk.id == chunk_id))
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "chunk_get_failed",
                operation="get_chunk_by_id",
                chunk_id=chunk_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить чанк",
                operation="get_chunk_by_id",
                original_error=e,
            ) from e

    async def get_by_feedback_id(self, feedback_id: int) -> list[Chunk]:
        """
        Получает все чанки для конкретного отзыва.

        Args:
            feedback_id: ID сырого отзыва.

        Returns:
            list[Chunk]: Список чанков.
        """
        try:
            result = await self.session.execute(
                select(Chunk).where(Chunk.feedback_id == feedback_id).order_by(Chunk.created_at)
            )
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "chunk_get_by_feedback_failed",
                operation="get_chunks_by_feedback_id",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить чанки",
                operation="get_chunks_by_feedback_id",
                original_error=e,
            ) from e

    async def search_by_embedding(
        self,
        embedding: list[float],
        top_k: int = 10,
        sentiment_filter: str | None = None,
        chunk_type_filter: str | None = None,
    ) -> list[Chunk]:
        """
        Выполняет векторный поиск чанков по косинусному сходству.

        Использует pgvector для эффективного поиска похожих векторов.

        Args:
            embedding: Вектор для поиска.
            top_k: Количество результатов.
            sentiment_filter: Фильтр по сентименту (опционально).
            chunk_type_filter: Фильтр по типу чанка (опционально).

        Returns:
            list[Chunk]: Найденные чанки, отсортированные по релевантности.
        """
        try:
            query = select(Chunk).order_by(Chunk.embedding.cosine_distance(embedding)).limit(top_k)

            if sentiment_filter:
                query = query.where(Chunk.sentiment == sentiment_filter)
            if chunk_type_filter:
                query = query.where(Chunk.chunk_type == chunk_type_filter)

            result = await self.session.execute(query)
            chunks = list(result.scalars().all())
            logger.debug("embedding_search_completed", top_k=top_k, results=len(chunks))
            return chunks
        except Exception as e:
            logger.error(
                "embedding_search_failed",
                operation="search_by_embedding",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось выполнить поиск",
                operation="search_by_embedding",
                original_error=e,
            ) from e

    async def search_by_embedding_with_scores(
        self,
        embedding: list[float],
        top_k: int = 10,
    ) -> list[tuple[Chunk, float]]:
        """
        Выполняет векторный поиск чанков и возвращает их вместе со score.

        Использует pgvector для эффективного поиска.
        Score вычисляется как 1 - cosine_distance (для сортировки по убыванию).

        Args:
            embedding: Вектор для поиска.
            top_k: Количество результатов.

        Returns:
            list[tuple[Chunk, float]]: Найденные чанки с similarity score.
        """
        try:
            from sqlalchemy import func, literal_column

            cosine_dist = Chunk.embedding.cosine_distance(embedding)
            similarity = 1.0 - cosine_dist

            query = (
                select(Chunk, similarity.label("similarity"))
                .order_by(similarity.desc())
                .limit(top_k)
            )

            result = await self.session.execute(query)
            rows = result.all()

            logger.debug("embedding_search_with_scores_completed", top_k=top_k, results=len(rows))
            return [(row[0], float(row[1])) for row in rows]
        except Exception as e:
            logger.error(
                "embedding_search_with_scores_failed",
                operation="search_by_embedding_with_scores",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось выполнить поиск",
                operation="search_by_embedding_with_scores",
                original_error=e,
            ) from e

    async def delete_by_feedback_id(self, feedback_id: int) -> int:
        """
        Удаляет все чанки связанные с отзывом.

        Args:
            feedback_id: ID сырого отзыва.

        Returns:
            int: Количество удаленных чанков.
        """
        try:
            result = await self.session.execute(
                delete(Chunk).where(Chunk.feedback_id == feedback_id)
            )
            await self.session.flush()
            deleted_count = result.row_count if hasattr(result, "row_count") else result.rowcount
            logger.info("chunks_deleted_by_feedback", feedback_id=feedback_id, count=deleted_count)
            return deleted_count
        except Exception as e:
            logger.error(
                "chunk_delete_by_feedback_failed",
                operation="delete_chunks_by_feedback",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось удалить чанки",
                operation="delete_chunks_by_feedback",
                original_error=e,
            ) from e

    async def count(self) -> int:
        """
        Подсчитывает общее количество чанков.

        Returns:
            int: Количество чанков в базе.
        """
        try:
            result = await self.session.execute(select(func.count(Chunk.id)))
            return result.scalar_one()
        except Exception as e:
            logger.error(
                "chunk_count_failed",
                operation="count_chunks",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось подсчитать чанки",
                operation="count_chunks",
                original_error=e,
            ) from e

    async def get_topics_summary(self) -> list[dict]:
        """
        Получает сводку по всем темам из чанков.

        Использует SQL-агрегацию для эффективного подсчёта.

        Returns:
            list[dict]: Список тем с статистикой, отсортированный по убыванию total.
        """
        from sqlalchemy import text

        try:
            start_time = time.time()

            query = text("""
                SELECT
                    topic,
                    COUNT(*) as total,
                    COUNT(*) FILTER (WHERE chunk_type = 'praises') as praises_count,
                    COUNT(*) FILTER (WHERE chunk_type = 'problems') as problems_count,
                    COUNT(*) FILTER (WHERE chunk_type = 'proposals') as proposals_count,
                    COUNT(*) FILTER (WHERE chunk_type = 'solutions') as solutions_count,
                    COUNT(*) FILTER (WHERE chunk_type = 'vibe') as vibe_count
                FROM chunks,
                     unnest(topics) as topic
                GROUP BY topic
                ORDER BY total DESC
            """)
            result = await self.session.execute(query)
            rows = result.fetchall()

            duration = time.time() - start_time
            app_metrics.observe_database_query_duration("get_topics_summary_counts", duration)

            topic_counts = {}
            for row in rows:
                topic_counts[row.topic] = {
                    "topic": row.topic,
                    "total": row.total,
                    "praises": row.praises_count or 0,
                    "problems": row.problems_count or 0,
                    "proposals": row.proposals_count or 0,
                    "solutions": row.solutions_count or 0,
                    "vibe": row.vibe_count or 0,
                }

            sentiment_query = text("""
                SELECT
                    topic,
                    chunk_type,
                    sentiment
                FROM chunks,
                     unnest(topics) as topic
                WHERE chunk_type IN ('praises', 'problems')
            """)
            start_time = time.time()
            result = await self.session.execute(sentiment_query)
            rows = result.fetchall()
            duration = time.time() - start_time
            app_metrics.observe_database_query_duration("get_topics_summary_sentiments", duration)

            praise_sentiments: dict[str, list[float]] = {}
            problems_sentiments: dict[str, list[float]] = {}

            for row in rows:
                if row.chunk_type == "praises":
                    if row.topic not in praise_sentiments:
                        praise_sentiments[row.topic] = []
                    praise_sentiments[row.topic].append(row.sentiment)
                elif row.chunk_type == "problems":
                    if row.topic not in problems_sentiments:
                        problems_sentiments[row.topic] = []
                    problems_sentiments[row.topic].append(row.sentiment)

            from app.utils.colors import calculate_median

            summary = []
            for topic, stats in topic_counts.items():
                praise_median = calculate_median(praise_sentiments.get(topic, []))
                problems_median = calculate_median(problems_sentiments.get(topic, []))

                all_sentiments = praise_sentiments.get(topic, []) + problems_sentiments.get(
                    topic, []
                )
                total_median = calculate_median(all_sentiments)

                summary.append(
                    {
                        "topic": topic,
                        "total": stats["total"],
                        "praises": stats["praises"],
                        "problems": stats["problems"],
                        "proposals": stats["proposals"],
                        "solutions": stats["solutions"],
                        "vibe": stats["vibe"],
                        "praise_median_sentiment": praise_median,
                        "problems_median_sentiment": problems_median,
                        "total_median_sentiment": total_median,
                    }
                )

            return summary

        except Exception as e:
            logger.error(
                "topics_summary_failed",
                operation="get_topics_summary",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить статистику по темам",
                operation="get_topics_summary",
                original_error=e,
            ) from e

    async def get_topics_by_chunk_type(self, chunk_type: str) -> list[dict]:
        """
        Получает статистику по темам для конкретного типа чанков.

        Использует SQL-агрегацию для эффективного подсчёта.

        Args:
            chunk_type: Тип чанка (praises, problems, proposals, solutions, vibe).

        Returns:
            list[dict]: Список тем с количеством и медианным сентиментом.
        """
        from sqlalchemy import text

        try:
            query = text("""
                SELECT
                    topic,
                    COUNT(*) as count
                FROM chunks,
                     unnest(topics) as topic
                WHERE chunk_type = :chunk_type
                GROUP BY topic
                ORDER BY count DESC
            """)
            start_time = time.time()
            result = await self.session.execute(query, {"chunk_type": chunk_type})
            rows = result.fetchall()
            duration = time.time() - start_time
            app_metrics.observe_database_query_duration(
                f"get_topics_by_{chunk_type}_counts", duration
            )

            sentiment_query = text("""
                SELECT
                    topic,
                    sentiment
                FROM chunks,
                     unnest(topics) as topic
                WHERE chunk_type = :chunk_type
            """)
            start_time = time.time()
            result = await self.session.execute(sentiment_query, {"chunk_type": chunk_type})
            sentiment_rows = result.fetchall()
            duration = time.time() - start_time
            app_metrics.observe_database_query_duration(
                f"get_topics_by_{chunk_type}_sentiments", duration
            )

            from app.utils.colors import calculate_median

            topic_sentiments: dict[str, list[float]] = {}
            for row in sentiment_rows:
                if row.topic not in topic_sentiments:
                    topic_sentiments[row.topic] = []
                topic_sentiments[row.topic].append(row.sentiment)

            summary = []
            for row in rows:
                median = calculate_median(topic_sentiments.get(row.topic, []))
                summary.append(
                    {
                        "topic": row.topic,
                        "count": row.count,
                        "median_sentiment": median,
                    }
                )

            return summary

        except Exception as e:
            logger.error(
                "topics_by_type_failed",
                operation="get_topics_by_chunk_type",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить статистику по темам",
                operation="get_topics_by_chunk_type",
                original_error=e,
            ) from e

    async def get_topic_details(
        self, topic_name: str, chunk_type: str | None = None, limit: int = 50, offset: int = 0
    ) -> dict:
        """
        Получает детальную информацию о топике.

        Args:
            topic_name: Имя топика.
            chunk_type: Опциональный фильтр по типу чанка.
            limit: Количество чанков на страницу.
            offset: Смещение для пагинации.

        Returns:
            dict: Словарь с total_chunks, unique_feedbacks, chunks.
        """
        from sqlalchemy import func, text

        try:
            # Базовый запрос для чанков
            base_condition = "WHERE topic = :topic_name"
            params = {"topic_name": topic_name, "limit": limit, "offset": offset}

            if chunk_type:
                base_condition += " AND chunk_type = :chunk_type"
                params["chunk_type"] = chunk_type

            # Запрос на получение чанков с пагинацией
            chunks_query = text(f"""
                SELECT
                    c.id as chunk_id,
                    c.text,
                    c.chunk_type,
                    c.sentiment,
                    c.feedback_id,
                    c.created_at,
                    f.age,
                    f.job_field,
                    f.position,
                    f.first_time
                FROM chunks c
                JOIN feedbacks f ON c.feedback_id = f.id,
                     unnest(c.topics) as topic
                {base_condition}
                ORDER BY ABS(c.sentiment) DESC
                LIMIT :limit OFFSET :offset
            """)
            result = await self.session.execute(chunks_query, params)
            chunks_rows = result.fetchall()

            # Подсчёт общего количества чанков
            count_query = text(f"""
                SELECT COUNT(*) as total
                FROM chunks,
                     unnest(topics) as topic
                {base_condition.replace("WHERE", "WHERE").replace("topic = :topic_name", "topic = :topic_name")}
            """)
            count_params = {"topic_name": topic_name}
            if chunk_type:
                count_params["chunk_type"] = chunk_type
            result = await self.session.execute(count_query, count_params)
            row = result.fetchone()
            total_chunks = row.total if row else 0

            # Подсчёт уникальных feedback
            unique_feedbacks_query = text(f"""
                SELECT COUNT(DISTINCT feedback_id) as unique_feedbacks
                FROM chunks,
                     unnest(topics) as topic
                {base_condition}
            """)
            result = await self.session.execute(unique_feedbacks_query, params)
            row = result.fetchone()
            unique_feedbacks = row.unique_feedbacks if row else 0

            # Подсчёт по каждому типу чанка
            counts_by_type_query = text(f"""
                SELECT
                    chunk_type,
                    COUNT(*) as count
                FROM chunks,
                     unnest(topics) as topic
                WHERE topic = :topic_name
                GROUP BY chunk_type
            """)
            result = await self.session.execute(counts_by_type_query, {"topic_name": topic_name})
            rows = result.fetchall()
            counts_by_type = {row.chunk_type: row.count for row in rows}

            chunks = []
            for row in chunks_rows:
                chunks.append(
                    {
                        "chunk_id": row.chunk_id,
                        "text": row.text,
                        "chunk_type": row.chunk_type,
                        "sentiment": row.sentiment,
                        "feedback_id": row.feedback_id,
                        "created_at": row.created_at,
                        "age": row.age,
                        "job_field": row.job_field,
                        "position": row.position,
                        "first_time": "Да"
                        if row.first_time
                        else "Нет"
                        if row.first_time is not None
                        else None,
                    }
                )

            return {
                "topic": topic_name,
                "total_chunks": total_chunks,
                "unique_feedbacks": unique_feedbacks,
                "chunks": chunks,
                "counts_by_type": counts_by_type,
            }

        except Exception as e:
            logger.error(
                "topic_details_failed",
                operation="get_topic_details",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить детали топика",
                operation="get_topic_details",
                original_error=e,
            ) from e


class FeedbackRepository:
    """
    Репозиторий для работы с нормализованными данными отзывов.

    Предоставляет методы для создания и получения записей
    в таблице feedbacks.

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

    async def create(
        self,
        raw_feedback_id: int,
        year: int,
        age: str | None = None,
        job_field: str | None = None,
        position: str | None = None,
        interview_date: datetime | None = None,
        answers: dict | None = None,
        first_time: bool | None = None,
        willing_to_help: bool | None = None,
    ) -> Feedback:
        """
        Создает новую запись нормализованного отзыва.

        Args:
            raw_feedback_id: ID связанной архивной записи raw_feedbacks.
            year: Год фестиваля.
            age: Возрастная группа (опционально).
            job_field: Сфера деятельности (опционально).
            position: Позиция/должность (опционально).
            interview_date: Дата и время интервью из CSV (опционально).
            answers: Ответы на вопросы {type: answer} (опционально).
            first_time: Первый раз на фестивале? (опционально).
            willing_to_help: Готов помочь? (опционально).

        Returns:
            Feedback: Созданная запись с заполненным id.

        Raises:
            DatabaseOperationError: При ошибке создания записи.
        """
        try:
            feedback = Feedback(
                raw_feedback_id=raw_feedback_id,
                year=year,
                age=age,
                job_field=job_field,
                position=position,
                interview_date=interview_date,
                answers=answers,
                first_time=first_time,
                willing_to_help=willing_to_help,
                created_at=datetime.utcnow(),
            )
            self.session.add(feedback)
            await self.session.flush()
            await self.session.refresh(feedback)
            logger.debug(
                "feedback_normalized_created",
                feedback_id=feedback.id,
                raw_feedback_id=raw_feedback_id,
            )
            return feedback
        except Exception as e:
            logger.error(
                "feedback_normalized_creation_failed",
                operation="create_feedback_normalized",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать нормализованный отзыв",
                operation="create_feedback_normalized",
                original_error=e,
            ) from e

    async def get_by_id(self, feedback_id: int) -> Feedback | None:
        """
        Получает нормализованный отзыв по ID.

        Args:
            feedback_id: ID отзыва.

        Returns:
            Optional[Feedback]: Найденный отзыв или None.
        """
        try:
            stmt = select(Feedback).where(Feedback.id == feedback_id)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "feedback_get_by_id_failed",
                operation="get_feedback_by_id",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить отзыв",
                operation="get_feedback_by_id",
                original_error=e,
            ) from e

    async def get_by_raw_feedback_id(self, raw_feedback_id: int) -> Feedback | None:
        """
        Получает нормализованный отзыв по ID архивной записи.

        Args:
            raw_feedback_id: ID архивной записи raw_feedbacks.

        Returns:
            Optional[Feedback]: Найденный отзыв или None.
        """
        try:
            stmt = select(Feedback).where(Feedback.raw_feedback_id == raw_feedback_id)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "feedback_get_by_raw_id_failed",
                operation="get_feedback_by_raw_feedback_id",
                raw_feedback_id=raw_feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить отзыв",
                operation="get_feedback_by_raw_feedback_id",
                original_error=e,
            ) from e

    async def list_(
        self,
        year: int | None = None,
        limit: int = 50,
        offset: int = 0,
        sort_by: str = "id",
        sort_order: str = "asc",
    ) -> tuple[list[dict], int]:
        """
        Получает список отзывов.

        Args:
            year: Год для фильтрации (опционально).
            limit: Максимальное количество записей.
            offset: Смещение для пагинации.
            sort_by: Поле для сортировки (id, year, age, job_field, interview_date, created_at).
            sort_order: Направление сортировки (asc, desc).

        Returns:
            tuple[list[dict], int]: Список отзывов и общее количество.
        """
        from sqlalchemy import func

        try:
            stmt = select(Feedback)

            if sort_by == "created_at":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.created_at.desc())
                else:
                    stmt = stmt.order_by(Feedback.created_at.asc())
            elif sort_by == "interview_date":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.interview_date.desc())
                else:
                    stmt = stmt.order_by(Feedback.interview_date.asc())
            elif sort_by == "id":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.id.desc())
                else:
                    stmt = stmt.order_by(Feedback.id.asc())
            elif sort_by == "year":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.year.desc())
                else:
                    stmt = stmt.order_by(Feedback.year.asc())
            elif sort_by == "age":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.age.desc())
                else:
                    stmt = stmt.order_by(Feedback.age.asc())
            elif sort_by == "job_field":
                if sort_order.lower() == "desc":
                    stmt = stmt.order_by(Feedback.job_field.desc())
                else:
                    stmt = stmt.order_by(Feedback.job_field.asc())
            else:
                stmt = stmt.order_by(Feedback.id.asc())

            if year is not None:
                stmt = stmt.where(Feedback.year == year)

            count_stmt = select(func.count(Feedback.id))
            if year is not None:
                count_stmt = count_stmt.where(Feedback.year == year)

            total_result = await self.session.execute(count_stmt)
            total = total_result.scalar() or 0

            chunks_count_stmt = (
                select(Chunk.feedback_id, func.count(Chunk.id).label("chunks_count"))
                .group_by(Chunk.feedback_id)
                .subquery()
            )

            stmt = select(
                Feedback, func.coalesce(chunks_count_stmt.c.chunks_count, 0).label("chunks_count")
            ).outerjoin(chunks_count_stmt, Feedback.id == chunks_count_stmt.c.feedback_id)

            if year is not None:
                stmt = stmt.where(Feedback.year == year)

            stmt = stmt.limit(limit).offset(offset)
            result = await self.session.execute(stmt)
            rows = result.all()

            feedbacks = []
            for row in rows:
                feedback = row[0]
                chunks_count = row[1]
                feedbacks.append(
                    {
                        "id": feedback.id,
                        "year": feedback.year,
                        "age": feedback.age,
                        "job_field": feedback.job_field,
                        "position": feedback.position,
                        "interview_date": feedback.interview_date,
                        "first_time": feedback.first_time,
                        "willing_to_help": feedback.willing_to_help,
                        "created_at": feedback.created_at,
                        "chunks_count": chunks_count,
                    }
                )

            return feedbacks, total
        except Exception as e:
            logger.error(
                "feedback_list_failed",
                operation="list_feedbacks",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить список отзывов",
                operation="list_feedbacks",
                original_error=e,
            ) from e

    async def delete(self, feedback_id: int) -> bool:
        """
        Удаляет отзыв по ID.

        Args:
            feedback_id: ID отзыва для удаления.

        Returns:
            bool: True если отзыв был удален, False если не найден.
        """
        try:
            feedback = await self.get_by_id(feedback_id)
            if feedback:
                await self.session.delete(feedback)
                await self.session.flush()
                logger.debug("feedback_deleted", feedback_id=feedback_id)
                return True
            return False
        except Exception as e:
            logger.error(
                "feedback_delete_failed",
                operation="delete_feedback",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось удалить отзыв",
                operation="delete_feedback",
                original_error=e,
            ) from e
