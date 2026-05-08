"""
Реализация реранкера на базе DiTy/cross-encoder-russian-msmarco.

Использует sentence-transformers CrossEncoder с российской моделью.
"""

import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

from app.core.logging import get_logger
from app.services.reranker.base import BaseReranker

logger = get_logger(__name__)

DEFAULT_MODEL = "DiTy/cross-encoder-russian-msmarco"


class DiTyReranker(BaseReranker):
    """
    Реализация реранкера с использованием DiTy Russian MS MARCO.

    Использует sentence-transformers CrossEncoder с российской моделью,
    обученной на русскоязычных данных MS MARCO.

    Attributes:
        model_name: Название модели на HuggingFace.
        max_length: Максимальная длина последовательности.
        device: Устройство для инференса (cpu, cuda).
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        max_length: int = 512,
        device: str = "cpu",
    ) -> None:
        """
        Инициализирует реранкер.

        Args:
            model_name: Название модели на HuggingFace.
            max_length: Максимальная длина последовательности.
            device: Устройство для инференса.
        """
        from sentence_transformers import CrossEncoder

        self.model_name = model_name
        self.max_length = max_length
        self.device = device
        self.timeout = 120.0

        logger.info("loading_reranker_model", model=model_name, backend="sentence-transformers")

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

        pairs = [[query, doc] for doc in documents]

        try:
            scores = await asyncio.wait_for(
                asyncio.to_thread(
                    self.model.predict,
                    pairs,
                    batch_size=32,
                    show_progress_bar=False,
                ),
                timeout=self.timeout,
            )
        except TimeoutError:
            logger.error("rerank_timeout", query=query, num_docs=len(documents))
            return []

        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

        return [(idx, float(scores[idx])) for idx in ranked_indices]
