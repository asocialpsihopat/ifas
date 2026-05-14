"""
Celery задачи для асинхронной обработки данных.

Содержит фоновые задачи для:
- Обработки загруженных CSV файлов
- Разбиения отзывов на чанки (многоэтапная обработка)
- Генерации эмбеддингов

Multi-stage Processing:
    Stage 1: Базовое чанкирование - создание чанков, sentiment, is_detailed
    Stage 2: Детальный анализ - headline, detailed_topics, feedback summary
    Stage2 запускается автоматически через Celery chain после успешного
    завершения Stage1 (если stage2_enabled=True в настройках).

Functions:
    get_csv_questions_mapping: Возвращает маппинг вопросов из CSV.
    get_current_year: Возвращает текущий год для фестиваля.
    parse_csv_row: Парсит строку CSV в данные отзыва.
    process_feedback_chunking_async: Обрабатывает один отзыв для создания чанков.
    generate_embeddings_async: Генерирует эмбеддинги для чанков.
    process_csv_upload: Обрабатывает загруженный CSV файл.
    process_feedback_chunking: Celery таск для обработки одного отзыва.
    generate_embeddings_batch: Celery таск для генерации эмбеддингов.
    process_feedbacks_batch: Celery таск для обработки батча отзывов.
"""

import asyncio
import csv
import io
import time
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.database import worker_session
from app.db.dto import FeedbackInput, LLMMetrics
from app.db.repositories import (
    ChunkRepository,
    FeedbackAnswerRepository,
    FeedbackRepository,
    SourceFeedbackRepository,
)
from app.db.repositories.chunk_topic_repository import ChunkTopicRepository
from app.db.repositories.feedback_batch_repository import FeedbackBatchRepository
from app.db.repositories.topic_repository import TopicRepository
from app.llm.base import ChunkResult
from app.services.chunking import ChunkData, ChunkingService, EmbeddingService
from app.utils.text_processing import find_substring_position, lemmatize_text, normalize_text
from app.workers.celery import celery_app

logger = get_logger(__name__)


def _get_app_metrics():
    """Lazy import для избежания circular imports."""
    try:
        from app.core import metrics as _app_metrics

        return _app_metrics
    except ImportError:

        class NoOpMetrics:
            def increment_celery_task(self, *args, **kwargs):
                pass

            def observe_celery_task_duration(self, *args, **kwargs):
                pass

        return NoOpMetrics()


def get_csv_questions_mapping() -> dict:
    """
    Возвращает маппинг вопросов из CSV на типы обработки.

    Returns:
        dict: Словарь {вопрос: тип_обработки}.
    """
    app_settings = get_app_settings()
    csv_config = app_settings.csv

    # Создаем обратный маппинг: тип -> вопрос
    questions = csv_config.get("questions", {})
    return {v: k for k, v in questions.items()}


def get_current_year() -> int:
    """
    Возвращает текущий год для определения года фестиваля.

    Логика: если текущий месяц <= июнь (до фестиваля),
    то год считается как предыдущий.

    Returns:
        int: Год для новых отзывов.
    """
    now = datetime.now()
    if now.month <= 6:
        return now.year - 1
    return now.year


async def process_feedback_chunking_async(feedback_id: int) -> dict:  # noqa: PLR0912, PLR0915
    """
    Обрабатывает один отзыв - разбивает на чанки с помощью LLM (многоэтапная обработка).

    Stage 1: Базовое чанкирование - создание чанков, sentiment, is_detailed.
    Stage 2: Детальный анализ - headline, detailed_topics, feedback summary.

    Args:
        feedback_id: ID отзыва для обработки.

    Returns:
        dict: Результат с количеством созданных чанков и связей.
    """
    # TODO: рефакторинг — вынести логику stage1/stage2 в отдельные функции
    from app.core.config import get_app_settings
    from app.db.repositories import (
        FeedbackAnswerRepository,
    )
    from app.services.chunking import ChunkingService

    app_settings = get_app_settings()
    async with worker_session() as session:
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)
        feedback_answer_repo = FeedbackAnswerRepository(session)

        feedback = await feedback_repo.get_by_id(feedback_id)
        if not feedback:
            logger.error("feedback_not_found", feedback_id=feedback_id)
            return {"chunks_created": 0}

        feedback_answers = await feedback_answer_repo.get_by_feedback_id(feedback.id)
        if not feedback_answers:
            logger.error("feedback_answers_not_found", feedback_id=feedback_id)
            return {"chunks_created": 0}

        # Update processing stage
        if app_settings.stage1_enabled:
            feedback.processing_stage = "stage1"
            await session.commit()

        chunking_service = ChunkingService()
        embedding_service = EmbeddingService()

        answers_dict = {fa.question_type: fa.answer_text for fa in feedback_answers}

        feedbacks_for_llm = [
            {
                "source_feedback_id": feedback.source_id,
                "feedback_id": feedback.id,
                "year": feedback.year,
                "answers": answers_dict,
            }
        ]

        logger.info("calling_multistage", feedback_id=feedback_id)
        try:
            multistage_result = await chunking_service.process_feedbacks_multistage(
                feedbacks_for_llm
            )
        except Exception as e:
            logger.error("multistage_call_failed", error=str(e), traceback=traceback.format_exc())
            raise

        # Process Stage 1 failed IDs (retry separately)
        if multistage_result.stage1_failed_ids:
            for failed_id in multistage_result.stage1_failed_ids:
                logger.warning("stage1_validation_failed_retrying_singly", feedback_id=failed_id)
                # Отправляем на повторную обработку по одному (больше шансов на успех без батча)
                process_feedback_chunking.delay(failed_id)

        # Process Stage 1 results (chunks, sentiment, is_detailed)
        if app_settings.stage1_enabled and multistage_result.stage1_results:
            stage1_results = multistage_result.stage1_results

            answers_basics = chunking_service.extract_answers_basics_from_results(stage1_results)

            if feedback.id in answers_basics:
                for question_type, detail in answers_basics[feedback.id].items():
                    # Handle both dict and dataclass
                    sentiment = (
                        detail.get("sentiment") if isinstance(detail, dict) else detail.sentiment
                    )
                    is_detailed = (
                        detail.get("is_detailed")
                        if isinstance(detail, dict)
                        else detail.is_detailed
                    )
                    await feedback_answer_repo.update_by_feedback_and_type(
                        feedback_id=feedback.id,
                        question_type=question_type,
                        headline=None,  # Will be set in stage 2
                        sentiment=sentiment,
                        is_detailed=is_detailed,
                        detailed_topics=None,  # Will be set in stage 2
                    )

            # Create chunks from stage 1
            chunks_by_feedback = chunking_service.extract_chunks_from_results(stage1_results)
            all_chunks = chunks_by_feedback.get(feedback.id, [])

            if all_chunks:
                chunks_for_embedding = [
                    {"text": chunk.text, "chunk_type": chunk.chunk_type, "topics": chunk.topics}
                    for chunk in all_chunks
                ]
                try:
                    embeddings = await embedding_service.embed_texts(chunks_for_embedding, session)
                except Exception as embed_err:
                    logger.error(
                        "embeddings_generation_failed",
                        error=str(embed_err),
                        feedback_id=feedback_id,
                    )
                    embeddings = None

                chunks_to_create = []
                for idx, chunk in enumerate(all_chunks):
                    embedding = embeddings[idx] if embeddings else None
                    chunks_to_create.append(
                        {
                            "feedback_id": feedback.id,
                            "text": chunk.text,
                            "embedding": embedding,
                            "sentiment": chunk.sentiment,
                            "topics": chunk.topics,
                            "chunk_type": chunk.chunk_type,
                        }
                    )
                await chunk_repo.create_batch(chunks_to_create)
                logger.info("chunks_created", count=len(chunks_to_create), feedback_id=feedback_id)

                # Emit events for created chunks
                from app.events import ChunkCreated, emit

                created_chunks = await chunk_repo.get_by_feedback_id(feedback.id)
                for chunk in created_chunks:
                    has_embedding = chunk.embedding is not None and len(chunk.embedding) > 0
                    logger.info(
                        "emit_chunk_created",
                        chunk_id=chunk.id,
                        chunk_type=chunk.chunk_type,
                        has_embedding=has_embedding,
                        feedback_id=feedback.id,
                    )
                    if has_embedding:  # только что созданные чанки
                        try:
                            emit(
                                ChunkCreated(
                                    chunk_id=chunk.id,
                                    text=chunk.text,
                                    feedback_id=chunk.feedback_id,
                                    chunk_type=chunk.chunk_type,
                                    timestamp=chunk.created_at,
                                )
                            )
                        except Exception as emit_err:
                            logger.error(
                                "emit_failed",
                                error=str(emit_err),
                                chunk_text=chunk.text[:50] if chunk.text else None,
                            )
                            raise

                if not embeddings:
                    logger.warning(
                        "chunks_saved_without_embeddings",
                        count=len(chunks_to_create),
                        feedback_id=feedback_id,
                    )

        # Process Stage 2 failed IDs
        if multistage_result.stage2_failed_ids:
            for failed_id in multistage_result.stage2_failed_ids:
                logger.warning("stage2_validation_failed", feedback_id=failed_id)
                # Для stage2 просто логируем, так как база уже имеет данные из stage1
                # Можно добавить retry именно для stage2 если критично

        # Process Stage 2 results (headlines, detailed_topics, summary)
        if app_settings.stage2_enabled and multistage_result.stage2_results:
            # Update processing stage to stage2
            feedback.processing_stage = "stage2"
            await session.commit()

            try:
                stage2_results = multistage_result.stage2_results

                answers_details = chunking_service.extract_answers_details_from_results(
                    stage2_results
                )
                feedback_summary = chunking_service.extract_summaries_from_results(stage2_results)

                # Update answers with detailed info — always update sentiment/is_detailed,
                # only update headline/detailed_topics if they exist
                if feedback.id in answers_details:
                    for question_type, detail in answers_details[feedback.id].items():
                        # Handle both dict and dataclass
                        headline = (
                            detail.get("headline") if isinstance(detail, dict) else detail.headline
                        )
                        sentiment = (
                            detail.get("sentiment")
                            if isinstance(detail, dict)
                            else detail.sentiment
                        )
                        is_detailed = (
                            detail.get("is_detailed")
                            if isinstance(detail, dict)
                            else detail.is_detailed
                        )
                        detailed_topics = (
                            detail.get("detailed_topics")
                            if isinstance(detail, dict)
                            else detail.detailed_topics
                        )
                        await feedback_answer_repo.update_by_feedback_and_type(
                            feedback_id=feedback.id,
                            question_type=question_type,
                            headline=headline if headline else None,
                            sentiment=sentiment,
                            is_detailed=is_detailed,
                            detailed_topics=detailed_topics if detailed_topics else None,
                        )

                # Update feedback summary
                if feedback.id in feedback_summary:
                    summary = feedback_summary[feedback.id]
                    feedback.headline = summary.headline
                    feedback.overall_sentiment = summary.overall_sentiment
                    feedback.is_detailed = summary.is_detailed
                    feedback.main_topics = summary.main_topics
                    feedback.writing_style = summary.writing_style

                # Mark as completed
                feedback.processing_stage = "completed"
                feedback.is_processed = True

            except Exception as e:
                # Roll back processing stage on stage2 failure
                feedback.processing_stage = "stage1"
                logger.error("stage2_processing_failed", feedback_id=feedback.id, error=str(e))
                raise

        elif app_settings.stage1_enabled and not app_settings.stage2_enabled:
            # Stage 1 only - mark as completed
            feedback.processing_stage = "completed"
            feedback.is_processed = True
        elif not app_settings.stage1_enabled and not app_settings.stage2_enabled:
            # Оба этапа отключены - помечаем как completed без обработки
            feedback.processing_stage = "completed"
            feedback.is_processed = True

        await session.commit()

        created_chunks = await chunk_repo.get_by_feedback_id(feedback.id)
        return {"chunks_created": len(created_chunks)}


async def generate_embeddings_async(chunk_ids: list[int]) -> dict:
    """
    Генерирует эмбеддинги для списка чанков.

    Args:
        chunk_ids: Список ID чанков для обработки.

    Returns:
        dict: Количество обновленных чанков.
    """
    async with worker_session() as session:
        chunk_repo = ChunkRepository(session)
        embedding_service = EmbeddingService()

        updated_count = 0
        failed_count = 0

        for chunk_id in chunk_ids:
            # RETRY LOGIC: Если чанк не найден, ждём и пробуем снова
            chunk = await chunk_repo.get_by_id(chunk_id)

            if chunk is None:
                logger.warning("chunk_not_found_retrying", chunk_id=chunk_id)
                await asyncio.sleep(2)  # Ждём фиксации транзакции
                chunk = await chunk_repo.get_by_id(chunk_id)

                if chunk is None:
                    logger.error("chunk_not_found_after_retry", chunk_id=chunk_id)
                    failed_count += 1
                    continue

            if chunk.embedding is None:
                try:
                    embedding = await embedding_service.embed_text(chunk.text)
                    chunk.embedding = embedding
                except Exception as embed_err:
                    logger.error(
                        "embedding_generation_failed", chunk_id=chunk_id, error=str(embed_err)
                    )
                    embedding = None
                    failed_count += 1

                if embedding is not None:
                    await session.flush()
                    updated_count += 1
            else:
                logger.debug("embedding_already_exists", chunk_id=chunk_id)

        await session.commit()

        logger.info(
            "embeddings_generated",
            updated_count=updated_count,
            failed_count=failed_count,
            total_requested=len(chunk_ids),
        )

        return {"updated_count": updated_count, "failed_count": failed_count}


def parse_csv_row(
    row: dict, question_to_type: dict
) -> tuple[dict, dict, datetime | None, bool | None, bool | None]:
    """
    Парсит одну строку CSV в данные отзыва.

    Args:
        row: Строка из CSV словаря.
        question_to_type: Маппинг вопрос → тип.

    Returns:
        Кортеж (answers, metadata, answered_at, first_time, willing_to_help):
            - answers: нормализованные ответы
            - metadata: {age, occupation, position}
            - answered_at: datetime | None
            - first_time: bool | None
            - willing_to_help: bool | None
    """
    csv_answers = dict(row)

    timestamp_str = csv_answers.get("Отметка времени")
    answered_at = None
    if timestamp_str:
        try:
            dt = datetime.strptime(timestamp_str, "%m/%d/%Y %H:%M:%S")
            answered_at = dt.replace(tzinfo=ZoneInfo("Europe/Moscow"))
        except ValueError:
            logger.warning("failed_parse_timestamp", value=timestamp_str)

    answers = {}
    for key, value in csv_answers.items():
        if value:
            normalized_key = question_to_type.get(key, key)
            answers[normalized_key] = value

    age = csv_answers.get("Сколько вам лет?")
    occupation = csv_answers.get("В какой сфере вы работаете?")
    position = csv_answers.get("Какая у вас позиция?")

    first_time_str = csv_answers.get("Вы были первый раз на «Бессоннице»?")
    first_time = None
    if first_time_str:
        first_time = first_time_str.strip().lower() == "да"

    willing_to_help_str = csv_answers.get(
        "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?"
    )
    willing_to_help = None
    if willing_to_help_str:
        willing_to_help = willing_to_help_str.strip().lower() == "да"

    return (
        answers,
        {"age": age, "occupation": occupation, "position": position},
        answered_at,
        first_time,
        willing_to_help,
    )


async def _process_csv_rows(
    rows: list[dict],
    year: int,
    app_settings,
) -> tuple[list[int], dict[int, int]]:
    """
    Обрабатывает строки CSV и создаёт записи в БД.

    Использует FFD-алгоритм для группировки отзывов в батчи
    на основе количества токенов.

    Args:
        rows: Список строк CSV.
        year: Год фестиваля.
        app_settings: Настройки приложения.

    Returns:
        tuple[list[int], dict[int, int]]: Список ID созданных отзывов
            и словарь {feedback_id: tokens}.
    """
    from app.llm.token_counter import count_feedback_tokens
    from app.services.batch_batcher import create_token_batches

    async with worker_session() as session:
        source_feedback_repo = SourceFeedbackRepository(session)
        questions_mapping = get_csv_questions_mapping()
        feedback_ids: list[int] = []
        feedback_tokens: dict[int, int] = {}

        for row in rows:
            answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
                row, questions_mapping
            )

            source_feedback = await source_feedback_repo.create(
                year=year,
                answers=answers,
            )

            feedback_repo = FeedbackRepository(session)
            response_length = sum(len(v) for v in answers.values()) if answers else 0
            feedback = await feedback_repo.create(
                source_id=source_feedback.id,
                year=year,
                age=metadata["age"],
                occupation=metadata["occupation"],
                position=metadata["position"],
                answered_at=answered_at,
                first_time=first_time,
                willing_to_help=willing_to_help,
                response_length=response_length,
            )

            feedback_answer_repo = FeedbackAnswerRepository(session)
            for qtype, answer_text in answers.items():
                if qtype in ["vibe", "praise", "problem", "solution", "proposal"]:
                    await feedback_answer_repo.create(
                        feedback_id=feedback.id,
                        question_type=qtype,
                        answer_text=answer_text,
                    )

            feedback_ids.append(feedback.id)

            tokens = count_feedback_tokens(answers)
            feedback_tokens[feedback.id] = tokens

        await session.commit()

    batches = create_token_batches(
        [(fb_id, feedback_tokens[fb_id]) for fb_id in feedback_ids],
        stage="stage1",
    )

    logger.info(
        "csv_batches_created",
        total_feedbacks=len(feedback_ids),
        total_batches=len(batches),
    )

    for batch in batches:
        process_feedbacks_batch.delay(batch, stage="stage1")  # type: ignore[attr-defined]

    return feedback_ids, feedback_tokens


@celery_app.task(bind=True, max_retries=3)
def process_csv_upload(self, file_content: str, year: int, delimiter: str = ","):
    """
    Обрабатывает загруженный CSV файл.

    Читает CSV, создает записи в БД, оценивает токены и ставит
    задачи на обработку батчей отзывов в очередь с использованием
    FFD-алгоритма для оптимального заполнения батчей.

    Args:
        file_content: Содержимое CSV файла в виде строки.
        year: Год фестиваля.
        delimiter: Разделитель в CSV файле.

    Returns:
        dict: Результат обработки с количеством созданных отзывов.
    """
    start_time = time.time()
    task_name = "process_csv_upload"

    app_settings = get_app_settings()

    reader = csv.DictReader(io.StringIO(file_content), delimiter=delimiter)
    rows = list(reader)

    try:
        feedback_ids, feedback_tokens = asyncio.run(_process_csv_rows(rows, year, app_settings))

        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        logger.info(
            "csv_upload_completed",
            feedback_count=len(feedback_ids),
            total_tokens=sum(feedback_tokens.values()),
        )

        return {"feedback_count": len(feedback_ids), "feedback_ids": feedback_ids}

    except Exception as exc:
        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        self.retry(exc=exc, countdown=120 * (2**self.request.retries))


@celery_app.task(bind=True, max_retries=3)
def process_feedback_chunking(self, feedback_id: int):
    """
    Обрабатывает один отзыв - разбивает на чанки и создает эмбеддинги.

    Использует новый подход: обрабатывает целый отзыв (все 5 ответов)
    за один LLM вызов для понимания связей между ними.

    Args:
        feedback_id: ID отзыва для обработки.

    Returns:
        dict: Результат с количеством созданных чанков и связей.
    """
    start_time = time.time()
    task_name = "process_feedback_chunking"

    logger.info("processing_feedback", feedback_id=feedback_id)

    try:
        result = asyncio.run(process_feedback_chunking_async(feedback_id))

        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception as exc:
        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        self.retry(exc=exc, countdown=120 * (2**self.request.retries))


async def process_feedbacks_batch_async(feedback_ids: list[int], stage: str = "stage1") -> dict:  # noqa: PLR0912, PLR0915
    """
    Обрабатывает несколько отзывов за один LLM вызов - разбивает на чанки.

    Использует новый подход: передает все 5 ответов каждого отзыва
    в одном LLM вызове для понимания связей между ними.

    Args:
        feedback_ids: Список ID отзывов для обработки.
        stage: Этап обработки (stage1 или stage2).

    Returns:
        dict: Результат с количеством созданных чанков и связей.
    """
    # TODO: рефакторинг — разбить на подфункции (prepare data, call LLM, save results)
    from app.db.repositories import (
        FeedbackAnswerRepository,
    )

    async with worker_session() as session:
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)
        feedback_answer_repo = FeedbackAnswerRepository(session)

        feedbacks_for_llm = []
        valid_feedback_ids = []
        feedbacks_data = {}

        for feedback_id in feedback_ids:
            feedback = await feedback_repo.get_by_id(feedback_id)
            if not feedback:
                logger.warning("feedback_not_found_in_batch", feedback_id=feedback_id)
                continue

            feedback_answers = await feedback_answer_repo.get_by_feedback_id(feedback.id)
            answers_dict = {fa.question_type: fa.answer_text for fa in feedback_answers}

            if not answers_dict:
                logger.warning("no_feedback_answers", feedback_id=feedback.id)
                continue

            from app.db.dto import AnswerTexts

            answer_texts = AnswerTexts(
                vibe=answers_dict.get("vibe", ""),
                praise=answers_dict.get("praise", ""),
                problem=answers_dict.get("problem", ""),
                solution=answers_dict.get("solution", ""),
                proposal=answers_dict.get("proposal", ""),
            )

            feedbacks_for_llm.append(
                FeedbackInput(
                    source_feedback_id=feedback.source_id,
                    feedback_id=feedback.id,
                    year=feedback.year,
                    age=feedback.age,
                    occupation=feedback.occupation,
                    answers=answer_texts,
                )
            )
            valid_feedback_ids.append(feedback_id)
            feedbacks_data[feedback.id] = feedback

        if not feedbacks_for_llm:
            logger.info("no_feedbacks_to_process_in_batch", feedback_count=len(feedback_ids))
            return {"feedbacks_processed": 0, "chunks_created": 0}

        # Словарь для отслеживания позиций каждого чанка в рамках feedback_id
        position_counter: dict[int, int] = {}

        # Словарь: feedback_id -> {question_type: answer_text}
        feedback_answers_map: dict[int, dict[str, str]] = {}
        for fb_id in valid_feedback_ids:
            answers = await feedback_answer_repo.get_by_feedback_id(fb_id)
            feedback_answers_map[fb_id] = {
                fa.question_type: fa.answer_text for fa in answers if fa.answer_text
            }

        batch_repo = FeedbackBatchRepository(session)

        batch = await batch_repo.create(
            feedback_ids=valid_feedback_ids,
            stage=stage,
            status="PROCESSING",
        )
        batch_id = batch.id

        logger.info(
            "batch_created_for_processing",
            batch_id=batch_id,
            feedback_count=len(valid_feedback_ids),
            stage=stage,
        )

        chunking_service = ChunkingService()

        # For stage2, read answers_basics from DB (Single Source of Truth)
        if stage == "stage2":
            from dataclasses import replace

            updated_feedbacks = []
            for fb in feedbacks_for_llm:
                fb_id = fb.feedback_id if isinstance(fb, FeedbackInput) else fb.get("feedback_id")
                if fb_id:
                    # Use production method to get answers_basics from FeedbackAnswer table
                    answers_basics = await feedback_answer_repo.get_answers_basics_for_stage2(fb_id)
                    if answers_basics:
                        if isinstance(fb, FeedbackInput):
                            fb_updated = replace(fb, answers_basics=answers_basics)
                            updated_feedbacks.append(fb_updated)
                        else:
                            fb["answers_basics"] = answers_basics
                            updated_feedbacks.append(fb)
                    else:
                        updated_feedbacks.append(fb)
            feedbacks_for_llm = updated_feedbacks

        # Измеряем время выполнения LLM
        start_time = time.time()
        batch_result = await chunking_service.analyze_feedbacks_batch(
            feedbacks_for_llm, stage=stage
        )
        logger.info("batch_raw_result", result=str(batch_result)[:500])
        logger.info(
            "batch_result_structure",
            result_type=type(batch_result).__name__,
            result_len=len(batch_result) if hasattr(batch_result, "__len__") else "no-len",
        )

        # Unpack 4-tuple: (results, failed_ids, usage, reasoning_text)
        if isinstance(batch_result, tuple) and len(batch_result) == 4:
            results, _failed_ids, usage, reasoning_text = batch_result
        else:
            logger.error(
                "unexpected_batch_result_structure",
                result_type=type(batch_result).__name__,
                result_len=len(batch_result) if hasattr(batch_result, "__len__") else "no-len",
            )
            results, _failed_ids, usage, reasoning_text = [], [], None, None

        first_result = results[0] if results else None
        logger.info(
            "batch_results_unpacked",
            results_type=type(results).__name__,
            results_len=len(results) if results else 0,
            first_type=type(first_result).__name__ if first_result else "None",
        )
        measured_duration_ms = (time.time() - start_time) * 1000

        answers_details = chunking_service.extract_answers_details_from_results(results)
        answers_basics = chunking_service.extract_answers_basics_from_results(results)
        summaries = chunking_service.extract_summaries_from_results(results)

        # Different processing based on stage
        if stage == "stage1":
            # Stage 1: Create chunks and embeddings, update answer basics (sentiment, is_detailed)
            for result in results:
                if result.feedback_id in summaries:
                    summary = summaries[result.feedback_id]
                    feedback = feedbacks_data.get(result.feedback_id)
                    if feedback:
                        feedback.headline = summary.headline
                        feedback.overall_sentiment = summary.overall_sentiment
                        feedback.is_detailed = summary.is_detailed
                        feedback.main_topics = summary.main_topics
                        feedback.writing_style = summary.writing_style

                # Stage 1: update sentiment and is_detailed for ALL answers from answers_basics
                if result.feedback_id in answers_basics:
                    for question_type, detail in answers_basics[result.feedback_id].items():
                        sentiment = (
                            detail.get("sentiment")
                            if isinstance(detail, dict)
                            else detail.sentiment
                        )
                        is_detailed = (
                            detail.get("is_detailed")
                            if isinstance(detail, dict)
                            else detail.is_detailed
                        )
                        await feedback_answer_repo.update_by_feedback_and_type(
                            feedback_id=result.feedback_id,
                            question_type=question_type,
                            headline=None,
                            sentiment=sentiment,
                            is_detailed=is_detailed,
                            detailed_topics=None,
                        )

                # Mark feedback as stage1 processed
                feedback = feedbacks_data.get(result.feedback_id)
                if feedback:
                    feedback.processing_stage = "stage1"

            all_chunks: list[tuple[int, ChunkResult]] = []
            for result in results:
                chunks_by_feedback = chunking_service.extract_chunks_from_results([result])
                feedback_chunks = chunks_by_feedback.get(result.feedback_id, [])

                if feedback_chunks:
                    all_chunks.extend([(result.feedback_id, chunk) for chunk in feedback_chunks])
        else:
            # Stage 2: Only update existing records with headlines and detailed_topics
            for result in results:
                if result.feedback_id in summaries:
                    summary = summaries[result.feedback_id]
                    feedback = feedbacks_data.get(result.feedback_id)
                    if feedback:
                        feedback.headline = summary.headline
                        feedback.overall_sentiment = summary.overall_sentiment
                        feedback.is_detailed = summary.is_detailed
                        feedback.main_topics = summary.main_topics
                        feedback.writing_style = summary.writing_style

                # Stage 2: update answers — always update sentiment/is_detailed,
                # but only update headline/detailed_topics if they exist
                if result.feedback_id in answers_details:
                    for question_type, detail in answers_details[result.feedback_id].items():
                        headline = (
                            detail.get("headline") if isinstance(detail, dict) else detail.headline
                        )
                        sentiment = (
                            detail.get("sentiment")
                            if isinstance(detail, dict)
                            else detail.sentiment
                        )
                        is_detailed = (
                            detail.get("is_detailed")
                            if isinstance(detail, dict)
                            else detail.is_detailed
                        )
                        detailed_topics = (
                            detail.get("detailed_topics")
                            if isinstance(detail, dict)
                            else detail.detailed_topics
                        )
                        await feedback_answer_repo.update_by_feedback_and_type(
                            feedback_id=result.feedback_id,
                            question_type=question_type,
                            headline=headline if headline else None,
                            sentiment=sentiment,
                            is_detailed=is_detailed,
                            detailed_topics=detailed_topics if detailed_topics else None,
                        )

                # Mark feedback as completed
                feedback = feedbacks_data.get(result.feedback_id)
                if feedback:
                    feedback.processing_stage = "completed"
                    feedback.is_processed = True

            # Stage 2 не создаёт чанки — коммитим изменения
            await session.commit()
            logger.info("stage2_feedback_updated", feedback_ids=feedback_ids)

            # Извлекаем reasoning_tokens для stage2
            reasoning_tokens = None
            if (
                usage
                and hasattr(usage, "completion_tokens_details")
                and usage.completion_tokens_details
            ):
                reasoning_tokens = getattr(
                    usage.completion_tokens_details, "reasoning_tokens", None
                )

            # Mark batch as completed for stage2
            await batch_repo.mark_completed(
                batch_id=batch_id,
                metrics=LLMMetrics(
                    llm_request_id=f"batch_{batch_id}",
                    model="deepseek/deepseek-v4-flash",
                    prompt_tokens=usage.prompt_tokens if usage else None,
                    completion_tokens=usage.completion_tokens if usage else None,
                    reasoning_tokens=reasoning_tokens,
                    total_tokens=usage.total_tokens if usage else None,
                    cost=usage.cost if usage else None,
                    duration_ms=measured_duration_ms if "measured_duration_ms" in dir() else None,
                    provider=str(usage.provider)
                    if usage and hasattr(usage, "provider") and usage.provider
                    else None,
                    reasoning_text=reasoning_text,
                ),
            )
            await session.commit()
            logger.info("feedback_batch_status_committed", batch_id=batch_id, status="COMPLETED")

            logger.info(
                "stage2_batch_processed",
                feedback_ids=feedback_ids,
                feedbacks_processed=len(valid_feedback_ids),
            )

            return {
                "feedbacks_processed": len(valid_feedback_ids),
                "chunks_created": 0,
            }

        # Stage 1 only: create chunks and embeddings
        if not all_chunks:
            logger.warning("no_chunks_generated_in_batch")
            return {
                "feedbacks_processed": len(valid_feedback_ids),
                "chunks_created": 0,
            }

        # Prepare data for creating chunks and embeddings
        chunks_to_create = []
        chunks_for_embedding: list[ChunkData] = []

        for feedback_id, chunk in all_chunks:
            chunk_text = chunk.text

            # Определяем position (порядковый номер в рамках feedback_id)
            if feedback_id not in position_counter:
                position_counter[feedback_id] = 0
            current_position = position_counter[feedback_id]
            position_counter[feedback_id] += 1

            # Вычисляем normalized_text
            normalized = normalize_text(chunk_text)

            # Вычисляем lemma_text (все слова, никакой фильтрации)
            lemma = lemmatize_text(chunk_text)

            # Определяем start_char и end_char
            start_char = None
            end_char = None

            # Ищем исходный текст ответа, содержащий текст чанка
            if feedback_id in feedback_answers_map:
                answers = feedback_answers_map[feedback_id]
                # Проверяем все ответы этого отзыва
                for _q_type, ans_text in answers.items():
                    if ans_text and chunk_text in ans_text:
                        start, end = find_substring_position(ans_text, chunk_text)
                        if start is not None:
                            start_char = start
                            end_char = end
                            break

            chunks_to_create.append(
                {
                    "feedback_id": feedback_id,
                    "text": chunk_text,
                    "embedding": None,  # Будет заполнено через embed_texts
                    "sentiment": chunk.sentiment,
                    "chunk_type": chunk.chunk_type,
                    "position": current_position,
                    "start_char": start_char,
                    "end_char": end_char,
                    "normalized_text": normalized,
                    "lemma_text": lemma,
                }
            )

        chunks_created = []
        if chunks_to_create:
            chunks_created = await chunk_repo.create_batch(chunks_to_create)

        # Заполняем таблицу chunk_topics через справочник topics
        chunk_topic_repo = ChunkTopicRepository(session)
        topic_repo = TopicRepository(session)
        topics_to_create = []

        for idx, (_feedback_id, chunk) in enumerate(all_chunks):
            if idx < len(chunks_created):
                created_chunk = chunks_created[idx]

                chunks_for_embedding.append(
                    {
                        "text": chunk.text,
                        "chunk_type": chunk.chunk_type,
                        "chunk_id": created_chunk.id,
                    }
                )

                # Удаляем старые темы (для rechunk)
                await chunk_topic_repo.delete_by_chunk_id(created_chunk.id)

                # Для каждой темы из chunk.topics получаем topic_id
                if chunk.topics:
                    for topic_text in chunk.topics:
                        topic_normalized = lemmatize_text(topic_text)
                        # Если лемматизация не удалась - используем исходную тему в нижнем регистре
                        if not topic_normalized:
                            topic_normalized = topic_text.lower()

                        # Получаем или создаём тему в справочнике
                        topic = await topic_repo.get_or_create(topic_normalized)
                        topics_to_create.append(
                            {
                                "chunk_id": created_chunk.id,
                                "topic_id": topic.id,
                            }
                        )

        # Создаём все связи одним батчем
        if topics_to_create:
            await chunk_topic_repo.create_batch(topics_to_create)

        # Коммитим сессию ПЕРЕД эмитом событий
        # Это гарантирует, что чанки видны другим сессиям (Celery workers)
        # в PostgreSQL READ COMMITTED изоляции
        await session.commit()
        logger.info(
            "chunks_committed_before_events",
            chunk_count=len(chunks_created),
            chunk_ids=[c.id for c in chunks_created[:10]],  # Логируем первые 10 ID
        )

        # Emit events for created chunks (теперь чанки видны другим сессиям)
        from app.events import ChunkCreated, emit

        for chunk in chunks_created:
            logger.info(
                "emitting_chunk_created_event",
                chunk_id=chunk.id,
                chunk_type=chunk.chunk_type,
            )
            emit(
                ChunkCreated(
                    chunk_id=chunk.id,
                    text=chunk.text,
                    feedback_id=chunk.feedback_id,
                    chunk_type=chunk.chunk_type,
                    timestamp=chunk.created_at,
                    lemma_text=chunk.lemma_text,
                )
            )

        logger.info(
            "feedbacks_batch_processed",
            feedback_ids=feedback_ids,
            feedbacks_processed=len(valid_feedback_ids),
            chunks_created=len(chunks_created),
            stage=stage,
            batch_id=batch_id,
        )

        # Извлекаем метрики из usage
        reasoning_tokens = None
        if (
            usage
            and hasattr(usage, "completion_tokens_details")
            and usage.completion_tokens_details
        ):
            reasoning_tokens = getattr(usage.completion_tokens_details, "reasoning_tokens", None)

        logger.info("before_try_block", batch_id=batch_id, has_usage=usage is not None)

        try:
            await batch_repo.mark_completed(
                batch_id=batch_id,
                metrics=LLMMetrics(
                    llm_request_id=f"batch_{batch_id}",
                    model="deepseek/deepseek-v4-flash",
                    prompt_tokens=usage.prompt_tokens if usage else None,
                    completion_tokens=usage.completion_tokens if usage else None,
                    reasoning_tokens=reasoning_tokens,
                    total_tokens=usage.total_tokens if usage else None,
                    cost=usage.cost if usage else None,
                    duration_ms=measured_duration_ms if "measured_duration_ms" in dir() else None,
                    provider=str(usage.provider)
                    if usage and hasattr(usage, "provider") and usage.provider
                    else None,
                    reasoning_text=reasoning_text,
                ),
            )
            await session.commit()
            logger.info("feedback_batch_status_committed", batch_id=batch_id, status="COMPLETED")
        except Exception as e:
            logger.error(
                "batch_commit_failed",
                batch_id=batch_id,
                error=str(e),
                traceback=traceback.format_exc(),
            )

        return {
            "feedbacks_processed": len(valid_feedback_ids),
            "chunks_created": len(chunks_created),
        }


@celery_app.task(bind=True, max_retries=3)
def process_feedbacks_batch(self, feedback_ids: list[int], stage: str = "stage1"):
    """
    Обрабатывает несколько отзывов за один LLM вызов.

    Multi-stage processing:
    - Stage1: Базовое чанкирование с созданием чанков и эмбеддингов
    - Stage2: Детальный анализ с headlines и detailed_topics

    После успешного завершения Stage1 автоматически запускается Stage2
    через Celery chain (если stage2_enabled=True в настройках).

    Args:
        feedback_ids: Список ID отзывов для обработки.
        stage: Этап обработки (stage1 или stage2).

    Returns:
        dict: Результат с количеством обработанных отзывов и созданных чанков.
    """
    start_time = time.time()
    task_name = f"process_feedbacks_batch_{stage}"

    logger.info("processing_feedbacks_batch", feedback_ids=feedback_ids, stage=stage)

    try:
        result = asyncio.run(process_feedbacks_batch_async(feedback_ids, stage=stage))

        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        if stage == "stage1" and result.get("feedbacks_processed", 0) > 0:
            app_settings = get_app_settings()
            if app_settings.stage2_enabled:
                process_feedbacks_batch.apply_async(
                    args=[feedback_ids],
                    kwargs={"stage": "stage2"},
                    link_error=_handle_stage_error.s(stage="stage2"),
                )
                logger.info(
                    "stage2_scheduled_via_chain",
                    feedback_ids=feedback_ids,
                    feedbacks_count=result.get("feedbacks_processed", 0),
                )

        return result

    except Exception as exc:
        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        self.retry(exc=exc, countdown=120 * (2**self.request.retries))


@celery_app.task(bind=True)
def _handle_stage_error(self, request, exc, traceback, stage: str = "unknown"):
    """
    Обрабатывает ошибки при выполнении этапов обработки.

    Логирует ошибку для дальнейшего анализа.

    Args:
        request: Celery request object.
        exc: Исключение.
        traceback: Traceback ошибки.
        stage: Название этапа (stage1 или stage2).
    """
    logger.error(
        "stage_processing_failed",
        stage=stage,
        task_id=request.id,
        error=str(exc),
        traceback=str(traceback),
    )
    app_metrics = _get_app_metrics()
    app_metrics.increment_celery_task(f"process_feedbacks_batch_{stage}", "error")


@celery_app.task(bind=True, max_retries=3)
def generate_embeddings_batch(self, chunk_ids: list[int]):
    """
    Генерирует эмбеддинги для списка чанков.

    Используется для перегенерации эмбеддингов или
    обработки чанков без эмбеддингов.

    Args:
        chunk_ids: Список ID чанков для обработки.

    Returns:
        dict: Количество обновленных чанков.
    """
    start_time = time.time()
    task_name = "generate_embeddings_batch"

    logger.info(
        "generating_embeddings_batch",
        chunk_count=len(chunk_ids),
        first_chunk_id=chunk_ids[0] if chunk_ids else None,
    )

    try:
        result = asyncio.run(generate_embeddings_async(chunk_ids))

        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception as exc:
        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        self.retry(exc=exc, countdown=120 * (2**self.request.retries))


async def generate_question_embeddings_async(question_ids: list[int]) -> dict:
    """
    Генерирует эмбеддинги для списка вопросов.

    Args:
        question_ids: Список ID вопросов для обработки.

    Returns:
        dict: Количество обновленных вопросов.
    """
    from app.db.repositories import QuestionRepository
    from app.services.chunking import EmbeddingService

    embedding_service = EmbeddingService()

    async with worker_session() as session:
        question_repo = QuestionRepository(session)

        updated_count = 0

        for question_id in question_ids:
            question = await question_repo.get_by_id(question_id)
            if question and question.embedding is None:
                embedding = await embedding_service.embed_text(question.text)

                if embedding is not None:
                    question.embedding = embedding
                    await session.flush()
                    updated_count += 1

        await session.commit()

        logger.info("question_embeddings_generated", updated_count=updated_count)

        return {"updated_count": updated_count}


@celery_app.task(bind=True, max_retries=3)
def generate_question_embeddings_batch(self, question_ids: list[int]):
    """
    Генерирует эмбеддинги для списка вопросов.

    Используется для перегенерации эмбеддингов или
    обработки вопросов без эмбеддингов.

    Args:
        question_ids: Список ID вопросов для обработки.

    Returns:
        dict: Количество обновленных вопросов.
    """
    start_time = time.time()
    task_name = "generate_question_embeddings_batch"

    logger.info("generating_question_embeddings_batch", question_count=len(question_ids))

    try:
        result = asyncio.run(generate_question_embeddings_async(question_ids))

        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception as exc:
        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        self.retry(exc=exc, countdown=120 * (2**self.request.retries))


def add_feedback_to_buffer(
    feedback_id: int,
    answers: dict[str, str],
) -> tuple[bool, list[int] | None]:
    """
    Добавляет отзыв в Redis-буфер для потоковой обработки.

    Используется при добавлении новых отзывов (не через CSV).
    Буфер автоматически отправляется при достижении лимита токенов
    или по таймауту (через flush_batch_buffers).

    Args:
        feedback_id: ID отзыва.
        answers: Словарь ответов {question_type: text}.

    Returns:
        tuple[bool, list[int] | None]:
            - (True, feedback_ids) если буфер был отправлен
            - (False, None) если отзыв добавлен в буфер
    """
    from app.llm.token_counter import count_feedback_tokens
    from app.services.batch_accumulator import BatchAccumulator

    tokens = count_feedback_tokens(answers)
    accumulator = BatchAccumulator()

    should_flush, flushed_ids = accumulator.add_feedback(feedback_id, tokens)

    if should_flush and flushed_ids:
        process_feedbacks_batch.delay(flushed_ids, stage="stage1")  # type: ignore[attr-defined]
        logger.info(
            "buffer_flushed_on_add",
            flushed_count=len(flushed_ids),
            new_feedback_id=feedback_id,
        )

    return should_flush, flushed_ids


@celery_app.task(bind=True)
def flush_batch_buffers(self):
    """
    Периодическая задача для отправки буферов по таймауту.

    Запускается через Celery Beat каждые N секунд
    (batch_timeout_seconds / 2). Сканирует все буферы и
    отправляет те, которые превысили таймаут.

    Returns:
        dict: Статистика выполнения.
    """
    from app.services.batch_accumulator import BatchAccumulator

    start_time = time.time()
    task_name = "flush_batch_buffers"

    try:
        accumulator = BatchAccumulator()
        timed_out_buffers = accumulator.get_timed_out_buffers()

        flushed_count = 0
        total_feedbacks = 0
        dispatched_keys: list[str] = []

        for key, feedback_ids in timed_out_buffers:
            if feedback_ids:
                process_feedbacks_batch.delay(feedback_ids, stage="stage1")  # type: ignore[attr-defined]
                dispatched_keys.append(key)
                flushed_count += 1
                total_feedbacks += len(feedback_ids)

        for key in dispatched_keys:
            accumulator._redis.delete(key)

        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        logger.info(
            "batch_buffers_flushed",
            flushed_batches=flushed_count,
            total_feedbacks=total_feedbacks,
            duration_ms=int(duration * 1000),
        )

        return {
            "flushed_batches": flushed_count,
            "total_feedbacks": total_feedbacks,
        }

    except Exception as exc:
        duration = time.time() - start_time
        app_metrics = _get_app_metrics()
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        logger.error("flush_batch_buffers_failed", error=str(exc))
        raise
