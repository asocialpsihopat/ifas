"""
Реализация реранкера на базе Qwen3-Reranker-0.6B.

Использует библиотеку sentence-transformers с CrossEncoder
для переранжирования результатов поиска.
"""

import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

from app.core.logging import get_logger
from app.services.reranker.base import BaseReranker

logger = get_logger(__name__)

_reranker_cache: "Qwen3Reranker | None" = None


def get_reranker(
    model_name: str = "Qwen/Qwen3-Reranker-0.6B",
    max_length: int = 512,
    device: str = "cpu",
    batch_size: int = 1,
    instruction: str | None = None,
) -> "Qwen3Reranker":
    """
    Получает кешированный экземпляр реранкера или создает новый.

    Использует singleton-паттерн для избежания повторной загрузки модели
    в рамках одного процесса.
    """
    global _reranker_cache  # noqa: PLW0603 - singleton pattern requires global

    if _reranker_cache is not None:
        logger.info("using_cached_reranker", model=model_name)
        return _reranker_cache

    logger.info(
        "loading_new_reranker",
        model=model_name,
        max_length=max_length,
        batch_size=batch_size,
        device=device,
    )
    _reranker_cache = Qwen3Reranker(
        model_name=model_name,
        max_length=max_length,
        device=device,
        batch_size=batch_size,
        instruction=instruction,
    )
    return _reranker_cache


class Qwen3Reranker(BaseReranker):
    """
    Реализация реранкера с использованием Qwen3-Reranker-0.6B.

    Использует CrossEncoder из sentence-transformers для
    оценки релевантности пар (запрос, документ).

    Attributes:
        model_name: Название модели на HuggingFace.
        max_length: Максимальная длина последовательности.
        device: Устройство для инференса (cpu, cuda, mps).
        batch_size: Размер батча для инференса.
    """

    def __init__(
        self,
        model_name: str = "Qwen/Qwen3-Reranker-0.6B",
        max_length: int = 512,
        device: str = "cpu",
        batch_size: int = 1,
        instruction: str | None = None,
    ) -> None:
        """
        Инициализирует реранкер.

        Args:
            model_name: Название модели на HuggingFace.
            max_length: Максимальная длина последовательности (уменьшено с 8192 для скорости).
            device: Устройство для инференса.
            batch_size: Размер батча (по умолчанию 1 для CPU).
            instruction: Инструкция для контекста (format: <Instruct>: ...\n<Query>: ...\n<Document>: ...).
        """
        from sentence_transformers import CrossEncoder

        self.model_name = model_name
        self.max_length = max_length
        self.device = device
        self.batch_size = batch_size
        self.instruction = instruction

        logger.info(
            "loading_reranker_model",
            model=model_name,
            device=device,
            max_length=max_length,
            batch_size=batch_size,
        )

        self.model = CrossEncoder(
            model_name_or_path=model_name,
            max_length=max_length,
            device=device,
        )

        logger.info("reranker_model_loaded", model=model_name)

    async def rerank(self, query: str, documents: list[str]) -> list[tuple[int, float]]:
        """
        Выполняет реранкинг документов.

        Выполняет predict в отдельном потоке, чтобы не блокировать event loop.

        Args:
            query: Поисковый запрос.
            documents: Список текстов документов.

        Returns:
            list[tuple[int, float]]: Список (индекс, скор), отсортированный по убыванию.
        """
        if not documents:
            return []

        if self.instruction and self.instruction.strip():
            pairs = [
                f"<Instruct>: {self.instruction}\n<Query>: {query}\n<Document>: {doc}"
                for doc in documents
            ]
        else:
            pairs = [[query, doc] for doc in documents]  # type: ignore[misc]

        scores = await asyncio.to_thread(self.model.predict, pairs)

        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

        return [(idx, float(scores[idx])) for idx in ranked_indices]
