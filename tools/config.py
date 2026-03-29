"""
Работа с конфигурацией в tools.

Все настройки берутся из config/settings.yaml через app.core.config.
НИКАКОГО хардкода допускается.

Functions:
    get_vector_dimension: Размерность вектора из конфигурации.
    get_question_mapping: Маппинг вопрос → тип ответа.
    get_type_to_question_mapping: Обратный маппинг тип → вопрос.
    get_embedding_batch_size: Размер батча для эмбеддингов.
    get_chunk_batch_size: Размер батча для чанкинга.
    get_rag_top_k: Количество результатов для RAG поиска.
    get_vector_index_type: Тип индекса для векторного поиска.
"""

from app.core.config import get_app_settings


def get_vector_dimension() -> int:
    """
    Возвращает размерность векторов из конфигурации.

    Returns:
        int: Размерность вектора (по умолчанию 1024).
    """
    return get_app_settings().vector.get("dimension", 1024)


def get_question_mapping() -> dict[str, str]:
    """
    Возвращает маппинг вопрос → тип ответа из конфигурации.

    Returns:
        dict[str, str]: Словарь {тип_ответа: текст_вопроса}.
    """
    return get_app_settings().csv.get("questions", {})


def get_type_to_question_mapping() -> dict[str, str]:
    """
    Возвращает обратный маппинг тип → вопрос.

    Returns:
        dict[str, str]: Словарь {тип_ответа: текст_вопроса}.
    """
    mapping = get_question_mapping()
    return {v: k for k, v in mapping.items()}


def get_question_to_type_mapping() -> dict[str, str]:
    """
    Возвращает маппинг текст_вопроса → тип_ответа.

    Returns:
        dict[str, str]: Словарь {текст_вопроса: тип_ответа}.
    """
    return get_question_mapping()


def get_embedding_batch_size() -> int:
    """
    Возвращает размер батча для генерации эмбеддингов.

    Returns:
        int: Размер батча (по умолчанию 32).
    """
    return get_app_settings().processing.get("embedding_batch_size", 32)


def get_chunk_batch_size() -> int:
    """
    Возвращает размер батча для чанкинга.

    Returns:
        int: Размер батча (по умолчанию 1).
    """
    return get_app_settings().processing.get("chunk_batch_size", 1)


def get_rag_top_k() -> int:
    """
    Возвращает количество результатов для RAG поиска.

    Returns:
        int: Количество результатов (по умолчанию 10).
    """
    return get_app_settings().rag.get("top_k", 10)


def get_vector_index_type() -> str:
    """
    Возвращает тип индекса для векторного поиска.

    Returns:
        str: Тип индекса (по умолчанию 'hnsw').
    """
    return get_app_settings().vector.get("index_type", "hnsw")


def get_vector_hnsw_settings() -> dict:
    """
    Возвращает настройки HNSW индекса.

    Returns:
        dict: Словарь с настройками m, ef_construction, ef_search.
    """
    return get_app_settings().vector.get("hnsw", {})


def get_chunking_instruction_prefix() -> bool:
    """
    Возвращает флаг использования инструкционного префикса для эмбеддингов.

    Returns:
        bool: True если нужно использовать префикс.
    """
    return get_app_settings().embedding.get("use_instruction_prefix", True)


def get_chunk_instructions() -> dict[str, str]:
    """
    Возвращает инструкции для чанков разных типов.

    Returns:
        dict[str, str]: Словарь {тип_чанка: инструкция}.
    """
    return get_app_settings().embedding.get("chunk_instructions", {})


def get_question_instruction() -> str:
    """
    Возвращает инструкцию для вопросов.

    Returns:
        str: Инструкция для вопросов.
    """
    return get_app_settings().embedding.get("question_instruction", "")
