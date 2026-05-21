"""
Модуль BM25 индекса для полнотекстового поиска чанков.

Использует библиотеку rank-bm25 для построения индекса на основе lemma_text чанков.
Позволяет выполнять гибридный поиск (векторный + BM25).

Classes:
    BM25Index: Класс для управления BM25 индексом.
"""

import asyncio
from typing import TYPE_CHECKING

from rank_bm25 import BM25Okapi

from app.core.logging import get_logger

if TYPE_CHECKING:
    from app.db.repositories.repositories import AsyncSessionMaker

logger = get_logger(__name__)


class BM25Index:
    """
    BM25 индекс для полнотекстового поиска чанков.

    Attributes:
        session_factory: Фабрика сессий для доступа к БД.
        chunk_ids: Список ID чанков (индекс соответствует корпусу).
        corpus: Токенизированные тексты чанков.
        index: Объект BM25Okapi.
    """

    def __init__(self, session_maker: "AsyncSessionMaker") -> None:
        """
        Инициализирует BM25 индекс.

        Args:
            session_maker: async_sessionmaker для создания сессий.
        """
        self.session_maker = session_maker
        self.chunk_ids: list[int] = []
        self.corpus: list[list[str]] = []
        self.index: BM25Okapi | None = None
        self._lock = asyncio.Lock()

    async def build_index(self) -> None:
        """
        Строит BM25 индекс из всех чанков с lemma_text.

        Загружает из БД все чанки, у которых lemma_text IS NOT NULL,
        токенизирует каждый текст (split по пробелам) и строит индекс.
        """
        from sqlalchemy import select

        from app.db.models import Chunk

        logger.info("building_bm25_index")

        session = self.session_maker()
        try:
            stmt = select(Chunk.id, Chunk.lemma_text).where(Chunk.lemma_text.isnot(None))
            result = await session.execute(stmt)
            rows = result.all()
        finally:
            await session.close()

        self.chunk_ids = [row[0] for row in rows if row[1]]
        self.corpus = [row[1].split() for row in rows if row[1]]

        if self.corpus:
            self.index = BM25Okapi(self.corpus)
        else:
            self.index = None

        logger.info(
            "bm25_index_built",
            chunk_count=len(self.chunk_ids),
        )

    async def add_chunk(self, chunk_id: int, lemma_text: str) -> None:
        """
        Добавляет чанк в индекс без перестройки всего индекса из БД.

        Добавляет в корпус и перестраивает BM25Okapi из памяти (O(n)).
        Потокобезопасна через asyncio.Lock.

        Args:
            chunk_id: ID чанка.
            lemma_text: Лемматизированный текст чанка.
        """
        async with self._lock:
            logger.debug("adding_chunk_to_bm25_index", chunk_id=chunk_id)

            tokens = lemma_text.split()
            self.corpus.append(tokens)
            self.chunk_ids.append(chunk_id)
            self.index = BM25Okapi(self.corpus)

    def search(self, query_text: str, top_k: int = 500) -> list[tuple[int, float]]:
        """
        Выполняет BM25 поиск по корпусу чанков.

        Args:
            query_text: Текст запроса.
            top_k: Количество результатов.

        Returns:
            Список кортежей (chunk_id, score), отсортированный по убыванию ск��ра.
        """
        if not self.index or not self.corpus:
            return []

        query_tokens = query_text.split()
        scores = self.index.get_scores(query_tokens)

        chunk_scores = list(zip(self.chunk_ids, scores, strict=True))
        chunk_scores.sort(key=lambda x: x[1], reverse=True)

        return chunk_scores[:top_k]


def _get_session_maker() -> "AsyncSessionMaker":
    """
    Ленивая загрузка session_maker.

    Returns:
        async_sessionmaker для создания сессий.
    """
    from app.db.database import get_session_maker

    return get_session_maker()


class _LazyBM25Index:
    """Lazy wrapper для BM25 индекса."""

    _instance: BM25Index | None = None

    async def build(self) -> BM25Index:
        """Build индекс если еще не создан."""
        if self._instance is None:
            session_maker = _get_session_maker()
            self._instance = BM25Index(session_maker)
            await self._instance.build_index()
        return self._instance

    def get(self) -> BM25Index | None:
        """Возвращает готовый индекс."""
        return self._instance


_bm25_lazy = _LazyBM25Index()


async def get_bm25_index() -> BM25Index:
    """Получает BM25 индекс (строит если нужно)."""
    return await _bm25_lazy.build()
