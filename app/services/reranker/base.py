"""
Базовый класс для реранкеров.

Определяет интерфейс для всех реализаций реранкинга
по принципу паттерна «Стратегия».
"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


class BaseReranker(ABC):
    """
    Абстрактный класс для реранкинга результатов поиска.

    Определяет интерфейс, который должны реализовать
    все конкретные реранкеры.
    """

    timeout: float = 120.0

    @abstractmethod
    async def rerank(self, query: str, documents: list[str]) -> list[tuple[int, float]]:
        """
        Выполняет реранкинг списка документов относительно запроса.

        Args:
            query: Поисковый запрос.
            documents: Список текстов документов для ранжирования.

        Returns:
            list[tuple[int, float]]: Список кортежей (индекс_документа, скор_релевантности),
                отсортированный по убыванию скора.
        """
        pass
