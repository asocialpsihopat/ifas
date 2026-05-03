"""
Модуль BM25 индекса для полнотекстового поиска чанков.

Использует библиотеку rank-bm25 для построения индекса на основе lemma_text чанков.
Позволяет выполнять гибридный поиск (векторный + BM25).

Classes:
    BM25Index: Класс для управления BM25 индексом.
"""

from typing import TYPE_CHECKING

from rank_bm25 import BM25Okapi

from app.core.logging import get_logger

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.ext.asyncio import AsyncSession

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

    def __init__(self, session_factory: "Callable[[], AsyncSession]") -> None:
        """
        Инициализирует BM25 индекс.

        Args:
            session_factory: Фабрика, возвращающая AsyncSession.
        """
        self.session_factory = session_factory
        self.chunk_ids: list[int] = []
        self.corpus: list[list[str]] = []
        self.index: BM25Okapi | None = None

    async def build_index(self) -> None:
        """
        Строит BM25 индекс из всех чанков с lemma_text.

        Загружает из БД все чанки, у которых lemma_text IS NOT NULL,
        токенизирует каждый текст (split по пробелам) и строит индекс.
        """
        from sqlalchemy import select

        from app.db.models import Chunk

        logger.info("building_bm25_index")

        async with self.session_factory() as session:
            stmt = select(Chunk.id, Chunk.lemma_text).where(
                Chunk.lemma_text.isnot(None)
            )
            result = await session.execute(stmt)
            rows = result.all()

        self.chunk_ids = [row[0] for row in rows]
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
        Добавляет чанк в индекс и перестраивает индекс.

        Args:
            chunk_id: ID чанка.
            lemma_text: Лемматизированный текст чанка.
        """
        logger.debug("adding_chunk_to_bm25_index", chunk_id=chunk_id)

        await self.build_index()

    def search(
        self, query_text: str, top_k: int = 500
    ) -> list[tuple[int, float]]:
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

        chunk_scores = list(zip(self.chunk_ids, scores))
        chunk_scores.sort(key=lambda x: x[1], reverse=True)

        return chunk_scores[:top_k]


def _get_session_factory() -> "Callable[[], AsyncSession]":
    """Ленивая загрузка session_factory."""
    from app.db.database import get_session_maker
    return get_session_maker()


bm25_index = BM25Index(_get_session_factory)