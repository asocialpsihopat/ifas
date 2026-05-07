"""
Обработчики доменных событий.

Связывают события с Celery tasks для асинхронной обработки.

"""

from app.core.logging import get_logger
from app.events import ChunkCreated, QuestionCreated, get_event_emitter

logger = get_logger(__name__)


def setup_event_handlers() -> None:
    """
    Настраивает обработчики событий.

    Подписывает Celery tasks на события создания сущностей.
    Вызывается при старте приложения.
    """
    emitter = get_event_emitter()

    # Подписываем обработчики на события
    emitter.subscribe(ChunkCreated, handle_chunk_created)
    emitter.subscribe(QuestionCreated, handle_question_created)

    logger.info("event_handlers_registered")


def handle_chunk_created(event: ChunkCreated) -> None:
    """
    Обрабатывает событие создания чанка.

    Запускает Celery task для генерации embedding, если LLM включён.
    Обновляет BM25 индекс, если есть lemma_text.

    Args:
        event: Событие создания чанка.
    """
    from app.workers.tasks import generate_embeddings_batch

    logger.debug(
        "chunk_created_event_received",
        chunk_id=event.chunk_id,
        chunk_type=event.chunk_type,
    )

    # Celery task сама проверит LLM_ENABLED и пропустит генерацию если выключено
    try:
        logger.info(
            "queueing_embedding_generation",
            chunk_id=event.chunk_id,
            chunk_type=event.chunk_type,
        )
        generate_embeddings_batch.delay([event.chunk_id])
        logger.debug(
            "embedding_generation_queued",
            chunk_id=event.chunk_id,
        )
    except Exception as e:
        logger.warning(
            "embedding_generation_queue_failed",
            chunk_id=event.chunk_id,
            error=str(e),
        )

    # Обновляем BM25 индекс
    if event.lemma_text:
        try:
            import asyncio
            import threading

            from app.services.bm25_index import get_bm25_index

            def _update_index():
                try:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    bm25_index = loop.run_until_complete(get_bm25_index())
                    loop.run_until_complete(
                        bm25_index.add_chunk(event.chunk_id, event.lemma_text)
                    )
                    loop.close()
                except Exception as inner_e:
                    logger.warning(
                        "bm25_index_update_failed",
                        chunk_id=event.chunk_id,
                        error=str(inner_e),
                    )

            thread = threading.Thread(target=_update_index, daemon=True)
            thread.start()
            logger.debug(
                "bm25_index_update_scheduled",
                chunk_id=event.chunk_id,
            )
        except Exception as e:
            logger.warning(
                "bm25_index_update_failed",
                chunk_id=event.chunk_id,
                error=str(e),
            )


def handle_question_created(event: QuestionCreated) -> None:
    """
    Обрабатывает событие создания вопроса.

    Запускает Celery task для генерации embedding, если LLM включён.

    Args:
        event: Событие создания вопроса.
    """
    from app.workers.tasks import generate_question_embeddings_batch

    logger.debug(
        "question_created_event_received",
        question_id=event.question_id,
    )

    try:
        generate_question_embeddings_batch.delay([event.question_id])
        logger.debug(
            "question_embedding_generation_queued",
            question_id=event.question_id,
        )
    except Exception as e:
        logger.warning(
            "question_embedding_generation_queue_failed",
            question_id=event.question_id,
            error=str(e),
        )
