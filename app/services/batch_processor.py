"""
Сервис обработки результатов LLM для батчей отзывов.

Обрабатывает результаты LLM вызова: создаёт чанки, обновляет ответы,
обновляет статусы отзывов. Не выполняет LLM вызовы напрямую -
принимает уже распарсенные результаты.

Classes:
    BatchProcessor: Сервис для обработки результатов LLM.
"""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.dto import FeedbackInput
from app.db.repositories import ChunkRepository, FeedbackAnswerRepository, FeedbackRepository
from app.llm.base import FeedbackResult

logger = get_logger(__name__)


@dataclass
class BatchProcessingResult:
    """
    Результат обработки батча отзывов.

    Содержит информацию о количестве обработанных отзывов
    и созданных чанков.

    Attributes:
        feedback_ids: Список ID обработанных отзывов.
        feedbacks_processed: Количество обработанных отзывов.
        chunks_created: Количество созданных чанков.
    """

    feedback_ids: list[int]
    feedbacks_processed: int
    chunks_created: int


class BatchProcessor:
    """
    Сервис для обработки результатов LLM батчей отзывов.

    Принимает результаты LLM обработки и выполняет:
    - Создание чанков из результатов
    - Обновление метаданных ответов (sentiment, is_detailed, headline)
    - Обновление статуса обработки отзывов (processing_stage)
    - Обновление агрегированных данных отзывов (headline, topics, sentiment)

    Не выполняет LLM вызовы - только обрабатывает результаты.
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Инициализирует процессор.

        Args:
            session: Асинхронная сессия базы данных.
        """
        self._session = session
        self._chunk_repo = ChunkRepository(session)
        self._answer_repo = FeedbackAnswerRepository(session)
        self._feedback_repo = FeedbackRepository(session)

    async def process_results(
        self,
        results: list[FeedbackResult],
        feedback_data: dict[int, FeedbackInput],
        stage: str = "stage1",
    ) -> BatchProcessingResult:
        """
        Обрабатывает результаты LLM для батча отзывов.

        Создаёт чанки, обновляет ответы и статусы отзывов
        в зависимости от этапа обработки.

        Args:
            results: Список результатов от LLM.
            feedback_data: Словарь {feedback_id: FeedbackInput} для доступа к исходным данным.
            stage: Этап обработки (stage1 или stage2).

        Returns:
            BatchProcessingResult: Результат обработки.
        """
        if not results:
            logger.warning("no_results_to_process")
            return BatchProcessingResult(
                feedback_ids=[],
                feedbacks_processed=0,
                chunks_created=0,
            )

        # Stage 1: полная обработка
        if stage == "stage1":
            return await self._process_stage1(results, feedback_data)

        # Stage 2: только обновление существующих записей
        return await self._process_stage2(results, feedback_data)

    async def _process_stage1(
        self,
        results: list[FeedbackResult],
        feedback_data: dict[int, FeedbackInput],
    ) -> BatchProcessingResult:
        """Обрабатывает результаты stage1 - создаёт чанки и обновляет ответы."""
        from app.services.chunking import ChunkingService

        chunking_service = ChunkingService()

        all_chunks_created = 0
        processed_feedback_ids: list[int] = []

        for result in results:
            feedback_id = result.feedback_id
            processed_feedback_ids.append(feedback_id)

            # Обновляем агрегированные данные отзыва
            if result.summary:
                feedback = feedback_data.get(feedback_id)
                if feedback:
                    # FeedbackRepository работает с ORM объектами, нужно получить объект
                    orm_feedback = await self._feedback_repo.get_by_id(feedback_id)
                    if orm_feedback:
                        orm_feedback.headline = result.summary.headline
                        orm_feedback.overall_sentiment = result.summary.overall_sentiment
                        orm_feedback.is_detailed = result.summary.is_detailed
                        orm_feedback.main_topics = result.summary.main_topics
                        orm_feedback.writing_style = result.summary.writing_style
                        orm_feedback.detailed_topics_overall = (
                            result.summary.detailed_topics_overall
                        )

            # Обновляем sentiment и is_detailed для всех ответов
            if result.answers_basics:
                for question_type, detail in result.answers_basics.items():
                    await self._answer_repo.update_by_feedback_and_type(
                        feedback_id=feedback_id,
                        question_type=question_type,
                        headline=None,
                        sentiment=detail.sentiment,
                        is_detailed=detail.is_detailed,
                        detailed_topics=None,
                    )

            # Помечаем отзыв как stage1 обработанный
            orm_feedback = await self._feedback_repo.get_by_id(feedback_id)
            if orm_feedback:
                orm_feedback.processing_stage = "stage1"

            # Создаём чанки
            chunks_by_feedback = chunking_service.extract_chunks_from_results([result])
            feedback_chunks = chunks_by_feedback.get(feedback_id, [])

            for chunk in feedback_chunks:
                await self._chunk_repo.create(
                    feedback_id=feedback_id,
                    text=chunk.text,
                    sentiment=chunk.sentiment,
                    topics=chunk.topics,
                    chunk_type=chunk.chunk_type,
                )
                all_chunks_created += 1

        await self._session.flush()

        logger.info(
            "stage1_batch_processed",
            feedbacks_processed=len(processed_feedback_ids),
            chunks_created=all_chunks_created,
        )

        return BatchProcessingResult(
            feedback_ids=processed_feedback_ids,
            feedbacks_processed=len(processed_feedback_ids),
            chunks_created=all_chunks_created,
        )

    async def _process_stage2(
        self,
        results: list[FeedbackResult],
        feedback_data: dict[int, FeedbackInput],
    ) -> BatchProcessingResult:
        """Обрабатывает результаты stage2 - только обновляет существующие записи."""
        processed_feedback_ids: list[int] = []

        for result in results:
            feedback_id = result.feedback_id
            processed_feedback_ids.append(feedback_id)

            # Обновляем агрегированные данные отзыва
            if result.summary:
                orm_feedback = await self._feedback_repo.get_by_id(feedback_id)
                if orm_feedback:
                    orm_feedback.headline = result.summary.headline
                    orm_feedback.overall_sentiment = result.summary.overall_sentiment
                    orm_feedback.is_detailed = result.summary.is_detailed
                    orm_feedback.main_topics = result.summary.main_topics
                    orm_feedback.writing_style = result.summary.writing_style
                    orm_feedback.detailed_topics_overall = result.summary.detailed_topics_overall

            # Обновляем ответы с детальной информацией
            if result.answers_details:
                for question_type, detail in result.answers_details.items():
                    await self._answer_repo.update_by_feedback_and_type(
                        feedback_id=feedback_id,
                        question_type=question_type,
                        headline=detail.headline if detail.headline else None,
                        sentiment=detail.sentiment,
                        is_detailed=detail.is_detailed,
                        detailed_topics=detail.detailed_topics if detail.detailed_topics else None,
                    )

            # Помечаем отзыв как завершённый
            orm_feedback = await self._feedback_repo.get_by_id(feedback_id)
            if orm_feedback:
                orm_feedback.processing_stage = "completed"
                orm_feedback.is_processed = True

        await self._session.flush()

        logger.info(
            "stage2_batch_processed",
            feedbacks_processed=len(processed_feedback_ids),
        )

        return BatchProcessingResult(
            feedback_ids=processed_feedback_ids,
            feedbacks_processed=len(processed_feedback_ids),
            chunks_created=0,
        )


async def process_llm_results(
    session: AsyncSession,
    results: list[FeedbackResult],
    feedback_ids: list[int],
    stage: str,
) -> BatchProcessingResult:
    """
    Обрабатывает результаты LLM для батча отзывов.

    Удобная функция-обёртка для создания BatchProcessor и вызова process_results.

    Args:
        session: Асинхронная сессия базы данных.
        results: Список результатов от LLM.
        feedback_ids: Список ID отзывов в батче.
        stage: Этап обработки (stage1 или stage2).

    Returns:
        BatchProcessingResult: Результат обработки.
    """
    # Создаём словарь FeedbackInput для каждого feedback_id (нужен для stage1)
    from app.db.repositories import FeedbackAnswerRepository

    feedback_data: dict[int, FeedbackInput] = {}

    feedback_answer_repo = FeedbackAnswerRepository(session)
    for fb_id in feedback_ids:
        answers = await feedback_answer_repo.get_by_feedback_id(fb_id)
        from app.db.dto import AnswerTexts

        answers_dict = {fa.question_type: fa.answer_text for fa in answers}
        feedback_data[fb_id] = FeedbackInput(
            feedback_id=fb_id,
            year=0,  # Не используется при обработке
            answers=AnswerTexts(
                vibe=answers_dict.get("vibe", ""),
                praise=answers_dict.get("praise", ""),
                problem=answers_dict.get("problem", ""),
                solution=answers_dict.get("solution", ""),
                proposal=answers_dict.get("proposal", ""),
            ),
        )

    processor = BatchProcessor(session)
    return await processor.process_results(results, feedback_data, stage)
