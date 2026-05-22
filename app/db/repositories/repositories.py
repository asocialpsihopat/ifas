"""
Репозитории для работы с базой данных.

Содержит классы для выполнения CRUD операций над моделями
SourceFeedback, Feedback, FeedbackAnswer, Chunk и Question.
Использует асинхронный SQLAlchemy.

Структура пакета:
- repositories.py: Основные репозитории (SourceFeedback, Feedback, FeedbackAnswer, Chunk, Question)
- topic_repository.py: Репозиторий для работы с темами чанков
- feedback_batch_repository.py: Репозиторий для работы с батчами отзывов

Classes:
    SourceFeedbackRepository: Репозиторий для работы с сырыми отзывами (архив).
    FeedbackRepository: Репозиторий для работы с нормализованными отзывами.
    FeedbackAnswerRepository: Репозиторий для работы с ответами на вопросы.
    ChunkRepository: Репозиторий для работы с чанками.
    QuestionRepository: Репозиторий для работы с вопросами.
"""

from datetime import UTC, datetime

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.exceptions import DatabaseOperationError
from app.db.models import (
    Chunk,
    ChunkTopic,
    Feedback,
    FeedbackAnswer,
    FeedbackBatch,
    Question,
    SourceFeedback,
)
from app.db.repositories.chunk_topic_repository import ChunkTopicRepository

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
        topic_ids: list[int] | None = None,
        chunk_type: str = "общее",
    ) -> Chunk:
        """
        Создает новый чанк.

        Args:
            feedback_id: ID связанного отзыва (из таблицы feedbacks).
            text: Текст чанка.
            embedding: Векторное представление (опционально).
            sentiment: Сентимент (от -1 до 1).
            topic_ids: Список ID тем (из таблицы topics).
            chunk_type: Тип чанка (praises/problems/proposals/solutions/personal/general).

        Returns:
            Chunk: Созданный чанк.
        """
        try:
            chunk = Chunk(
                feedback_id=feedback_id,
                text=text,
                embedding=embedding,
                sentiment=sentiment,
                chunk_type=chunk_type,
                created_at=datetime.now(UTC),
            )
            self.session.add(chunk)
            await self.session.flush()  # Получаем chunk.id

            # Сохраняем связи чанк-тема в таблицу chunk_topics
            if topic_ids:
                from app.db.repositories.chunk_topic_repository import ChunkTopicRepository

                topic_repo = ChunkTopicRepository(self.session)
                topics_data = [{"chunk_id": chunk.id, "topic_id": tid} for tid in topic_ids]
                await topic_repo.create_batch(topics_data)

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
        Создаёт несколько чанков за один запрос.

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
                    chunk_type=data.get("chunk_type", "общее"),
                    position=data.get("position"),
                    start_char=data.get("start_char"),
                    end_char=data.get("end_char"),
                    normalized_text=data.get("normalized_text"),
                    lemma_text=data.get("lemma_text"),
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

    async def get_by_ids(self, chunk_ids: list[int]) -> list[Chunk]:
        """
        Получает чанки по списку ID.

        Args:
            chunk_ids: Список ID чанков.

        Returns:
            list[Chunk]: Найденные чанки.
        """
        if not chunk_ids:
            return []
        try:
            stmt = (
                select(Chunk)
                .options(
                    joinedload(Chunk.feedback),
                )
                .where(Chunk.id.in_(chunk_ids))
            )
            result = await self.session.execute(stmt)
            return list(result.scalars().unique().all())
        except Exception as e:
            logger.error(
                "chunks_get_by_ids_failed",
                operation="get_chunks_by_ids",
                chunk_ids=chunk_ids,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить чанки по IDs",
                operation="get_chunks_by_ids",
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

    async def get_by_feedback_id_with_topics(self, feedback_id: int) -> list[Chunk]:
        """
        Получает чанки отзыва с темами через JOIN chunk_topics -> topics.
        Сортировка по position.

        Args:
            feedback_id: ID отзыва.

        Returns:
            list[Chunk]: Список чанков с темами.
        """
        from sqlalchemy.orm import selectinload

        try:
            stmt = (
                select(Chunk)
                .options(selectinload(Chunk.chunk_topics).selectinload(ChunkTopic.topic))
                .where(Chunk.feedback_id == feedback_id)
                .order_by(Chunk.position)
            )
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "chunk_get_with_topics_failed",
                operation="get_by_feedback_id_with_topics",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить чанки с темами",
                operation="get_by_feedback_id_with_topics",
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
            ef_search = get_app_settings().vector.hnsw.ef_search
            await self.session.execute(text(f"SET LOCAL hnsw.ef_search = {ef_search}"))

            query = (
                select(Chunk)
                .where(Chunk.embedding.isnot(None))
                .order_by(Chunk.embedding.cosine_distance(embedding))
                .limit(top_k)
            )

            if sentiment_filter is not None:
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
        chunk_types: list[str] | None = None,
        year: int | None = None,
        sentiment_min: float | None = None,
        sentiment_max: float | None = None,
    ) -> list[tuple[Chunk, float]]:
        """
        Выполняет векторный поиск чанков и возвращает их вместе со score.

        Использует pgvector для эффективного поиска.
        Score вычисляется как 1 - cosine_distance (для сортировки по убыванию).

        Args:
            embedding: Вектор для поиска.
            top_k: Количество результатов.
            chunk_types: Фильтр по типам чанков (опционально).
            year: Фильтр по году отзыва (опционально).
            sentiment_min: Минимальный сентимент (опционально).
            sentiment_max: Максимальный сентимент (опционально).

        Returns:
            list[tuple[Chunk, float]]: Найденные чанки с similarity score.
        """
        try:
            ef_search = get_app_settings().vector.hnsw.ef_search
            await self.session.execute(text(f"SET LOCAL hnsw.ef_search = {ef_search}"))

            cosine_dist = Chunk.embedding.cosine_distance(embedding)
            similarity = 1.0 - cosine_dist

            query = select(Chunk, similarity.label("similarity")).where(Chunk.embedding.isnot(None))

            if chunk_types:
                query = query.where(Chunk.chunk_type.in_(chunk_types))
            if sentiment_min is not None:
                query = query.where(Chunk.sentiment >= sentiment_min)
            if sentiment_max is not None:
                query = query.where(Chunk.sentiment <= sentiment_max)
            if year is not None:
                from app.db.models import Feedback

                query = query.join(Feedback, Chunk.feedback_id == Feedback.id).where(
                    Feedback.year == year
                )

            query = query.order_by(similarity.desc()).limit(top_k)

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

    async def get_embeddings_batch(
        self,
        chunk_ids: list[int],
    ) -> dict[int, list[float]]:
        """
        Получает эмбеддинги для списка чанков одним запросом.

        Args:
            chunk_ids: Список ID чанков.

        Returns:
            dict[int, list[float]]: Словарь {chunk_id: embedding}.
        """
        if not chunk_ids:
            return {}

        try:
            query = (
                select(Chunk.id, Chunk.embedding)
                .where(Chunk.id.in_(chunk_ids))
                .where(Chunk.embedding.isnot(None))
            )
            result = await self.session.execute(query)
            rows = result.all()

            embeddings = {}
            for chunk_id, embedding in rows:
                if embedding is not None:
                    embeddings[chunk_id] = embedding.tolist()

            logger.debug("embeddings_batch_loaded", requested=len(chunk_ids), found=len(embeddings))
            return embeddings
        except Exception as e:
            logger.error(
                "embeddings_batch_failed",
                operation="get_embeddings_batch",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось загрузить эмбеддинги",
                operation="get_embeddings_batch",
                original_error=e,
            ) from e

    async def get_texts_batch(
        self,
        chunk_ids: list[int],
    ) -> dict[int, str]:
        """
        Получает тексты для списка чанков одним запросом.

        Args:
            chunk_ids: Список ID чанков.

        Returns:
            dict[int, str]: Словарь {chunk_id: text}.
        """
        if not chunk_ids:
            return {}

        try:
            query = select(Chunk.id, Chunk.text).where(Chunk.id.in_(chunk_ids))
            result = await self.session.execute(query)
            rows = result.all()

            texts = {chunk_id: text for chunk_id, text in rows}
            logger.debug("texts_batch_loaded", requested=len(chunk_ids), found=len(texts))
            return texts
        except Exception as e:
            logger.error(
                "texts_batch_failed",
                operation="get_texts_batch",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось загрузить тексты",
                operation="get_texts_batch",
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

    async def get_chunk_ids_without_embeddings(self, limit: int = 100) -> list[int]:
        """
        Возвращает ID чанков без эмбеддингов для повторной генерации.

        Args:
            limit: Максимальное количество ID.

        Returns:
            list[int]: Список ID чанков.
        """
        try:
            stmt = (
                select(Chunk.id)
                .where(Chunk.embedding.is_(None))
                .order_by(Chunk.created_at)
                .limit(limit)
            )
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(
                "chunk_ids_without_embeddings_failed",
                operation="get_chunk_ids_without_embeddings",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить ID чанков без эмбеддингов",
                operation="get_chunk_ids_without_embeddings",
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

            # Подзапрос для определения batch_id по наличию feedback_id в массиве feedback_ids
            batch_id_stmt = select(
                FeedbackBatch.id.label("batch_id"), FeedbackBatch.feedback_ids
            ).subquery()

            stmt = select(
                Feedback,
                func.coalesce(chunks_count_stmt.c.chunks_count, 0).label("chunks_count"),
                # Вычисляем batch_id как id батча, содержащего данный feedback_id в массиве
                (
                    select(batch_id_stmt.c.batch_id)
                    .where(batch_id_stmt.c.feedback_ids.any(Feedback.id))
                    .limit(1)
                    .scalar_subquery()
                ).label("batch_id"),
            ).outerjoin(chunks_count_stmt, Feedback.id == chunks_count_stmt.c.feedback_id)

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
            elif sort_by == "response_length":
                stmt = stmt.order_by(sort_func(Feedback.response_length))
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
                batch_id = row[2]  # batch_id from subquery
                feedbacks.append(
                    {
                        "id": feedback.id,
                        "year": feedback.year,
                        "age": feedback.age,
                        "occupation": feedback.occupation,
                        "position": feedback.position,
                        "first_time": feedback.first_time,
                        "willing_to_help": feedback.willing_to_help,
                        "overall_sentiment": feedback.overall_sentiment,
                        "processing_stage": feedback.processing_stage,
                        "headlines": feedback.headline,
                        "topics": feedback.main_topics,
                        "chunks_count": chunks_count,
                        "chars_count": feedback.response_length,
                        "batch_id": batch_id,
                        "answered_at": feedback.answered_at,
                        "created_at": feedback.created_at,
                        "is_processed": feedback.is_processed,
                        "headline": feedback.headline,
                        "main_topics": feedback.main_topics or [],
                        "is_detailed": feedback.is_detailed,
                        "writing_style": feedback.writing_style,
                        "response_length": feedback.response_length,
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

    async def get_feedbacks_with_filters(  # noqa: PLR0912
        self,
        year: int,
        type: list[str] | None = None,
        age: str | None = None,
        occupation: str | None = None,
        position: str | None = None,
        first_time: bool | None = None,
        willing_to_help: bool | None = None,
        is_detailed: bool | None = None,
        sentiment_min: float | None = None,
        sentiment_max: float | None = None,
        page: int = 1,
        per_page: int = 50,
        sort_by: str = "id",
        sort_order: str = "asc",
    ) -> tuple[list[dict], int]:
        """
        Получает отфильтрованные отзывы с пагинацией.

        Для фильтра type: только отзывы, у которых есть FeedbackAnswer
        с question_type=type и непустым answer_text.

        Args:
            year: Год (обязательно).
            type: Фильтр по типу ответа (можно несколько: [personal, praise]).
            age: Фильтр по возрастной группе.
            occupation: Фильтр по сфере деятельности.
            position: Фильтр по позиции.
            first_time: Фильтр по первому разу.
            willing_to_help: Фильтр по готовности помочь.
            is_detailed: Фильтр по развернутому ответу.
            page: Номер страницы (начиная с 1).
            per_page: Количество записей на страницу.
            sort_by: Поле для сортировки.
            sort_order: Направление сортировки (asc/desc).

        Returns:
            tuple[list[dict], int]: Список отзывов и общее количество.
        """
        from sqlalchemy import and_, asc, desc, func, select

        try:
            # Подзапрос для подсчёта chunks_count
            chunks_count_stmt = (
                select(Chunk.feedback_id, func.count(Chunk.id).label("chunks_count"))
                .group_by(Chunk.feedback_id)
                .subquery()
            )

            # Базовый запрос с JOIN для chunks_count
            stmt = select(
                Feedback,
                func.coalesce(chunks_count_stmt.c.chunks_count, 0).label("chunks_count"),
            ).outerjoin(chunks_count_stmt, Feedback.id == chunks_count_stmt.c.feedback_id)

            # Фильтр по году (обязательный)
            stmt = stmt.where(Feedback.year == year)

            # Фильтр по type (наличие ответа нужного типа)
            if type and len(type) > 0:
                type_subquery = (
                    select(FeedbackAnswer.feedback_id)
                    .where(
                        and_(
                            FeedbackAnswer.question_type.in_(type),
                            FeedbackAnswer.answer_text != None,
                            FeedbackAnswer.answer_text != "",
                        )
                    )
                    .subquery()
                )
                stmt = stmt.where(Feedback.id.in_(type_subquery))

            # Фильтры по демографии

            # Фильтры по демографии
            if age is not None:
                stmt = stmt.where(Feedback.age == age)
            if occupation is not None:
                stmt = stmt.where(Feedback.occupation == occupation)
            if position is not None:
                stmt = stmt.where(Feedback.position == position)
            if first_time is not None:
                stmt = stmt.where(Feedback.first_time == first_time)
            if willing_to_help is not None:
                stmt = stmt.where(Feedback.willing_to_help == willing_to_help)
            if is_detailed is not None:
                stmt = stmt.where(Feedback.is_detailed == is_detailed)

            if sentiment_min is not None:
                stmt = stmt.where(Feedback.overall_sentiment >= sentiment_min)
            if sentiment_max is not None:
                stmt = stmt.where(Feedback.overall_sentiment <= sentiment_max)

            # Подсчёт общего количества (до пагинации)
            count_stmt = select(func.count()).select_from(stmt.subquery())
            total_result = await self.session.execute(count_stmt)
            total = total_result.scalar() or 0

            # Сортировка
            sort_order_func = desc if sort_order.lower() == "desc" else asc

            if sort_by == "answered_at":
                stmt = stmt.order_by(sort_order_func(Feedback.answered_at))
            elif sort_by == "overall_sentiment":
                stmt = stmt.order_by(sort_order_func(Feedback.overall_sentiment))
            elif sort_by == "chunks_count":
                stmt = stmt.order_by(
                    sort_order_func(func.coalesce(chunks_count_stmt.c.chunks_count, 0))
                )
            elif sort_by == "response_length":
                stmt = stmt.order_by(sort_order_func(Feedback.response_length))
            else:  # id по умолчанию
                stmt = stmt.order_by(sort_order_func(Feedback.id))

            # Пагинация
            offset = (page - 1) * per_page
            stmt = stmt.limit(per_page).offset(offset)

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
                        "occupation": feedback.occupation,
                        "position": feedback.position,
                        "first_time": feedback.first_time,
                        "willing_to_help": feedback.willing_to_help,
                        "answered_at": feedback.answered_at,
                        "is_processed": feedback.is_processed,
                        "processing_stage": feedback.processing_stage,
                        "overall_sentiment": feedback.overall_sentiment,
                        "headline": feedback.headline,
                        "main_topics": feedback.main_topics or [],
                        "is_detailed": feedback.is_detailed,
                        "writing_style": feedback.writing_style,
                        "chunks_count": chunks_count,
                        "response_length": feedback.response_length,
                    }
                )

            return feedbacks, total

        except Exception as e:
            logger.error(
                "feedbacks_with_filters_failed",
                operation="get_feedbacks_with_filters",
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить список отзывов",
                operation="get_feedbacks_with_filters",
                original_error=e,
            ) from e

    async def get_by_id_with_relations(self, feedback_id: int) -> dict | None:
        """
        Получает отзыв со всеми связями: answers и chunks.

        Args:
            feedback_id: ID отзыва.

        Returns:
            dict | None: Отзыв с answers и chunks или None.
        """
        from sqlalchemy.orm import selectinload

        try:
            stmt = (
                select(Feedback)
                .options(
                    selectinload(Feedback.answers),
                    selectinload(Feedback.chunks),
                )
                .where(Feedback.id == feedback_id)
            )
            result = await self.session.execute(stmt)
            feedback = result.scalar_one_or_none()

            if not feedback:
                return None

            # Получаем topics для каждого чанка
            chunk_topic_repo = ChunkTopicRepository(self.session)

            # Ответы (сортировка по фиксированному порядку)
            type_order = {"personal": 0, "praise": 1, "problem": 2, "solution": 3, "proposal": 4}
            sorted_answers = sorted(
                feedback.answers, key=lambda a: type_order.get(a.question_type, 99)
            )

            # Чанки (сортировка по position)
            sorted_chunks = sorted(
                feedback.chunks, key=lambda c: c.position if c.position is not None else 999999
            )

            # Получаем topics для всех чанков
            chunks_with_topics = []
            for chunk in sorted_chunks:
                topics = await chunk_topic_repo.get_by_chunk_id(chunk.id)
                chunks_with_topics.append(
                    {
                        "id": chunk.id,
                        "chunk_type": chunk.chunk_type,
                        "text": chunk.text,
                        "sentiment": chunk.sentiment,
                        "topics": topics,
                        "position": chunk.position,
                        "start_char": chunk.start_char,
                        "end_char": chunk.end_char,
                    }
                )

            return {
                "id": feedback.id,
                "year": feedback.year,
                "age": feedback.age,
                "occupation": feedback.occupation,
                "position": feedback.position,
                "first_time": feedback.first_time,
                "willing_to_help": feedback.willing_to_help,
                "answered_at": feedback.answered_at,
                "is_processed": feedback.is_processed,
                "processing_stage": feedback.processing_stage,
                "overall_sentiment": feedback.overall_sentiment,
                "headline": feedback.headline,
                "main_topics": feedback.main_topics or [],
                "is_detailed": feedback.is_detailed,
                "writing_style": feedback.writing_style,
                "response_length": feedback.response_length,
                "answers": [
                    {
                        "question_type": ans.question_type,
                        "answer_text": ans.answer_text,
                        "headline": ans.headline,
                        "sentiment": ans.sentiment,
                        "is_detailed": ans.is_detailed,
                        "detailed_topics": ans.detailed_topics,
                    }
                    for ans in sorted_answers
                ],
                "chunks": chunks_with_topics,
            }

        except Exception as e:
            logger.error(
                "feedback_with_relations_failed",
                operation="get_by_id_with_relations",
                feedback_id=feedback_id,
                error=str(e),
            )
            raise DatabaseOperationError(
                "Не удалось получить отзыв",
                operation="get_by_id_with_relations",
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
            question_type: Тип вопроса (personal/praise/problem/solution/proposal).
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

    async def get_answers_basics_for_stage2(self, feedback_id: int) -> dict | None:
        """
        Читает answers_basics из БД для подготовки к stage2.

        Использует поля sentiment и is_detailed из FeedbackAnswer,
        которые заполняются после stage1.
        Является Single Source of Truth для answers_basics.

        Args:
            feedback_id: ID отзыва.

        Returns:
            dict | None: {question_type: {"sentiment": ..., "is_detailed": ...}}
                            или None, если данных нет.
        """
        answers = await self.get_by_feedback_id(feedback_id)
        basics = {}
        for answer in answers:
            if answer.sentiment is not None or answer.is_detailed is not None:
                basics[answer.question_type] = {
                    "sentiment": answer.sentiment,
                    "is_detailed": answer.is_detailed,
                }
        return basics if basics else None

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
