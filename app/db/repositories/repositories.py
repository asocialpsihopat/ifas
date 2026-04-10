"""
Репозитории для работы с базой данных.

Содержит классы для выполнения CRUD операций над моделями
SourceFeedback, Feedback, FeedbackAnswer, Chunk, ChunkRelation и Question.
Использует асинхронный SQLAlchemy.

Структура пакета:
- repositories.py: Основные репозитории (SourceFeedback, Feedback, FeedbackAnswer, Chunk, ChunkRelation, Question)
- topic_repository.py: Репозиторий для работы с темами чанков
- batch_stats_repository.py: Репозиторий для работы со статистикой батчей

Classes:
    SourceFeedbackRepository: Репозиторий для работы с сырыми отзывами (архив).
    FeedbackRepository: Репозиторий для работы с нормализованными отзывами.
    FeedbackAnswerRepository: Репозиторий для работы с ответами на вопросы.
    ChunkRepository: Репозиторий для работы с чанками.
    ChunkRelationRepository: Репозиторий для работы со связями чанков.
    QuestionRepository: Репозиторий для работы с вопросами.
"""

from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.exceptions import DatabaseOperationError
from app.db.models import (
    Chunk,
    ChunkRelation,
    Feedback,
    FeedbackAnswer,
    FeedbackChunkingStats,
    Question,
    SourceFeedback,
)

logger = get_logger(__name__)


class SourceFeedbackRepository:
    """
    Репозиторий для работы с сырыми отзывами (архив).

    Предоставляет методы для создания, чтения, обновления и удаления
    записей в таблице source_feedbacks.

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
    ) -> SourceFeedback:
        """
        Создает новую запись сырого отзыва (архив).

        Args:
            year: Год фестиваля.
            answers: JSON-объект с ответами на вопросы.

        Returns:
            SourceFeedback: Созданная запись с заполненным id.

        Raises:
            DatabaseOperationError: При ошибке создания записи.
        """
        try:
            feedback = SourceFeedback(
                year=year,
                answers=answers,
                uploaded_at=datetime.now(UTC),
            )
            self.session.add(feedback)
            await self.session.flush()
            await self.session.refresh(feedback)
            logger.debug("source_feedback_created", feedback_id=feedback.id, year=year)
            return feedback
        except Exception as e:
            logger.error(
                "source_feedback_creation_failed",
                operation="create_source_feedback",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать сырой отзыв",
                operation="create_source_feedback",
                original_error=e,
            ) from e

    async def get_by_id(self, source_feedback_id: int) -> SourceFeedback | None:
        """
        Получает сырой отзыв по ID.

        Args:
            source_feedback_id: ID сырого отзыва.

        Returns:
            SourceFeedback | None: Найденный отзыв или None.
        """
        try:
            result = await self.session.execute(
                select(SourceFeedback).where(SourceFeedback.id == source_feedback_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "source_feedback_get_failed",
                operation="get_source_feedback_by_id",
                source_feedback_id=source_feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить сырой отзыв",
                operation="get_source_feedback_by_id",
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
            from sqlalchemy import desc, select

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
            from sqlalchemy import func, select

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
            return result.rowcount > 0  # type: ignore[attr-defined,no-any-return]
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
                created_at=datetime.now(UTC),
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
                    created_at=datetime.now(UTC),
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

    async def get_counts_by_feedback_ids(
        self, feedback_ids: list[int]
    ) -> dict[int, tuple[int, int]]:
        """
        Получает количество чанков и символов для списка отзывов.

        Args:
            feedback_ids: Список ID отзывов.

        Returns:
            dict[int, tuple[int, int]]: Словарь {feedback_id: (chunk_count, total_chars)}.
        """
        if not feedback_ids:
            return {}
        try:
            stmt = (
                select(
                    Chunk.feedback_id,
                    func.count(Chunk.id).label("chunk_count"),
                    func.coalesce(func.sum(func.length(Chunk.text)), 0).label("total_chars"),
                )
                .where(Chunk.feedback_id.in_(feedback_ids))
                .group_by(Chunk.feedback_id)
            )
            result = await self.session.execute(stmt)
            return {row.feedback_id: (row.chunk_count, row.total_chars) for row in result}
        except Exception as e:
            logger.error(
                "chunk_counts_by_feedback_ids_failed",
                operation="get_counts_by_feedback_ids",
                feedback_ids=feedback_ids,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить количество чанков",
                operation="get_counts_by_feedback_ids",
                original_error=e,
            ) from e

    async def search_by_embedding(
        self,
        embedding: list[float],
        top_k: int = 10,
        sentiment_filter: float | None = None,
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
            query = (
                select(Chunk)
                .where(Chunk.embedding.isnot(None))
                .order_by(Chunk.embedding.cosine_distance(embedding))
                .limit(top_k)
            )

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
            cosine_dist = Chunk.embedding.cosine_distance(embedding)
            similarity = 1.0 - cosine_dist

            query = (
                select(Chunk, similarity.label("similarity"))
                .where(Chunk.embedding.isnot(None))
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
            deleted_count = result.rowcount  # type: ignore[attr-defined,no-any-return]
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
        source_id: int,
        year: int,
        age: str | None = None,
        occupation: str | None = None,
        position: str | None = None,
        answered_at: datetime | None = None,
        first_time: bool | None = None,
        willing_to_help: bool | None = None,
        headline: str | None = None,
        overall_sentiment: float | None = None,
        is_detailed: bool | None = None,
        main_topics: list[str] | None = None,
        writing_style: str | None = None,
        detailed_topics_overall: list[str] | None = None,
        response_length: int = 0,
    ) -> Feedback:
        """
        Создает новую запись нормализованного отзыва.

        Args:
            source_id: ID связанной архивной записи source_feedbacks.
            year: Год фестиваля.
            age: Возрастная группа (опционально).
            occupation: Сфера деятельности (опционально).
            position: Позиция/должность (опционально).
            answered_at: Дата и время ответа из CSV (опционально).
            first_time: Первый раз на фестивале? (опционально).
            willing_to_help: Готов помочь? (опционально).
            headline: Эмоциональный заголовок отзыва (опционально).
            overall_sentiment: Общая тональность отзыва (опционально).
            is_detailed: Связный текст или список (опционально).
            main_topics: 1-2 главные темы (опционально).
            writing_style: Стиль написания (опционально).
            detailed_topics_overall: Все подробно раскрытые темы (опционально).
            response_length: Общая длина ответа (по умолчанию 0).

        Returns:
            Feedback: Созданная запись с заполненным id.

        Raises:
            DatabaseOperationError: При ошибке создания записи.
        """
        try:
            feedback = Feedback(
                source_id=source_id,
                year=year,
                age=age,
                occupation=occupation,
                position=position,
                answered_at=answered_at,
                first_time=first_time,
                willing_to_help=willing_to_help,
                headline=headline,
                overall_sentiment=overall_sentiment,
                is_detailed=is_detailed,
                main_topics=main_topics,
                writing_style=writing_style,
                detailed_topics_overall=detailed_topics_overall,
                response_length=response_length,
                created_at=datetime.now(UTC),
            )
            self.session.add(feedback)
            await self.session.flush()
            await self.session.refresh(feedback)
            logger.debug(
                "feedback_normalized_created",
                feedback_id=feedback.id,
                source_id=source_id,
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

    async def update_stats_id(self, feedback_id: int, stats_id: int) -> None:
        """
        Обновляет stats_id для отзыва.

        Args:
            feedback_id: ID отзыва.
            stats_id: ID батча обработки.
        """
        try:
            stmt = select(Feedback).where(Feedback.id == feedback_id)
            result = await self.session.execute(stmt)
            feedback = result.scalar_one_or_none()
            if feedback:
                feedback.stats_id = stats_id
                await self.session.flush()
                logger.debug(
                    "feedback_stats_id_updated", feedback_id=feedback_id, stats_id=stats_id
                )
        except Exception as e:
            logger.error(
                "feedback_update_stats_id_failed",
                operation="update_stats_id",
                feedback_id=feedback_id,
                stats_id=stats_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось обновить stats_id",
                operation="update_stats_id",
                original_error=e,
            ) from e

    async def get_by_source_id(self, source_id: int) -> Feedback | None:
        """
        Получает нормализованный отзыв по ID архивной записи.

        Args:
            source_id: ID архивной записи source_feedbacks.

        Returns:
            Optional[Feedback]: Найденный отзыв или None.
        """
        try:
            stmt = select(Feedback).where(Feedback.source_id == source_id)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "feedback_get_by_source_id_failed",
                operation="get_feedback_by_source_id",
                source_id=source_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить отзыв",
                operation="get_feedback_by_source_id",
                original_error=e,
            ) from e

    async def get_by_ids(self, feedback_ids: list[int]) -> list[Feedback]:
        """
        Получает отзывы по списку ID.

        Args:
            feedback_ids: Список ID отзывов.

        Returns:
            list[Feedback]: Список найденных отзывов.
        """
        try:
            if not feedback_ids:
                return []
            stmt = select(Feedback).where(Feedback.id.in_(feedback_ids))
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "feedback_get_by_ids_failed",
                operation="get_by_ids",
                feedback_ids=feedback_ids,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить отзывы",
                operation="get_by_ids",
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
            sort_by: Поле для сортировки (id, year, age, occupation, answered_at, created_at).
            sort_order: Направление сортировки (asc, desc).

        Returns:
            tuple[list[dict], int]: Список отзывов и общее количество.
        """
        from sqlalchemy import asc, desc, func

        try:
            chunks_count_stmt = (
                select(Chunk.feedback_id, func.count(Chunk.id).label("chunks_count"))
                .group_by(Chunk.feedback_id)
                .subquery()
            )

            unnested_stats = select(
                func.unnest(FeedbackChunkingStats.feedback_ids).label("fb_id"),
                FeedbackChunkingStats.id.label("stats_id"),
                FeedbackChunkingStats.created_at.label("created_at"),
            ).subquery()

            latest_stats_per_feedback = select(
                unnested_stats.c.fb_id,
                unnested_stats.c.stats_id,
                func.row_number()
                .over(
                    partition_by=unnested_stats.c.fb_id, order_by=unnested_stats.c.created_at.desc()
                )
                .label("rn"),
            ).subquery()

            stmt = (
                select(
                    Feedback,
                    func.coalesce(chunks_count_stmt.c.chunks_count, 0).label("chunks_count"),
                    latest_stats_per_feedback.c.stats_id,
                )
                .outerjoin(chunks_count_stmt, Feedback.id == chunks_count_stmt.c.feedback_id)
                .outerjoin(
                    latest_stats_per_feedback,
                    (Feedback.id == latest_stats_per_feedback.c.fb_id)
                    & (latest_stats_per_feedback.c.rn == 1),
                )
            )

            sort_order_lower = sort_order.lower()
            sort_func = desc if sort_order_lower == "desc" else asc

            if sort_by == "created_at":
                stmt = stmt.order_by(sort_func(Feedback.created_at))
            elif sort_by == "answered_at":
                stmt = stmt.order_by(sort_func(Feedback.answered_at))
            elif sort_by == "id":
                stmt = stmt.order_by(sort_func(Feedback.id))
            elif sort_by == "year":
                stmt = stmt.order_by(sort_func(Feedback.year))
            elif sort_by == "age":
                stmt = stmt.order_by(sort_func(Feedback.age))
            elif sort_by == "occupation":
                stmt = stmt.order_by(sort_func(Feedback.occupation))
            elif sort_by == "chunks_count":
                stmt = stmt.order_by(sort_func(func.coalesce(chunks_count_stmt.c.chunks_count, 0)))
            else:
                stmt = stmt.order_by(Feedback.id.asc())

            if year is not None:
                stmt = stmt.where(Feedback.year == year)

            count_stmt = select(func.count(Feedback.id))
            if year is not None:
                count_stmt = count_stmt.where(Feedback.year == year)

            total_result = await self.session.execute(count_stmt)
            total = total_result.scalar() or 0

            stmt = stmt.limit(limit).offset(offset)
            result = await self.session.execute(stmt)
            rows = result.all()

            feedbacks = []
            for row in rows:
                feedback = row[0]
                chunks_count = row[1]
                stats_id = row[2]
                feedbacks.append(
                    {
                        "id": feedback.id,
                        "year": feedback.year,
                        "is_processed": feedback.is_processed,
                        "headline": feedback.headline,
                        "overall_sentiment": feedback.overall_sentiment,
                        "is_detailed": feedback.is_detailed,
                        "writing_style": feedback.writing_style,
                        "main_topics": feedback.main_topics or [],
                        "detailed_topics_overall": feedback.detailed_topics_overall or [],
                        "response_length": feedback.response_length,
                        "chunks_count": chunks_count,
                        "stats_id": stats_id,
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

    async def get_summary_stats(
        self, year: int | None = None, stage: str | None = None
    ) -> dict | None:
        """
        Получает агрегированную статистику по всем отзывам.

        Args:
            year: Год для фильтрации (опционально).

        Returns:
            dict: Словарь с суммой, средним и медианой для каждого показателя.
        """
        from sqlalchemy import func, select

        try:
            stats_query = select(
                func.unnest(FeedbackChunkingStats.feedback_ids).label("feedback_id"),
                FeedbackChunkingStats.total_tokens,
                FeedbackChunkingStats.prompt_tokens,
                FeedbackChunkingStats.reasoning_tokens,
                FeedbackChunkingStats.completion_tokens,
                FeedbackChunkingStats.duration_ms,
                FeedbackChunkingStats.cost,
            )
            if stage is not None:
                stats_query = stats_query.where(FeedbackChunkingStats.stage == stage)
            unnested_stats = stats_query.subquery()

            chunks_count_stmt = (
                select(Chunk.feedback_id, func.count(Chunk.id).label("chunks_count"))
                .group_by(Chunk.feedback_id)
                .subquery()
            )

            combined = (
                select(
                    Feedback.id,
                    Feedback.response_length,
                    func.coalesce(chunks_count_stmt.c.chunks_count, 0).label("chunks_count"),
                    unnested_stats.c.total_tokens,
                    unnested_stats.c.prompt_tokens,
                    unnested_stats.c.reasoning_tokens,
                    unnested_stats.c.completion_tokens,
                    unnested_stats.c.duration_ms,
                    unnested_stats.c.cost,
                )
                .outerjoin(chunks_count_stmt, Feedback.id == chunks_count_stmt.c.feedback_id)
                .outerjoin(unnested_stats, Feedback.id == unnested_stats.c.feedback_id)
            )

            if year is not None:
                combined = combined.where(Feedback.year == year)

            result = await self.session.execute(combined)
            rows = result.all()

            if not rows:
                return None

            response_lengths = [r.response_length for r in rows if r.response_length is not None]
            chunks_counts = [r.chunks_count for r in rows if r.chunks_count is not None]
            total_tokens_list = [r.total_tokens for r in rows if r.total_tokens is not None]
            prompt_tokens_list = [r.prompt_tokens for r in rows if r.prompt_tokens is not None]
            reasoning_tokens_list = [
                r.reasoning_tokens for r in rows if r.reasoning_tokens is not None
            ]
            completion_tokens_list = [
                r.completion_tokens for r in rows if r.completion_tokens is not None
            ]
            durations = [r.duration_ms for r in rows if r.duration_ms is not None]
            costs = [r.cost for r in rows if r.cost is not None]

            from app.utils.statistics import calc_stats, calc_stats_int

            return {
                "response_length": calc_stats_int(response_lengths),
                "chunks_count": calc_stats_int(chunks_counts),
                "total_tokens": calc_stats_int(total_tokens_list),
                "prompt_tokens": calc_stats_int(prompt_tokens_list),
                "reasoning_tokens": calc_stats_int(reasoning_tokens_list),
                "completion_tokens": calc_stats_int(completion_tokens_list),
                "duration_ms": calc_stats(durations),
                "cost": calc_stats(costs),
                "feedbacks_count": len(rows),
            }

        except Exception as e:
            logger.error(
                "feedback_summary_stats_failed",
                operation="get_summary_stats",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить статистику",
                operation="get_summary_stats",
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

    async def set_processed(self, feedback_id: int, processed: bool = True) -> bool:
        """
        Устанавливает признак обработки отзыва.

        Args:
            feedback_id: ID отзыва.
            processed: Значение признака (по умолчанию True).

        Returns:
            bool: True если обновление успешно.
        """
        try:
            feedback = await self.get_by_id(feedback_id)
            if feedback:
                feedback.is_processed = processed
                await self.session.flush()
                logger.debug("feedback_processed_set", feedback_id=feedback_id, processed=processed)
                return True
            return False
        except Exception as e:
            logger.error(
                "feedback_processed_set_failed",
                operation="set_processed",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось установить признак обработки",
                operation="set_processed",
                original_error=e,
            ) from e


class FeedbackAnswerRepository:
    """
    Репозиторий для работы с ответами на вопросы.

    Предоставляет методы для создания, чтения и управления
    записями в таблице feedback_answers.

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
        question_type: str,
        answer_text: str | None = None,
        headline: str | None = None,
        sentiment: float | None = None,
        is_detailed: bool | None = None,
        detailed_topics: list[str] | None = None,
    ) -> FeedbackAnswer:
        """
        Создает новую запись ответа на вопрос.

        Args:
            feedback_id: ID связанного отзыва.
            question_type: Тип вопроса (vibe/praise/problem/solution/proposal).
            answer_text: Текст ответа респондента (опционально).
            headline: Эмоциональный заголовок ответа (опционально).
            sentiment: Тональность ответа (опционально).
            is_detailed: Связный текст или список (опционально).
            detailed_topics: Темы, подробно раскрытые в ответе (опционально).

        Returns:
            FeedbackAnswer: Созданная запись с заполненным id.

        Raises:
            DatabaseOperationError: При ошибке создания записи.
        """
        try:
            answer = FeedbackAnswer(
                feedback_id=feedback_id,
                question_type=question_type,
                answer_text=answer_text,
                headline=headline,
                sentiment=sentiment,
                is_detailed=is_detailed,
                detailed_topics=detailed_topics,
                created_at=datetime.now(UTC),
            )
            self.session.add(answer)
            await self.session.flush()
            await self.session.refresh(answer)
            logger.debug(
                "feedback_answer_created",
                answer_id=answer.id,
                feedback_id=feedback_id,
                question_type=question_type,
            )
            return answer
        except Exception as e:
            logger.error(
                "feedback_answer_creation_failed",
                operation="create_feedback_answer",
                feedback_id=feedback_id,
                question_type=question_type,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать ответ на вопрос",
                operation="create_feedback_answer",
                original_error=e,
            ) from e

    async def create_batch(
        self,
        feedback_id: int,
        answers_data: list[dict],
    ) -> list[FeedbackAnswer]:
        """
        Создает несколько ответов на вопросы за один запрос.

        Args:
            feedback_id: ID связанного отзыва.
            answers_data: Список словарей с данными ответов.

        Returns:
            list[FeedbackAnswer]: Созданные ответы.
        """
        try:
            answers = []
            for data in answers_data:
                answer = FeedbackAnswer(
                    feedback_id=feedback_id,
                    question_type=data["question_type"],
                    answer_text=data.get("answer_text"),
                    headline=data.get("headline"),
                    sentiment=data.get("sentiment"),
                    is_detailed=data.get("is_detailed"),
                    detailed_topics=data.get("detailed_topics"),
                    created_at=datetime.now(UTC),
                )
                answers.append(answer)
            self.session.add_all(answers)
            await self.session.flush()
            for answer in answers:
                await self.session.refresh(answer)
            logger.info(
                "feedback_answers_batch_created",
                feedback_id=feedback_id,
                count=len(answers),
            )
            return answers
        except Exception as e:
            logger.error(
                "feedback_answers_batch_creation_failed",
                operation="create_feedback_answers_batch",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать ответы на вопросы",
                operation="create_feedback_answers_batch",
                original_error=e,
            ) from e

    async def get_by_id(self, answer_id: int) -> FeedbackAnswer | None:
        """
        Получает ответ по ID.

        Args:
            answer_id: ID ответа.

        Returns:
            FeedbackAnswer | None: Найденный ответ или None.
        """
        try:
            result = await self.session.execute(
                select(FeedbackAnswer).where(FeedbackAnswer.id == answer_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "feedback_answer_get_failed",
                operation="get_feedback_answer_by_id",
                answer_id=answer_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить ответ на вопрос",
                operation="get_feedback_answer_by_id",
                original_error=e,
            ) from e

    async def get_by_feedback_id(self, feedback_id: int) -> list[FeedbackAnswer]:
        """
        Получает все ответы для конкретного отзыва.

        Args:
            feedback_id: ID отзыва.

        Returns:
            list[FeedbackAnswer]: Список ответов.
        """
        try:
            result = await self.session.execute(
                select(FeedbackAnswer)
                .where(FeedbackAnswer.feedback_id == feedback_id)
                .order_by(FeedbackAnswer.question_type)
            )
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "feedback_answers_get_by_feedback_failed",
                operation="get_feedback_answers_by_feedback_id",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить ответы на вопросы",
                operation="get_feedback_answers_by_feedback_id",
                original_error=e,
            ) from e

    async def get_by_feedback_and_type(
        self, feedback_id: int, question_type: str
    ) -> FeedbackAnswer | None:
        """
        Получает ответ по ID отзыва и типу вопроса.

        Args:
            feedback_id: ID отзыва.
            question_type: Тип вопроса.

        Returns:
            FeedbackAnswer | None: Найденный ответ или None.
        """
        try:
            result = await self.session.execute(
                select(FeedbackAnswer)
                .where(FeedbackAnswer.feedback_id == feedback_id)
                .where(FeedbackAnswer.question_type == question_type)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "feedback_answer_get_by_type_failed",
                operation="get_feedback_answer_by_type",
                feedback_id=feedback_id,
                question_type=question_type,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить ответ на вопрос",
                operation="get_feedback_answer_by_type",
                original_error=e,
            ) from e

    async def update_by_feedback_and_type(
        self,
        feedback_id: int,
        question_type: str,
        headline: str | None = None,
        sentiment: float | None = None,
        is_detailed: bool | None = None,
        detailed_topics: list[str] | None = None,
    ) -> FeedbackAnswer | None:
        """
        Обновляет метаданные ответа на вопрос.

        Args:
            feedback_id: ID отзыва.
            question_type: Тип вопроса.
            headline: Новый заголовок (опционально).
            sentiment: Новый сентимент (опционально).
            is_detailed: Признак связности (опционально).
            detailed_topics: Новый список тем (опционально).

        Returns:
            FeedbackAnswer | None: Обновлённый ответ или None.
        """
        try:
            answer = await self.get_by_feedback_and_type(feedback_id, question_type)
            if not answer:
                return None

            if headline is not None:
                answer.headline = headline
            if sentiment is not None:
                answer.sentiment = sentiment
            if is_detailed is not None:
                answer.is_detailed = is_detailed
            if detailed_topics is not None:
                answer.detailed_topics = detailed_topics

            await self.session.flush()
            logger.debug(
                "feedback_answer_updated",
                feedback_id=feedback_id,
                question_type=question_type,
            )
            return answer
        except Exception as e:
            logger.error(
                "feedback_answer_update_failed",
                operation="update_feedback_answer",
                feedback_id=feedback_id,
                question_type=question_type,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось обновить ответ на вопрос",
                operation="update_feedback_answer",
                original_error=e,
            ) from e

    async def delete_by_feedback_id(self, feedback_id: int) -> int:
        """
        Удаляет все ответы связанные с отзывом.

        Args:
            feedback_id: ID отзыва.

        Returns:
            int: Количество удаленных ответов.
        """
        try:
            result = await self.session.execute(
                delete(FeedbackAnswer).where(FeedbackAnswer.feedback_id == feedback_id)
            )
            await self.session.flush()
            deleted_count = result.rowcount  # type: ignore[attr-defined,no-any-return]
            logger.info(
                "feedback_answers_deleted_by_feedback",
                feedback_id=feedback_id,
                count=deleted_count,
            )
            return deleted_count
        except Exception as e:
            logger.error(
                "feedback_answers_delete_by_feedback_failed",
                operation="delete_feedback_answers_by_feedback",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось удалить ответы на вопросы",
                operation="delete_feedback_answers_by_feedback",
                original_error=e,
            ) from e


class ChunkRelationRepository:
    """
    Репозиторий для работы со связями чанков.

    Предоставляет методы для создания, чтения и управления
    записями в таблице chunk_relations.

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
        source_chunk_id: int,
        target_chunk_id: int,
        confidence: float | None = None,
    ) -> ChunkRelation:
        """
        Создает новую связь между чанками.

        Args:
            source_chunk_id: ID чанка-источника связи.
            target_chunk_id: ID чанка-цели.
            confidence: Уверенность в связи (0-1).

        Returns:
            ChunkRelation: Созданная связь с заполненным id.

        Raises:
            DatabaseOperationError: При ошибке создания записи.
        """
        try:
            relation = ChunkRelation(
                source_chunk_id=source_chunk_id,
                target_chunk_id=target_chunk_id,
                confidence=confidence,
                created_at=datetime.now(UTC),
            )
            self.session.add(relation)
            await self.session.flush()
            await self.session.refresh(relation)
            logger.debug(
                "chunk_relation_created",
                relation_id=relation.id,
                source_chunk_id=source_chunk_id,
                target_chunk_id=target_chunk_id,
            )
            return relation
        except Exception as e:
            logger.error(
                "chunk_relation_creation_failed",
                operation="create_chunk_relation",
                source_chunk_id=source_chunk_id,
                target_chunk_id=target_chunk_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать связь между чанками",
                operation="create_chunk_relation",
                original_error=e,
            ) from e

    async def create_batch(
        self,
        relations_data: list[dict],
    ) -> list[ChunkRelation]:
        """
        Создает несколько связей между чанками за один запрос.

        Args:
            relations_data: Список словарей с данными связей.

        Returns:
            list[ChunkRelation]: Созданные связи.
        """
        try:
            relations = []
            for data in relations_data:
                relation = ChunkRelation(
                    source_chunk_id=data["source_chunk_id"],
                    target_chunk_id=data["target_chunk_id"],
                    confidence=data.get("confidence"),
                    created_at=datetime.now(UTC),
                )
                relations.append(relation)
            self.session.add_all(relations)
            await self.session.flush()
            for relation in relations:
                await self.session.refresh(relation)
            logger.info("chunk_relations_batch_created", count=len(relations))
            return relations
        except Exception as e:
            logger.error(
                "chunk_relations_batch_creation_failed",
                operation="create_chunk_relations_batch",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать связи между чанками",
                operation="create_chunk_relations_batch",
                original_error=e,
            ) from e

    async def get_by_id(self, relation_id: int) -> ChunkRelation | None:
        """
        Получает связь по ID.

        Args:
            relation_id: ID связи.

        Returns:
            ChunkRelation | None: Найденная связь или None.
        """
        try:
            result = await self.session.execute(
                select(ChunkRelation).where(ChunkRelation.id == relation_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "chunk_relation_get_failed",
                operation="get_chunk_relation_by_id",
                relation_id=relation_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить связь между чанками",
                operation="get_chunk_relation_by_id",
                original_error=e,
            ) from e

    async def get_by_source_chunk_id(self, source_chunk_id: int) -> list[ChunkRelation]:
        """
        Получает все связи где чанк является источником.

        Args:
            source_chunk_id: ID чанка-источника.

        Returns:
            list[ChunkRelation]: Список связей.
        """
        try:
            result = await self.session.execute(
                select(ChunkRelation)
                .where(ChunkRelation.source_chunk_id == source_chunk_id)
                .order_by(ChunkRelation.confidence.desc())
            )
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "chunk_relations_get_by_source_failed",
                operation="get_chunk_relations_by_source",
                source_chunk_id=source_chunk_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить связи чанка",
                operation="get_chunk_relations_by_source",
                original_error=e,
            ) from e

    async def get_by_target_chunk_id(self, target_chunk_id: int) -> list[ChunkRelation]:
        """
        Получает все связи где чанк является целью.

        Args:
            target_chunk_id: ID чанка-цели.

        Returns:
            list[ChunkRelation]: Список связей.
        """
        try:
            result = await self.session.execute(
                select(ChunkRelation)
                .where(ChunkRelation.target_chunk_id == target_chunk_id)
                .order_by(ChunkRelation.confidence.desc())
            )
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "chunk_relations_get_by_target_failed",
                operation="get_chunk_relations_by_target",
                target_chunk_id=target_chunk_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить связи чанка",
                operation="get_chunk_relations_by_target",
                original_error=e,
            ) from e

    async def get_by_feedback_id(self, feedback_id: int) -> list[ChunkRelation]:
        """
        Получает все связи для чанков данного отзыва.

        Args:
            feedback_id: ID отзыва.

        Returns:
            list[ChunkRelation]: Список связей.
        """
        try:
            from sqlalchemy import or_

            result = await self.session.execute(
                select(ChunkRelation)
                .where(
                    or_(
                        ChunkRelation.source_chunk_id.in_(
                            select(Chunk.id).where(Chunk.feedback_id == feedback_id)
                        ),
                        ChunkRelation.target_chunk_id.in_(
                            select(Chunk.id).where(Chunk.feedback_id == feedback_id)
                        ),
                    )
                )
                .order_by(ChunkRelation.confidence.desc())
            )
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "chunk_relations_get_by_feedback_failed",
                operation="get_chunk_relations_by_feedback",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить связи чанков отзыва",
                operation="get_chunk_relations_by_feedback",
                original_error=e,
            ) from e

    async def delete_by_feedback_id(self, feedback_id: int) -> int:
        """
        Удаляет все связи связанные с отзывом через чанки.

        Args:
            feedback_id: ID отзыва.

        Returns:
            int: Количество удаленных связей.
        """
        try:
            from sqlalchemy import or_

            result = await self.session.execute(
                delete(ChunkRelation).where(
                    or_(
                        ChunkRelation.source_chunk_id.in_(
                            select(Chunk.id).where(Chunk.feedback_id == feedback_id)
                        ),
                        ChunkRelation.target_chunk_id.in_(
                            select(Chunk.id).where(Chunk.feedback_id == feedback_id)
                        ),
                    )
                )
            )
            await self.session.flush()
            deleted_count = result.rowcount  # type: ignore[attr-defined,no-any-return]
            logger.info(
                "chunk_relations_deleted_by_feedback",
                feedback_id=feedback_id,
                count=deleted_count,
            )
            return deleted_count
        except Exception as e:
            logger.error(
                "chunk_relations_delete_by_feedback_failed",
                operation="delete_chunk_relations_by_feedback",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось удалить связи между чанками",
                operation="delete_chunk_relations_by_feedback",
                original_error=e,
            ) from e


class FeedbackChunkingStatsRepository:
    """
    Репозиторий для работы со статистикой обработки отзывов через LLM.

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
        feedback_ids: list[int],
        llm_request_id: str | None,
        model: str | None,
        provider: str | None,
        duration_ms: float,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        reasoning_tokens: int | None,
        total_tokens: int | None,
        cost: float | None,
        stage: str | None = None,
        reasoning_text: str | None = None,
    ) -> FeedbackChunkingStats:
        """
        Создаёт запись статистики обработки батча отзывов.

        Args:
            feedback_ids: Список ID отзывов в батче.
            llm_request_id: ID запроса к LLM.
            model: Название модели LLM.
            provider: Провайдер LLM (например, OpenRouter).
            duration_ms: Время выполнения в миллисекундах.
            prompt_tokens: Количество токенов в запросе.
            completion_tokens: Количество токенов в ответе.
            reasoning_tokens: Количество токенов в reasoning.
            total_tokens: Общее количество токенов.
            cost: Стоимость в USD.
            stage: Этап обработки (stage1, stage2, batch, или null).
            reasoning_text: Текст reasoning от LLM.

        Returns:
            FeedbackChunkingStats: Созданная запись.
        """
        try:
            stats = FeedbackChunkingStats(
                feedback_ids=feedback_ids,
                batch_count=len(feedback_ids) if feedback_ids else None,
                llm_request_id=llm_request_id,
                model=model,
                provider=provider,
                duration_ms=duration_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                reasoning_tokens=reasoning_tokens,
                total_tokens=total_tokens,
                cost=cost,
                stage=stage,
                reasoning_text=reasoning_text,
            )
            self.session.add(stats)
            await self.session.flush()
            await self.session.refresh(stats)
            logger.debug(
                "feedback_chunking_stats_created",
                stats_id=stats.id,
                feedback_ids=feedback_ids,
                batch_count=stats.batch_count,
                cost=cost,
            )
            return stats
        except Exception as e:
            logger.error(
                "feedback_chunking_stats_creation_failed",
                operation="create_feedback_chunking_stats",
                feedback_ids=feedback_ids,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось создать статистику обработки отзыва",
                operation="create_feedback_chunking_stats",
                original_error=e,
            ) from e
