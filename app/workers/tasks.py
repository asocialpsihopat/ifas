"""
Celery задачи для асинхронной обработки данных.

Содержит фоновые задачи для:
- Обработки загруженных CSV файлов
- Разбиения отзывов на чанки
- Генерации эмбеддингов

Functions:
    get_csv_questions_mapping: Возвращает маппинг вопросов из CSV.
    get_current_year: Возвращает текущий год для фестиваля.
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

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.database import create_session_maker_for_worker
from app.db.repositories import ChunkRepository, RawFeedbackRepository
from app.services.chunking import ChunkingService, EmbeddingService
from app.workers.celery import celery_app
from app.api import metrics as app_metrics

logger = get_logger(__name__)


def get_csv_questions_mapping() -> dict:
    """
    Возвращает маппинг вопросов из CSV на типы обработки.

    Returns:
        dict: Словарь {вопрос: тип_обработки}.
    """
    return {
        "Что такое «Бессонница» для вас?": "philosophy",
        "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?": "praise",
        "Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?": "problems",
        "Есть ли у вас новые идеи для фестиваля на следующий год?": "ideas",
    }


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


@celery_app.task(bind=True, max_retries=3)
def process_csv_upload(self, file_content: str, year: int, delimiter: str = ","):
    """
    Обрабатывает загруженный CSV файл.

    Читает CSV, создает записи в БД и ставит задачи
    на обработку каждого отзыва в очередь.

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
    csv_config = app_settings.csv
    _batch_size = csv_config.get("batch_size", 20)  # для будущего использования

    # Читаем CSV
    reader = csv.DictReader(io.StringIO(file_content), delimiter=delimiter)
    rows = list(reader)
    feedback_ids: list[int] = []

    try:
        # Обрабатываем в асинхронном контексте
        async def _process():
            session_maker = create_session_maker_for_worker()
            async with session_maker() as session:
                feedback_repo = RawFeedbackRepository(session)

                for row in rows:
                    answers = dict(row)

                    # Извлекаем метаданные
                    age = answers.get("Сколько вам лет?")
                    job_field = answers.get("В какой сфере вы работаете?")
                    position = answers.get("Какая у вас позиция?")
                    first_time = answers.get("Это ваш первый раз на Бессоннице?")
                    timestamp_str = answers.get("Отметка времени")

                    # Парсим дату и время из CSV (формат: M/D/YYYY H:MM:SS)
                    feedback_datetime = None
                    if timestamp_str:
                        try:
                            dt = datetime.strptime(timestamp_str, "%m/%d/%Y %H:%M:%S")
                            feedback_datetime = dt.replace(tzinfo=ZoneInfo("Europe/Moscow"))
                        except ValueError:
                            logger.warning("failed_parse_timestamp", value=timestamp_str)

                    # Создаем запись в БД
                    feedback = await feedback_repo.create(
                        year=year,
                        age=age,
                        job_field=job_field,
                        position=position,
                        answers=answers,
                        feedback_datetime=feedback_datetime,
                    )
                    feedback_ids.append(feedback.id)

                    # Ставим задачу на обработку в очередь
                    process_feedback_chunking.delay(feedback.id)

                # Коммитим транзакцию после создания всех отзывов
                await session.commit()

        asyncio.run(_process())

        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return {"feedback_count": len(feedback_ids), "feedback_ids": feedback_ids}

    except Exception as e:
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

    app_settings = get_app_settings()
    processing_config = app_settings.processing
    _chunk_batch_size = processing_config.get("chunk_batch_size", 20)  # для будущего использования

    logger.info("processing_feedback", feedback_id=feedback_id)

    try:

        async def _process():
            session_maker = create_session_maker_for_worker()
            async with session_maker() as session:
                feedback_repo = RawFeedbackRepository(session)
                chunk_repo = ChunkRepository(session)

                # Получаем отзыв
                feedback = await feedback_repo.get_by_id(feedback_id)
                if not feedback:
                    logger.error("feedback_not_found", feedback_id=feedback_id)
                    return

                # Инициализируем сервисы
                chunking_service = ChunkingService()
                embedding_service = EmbeddingService()

                # Получаем маппинг вопросов
                questions_map = get_csv_questions_mapping()
                chunks_to_create = []

                # Обрабатываем каждый вопрос
                for question, question_type in questions_map.items():
                    answer = feedback.answers.get(question, "")

                    # Обрабатываем все вопросы через chunk_answer
                    chunks = await chunking_service.chunk_answer(answer, question, question_type)

                    if not chunks:
                        continue

                    # Генерируем эмбеддинги для чанков
                    chunk_texts = [chunk.text for chunk in chunks]
                    embeddings = await embedding_service.embed_texts(chunk_texts)

                    # Формируем данные для сохранения
                    for chunk, embedding in zip(chunks, embeddings, strict=True):
                        chunks_to_create.append(
                            {
                                "raw_feedback_id": feedback_id,
                                "text": chunk.text,
                                "embedding": embedding,
                                "sentiment": chunk.sentiment,
                                "topics": chunk.topics,
                                "chunk_type": chunk.chunk_type,
                                "chunk_metadata": {
                                    "age": feedback.age,
                                    "job_field": feedback.job_field,
                                    "position": feedback.position,
                                    "year": feedback.year,
                                    "first_time": answers.get("Это ваш первый раз на Бессоннице?"),
                                    "original_question": question,
                                },
                            }
                        )

                # Сохраняем чанки в БД
                if chunks_to_create:
                    await chunk_repo.create_batch(chunks_to_create)
                    await session.commit()

                logger.info(
                    "feedback_processed",
                    feedback_id=feedback_id,
                    chunks_created=len(chunks_to_create),
                )

                return {"chunks_created": len(chunks_to_create)}

        result = asyncio.run(_process())

        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception as e:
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

        async def _process():
            session_maker = create_session_maker_for_worker()
            async with session_maker() as session:
                chunk_repo = ChunkRepository(session)
                embedding_service = EmbeddingService()

                updated_count = 0

                for chunk_id in chunk_ids:
                    chunk = await chunk_repo.get_by_id(chunk_id)
                    if chunk and not chunk.embedding:
                        embedding = await embedding_service.embed_text(chunk.text)

                        chunk.embedding = embedding
                        await session.flush()
                        updated_count += 1

                await session.commit()

                logger.info("embeddings_generated", updated_count=updated_count)

                return {"updated_count": updated_count}

        result = asyncio.run(_process())

        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "success")
        app_metrics.observe_celery_task_duration(task_name, "success", duration)

        return result

    except Exception as e:
        duration = time.time() - start_time
        app_metrics.increment_celery_task(task_name, "fail")
        app_metrics.observe_celery_task_duration(task_name, "fail", duration)
        raise
