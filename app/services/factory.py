"""
Фабрики для создания сервисов с внедрением зависимостей.

Используется в Celery workers и API handlers для создания
сервисов с правильными зависимостями.
"""

from app.llm.base import LLMProvider
from app.llm.deepseek import get_llm_provider
from app.services.chunking import ChunkingService
from app.services.embeddings import EmbeddingService
from app.services.prompt_builder import PromptBuilder
from app.services.rag import RagService


def create_chunking_service(
    provider: LLMProvider | None = None,
    prompt_builder: PromptBuilder | None = None,
) -> ChunkingService:
    """
    Создаёт ChunkingService с внедрёнными зависимостями.

    Args:
        provider: LLM провайдер (по умолчанию создаётся через get_llm_provider).
        prompt_builder: Конструктор промптов (по умолчанию создаётся новый).

    Returns:
        ChunkingService: Готовый к использованию сервис.
    """
    return ChunkingService(
        provider=provider or get_llm_provider(),
        prompt_builder=prompt_builder or PromptBuilder(),
    )


def create_embedding_service(
    provider: LLMProvider | None = None,
) -> EmbeddingService:
    """
    Создаёт EmbeddingService с внедрёнными зависимостями.

    Args:
        provider: LLM провайдер (по умолчанию создаётся через get_llm_provider).

    Returns:
        EmbeddingService: Готовый к использованию сервис.
    """
    return EmbeddingService(provider=provider or get_llm_provider())


def create_rag_service(
    provider: LLMProvider | None = None,
    session_maker=None,
) -> RagService:
    """
    Создаёт RagService с внедрёнными зависимостями.

    Args:
        provider: LLM провайдер (по умолчанию создаётся через get_llm_provider).
        session_maker: Фабрика сессий БД (по умолчанию создаётся через get_session_maker).

    Returns:
        RagService: Готовый к использованию сервис.
    """
    return RagService(
        provider=provider or get_llm_provider(),
        session_maker=session_maker,
    )
