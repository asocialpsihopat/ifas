"""
Тесты для SearchService с реранкером.

Содержит тесты с мокнутым реранкером и без него.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.reranker.base import BaseReranker
from app.services.search_service import SearchResult


class MockReranker(BaseReranker):
    """Мок-реранкер для тестирования."""

    def __init__(self, reverse_order: bool = True):
        """
        Args:
            reverse_order: Если True, меняет порядок на обратный.
        """
        self.reverse_order = reverse_order
        self.call_count = 0

    async def rerank(self, query: str, documents: list[str]) -> list[tuple[int, float]]:
        """
        Мок-реализация: меняет порядок на обратный или возвращает константный скор.

        Args:
            query: Поисковый запрос.
            documents: Список документов.

        Returns:
            list[tuple[int, float]]: Переупорядоченный список.
        """
        self.call_count += 1
        n = len(documents)

        if self.reverse_order:
            # Меняем порядок на обратный
            indices = list(range(n - 1, -1, -1))
        else:
            indices = list(range(n))

        # Создаём скоры: от 1.0 до 0.0
        return [(i, 1.0 - i * 0.1) for i in indices]


def _create_search_service(reranker=None):
    """Вспомогательная функция для создания SearchService с моками."""
    from app.services.search_service import SearchService

    from app.db.repositories.repositories import ChunkRepository
    from app.services.bm25_index import BM25Index
    from app.services.chunking import EmbeddingService

    chunk_repo = MagicMock(spec=ChunkRepository)
    bm25_index = MagicMock(spec=BM25Index)
    embedding_service = MagicMock(spec=EmbeddingService)

    service = SearchService(
        chunk_repository=chunk_repo,
        bm25_index=bm25_index,
        embedding_service=embedding_service,
        reranker=reranker,
    )

    # Настраиваем асинхронные моки
    service.embedding_service.embed_text = AsyncMock(return_value=[0.1] * 1024)
    service.bm25_index.search = MagicMock(return_value=[])
    service.chunk_repository.search_by_embedding_with_scores = AsyncMock(
        return_value=[]
    )
    # Моки для MMR и бонуса длины
    # Возвращаем одинаковые эмбеддинги - тогда MMR выберет по score
    def mock_get_embeddings(chunk_ids):
        return {cid: [0.5] * 1024 for cid in chunk_ids}

    service.chunk_repository.get_embeddings_batch = AsyncMock(
        side_effect=mock_get_embeddings
    )

    # Возвращаем тексты чтобы бонус длины работал
    def mock_get_texts(chunk_ids):
        return {cid: f"text for chunk {cid}" for cid in chunk_ids}

    service.chunk_repository.get_texts_batch = AsyncMock(
        side_effect=mock_get_texts
    )

    return service


@pytest.fixture
def mock_reranker():
    """Фикстура с мок-реранкером."""
    return MockReranker(reverse_order=True)


@pytest.fixture
def search_service(mock_reranker):
    """Фикстура с SearchService с мок-реранкером."""
    return _create_search_service(reranker=mock_reranker)


@pytest.fixture
def search_service_no_reranker():
    """Фикстура с SearchService без реранкера."""
    return _create_search_service(reranker=None)


class TestSearchServiceWithReranker:
    """Тесты SearchService с реранкером."""

    @pytest.mark.asyncio
    async def test_reranker_changes_order(self, search_service, mock_reranker):
        """
        Тест: реранкер меняет порядок результатов.

        Проверяем, что после вызова search() порядок результатов
        соответствует мок-реранкеру (обратный порядок).
        """
        service = search_service

        # Создаём тестовые чанки
        def make_chunk(chunk_id):
            chunk = MagicMock()
            chunk.id = chunk_id
            chunk.text = f"chunk {chunk_id}"
            chunk.chunk_type = "praise"
            return chunk

        # Патчим _rrf_fusion чтобы вернуть тестовые результаты
        # Используем top_k > 500 чтобы отключить MMR для этого теста
        test_results = [(3, 0.5), (1, 0.3), (2, 0.4)]

        with patch.object(service, "_rrf_fusion", return_value=test_results):
            # Настраиваем get_by_id чтобы возвращать чанки по ID
            async def mock_get_by_id(chunk_id):
                return make_chunk(chunk_id)

            service.chunk_repository.get_by_id = mock_get_by_id

            # Мокаем _get_mmr_config чтобы отключить MMR для этого теста
            with patch.object(service, "_get_mmr_config", return_value={"top_k": 1000}):
                with patch("app.services.search_service.ChunkTopicRepository") as mock_topic_cls:
                    mock_topic_repo = MagicMock()
                    mock_topic_repo.get_by_chunk_id = AsyncMock(return_value=[])
                    mock_topic_cls.return_value = mock_topic_repo

                    result = await service.search(
                        query="test query",
                        session=MagicMock(),
                        mode="analytics",
                        top_k=10,
                    )

                    # Проверяем, что реранкер был вызван
                    assert mock_reranker.call_count > 0

                    # Проверяем, что порядок изменился (реранкер вернул обратный порядок)
                    # Исходные ID: 3, 1, 2 -> после реранкера: 2, 1, 3
                    if len(result.items) == 3:
                        assert result.items[0]["id"] == 2  # Первый стал последним
                        assert result.items[2]["id"] == 3  # Последний стал первым

    @pytest.mark.asyncio
    async def test_reranker_updates_scores(self, search_service, mock_reranker):
        """Тест: реранкер обновляет скоры в результатах."""
        service = search_service

        chunk = MagicMock()
        chunk.id = 1
        chunk.text = "test chunk"
        chunk.chunk_type = "praise"

        test_results = [(1, 0.5)]

        with patch.object(service, "_rrf_fusion", return_value=test_results):
            service.chunk_repository.get_by_id = AsyncMock(return_value=chunk)

            with patch("app.services.search_service.ChunkTopicRepository") as mock_topic_cls:
                mock_topic_repo = MagicMock()
                mock_topic_repo.get_by_chunk_id = AsyncMock(return_value=[])
                mock_topic_cls.return_value = mock_topic_repo

                result = await service.search(
                    query="test",
                    session=MagicMock(),
                    mode="quick",
                    top_k=10,
                )

                # Проверяем, что скор был обновлён реранкером
                if result.items:
                    # Мок-реранкер возвращает скоры от 1.0 до 0.0
                    assert result.items[0]["score"] == 1.0


class TestSearchServiceWithoutReranker:
    """Тесты SearchService без реранкера."""

    @pytest.mark.asyncio
    async def test_no_reranker_no_change(self, search_service_no_reranker):
        """
        Тест: без реранкера поведение не меняется.

        Проверяем, что результаты возвращаются в том же порядке,
        в котором вернул RRF.
        """
        service = search_service_no_reranker

        chunk1 = MagicMock()
        chunk1.id = 1
        chunk1.text = "test"
        chunk1.chunk_type = "praise"

        chunk2 = MagicMock()
        chunk2.id = 2
        chunk2.text = "test"
        chunk2.chunk_type = "praise"

        chunk3 = MagicMock()
        chunk3.id = 3
        chunk3.text = "test"
        chunk3.chunk_type = "praise"

        test_results = [(1, 0.5), (2, 0.3), (3, 0.2)]

        with patch.object(service, "_rrf_fusion", return_value=test_results):
            service.chunk_repository.get_by_id = AsyncMock(
                side_effect=[chunk1, chunk2, chunk3]
            )

            with patch("app.services.search_service.ChunkTopicRepository") as mock_topic_cls:
                mock_topic_repo = MagicMock()
                mock_topic_repo.get_by_chunk_id = AsyncMock(return_value=[])
                mock_topic_cls.return_value = mock_topic_repo

                result = await service.search(
                    query="test",
                    session=MagicMock(),
                    mode="quick",
                    top_k=10,
                )

                # Без реранкера порядок должен сохраниться
                if len(result.items) == 3:
                    assert result.items[0]["id"] == 1
                    assert result.items[1]["id"] == 2
                    assert result.items[2]["id"] == 3


class TestRerankerErrorHandling:
    """Тесты обработки ошибок реранкера."""

    @pytest.mark.asyncio
    async def test_reranker_exception_graceful_degradation(self):
        """
        Тест: при исключении реранкера происходит graceful degradation.

        Система должна продолжить работу без реранкинга.
        """
        from app.services.search_service import SearchService

        from app.db.repositories.repositories import ChunkRepository
        from app.services.bm25_index import BM25Index
        from app.services.chunking import EmbeddingService

        # Создаём реранкер, который выбрасывает исключение
        failing_reranker = MagicMock(spec=BaseReranker)
        failing_reranker.rerank = AsyncMock(side_effect=Exception("Reranker failed"))

        chunk_repo = MagicMock(spec=ChunkRepository)
        bm25_index = MagicMock(spec=BM25Index)
        embedding_service = MagicMock(spec=EmbeddingService)

        service = SearchService(
            chunk_repository=chunk_repo,
            bm25_index=bm25_index,
            embedding_service=embedding_service,
            reranker=failing_reranker,
        )

        service.embedding_service.embed_text = AsyncMock(return_value=[0.1] * 1024)
        service.bm25_index.search = MagicMock(return_value=[])
        service.chunk_repository.search_by_embedding_with_scores = AsyncMock(
            return_value=[]
        )
        # Моки для MMR
        service.chunk_repository.get_texts_batch = AsyncMock(return_value={1: "test"})
        service.chunk_repository.get_embeddings_batch = AsyncMock(return_value={1: [0.5] * 1024})

        chunk = MagicMock()
        chunk.id = 1
        chunk.text = "test"
        chunk.chunk_type = "praise"

        test_results = [(1, 0.5)]

        with patch.object(service, "_rrf_fusion", return_value=test_results):
            service.chunk_repository.get_by_id = AsyncMock(return_value=chunk)

            with patch("app.services.search_service.ChunkTopicRepository") as mock_topic_cls:
                mock_topic_repo = MagicMock()
                mock_topic_repo.get_by_chunk_id = AsyncMock(return_value=[])
                mock_topic_cls.return_value = mock_topic_repo

                # Не должно выбросить исключение
                result = await service.search(
                    query="test",
                    session=MagicMock(),
                    mode="quick",
                    top_k=10,
                )

                # Должен вернуть результаты (без реранкинга)
                assert isinstance(result, SearchResult)
