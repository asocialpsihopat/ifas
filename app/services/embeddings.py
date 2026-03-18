"""
Сервисы для работы с эмбеддингами.

Содержит функции для форматирования текстов перед генерацией
эмбеддингов с использованием инструкционных префиксов.

Functions:
    format_chunk_for_embedding: Форматирует текст чанка с префиксом.
    format_question_for_embedding: Форматирует текст вопроса с префиксом.
"""

from app.core.config import get_app_settings


def format_chunk_for_embedding(
    text: str,
    chunk_type: str,
    topics: list[str],
) -> str:
    """
    Форматирует текст чанка для генерации эмбеддинга.

    Добавляет инструкционный префикс для улучшения качества
    эмбеддингов при использовании Qwen3-Embedding-8B.

    Args:
        text: Исходный текст чанка.
        chunk_type: Тип чанка (praise/problem/solution/proposal/vibe).
        topics: Список тем чанка.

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

    topics_str = ", ".join(topics[:3]) if topics else ""
    if topics_str:
        topics_part = f" Topics: {topics_str}"
    else:
        topics_part = ""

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
