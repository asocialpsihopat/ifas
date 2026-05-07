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


class Qwen3Reranker(BaseReranker):
    """
    Реализация реранкера с использованием Qwen3-Reranker-0.6B.

    Использует CrossEncoder из sentence-transformers для
    оценки релевантности пар (запрос, документ).

    Attributes:
        model_name: Название модели на HuggingFace.
        max_length: Максимальная длина последовательности.
        device: Устройство для инференса (cpu, cuda, mps).
    """

    def __init__(
        self,
        model_name: str = "Qwen/Qwen3-Reranker-0.6B",
        max_length: int = 8192,
        device: str = "cpu",
        instruction: str | None = None,  # НОВОЕ: инструкция для Qwen3
    ) -> None:
        """
        Инициализирует реранкер.

        Args:
            model_name: Название модели на HuggingFace.
            max_length: Максимальная длина последовательности.
            device: Устройство для инференса.
            instruction: Инструкция для контекста (format: <Instruct>: ...\n<Query>: ...\n<Document>: ...).
        """
        from sentence_transformers import CrossEncoder

        self.model_name = model_name
        self.max_length = max_length
        self.device = device
        self.instruction = instruction  # НОВОЕ

        logger.info("loading_reranker_model", model=model_name, device=device)

        self.model = CrossEncoder(
            model_name_or_path=model_name,
            max_length=max_length,
            device=device,
        )

        # Прогрев модели (опционально)
        self.model.predict([["test", "test"]])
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

        # Формируем пары в зависимости от наличия instruction
        if self.instruction and self.instruction.strip():
            # Формат с инструкцией: <Instruct>: ...\n<Query>: ...\n<Document>: ...
            pairs = [
                f"<Instruct>: {self.instruction}\n<Query>: {query}\n<Document>: {doc}"
                for doc in documents
            ]
        else:
            # Стандартный формат [query, document]
            pairs = [[query, doc] for doc in documents] # type: ignore[misc]

        # Выполняем predict в отдельном потоке
        scores = await asyncio.to_thread(self.model.predict, pairs)

        # Сортировка по убыванию скора
        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

        return [(idx, float(scores[idx])) for idx in ranked_indices]
