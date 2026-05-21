"""
Сервисы для работы с эмбеддингами.

Содержит функции для форматирования текстов перед генерацией
эмбеддингов с использованием инструкционных префиксов.

Functions:
    format_chunk_for_embedding: Форматирует текст чанка с префиксом.
    format_question_for_embedding: Форматирует текст вопроса с префиксом.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_app_settings
from app.core.logging import get_logger
from app.db.repositories.chunk_topic_repository import ChunkTopicRepository


async def format_chunk_for_embedding(
    text: str,
    chunk_type: str,
    chunk_id: int,
    session: AsyncSession,
) -> str:
    """
    Форматирует текст чанка для генерации эмбеддинга.

    Добавляет инструкционный префикс для улучшения качества
    эмбеддингов при использовании Qwen3-Embedding-8B.
    Темы получает из таблицы chunk_topics через ChunkTopicRepository.

    Args:
        text: Исходный текст чанка.
        chunk_type: Тип чанка (praise/problem/solution/proposal/personal).
        chunk_id: ID чанка для получения тем.
        session: Сессия БД.

    Returns:
        str: Отформатированный текст с префиксом или исходный текст.
    """
    app_settings = get_app_settings()
    embedding_config = app_settings.embedding

    if not embedding_config.get("use_instruction_prefix", False):
        return text

    instructions = embedding_config.get("chunk_instructions", {})
    instruction = instructions.get(chunk_type, "")

    if not instruction:
        return text

    # Получаем темы из chunk_topics
    repo = ChunkTopicRepository(session)
    topics = await repo.get_by_chunk_id(chunk_id)

    if not topics:
        logger = get_logger(__name__)
        logger.warning("No topics found for chunk", chunk_id=chunk_id)
        return f"Instruct: {instruction}\nDocument: {text}"

    topics_str = ", ".join(topics[:3])
    topics_part = f" Topics: {topics_str}"
    return f"Instruct: {instruction}{topics_part}\nDocument: {text}"


def format_question_for_embedding(text: str) -> str:
    """
    Форматирует текст вопроса для генерации эмбеддинга.

    Добавляет инструкционный префикс для улучшения качества
    эмбеддингов при использовании Qwen3-Embedding-8B.

    Args:
        text: Текст вопроса.

    Returns:
        str: Отформатированный текст с префиксом или исходный текст.
    """
    app_settings = get_app_settings()
    embedding_config = app_settings.embedding

    if not embedding_config.get("use_instruction_prefix", False):
        return text

    instruction = embedding_config.get("question_instruction", "")

    if not instruction:
        return text

    return f"{instruction}\n{text}"


async def embed_query(query_text: str) -> list[float] | None:
    """
    Генерирует эмбеддинг для поискового запроса.

    Использует question_instruction из конфига для форматирования
    запроса перед векторизацией. Использует EmbeddingService.

    Args:
        query_text: Текст поискового запроса.

    Returns:
        list[float] | None: Вектор запроса или None если LLM отключён.
    """
    from app.services.chunking import EmbeddingService

    formatted = format_question_for_embedding(query_text)
    service = EmbeddingService()
    return await service.embed_text(formatted)
