"""
Тесты для worker-задач и функций генерации эмбеддингов.

Содержит тесты для:
- Retry-логики в generate_embeddings_async
- Корректной обработки отсутствующих чанков
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.workers.tasks import generate_embeddings_async


class TestGenerateEmbeddingsRetryLogic:
    """Тесты для retry-логики в generate_embeddings_async."""

    @pytest.mark.asyncio
    async def test_chunk_found_first_attempt(self):
        """
        Тест: чанк находится с первой попытки.

        Проверяем, что при успешном нахождении чанка с первой попытки
        retry-логика не срабатывает (нет повторной попытки).
        """
        mock_session = AsyncMock()
        mock_chunk_repo = MagicMock()
        mock_embedding_service = MagicMock()

        # Мок чанка с пустым embedding
        mock_chunk = MagicMock()
        mock_chunk.id = 1
        mock_chunk.embedding = None
        mock_chunk.text = "test text"

        mock_chunk_repo.get_by_id = AsyncMock(return_value=mock_chunk)
        mock_embedding_service.embed_text = AsyncMock(return_value=[0.1] * 1024)
        mock_session.commit = AsyncMock()

        with (
            patch("app.workers.tasks.ChunkRepository", return_value=mock_chunk_repo),
            patch("app.workers.tasks.EmbeddingService", return_value=mock_embedding_service),
            patch("app.workers.tasks.worker_session") as mock_worker_session,
        ):
            mock_worker_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_worker_session.return_value.__aexit__ = AsyncMock()

            result = await generate_embeddings_async([1])

            # Проверяем, что get_by_id вызвался только 1 раз (без retry)
            assert mock_chunk_repo.get_by_id.call_count == 1
            assert result["updated_count"] == 1
            assert result["failed_count"] == 0

    @pytest.mark.asyncio
    async def test_chunk_not_found_retry(self):
        """
        Тест: чанк не найден с первой попытки, но найден после retry.

        Проверяем, что при отсутствии чанка срабатывает retry-логика
        (вторая попытка после задержки).
        """
        mock_session = AsyncMock()
        mock_chunk_repo = MagicMock()
        mock_embedding_service = MagicMock()

        # Мок чанка, который находится только со второй попытки
        mock_chunk = MagicMock()
        mock_chunk.id = 1
        mock_chunk.embedding = None
        mock_chunk.text = "test text"

        # Первый вызов возвращает None, второй - чанк
        mock_chunk_repo.get_by_id = AsyncMock(side_effect=[None, mock_chunk])
        mock_embedding_service.embed_text = AsyncMock(return_value=[0.1] * 1024)
        mock_session.commit = AsyncMock()

        with (
            patch("app.workers.tasks.ChunkRepository", return_value=mock_chunk_repo),
            patch("app.workers.tasks.EmbeddingService", return_value=mock_embedding_service),
            patch("app.workers.tasks.worker_session") as mock_worker_session,
            patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep,
        ):
            mock_worker_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_worker_session.return_value.__aexit__ = AsyncMock()

            result = await generate_embeddings_async([1])

            # Проверяем, что было 2 попытки (первая + retry)
            assert mock_chunk_repo.get_by_id.call_count == 2
            # Проверяем, что sleep был вызван (задержка перед retry)
            mock_sleep.assert_called_once_with(2)
            assert result["updated_count"] == 1

    @pytest.mark.asyncio
    async def test_chunk_not_found_after_retry(self):
        """
        Тест: чанк не найден даже после retry.

        Проверяем, что при отсутствии чанка после retry
        чанк помечается как failed.
        """
        mock_session = AsyncMock()
        mock_chunk_repo = MagicMock()
        mock_embedding_service = MagicMock()

        # Оба вызова возвращают None
        mock_chunk_repo.get_by_id = AsyncMock(return_value=None)
        mock_session.commit = AsyncMock()

        with (
            patch("app.workers.tasks.ChunkRepository", return_value=mock_chunk_repo),
            patch("app.workers.tasks.EmbeddingService", return_value=mock_embedding_service),
            patch("app.workers.tasks.worker_session") as mock_worker_session,
            patch("asyncio.sleep", new_callable=AsyncMock) as _mock_sleep,
        ):
            mock_worker_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_worker_session.return_value.__aexit__ = AsyncMock()

            result = await generate_embeddings_async([1])

            # Проверяем, что было 2 попытки
            assert mock_chunk_repo.get_by_id.call_count == 2
            # Проверяем, что failed_count = 1 (чанк не найден)
            assert result["failed_count"] == 1
            assert result["updated_count"] == 0

    @pytest.mark.asyncio
    async def test_chunk_already_has_embedding(self):
        """
        Тест: чанк уже имеет эмбеддинг.

        Проверяем, что чанки с уже существующими эмбеддингами
        не обрабатываются повторно.
        """
        mock_session = AsyncMock()
        mock_chunk_repo = MagicMock()
        mock_embedding_service = MagicMock()

        # Чанк с уже заполненным embedding
        mock_chunk = MagicMock()
        mock_chunk.id = 1
        mock_chunk.embedding = [0.1] * 1024  # Уже есть эмбеддинг
        mock_chunk.text = "test text"

        mock_chunk_repo.get_by_id = AsyncMock(return_value=mock_chunk)
        mock_session.commit = AsyncMock()

        with (
            patch("app.workers.tasks.ChunkRepository", return_value=mock_chunk_repo),
            patch("app.workers.tasks.EmbeddingService", return_value=mock_embedding_service),
            patch("app.workers.tasks.worker_session") as mock_worker_session,
        ):
            mock_worker_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_worker_session.return_value.__aexit__ = AsyncMock()

            result = await generate_embeddings_async([1])

            # Проверяем, что эмбеддинг НЕ генерировался (сервис не вызывался)
            mock_embedding_service.embed_text.assert_not_called()
            assert result["updated_count"] == 0


class TestGenerateEmbeddingsBatch:
    """Тесты для функции generate_embeddings_batch (Celery task)."""

    def test_batch_task_is_callable(self):
        """Тест: проверяем, что таска является вызываемой."""
        from app.workers.tasks import generate_embeddings_batch

        # Проверяем, что функция определена и является вызываемой
        assert callable(generate_embeddings_batch)
        assert hasattr(generate_embeddings_batch, "delay")
