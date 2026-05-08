"""
Реализация реранкера на базе FlashRank.

Использует ONNX Runtime для максимальной скорости на CPU.
"""

import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

from app.core.logging import get_logger
from app.services.reranker.base import BaseReranker

logger = get_logger(__name__)

DEFAULT_MODEL = "ms-marco-MiniLM-L-12-v2"


class FlashRankReranker(BaseReranker):
    """
    Реализация реранкера с использованием FlashRank.

    Использует ONNX Runtime для сверхбыстрого инференса на CPU.
    Модель: ms-marco-MiniLM-L-12-v2 (лучший cross-encoder, ~34MB).

    Attributes:
        model_name: Название модели на HuggingFace.
        max_length: Максимальная длина последовательности.
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        max_length: int = 512,
    ) -> None:
        """
        Инициализирует реранкер.

        Args:
            model_name: Название модели (по умолчанию ms-marco-MiniLM-L-12-v2).
            max_length: Максимальная длина последовательности.
        """
        from flashrank import Ranker

        self.model_name = model_name
        self.max_length = max_length
        self.timeout = 300.0

        logger.info("loading_reranker_model", model=model_name, backend="FlashRank")

        self.ranker = Ranker(
            model_name=model_name,
            max_length=max_length,
        )

        logger.info("reranker_model_loaded", model=model_name, backend="FlashRank")

    async def rerank(self, query: str, documents: list[str]) -> list[tuple[int, float]]:
        """
        Выполняет реранкинг документов.

        Выполняет ONNX inference в отдельном потоке, чтобы не блокировать event loop.

        Args:
            query: Поисковый запрос.
            documents: Список текстов документов.

        Returns:
            list[tuple[int, float]]: Список (индекс, скор), отсортированный по убыванию.
        """
        if not documents:
            return []

        from flashrank import RerankRequest

        passages = [
            {"id": i, "text": doc}
            for i, doc in enumerate(documents)
        ]
        rerank_request = RerankRequest(query=query, passages=passages)

        try:
            results = await asyncio.wait_for(
                asyncio.to_thread(
                    self.ranker.rerank,
                    rerank_request,
                ),
                timeout=self.timeout,
            )
        except TimeoutError:
            logger.error("rerank_timeout", query=query, num_docs=len(documents))
            return []

        ranked = [(item["id"], item["score"]) for item in results]
        return ranked
