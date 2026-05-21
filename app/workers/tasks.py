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
    Возвращает год по умолчанию для новых отзывов.

    **ВНИМАНИЕ:** Год задаётся ТОЛЬКО ВРУЧНУЮ администратором
    в `config/settings.yaml` (поле `app.default_year`).
    Категорически запрещено вычислять его автоматически на основе
    календарной даты — это приведёт к неверному определению
    года фестиваля (зависит от фактической готовности отзывов).

    Returns:
        int: Год для новых отзывов (из конфига).
    """
    return get_app_settings().default_year


async def _prepare_single_feedback_data(
    feedback_id: int,
    session,
):
    """Загружает данные одного отзыва для LLM обработки."""
    from app.core.config import get_app_settings
    from app.db.repositories import FeedbackAnswerRepository

    feedback_repo = FeedbackRepository(session)
    feedback_answer_repo = FeedbackAnswerRepository(session)
    app_settings = get_app_settings()

    feedback = await feedback_repo.get_by_id(feedback_id)
    if not feedback:
        logger.error("feedback_not_found", feedback_id=feedback_id)
        return None, None, None, None

    feedback_answers = await feedback_answer_repo.get_by_feedback_id(feedback.id)
    if not feedback_answers:
        logger.error("feedback_answers_not_found", feedback_id=feedback_id)
        return None, None, None, None

    if app_settings.stage1_enabled:
        feedback.processing_stage = "stage1"
        await session.commit()

    answers_dict = {fa.question_type: fa.answer_text for fa in feedback_answers}
    return feedback, feedback_answer_repo, answers_dict, app_settings


async def _call_multistage(feedback, answers_dict, chunking_service):
    """Вызывает LLM многоэтапную обработку для одного отзыва."""
    feedbacks_for_llm = [
        {
            "source_feedback_id": feedback.source_id,
            "feedback_id": feedback.id,
            "year": feedback.year,
            "answers": answers_dict,
        }
    ]
    try:
        return await chunking_service.process_feedbacks_multistage(feedbacks_for_llm)
    except Exception as e:
        logger.error("multistage_call_failed", error=str(e), traceback=traceback.format_exc())
        raise


async def _handle_single_stage1_results(
    feedback,
    multistage_result,
    chunking_service,
    chunk_repo,
    feedback_answer_repo,
    session,
):
    """Обрабатывает результаты Stage 1: создаёт чанки и обновляет базовые метаданные ответов."""
    from app.events import ChunkCreated, emit

    if not multistage_result.stage1_results:
        return

    existing_chunks = await chunk_repo.get_by_feedback_id(feedback.id)
    if existing_chunks:
        logger.info(
            "chunks_already_exist_skipping_stage1",
            feedback_id=feedback.id,
            count=len(existing_chunks),
        )
        return

    stage1_results = multistage_result.stage1_results
    answers_basics = chunking_service.extract_answers_basics_from_results(stage1_results)

    if feedback.id in answers_basics:
        for question_type, detail in answers_basics[feedback.id].items():
            sentiment = detail.get("sentiment") if isinstance(detail, dict) else detail.sentiment
            is_detailed = (
                detail.get("is_detailed") if isinstance(detail, dict) else detail.is_detailed
            )
            await feedback_answer_repo.update_by_feedback_and_type(
                feedback_id=feedback.id,
                question_type=question_type,
                headline=None,
                sentiment=sentiment,
                is_detailed=is_detailed,
                detailed_topics=None,
            )

    chunks_by_feedback = chunking_service.extract_chunks_from_results(stage1_results)
    all_chunks = chunks_by_feedback.get(feedback.id, [])
    if not all_chunks:
        return

    chunks_to_create = [
        {
            "feedback_id": feedback.id,
            "text": chunk.text,
            "embedding": None,
            "sentiment": chunk.sentiment,
            "chunk_type": chunk.chunk_type,
        }
        for chunk in all_chunks
    ]
    await chunk_repo.create_batch(chunks_to_create)
    await session.commit()
    logger.info("chunks_created", count=len(chunks_to_create), feedback_id=feedback.id)

    created_chunks = await chunk_repo.get_by_feedback_id(feedback.id)
    for chunk in created_chunks:
        try:
            await emit(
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


async def _handle_single_stage2_results(
    feedback,
    multistage_result,
    chunking_service,
    feedback_answer_repo,
):
    """Обрабатывает результаты Stage 2: headline, detailed_topics, summary."""
    if not multistage_result.stage2_results:
        return

    if feedback.processing_stage == "completed":
        logger.info(
            "feedback_already_completed_skipping_stage2",
            feedback_id=feedback.id,
        )
        return

    try:
        feedback.processing_stage = "stage2"
        stage2_results = multistage_result.stage2_results
        answers_details = chunking_service.extract_answers_details_from_results(stage2_results)
        feedback_summary = chunking_service.extract_summaries_from_results(stage2_results)

        if feedback.id in answers_details:
            for question_type, detail in answers_details[feedback.id].items():
                headline = detail.get("headline") if isinstance(detail, dict) else detail.headline
                sentiment = (
                    detail.get("sentiment") if isinstance(detail, dict) else detail.sentiment
                )
                is_detailed = (
                    detail.get("is_detailed") if isinstance(detail, dict) else detail.is_detailed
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

        if feedback.id in feedback_summary:
            summary = feedback_summary[feedback.id]
            feedback.headline = summary.headline
            feedback.overall_sentiment = summary.overall_sentiment
            feedback.is_detailed = summary.is_detailed
            feedback.main_topics = summary.main_topics
            feedback.writing_style = summary.writing_style

        feedback.processing_stage = "completed"
        feedback.is_processed = True
    except Exception as e:
        feedback.processing_stage = "stage1"
        logger.error("stage2_processing_failed", feedback_id=feedback.id, error=str(e))
        raise


async def process_feedback_chunking_async(feedback_id: int) -> dict:
    """
    Обрабатывает один отзыв - разбивает на чанки с помощью LLM (многоэтапная обработка).

    Stage 1: Базовое чанкирование - создание чанков, sentiment, is_detailed.
    Stage 2: Детальный анализ - headline, detailed_topics, feedback summary.

    Args:
        feedback_id: ID отзыва для обработки.

    Returns:
        dict: Результат с количеством созданных чанков.
    """
    from app.services.chunking import ChunkingService

    async with worker_session() as session:
        (
            feedback,
            feedback_answer_repo,
            answers_dict,
            app_settings,
        ) = await _prepare_single_feedback_data(feedback_id, session)
        if feedback is None:
            return {"chunks_created": 0}

        chunk_repo = ChunkRepository(session)
        chunking_service = ChunkingService()

        multistage_result = await _call_multistage(feedback, answers_dict, chunking_service)

        # Retry stage1 failed
        for failed_id in multistage_result.stage1_failed_ids or []:
            logger.warning("stage1_validation_failed_retrying_singly", feedback_id=failed_id)
            process_feedback_chunking.delay(failed_id)

        # Process stage1 results
        await _handle_single_stage1_results(
            feedback,
            multistage_result,
            chunking_service,
            chunk_repo,
            feedback_answer_repo,
            session,
        )

        # Log stage2 failed
        for failed_id in multistage_result.stage2_failed_ids or []:
            logger.warning("stage2_validation_failed", feedback_id=failed_id)

        # Process stage2 results
        if app_settings.stage2_enabled:
            await _handle_single_stage2_results(
                feedback,
                multistage_result,
                chunking_service,
                feedback_answer_repo,
            )
        elif app_settings.stage1_enabled:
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
                if qtype in ["personal", "praise", "problem", "solution", "proposal"]:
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


async def _load_batch_feedbacks(feedback_ids: list[int], session) -> tuple:
    """Загружает данные отзывов для batch-обработки."""
    from app.db.dto import AnswerTexts
    from app.db.repositories import FeedbackAnswerRepository

    feedback_repo = FeedbackRepository(session)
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

        answer_texts = AnswerTexts(
            personal=answers_dict.get("personal", answers_dict.get("vibe", "")),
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

    return feedbacks_for_llm, valid_feedback_ids, feedbacks_data, feedback_answer_repo


async def _prepare_stage2_feedbacks(feedbacks_for_llm, feedback_answer_repo):
    """Обогащает feedbacks данными answers_basics из БД для stage2."""
    from dataclasses import replace

    updated = []
    for fb in feedbacks_for_llm:
        fb_id = fb.feedback_id if isinstance(fb, FeedbackInput) else fb.get("feedback_id")
        if fb_id:
            answers_basics = await feedback_answer_repo.get_answers_basics_for_stage2(fb_id)
            if answers_basics:
                if isinstance(fb, FeedbackInput):
                    updated.append(replace(fb, answers_basics=answers_basics))
                else:
                    fb["answers_basics"] = answers_basics
                    updated.append(fb)
            else:
                updated.append(fb)
    return updated


async def _update_batch_summaries(results, summaries, feedbacks_data):
    """Обновляет сводки отзывов из результатов LLM."""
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


async def _prepare_chunk_records(
    all_chunks,
    feedback_answers_map,
    position_counter,
) -> tuple[list[dict], list[dict]]:
    """Создаёт records для chunks_to_create и chunks_for_embedding."""
    chunks_to_create = []
    chunks_for_embedding: list[ChunkData] = []

    for feedback_id, chunk in all_chunks:
        chunk_text = chunk.text
        if feedback_id not in position_counter:
            position_counter[feedback_id] = 0
        current_position = position_counter[feedback_id]
        position_counter[feedback_id] += 1

        normalized = normalize_text(chunk_text)
        lemma = lemmatize_text(chunk_text)

        start_char = None
        end_char = None
        if feedback_id in feedback_answers_map:
            for ans_text in feedback_answers_map[feedback_id].values():
                if ans_text and chunk_text in ans_text:
                    start, end = find_substring_position(ans_text, chunk_text)
                    if start is not None:
                        start_char, end_char = start, end
                        break

        chunks_to_create.append(
            {
                "feedback_id": feedback_id,
                "text": chunk_text,
                "embedding": None,
                "sentiment": chunk.sentiment,
                "chunk_type": chunk.chunk_type,
                "position": current_position,
                "start_char": start_char,
                "end_char": end_char,
                "normalized_text": normalized,
                "lemma_text": lemma,
            }
        )

    return chunks_to_create, chunks_for_embedding


async def _create_chunk_topics(all_chunks, chunks_created, chunk_topic_repo, topic_repo) -> None:
    """Создаёт связи чанков с темами через справочник topics."""
    topics_to_create = []
    for idx, (_feedback_id, chunk) in enumerate(all_chunks):
        if idx >= len(chunks_created) or not chunk.topics:
            continue
        created_chunk = chunks_created[idx]
        await chunk_topic_repo.delete_by_chunk_id(created_chunk.id)
        for topic_text in chunk.topics:
            topic_normalized = lemmatize_text(topic_text) or topic_text.lower()
            topic = await topic_repo.get_or_create(topic_normalized, topic_text)
            topics_to_create.append({"chunk_id": created_chunk.id, "topic_id": topic.id})

    if topics_to_create:
        await chunk_topic_repo.create_batch(topics_to_create)


async def _emit_chunk_events(chunks_created) -> None:
    """Emit ChunkCreated события для всех созданных чанков."""
    from app.events import ChunkCreated, emit

    for chunk in chunks_created:
        await emit(
            ChunkCreated(
                chunk_id=chunk.id,
                text=chunk.text,
                feedback_id=chunk.feedback_id,
                chunk_type=chunk.chunk_type,
                timestamp=chunk.created_at,
                lemma_text=chunk.lemma_text,
            )
        )


async def _finalize_batch(
    batch_repo, batch_id, usage, reasoning_text, measured_duration_ms, session
):
    """Помечает батч как завершённый и фиксирует метрики."""
    reasoning_tokens = None
    if usage and hasattr(usage, "completion_tokens_details") and usage.completion_tokens_details:
        reasoning_tokens = getattr(usage.completion_tokens_details, "reasoning_tokens", None)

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
                duration_ms=measured_duration_ms,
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
            "batch_commit_failed", batch_id=batch_id, error=str(e), traceback=traceback.format_exc()
        )


async def _process_batch_stage1(
    results,
    valid_feedback_ids,
    feedbacks_data,
    feedback_answer_repo,
    chunking_service,
    chunk_repo,
    session,
    feedback_answers_map,
    position_counter,
    usage,
    reasoning_text,
    measured_duration_ms,
    batch_repo,
    batch_id,
) -> dict:
    """Обрабатывает результаты Stage 1: создаёт чанки, темы, эмитит события."""
    answers_basics = chunking_service.extract_answers_basics_from_results(results)
    summaries = chunking_service.extract_summaries_from_results(results)

    await _update_batch_summaries(results, summaries, feedbacks_data)
    for result in results:
        if result.feedback_id in answers_basics:
            for qtype, detail in answers_basics[result.feedback_id].items():
                s = detail.get("sentiment") if isinstance(detail, dict) else detail.sentiment
                d = detail.get("is_detailed") if isinstance(detail, dict) else detail.is_detailed
                await feedback_answer_repo.update_by_feedback_and_type(
                    result.feedback_id,
                    qtype,
                    headline=None,
                    sentiment=s,
                    is_detailed=d,
                    detailed_topics=None,
                )
        fb = feedbacks_data.get(result.feedback_id)
        if fb:
            fb.processing_stage = "stage1"

    all_chunks: list[tuple[int, ChunkResult]] = []
    for result in results:
        for chunk in chunking_service.extract_chunks_from_results([result]).get(
            result.feedback_id, []
        ):
            all_chunks.append((result.feedback_id, chunk))

    existing_feedback_ids: set[int] = set()
    for fb_id in valid_feedback_ids:
        existing = await chunk_repo.get_by_feedback_id(fb_id)
        if existing:
            existing_feedback_ids.add(fb_id)
    if existing_feedback_ids:
        logger.info(
            "batch_skip_existing_feedbacks",
            count=len(existing_feedback_ids),
            feedback_ids=list(existing_feedback_ids),
        )
        all_chunks = [(fid, c) for fid, c in all_chunks if fid not in existing_feedback_ids]
        valid_feedback_ids = [fid for fid in valid_feedback_ids if fid not in existing_feedback_ids]

    if not all_chunks:
        await _finalize_batch(
            batch_repo, batch_id, usage, reasoning_text, measured_duration_ms, session
        )
        return {
            "feedbacks_processed": len(valid_feedback_ids),
            "valid_ids": valid_feedback_ids,
            "chunks_created": 0,
        }

    chunks_to_create, _ = await _prepare_chunk_records(
        all_chunks, feedback_answers_map, position_counter
    )
    chunks_created = await chunk_repo.create_batch(chunks_to_create) if chunks_to_create else []

    chunk_topic_repo = ChunkTopicRepository(session)
    topic_repo = TopicRepository(session)
    await _create_chunk_topics(all_chunks, chunks_created, chunk_topic_repo, topic_repo)

    await session.commit()
    await _emit_chunk_events(chunks_created)
    await _finalize_batch(
        batch_repo, batch_id, usage, reasoning_text, measured_duration_ms, session
    )
    return {
        "feedbacks_processed": len(valid_feedback_ids),
        "valid_ids": valid_feedback_ids,
        "chunks_created": len(chunks_created),
    }


async def _process_batch_stage2(
    results,
    valid_feedback_ids,
    feedbacks_data,
    feedback_answer_repo,
    chunking_service,
    usage,
    reasoning_text,
    measured_duration_ms,
    batch_repo,
    batch_id,
    session,
) -> dict:
    """Обрабатывает результаты Stage 2: обновляет answers и summaries."""
    answers_details = chunking_service.extract_answers_details_from_results(results)
    summaries = chunking_service.extract_summaries_from_results(results)

    await _update_batch_summaries(results, summaries, feedbacks_data)
    for result in results:
        if result.feedback_id in answers_details:
            for qtype, detail in answers_details[result.feedback_id].items():
                h = detail.get("headline") if isinstance(detail, dict) else detail.headline
                s = detail.get("sentiment") if isinstance(detail, dict) else detail.sentiment
                d = detail.get("is_detailed") if isinstance(detail, dict) else detail.is_detailed
                dt = (
                    detail.get("detailed_topics")
                    if isinstance(detail, dict)
                    else detail.detailed_topics
                )
                await feedback_answer_repo.update_by_feedback_and_type(
                    result.feedback_id,
                    qtype,
                    headline=h or None,
                    sentiment=s,
                    is_detailed=d,
                    detailed_topics=dt or None,
                )
        fb = feedbacks_data.get(result.feedback_id)
        if fb:
            fb.processing_stage = "completed"
            fb.is_processed = True

    await session.commit()
    await _finalize_batch(
        batch_repo, batch_id, usage, reasoning_text, measured_duration_ms, session
    )
    return {
        "feedbacks_processed": len(valid_feedback_ids),
        "valid_ids": valid_feedback_ids,
        "chunks_created": 0,
    }


async def process_feedbacks_batch_async(feedback_ids: list[int], stage: str = "stage1") -> dict:
    """
    Обрабатывает несколько отзывов за один LLM вызов.

    Args:
        feedback_ids: Список ID отзывов для обработки.
        stage: Этап обработки (stage1 или stage2).

    Returns:
        dict: Результат с количеством созданных чанков.
    """
    async with worker_session() as session:
        chunking_service = ChunkingService()
        chunk_repo = ChunkRepository(session)

        (
            feedbacks_for_llm,
            valid_feedback_ids,
            feedbacks_data,
            feedback_answer_repo,
        ) = await _load_batch_feedbacks(feedback_ids, session)
        if not feedbacks_for_llm:
            return {"feedbacks_processed": 0, "chunks_created": 0}

        feedback_answers_map: dict[int, dict[str, str]] = {}
        for fb_id in valid_feedback_ids:
            answers = await feedback_answer_repo.get_by_feedback_id(fb_id)
            feedback_answers_map[fb_id] = {
                fa.question_type: fa.answer_text for fa in answers if fa.answer_text
            }

        batch_repo = FeedbackBatchRepository(session)
        batch = await batch_repo.create(
            feedback_ids=valid_feedback_ids, stage=stage, status="PROCESSING"
        )
        batch_id = batch.id
        position_counter: dict[int, int] = {}

        if stage == "stage2":
            feedbacks_for_llm = await _prepare_stage2_feedbacks(
                feedbacks_for_llm, feedback_answer_repo
            )

        start_time = time.time()
        batch_result = await chunking_service.analyze_feedbacks_batch(
            feedbacks_for_llm, stage=stage
        )

        if isinstance(batch_result, tuple) and len(batch_result) == 4:
            results, _failed_ids, usage, reasoning_text = batch_result
        else:
            results, _failed_ids, usage, reasoning_text = [], [], None, None

        measured_duration_ms = (time.time() - start_time) * 1000

        if stage == "stage1":
            return await _process_batch_stage1(
                results,
                valid_feedback_ids,
                feedbacks_data,
                feedback_answer_repo,
                chunking_service,
                chunk_repo,
                session,
                feedback_answers_map,
                position_counter,
                usage,
                reasoning_text,
                measured_duration_ms,
                batch_repo,
                batch_id,
            )

        return await _process_batch_stage2(
            results,
            valid_feedback_ids,
            feedbacks_data,
            feedback_answer_repo,
            chunking_service,
            usage,
            reasoning_text,
            measured_duration_ms,
            batch_repo,
            batch_id,
            session,
        )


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
                valid_ids = result.get("valid_ids", feedback_ids)
                process_feedbacks_batch.apply_async(
                    args=[valid_ids],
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
def _handle_stage_error(self, task_id, exc, traceback, stage: str = "unknown"):
    """
    Обрабатывает ошибки при выполнении этапов обработки.

    Логирует ошибку для дальнейшего анализа.

    Args:
        task_id: Celery task ID (строка).
        exc: Исключение.
        traceback: Traceback ошибки.
        stage: Название этапа (stage1 или stage2).
    """
    logger.error(
        "stage_processing_failed",
        stage=stage,
        task_id=task_id,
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


async def add_feedback_to_buffer_async(
    feedback_id: int,
    answers: dict[str, str],
) -> tuple[bool, list[int] | None]:
    """
    Добавляет отзыв в Redis-буфер для потоковой обработки.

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

    should_flush, flushed_ids = await accumulator.add_feedback(feedback_id, tokens)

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

    Запускается через Celery Beat каждые N секунд.
    Сканирует все буферы и отправляет те, которые превысили таймаут.

    Returns:
        dict: Статистика выполнения.
    """
    return asyncio.run(_flush_batch_buffers_async())


async def _flush_batch_buffers_async() -> dict:
    """Асинхронная реализация flush_batch_buffers."""
    from app.services.batch_accumulator import BatchAccumulator

    start_time = time.time()
    task_name = "flush_batch_buffers"

    try:
        accumulator = BatchAccumulator()
        timed_out_buffers = await accumulator.get_timed_out_buffers()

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
            await accumulator._redis.delete(key)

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


@celery_app.task(bind=True, max_retries=3)
def retry_missing_embeddings(self):
    """
    Периодическая задача для повторной генерации эмбеддингов у чанков без них.

    Запускается через Celery Beat каждые 60 минут.
    Находит чанки с embedding IS NULL и запускает для них генерацию.
    """
    start_time = time.time()
    task_name = "retry_missing_embeddings"

    async def _run() -> dict:
        async with worker_session() as session:
            chunk_repo = ChunkRepository(session)
            chunk_ids = await chunk_repo.get_chunk_ids_without_embeddings(limit=100)
            if chunk_ids:
                logger.info(
                    "retrying_missing_embeddings",
                    count=len(chunk_ids),
                    first_id=chunk_ids[0],
                )
                generate_embeddings_batch.delay(chunk_ids)  # type: ignore[attr-defined]
            return {"processed": len(chunk_ids)}

    try:
        result = asyncio.run(_run())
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
        logger.error("retry_missing_embeddings_failed", error=str(exc))
        self.retry(exc=exc, countdown=120 * (2**self.request.retries))
