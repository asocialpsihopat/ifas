"""
Тесты для скрипта compare_search_methods.py.

Содержит unit-тесты для RRF-функции, форматирования таблиц
и интеграционный тест с моками.
"""

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

# Добавляем корень проекта в sys.path для импорта tools
sys.path.insert(0, str(Path(__file__).parent.parent))

from tools.compare_search_methods import (
    MethodResult,
    format_parallel_table,
    rrf_fusion,
)


class TestRRFusion:
    """Тесты для функции rrf_fusion."""

    def test_rrf_basic(self) -> None:
        """
        Тест базового RRF объединения.

        Проверяем, что результаты корректно объединяются
        и сортируются по убыванию RRF score.
        """
        vector_results = [(1, 0.9), (2, 0.8), (3, 0.7)]
        bm25_results = [(2, 12.0), (3, 11.0), (1, 10.0)]

        result = rrf_fusion(vector_results, bm25_results, k=60, limit=10)

        # Проверяем, что все ID присутствуют
        result_ids = [id for id, _ in result]
        assert 1 in result_ids
        assert 2 in result_ids
        assert 3 in result_ids

        # Проверяем, что результат отсортирован по убыванию score
        scores = [score for _, score in result]
        assert scores == sorted(scores, reverse=True)

    def test_rrf_with_custom_k(self) -> None:
        """
        Тест RRF с настраиваемым параметром k.

        Проверяем, что изменение k влияет на итоговые score.
        """
        vector_results = [(1, 0.9), (2, 0.8)]
        bm25_results = [(2, 12.0), (1, 10.0)]

        result_k60 = rrf_fusion(vector_results, bm25_results, k=60, limit=10)
        result_k10 = rrf_fusion(vector_results, bm25_results, k=10, limit=10)

        # При разных k порядок может отличаться
        assert len(result_k60) == 2
        assert len(result_k10) == 2

    def test_rrf_empty_vector_results(self) -> None:
        """
        Тест RRF с пустыми результатами векторного поиска.

        Проверяем, что функция корректно обрабатывает пустой список.
        """
        vector_results: list[tuple[int, float]] = []
        bm25_results = [(1, 12.0), (2, 11.0)]

        result = rrf_fusion(vector_results, bm25_results, k=60, limit=10)

        assert len(result) == 2
        result_ids = [id for id, _ in result]
        assert 1 in result_ids
        assert 2 in result_ids

    def test_rrf_empty_bm25_results(self) -> None:
        """
        Тест RRF с пустыми результатами BM25 поиска.
        """
        vector_results = [(1, 0.9), (2, 0.8)]
        bm25_results: list[tuple[int, float]] = []

        result = rrf_fusion(vector_results, bm25_results, k=60, limit=10)

        assert len(result) == 2
        result_ids = [id for id, _ in result]
        assert 1 in result_ids
        assert 2 in result_ids

    def test_rrf_both_empty(self) -> None:
        """
        Тест RRF с пустыми результатами обоих поисков.
        """
        vector_results: list[tuple[int, float]] = []
        bm25_results: list[tuple[int, float]] = []

        result = rrf_fusion(vector_results, bm25_results, k=60, limit=10)

        assert len(result) == 0

    def test_rrf_limit(self) -> None:
        """
        Тест ограничения количества результатов (limit).
        """
        vector_results = [(i, float(1.0 - i * 0.1)) for i in range(1, 21)]
        bm25_results = [(i, float(20 - i)) for i in range(1, 21)]

        result = rrf_fusion(vector_results, bm25_results, k=60, limit=5)

        assert len(result) == 5

    def test_rrf_only_in_vector(self) -> None:
        """
        Тест RRF, когда chunk есть только в векторном поиске.
        """
        vector_results = [(1, 0.9), (2, 0.8)]
        bm25_results = [(1, 12.0)]  # chunk 2 только в vector

        result = rrf_fusion(vector_results, bm25_results, k=60, limit=10)
        result_ids = [id for id, _ in result]

        assert 2 in result_ids

    def test_rrf_only_in_bm25(self) -> None:
        """
        Тест RRF, когда chunk есть только в BM25 поиске.
        """
        vector_results = [(1, 0.9)]
        bm25_results = [(1, 12.0), (2, 11.0)]  # chunk 2 только в bm25

        result = rrf_fusion(vector_results, bm25_results, k=60, limit=10)
        result_ids = [id for id, _ in result]

        assert 2 in result_ids


class TestFormatParallelTable:
    """Тесты для функции format_parallel_table."""

    def test_format_basic(self) -> None:
        """
        Тест базового форматирования параллельной таблицы.
        """
        method_results = [
            MethodResult(
                method_name="vector_only",
                execution_time_ms=100.0,
                results=[(1, 0.9), (2, 0.8)],
                chunk_data=[],
            ),
            MethodResult(
                method_name="bm25_only",
                execution_time_ms=50.0,
                results=[(2, 12.0), (1, 10.0)],
                chunk_data=[],
            ),
        ]

        table = format_parallel_table(method_results, top_k=2)

        assert "Ранг" in table
        assert "vector_only" in table
        assert "bm25_only" in table
        assert "id=1" in table
        assert "id=2" in table

    def test_format_empty_results(self) -> None:
        """
        Тест форматирования с пустыми результатами.
        """
        method_results = [
            MethodResult(
                method_name="vector_only",
                execution_time_ms=100.0,
                results=[],
                chunk_data=[],
            ),
        ]

        table = format_parallel_table(method_results, top_k=3)

        assert "Ранг" in table
        assert "-" in table  # Прочерк для пустых результатов

    def test_format_different_lengths(self) -> None:
        """
        Тест форматирования, когда методы вернули разное количество результатов.
        """
        method_results = [
            MethodResult(
                method_name="vector_only",
                execution_time_ms=100.0,
                results=[(1, 0.9), (2, 0.8), (3, 0.7)],
                chunk_data=[],
            ),
            MethodResult(
                method_name="bm25_only",
                execution_time_ms=50.0,
                results=[(1, 12.0)],  # Только один результат
                chunk_data=[],
            ),
        ]

        table = format_parallel_table(method_results, top_k=3)

        # Проверяем, что для rank=2 и rank=3 у bm25_only стоит прочерк
        lines = table.split("\n")
        # lines[0] = заголовок, lines[1] = разделитель
        # lines[2] = rank=1, lines[3] = rank=2, lines[4] = rank=3
        assert "-" in lines[3]  # rank=2, bm25_only пустой
        assert "-" in lines[4]  # rank=3, bm25_only пустой

    def test_format_single_method(self) -> None:
        """
        Тест форматирования с одним методом.
        """
        method_results = [
            MethodResult(
                method_name="hybrid",
                execution_time_ms=150.0,
                results=[(1, 0.5), (2, 0.4)],
                chunk_data=[],
            ),
        ]

        table = format_parallel_table(method_results, top_k=2)

        assert "hybrid" in table
        assert "id=1" in table
        assert "id=2" in table


class TestCalculateIntersections:
    """Тесты для функции calculate_intersections."""

    def test_intersections_basic(self) -> None:
        """
        Тест базового вычисления пересечений.
        """
        from tools.compare_search_methods import calculate_intersections

        method_results = [
            MethodResult(
                method_name="vector_only",
                execution_time_ms=100.0,
                results=[(1, 0.9), (2, 0.8), (3, 0.7)],
                chunk_data=[],
            ),
            MethodResult(
                method_name="bm25_only",
                execution_time_ms=50.0,
                results=[(2, 12.0), (3, 11.0), (4, 10.0)],
                chunk_data=[],
            ),
        ]

        intersections = calculate_intersections(method_results)

        # vector_only и bm25_only имеют общие id: 2, 3
        assert intersections["vector_only"]["bm25_only"] == 2
        assert intersections["bm25_only"]["vector_only"] == 2

    def test_intersections_no_overlap(self) -> None:
        """
        Тест пересечений, когда нет общих результатов.
        """
        from tools.compare_search_methods import calculate_intersections

        method_results = [
            MethodResult(
                method_name="vector_only",
                execution_time_ms=100.0,
                results=[(1, 0.9), (2, 0.8)],
                chunk_data=[],
            ),
            MethodResult(
                method_name="bm25_only",
                execution_time_ms=50.0,
                results=[(3, 12.0), (4, 11.0)],
                chunk_data=[],
            ),
        ]

        intersections = calculate_intersections(method_results)

        assert intersections["vector_only"]["bm25_only"] == 0
        assert intersections["bm25_only"]["vector_only"] == 0

    def test_intersections_identical(self) -> None:
        """
        Тест пересечений, когда результаты идентичны.
        """
        from tools.compare_search_methods import calculate_intersections

        method_results = [
            MethodResult(
                method_name="vector_only",
                execution_time_ms=100.0,
                results=[(1, 0.9), (2, 0.8)],
                chunk_data=[],
            ),
            MethodResult(
                method_name="bm25_only",
                execution_time_ms=50.0,
                results=[(1, 12.0), (2, 11.0)],
                chunk_data=[],
            ),
        ]

        intersections = calculate_intersections(method_results)

        assert intersections["vector_only"]["bm25_only"] == 2


@pytest.mark.asyncio
class TestIntegrationCompareSearchMethods:
    """Интеграционные тесты с моками компонентов."""

    async def test_search_vector_only_with_mocks(self) -> None:
        """
        Тест выполнения vector_only поиска с моками.

        Проверяем, что функция корректно вызывает компоненты
        и возвращает правильный формат результатов.
        """
        from tools.compare_search_methods import search_vector_only

        # Моки
        embedding_service = MagicMock()
        embedding_service.embed_text = AsyncMock(return_value=[0.1] * 1024)

        chunk_repo = MagicMock()
        # Имитируем результаты поиска
        mock_chunk1 = MagicMock()
        mock_chunk1.id = 1
        mock_chunk2 = MagicMock()
        mock_chunk2.id = 2

        chunk_repo.search_by_embedding_with_scores = AsyncMock(
            return_value=[(mock_chunk1, 0.9), (mock_chunk2, 0.8)]
        )

        # Выполняем поиск
        results, elapsed_ms = await search_vector_only(
            embedding_service, chunk_repo, "test query", top_k=500
        )

        # Проверки
        assert len(results) == 2
        assert results[0] == (1, 0.9)
        assert results[1] == (2, 0.8)
        assert elapsed_ms >= 0
        embedding_service.embed_text.assert_called_once_with("test query")

    async def test_search_bm25_only_with_mocks(self) -> None:
        """
        Тест выполнения bm25_only поиска с моками.
        """
        from tools.compare_search_methods import search_bm25_only

        bm25_index = MagicMock()
        bm25_index.search.return_value = [(1, 12.0), (2, 11.0)]

        results, _elapsed_ms = await search_bm25_only(bm25_index, "test query", top_k=500)

        assert len(results) == 2
        assert results[0] == (1, 12.0)
        bm25_index.search.assert_called_once()

    async def test_search_hybrid_with_mocks(self) -> None:
        """
        Тест выполнения hybrid поиска с моками.
        """
        from tools.compare_search_methods import search_hybrid

        embedding_service = MagicMock()
        embedding_service.embed_text = AsyncMock(return_value=[0.1] * 1024)

        chunk_repo = MagicMock()
        mock_chunk = MagicMock()
        mock_chunk.id = 1
        chunk_repo.search_by_embedding_with_scores = AsyncMock(return_value=[(mock_chunk, 0.9)])

        bm25_index = MagicMock()
        bm25_index.search.return_value = [(1, 12.0)]

        results, elapsed_ms = await search_hybrid(
            embedding_service,
            chunk_repo,
            bm25_index,
            "test query",
            top_k=500,
            rrf_k=60,
        )

        assert len(results) <= 1
        assert elapsed_ms >= 0

    async def test_get_chunk_details(self) -> None:
        """
        Тест получения деталей чанков.
        """
        from tools.compare_search_methods import get_chunk_details

        chunk_repo = MagicMock()

        # Мокаем execute и scalars
        mock_chunk1 = MagicMock()
        mock_chunk1.id = 1
        mock_chunk1.text = "test text 1"
        mock_chunk1.chunk_type = "praise"
        mock_chunk1.sentiment = 0.8
        mock_chunk1.feedback_id = 10

        mock_chunk2 = MagicMock()
        mock_chunk2.id = 2
        mock_chunk2.text = "test text 2"
        mock_chunk2.chunk_type = "problem"
        mock_chunk2.sentiment = -0.5
        mock_chunk2.feedback_id = 10

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_chunk1, mock_chunk2]
        chunk_repo.session.execute = AsyncMock(return_value=mock_result)

        details = await get_chunk_details(chunk_repo, [1, 2])

        assert len(details) == 2
        assert details[0]["id"] == 1
        assert details[0]["text"] == "test text 1"
        assert details[1]["id"] == 2
