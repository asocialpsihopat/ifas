"""
Celery задачи для асинхронной обработки данных.

Содержит фоновые задачи для:
- Обработки загруженных CSV файлов
- Разбиения отзывов на чанки
- Генерации эмбеддингов

Functions:
    get_csv_questions_mapping: Возвращает маппинг вопросов из CSV.
    get_current_year: Возвращает текущий год для фестиваля.
    parse_csv_row: Парсит строку CSV в данные отзыва.
    process_csv_row_async: Обрабатывает одну строку CSV.
    process_feedback_async: Обрабатывает один отзыв для создания чанков.
    generate_embeddings_async: Генерирует эмбеддинги для чанков.
    process_csv_upload: Обрабатывает загруженный CSV файл.
    process_feedback_chunking: Обрабатывает один отзыв.
    generate_embeddings_batch: Генерирует эмбеддинги для чанков.
"""

import asyncio
import csv
import io
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from app.api import metrics as app_metrics
from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.database import create_session_maker_for_worker
from app.db.repositories import ChunkRepository, RawFeedbackRepository
from app.services.chunking import ChunkingService, EmbeddingService
from app.workers.celery import celery_app

logger = get_logger(__name__)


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


def parse_csv_row(row: dict) -> dict:
    """
    Парсит строку CSV в структурированные данные.

    Args:
        row: Строка из CSV словаря.

    Returns:
        dict: Словарь с данными для создания отзыва.
    """
    csv_answers = dict(row)

    timestamp_str = csv_answers.get("Отметка времени")
    interview_date = None
    if timestamp_str:
        try:
            dt = datetime.strptime(timestamp_str, "%m/%d/%Y %H:%M:%S")
            interview_date = dt.replace(tzinfo=ZoneInfo("Europe/Moscow"))
        except ValueError:
            logger.warning("failed_parse_timestamp", value=timestamp_str)

    # Нормализация ключей answers: вопрос → тип (singular)
    question_to_type = {
        "Что такое «Бессонница» для вас?": "vibe",
        "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?": "praise",
        "Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?": "problem",
        "Есть ли у вас понимание, как именно можно решить обозначенные вами проблемы или претворить в жизнь новую идею?": "solution",
        "Есть ли у вас новые идеи для фестиваля на следующий год?": "proposal",
    }

    answers = {}
    for key, value in csv_answers.items():
        if value:
            # Нормализуем ключ вопроса в тип
            normalized_key = question_to_type.get(key, key)
            answers[normalized_key] = value

    age = csv_answers.get("Сколько вам лет?")
    job_field = csv_answers.get("В какой сфере вы работаете?")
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

    return {
        "answers": answers,
        "age": age,
        "job_field": job_field,
        "position": position,
        "interview_date": interview_date,
        "first_time": first_time,
        "willing_to_help": willing_to_help,
    }


async def process_csv_row_async(
    session,
    row: dict,
    year: int,
) -> int | None:
    """
    Обрабатывает одну строку CSV - создает записи в БД.

    Args:
        session: Сессия БД.
        row: Строка из CSV.
        year: Год фестиваля.

    Returns:
        ID созданного отзыва или None в случае ошибки.
    """
    parsed = parse_csv_row(row)

    feedback_repo = RawFeedbackRepository(session)
    raw_feedback = await feedback_repo.create(
        year=year,
        answers=parsed["answers"],
    )

    from app.db.repositories import FeedbackRepository

    feedback_repo_normalized = FeedbackRepository(session)
    feedback = await feedback_repo_normalized.create(
        raw_feedback_id=raw_feedback.id,
        year=year,
        age=parsed["age"],
        job_field=parsed["job_field"],
        position=parsed["position"],
        interview_date=parsed["interview_date"],
        answers=parsed["answers"] if parsed["answers"] else None,
        first_time=parsed["first_time"],
        willing_to_help=parsed["willing_to_help"],
    )

    return feedback.id


async def process_feedback_async(feedback_id: int) -> dict:
    """
    Обрабатывает один отзыв - разбивает на чанки.

    Args:
        feedback_id: ID отзыва для обработки.

    Returns:
        dict: Результат с количеством созданных чанков.
    """
    from app.db.repositories import FeedbackRepository

    session_maker = create_session_maker_for_worker()
    async with session_maker() as session:
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)

        feedback = await feedback_repo.get_by_id(feedback_id)
        if not feedback:
            logger.error("feedback_not_found", feedback_id=feedback_id)
            return {"chunks_created": 0}

        chunking_service = ChunkingService()
        embedding_service = EmbeddingService()

        questions_map = get_csv_questions_mapping()
        type_to_question = {v: k for k, v in questions_map.items()}
        chunks_to_create = []

        for question_type, question_text in type_to_question.items():
            answers_dict = feedback.answers or {}
            answer = answers_dict.get(question_type, "")

            chunks = await chunking_service.chunk_answer(answer, question_text, question_type)

            if not chunks:
                continue

            # Если LLM отключён, chunking_service возвращает пустой список
            # и мы не создаём чанки без эмбеддингов
            chunks_for_embedding = [
                {"text": chunk.text, "chunk_type": chunk.chunk_type, "topics": chunk.topics}
                for chunk in chunks
            ]
            embeddings = await embedding_service.embed_texts(chunks_for_embedding)

            # Если эмбеддинги не сгенерированы (LLM отключён), пропускаем чанк
            if not embeddings:
                logger.debug(
                    "skipping_chunks_no_embedding",
                    feedback_id=feedback_id,
                    question_type=question_type,
                )
                continue

            for chunk, embedding in zip(chunks, embeddings, strict=True):
                chunks_to_create.append(
                    {
                        "feedback_id": feedback_id,
                        "text": chunk.text,
                        "embedding": embedding,
                        "sentiment": chunk.sentiment,
                        "topics": chunk.topics,
                        "chunk_type": chunk.chunk_type,
                    }
                )

        if chunks_to_create:
            await chunk_repo.create_batch(chunks_to_create)
            await session.commit()

        logger.info(
            "feedback_processed",
            feedback_id=feedback_id,
            chunks_created=len(chunks_to_create),
        )

        return {"chunks_created": len(chunks_to_create)}


async def generate_embeddings_async(chunk_ids: list[int]) -> dict:
    """
    Генерирует эмбеддинги для списка чанков.

    Args:
        chunk_ids: Список ID чанков для обработки.

    Returns:
        dict: Количество обновленных чанков.
    """
    session_maker = create_session_maker_for_worker()
    async with session_maker() as session:
        chunk_repo = ChunkRepository(session)
        embedding_service = EmbeddingService()

        updated_count = 0

        for chunk_id in chunk_ids:
            chunk = await chunk_repo.get_by_id(chunk_id)
            if chunk and chunk.embedding is None:
                embedding = await embedding_service.embed_text(chunk.text)

                chunk.embedding = embedding
                await session.flush()
                updated_count += 1

        await session.commit()

        logger.info("embeddings_generated", updated_count=updated_count)

        return {"updated_count": updated_count}


def _parse_csv_row(
    row: dict, question_to_type: dict
) -> tuple[dict, dict | None, dict | None, datetime | None, bool | None, bool | None]:
    """
    Парсит одну строку CSV в данные отзыва.

    Args:
        row: Строка из CSV словаря.
        question_to_type: Маппинг вопрос → тип.

    Returns:
        Кортеж (answers, metadata, optional(f1, f2, dt, f3, f4)):
            - answers: нормализованные ответы
            - metadata: {age, job_field, position}
            - first_time: bool | None
            - interview_date: datetime | None
            - willing_to_help: bool | None
    """
    csv_answers = dict(row)

    timestamp_str = csv_answers.get("Отметка времени")
    interview_date = None
    if timestamp_str:
        try:
            dt = datetime.strptime(timestamp_str, "%m/%d/%Y %H:%M:%S")
            interview_date = dt.replace(tzinfo=ZoneInfo("Europe/Moscow"))
        except ValueError:
            logger.warning("failed_parse_timestamp", value=timestamp_str)

    answers = {}
    for key, value in csv_answers.items():
        if value:
            normalized_key = question_to_type.get(key, key)
            answers[normalized_key] = value

    age = csv_answers.get("Сколько вам лет?")
    job_field = csv_answers.get("В какой сфере вы работаете?")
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
        {"age": age, "job_field": job_field, "position": position},
        first_time,
        interview_date,
        willing_to_help,
    )


async def _process_csv_rows(
    rows: list[dict], year: int, app_settings, pending_batch: list[int]
) -> list[int]:
    """
    Обрабатывает строки CSV и создаёт записи в БД.

    Args:
        rows: Список строк CSV.
        year: Год фестиваля.
        app_settings: Настройки приложения.
        pending_batch: Список для накопления ID отзывов в батч.

    Returns:
        Список ID созданных отзывов.
    """
    session_maker = create_session_maker_for_worker()
    async with session_maker() as session:
        feedback_repo = RawFeedbackRepository(session)
        questions_mapping = get_csv_questions_mapping()
        question_to_type = {v: k for k, v in questions_mapping.items()}
        feedback_ids: list[int] = []

        def flush_batch():
            if pending_batch:
                process_feedbacks_batch.delay(pending_batch.copy())
                pending_batch.clear()

        for row in rows:
            answers, metadata, first_time, interview_date, willing_to_help = _parse_csv_row(
                row, question_to_type
            )

            raw_feedback = await feedback_repo.create(
                year=year,
                answers=answers,
            )

            from app.db.repositories import FeedbackRepository

            feedback_repo_normalized = FeedbackRepository(session)
            feedback = await feedback_repo_normalized.create(
                raw_feedback_id=raw_feedback.id,
                year=year,
                age=metadata["age"],
                job_field=metadata["job_field"],
                position=metadata["position"],
                interview_date=interview_date,
                answers=answers if answers else None,
                first_time=first_time,
                willing_to_help=willing_to_help,
            )

            feedback_ids.append(feedback.id)
            pending_batch.append(feedback.id)

            chunk_batch_size = app_settings.chunk_batch_size
            if len(pending_batch) >= chunk_batch_size:
                flush_batch()

        flush_batch()
        await session.commit()
        return feedback_ids


@celery_app.task(bind=True, max_retries=3)
def process_csv_upload(self, file_content: str, year: int, delimiter: str = ","):
    """
    Обрабатывает загруженный CSV файл.

    Читает CSV, создает записи в БД и ставит задачи
    на обработку батчей отзывов в очередь.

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
    pending_batch: list[int] = []

    try:
        feedback_ids = asyncio.run(_process_csv_rows(rows, year, app_settings, pending_batch))

        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return {"feedback_count": len(feedback_ids), "feedback_ids": feedback_ids}

    except Exception:
        if pending_batch:
            process_feedbacks_batch.delay(pending_batch.copy())
        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        raise


@celery_app.task(bind=True, max_retries=3)
def process_feedback_chunking(self, feedback_id: int):
    """
    Обрабатывает один отзыв - разбивает на чанки и создает эмбеддинги.

    Для каждого вопроса из CSV вызывает LLM для разбиения
    ответа на смысловые чанки, затем генерирует эмбеддинги.

    Args:
        feedback_id: ID отзыва для обработки.

    Returns:
        dict: Результат с количеством созданных чанков.
    """
    start_time = time.time()
    task_name = "process_feedback_chunking"

    logger.info("processing_feedback", feedback_id=feedback_id)

    try:
        result = asyncio.run(process_feedback_async(feedback_id))

        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception:
        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        raise


async def process_feedbacks_batch_async(feedback_ids: list[int]) -> dict:
    """
    Обрабатывает несколько отзывов за один LLM вызов - разбивает на чанки.

    Args:
        feedback_ids: Список ID отзывов для обработки.

    Returns:
        dict: Результат с количеством обработанных отзывов и созданных чанков.
    """
    from app.db.repositories import FeedbackRepository

    session_maker = create_session_maker_for_worker()
    async with session_maker() as session:
        feedback_repo = FeedbackRepository(session)
        chunk_repo = ChunkRepository(session)

        feedbacks_data = []
        for feedback_id in feedback_ids:
            feedback = await feedback_repo.get_by_id(feedback_id)
            if not feedback:
                logger.warning("feedback_not_found_in_batch", feedback_id=feedback_id)
                continue

            questions_map = get_csv_questions_mapping()
            type_to_question = {v: k for k, v in questions_map.items()}

            for question_type, question_text in type_to_question.items():
                answers_dict = feedback.answers or {}
                answer = answers_dict.get(question_type, "")
                if answer and answer.strip():
                    feedbacks_data.append(
                        {
                            "feedback_id": feedback_id,
                            "question": question_text,
                            "question_type": question_type,
                            "answer": answer,
                        }
                    )

        if not feedbacks_data:
            logger.info("no_feedbacks_to_process_in_batch", feedback_count=len(feedback_ids))
            return {"feedbacks_processed": 0, "chunks_created": 0}

        chunking_service = ChunkingService()
        embedding_service = EmbeddingService()

        chunks = await chunking_service.chunk_answers_batch(feedbacks_data)

        if not chunks:
            logger.warning("no_chunks_generated_in_batch")
            return {"feedbacks_processed": len(feedbacks_data), "chunks_created": 0}

        chunks_for_embedding = [
            {"text": chunk.text, "chunk_type": chunk.chunk_type, "topics": chunk.topics}
            for chunk in chunks
        ]
        embeddings = await embedding_service.embed_texts(chunks_for_embedding)

        if not embeddings:
            logger.warning("no_embeddings_generated_in_batch")
            return {"feedbacks_processed": len(feedbacks_data), "chunks_created": 0}

        chunks_to_create = []
        for chunk, embedding in zip(chunks, embeddings, strict=True):
            chunks_to_create.append(
                {
                    "feedback_id": chunk.feedback_id,
                    "text": chunk.text,
                    "embedding": embedding,
                    "sentiment": chunk.sentiment,
                    "topics": chunk.topics,
                    "chunk_type": chunk.chunk_type,
                }
            )

        if chunks_to_create:
            await chunk_repo.create_batch(chunks_to_create)
            await session.commit()

        logger.info(
            "feedbacks_batch_processed",
            feedback_ids=feedback_ids,
            chunks_created=len(chunks_to_create),
        )

        return {"feedbacks_processed": len(feedbacks_data), "chunks_created": len(chunks_to_create)}


@celery_app.task(bind=True, max_retries=3)
def process_feedbacks_batch(self, feedback_ids: list[int]):
    """
    Обрабатывает несколько отзывов за один LLM вызов.

    Args:
        feedback_ids: Список ID отзывов для обработки.

    Returns:
        dict: Результат с количеством обработанных отзывов и созданных чанков.
    """
    start_time = time.time()
    task_name = "process_feedbacks_batch"

    logger.info("processing_feedbacks_batch", feedback_ids=feedback_ids)

    try:
        result = asyncio.run(process_feedbacks_batch_async(feedback_ids))

        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception:
        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        raise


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

    logger.info("generating_embeddings_batch", chunk_count=len(chunk_ids))

    try:
        result = asyncio.run(generate_embeddings_async(chunk_ids))

        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception:
        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        raise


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

    session_maker = create_session_maker_for_worker()
    embedding_service = EmbeddingService()

    async with session_maker() as session:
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
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception:
        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        raise
