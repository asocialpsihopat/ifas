"""
Модуль BM25 индекса для полнотекстового поиска чанков.

Использует библиотеку bm25s для построения индекса на основе lemma_text чанков.
Позволяет выполнять гибридный поиск (векторный + BM25).

Classes:
    BM25Index: Класс для управления BM25 индексом.
"""

import asyncio
from typing import TYPE_CHECKING

import bm25s

from app.core.logging import get_logger

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
    AsyncSessionMaker = async_sessionmaker[AsyncSession]

logger = get_logger(__name__)


class BM25Index:
    """
    BM25 индекс для полнотекстового поиска чанков.

    Attributes:
        session_factory: Фабрика сессий для доступа к БД.
        chunk_ids: Список ID чанков (индекс соответствует корпусу).
        corpus: Токенизированные тексты чанков.
        index: Объект bm25s.BM25.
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
        self.index = bm25s.BM25(k1=1.5, b=0.75)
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
            self.index.index(self.corpus, show_progress=False)
        else:
            self.index = bm25s.BM25(k1=1.5, b=0.75)

        logger.info(
            "bm25_index_built",
            chunk_count=len(self.chunk_ids),
        )

    async def add_chunk(self, chunk_id: int, lemma_text: str) -> None:
        """
        Добавляет чанк в индекс с перестройкой.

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
            self.index.index(self.corpus, show_progress=False)

    def search(self, query_text: str, top_k: int = 500) -> list[tuple[int, float]]:
        """
        Выполняет BM25 поиск по корпусу чанков.

        Args:
            query_text: Текст запроса.
            top_k: Количество результатов.

        Returns:
            Список кортежей (chunk_id, score), отсортированный по убыванию скра.
        """
        if not self.corpus:
            return []

        query_tokens = query_text.split()
        results, scores = self.index.retrieve(
            [query_tokens],
            k=min(top_k, len(self.corpus)),
            show_progress=False,
        )

        indices = results[0]
        score_values = scores[0]
        return [(self.chunk_ids[idx], float(score_values[i])) for i, idx in enumerate(indices)]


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
