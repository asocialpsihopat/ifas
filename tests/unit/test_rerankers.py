"""
Тесты для FlashRankReranker и DiTyReranker.
"""

import asyncio
from unittest.mock import MagicMock, patch

import pytest

from app.services.reranker.dity_reranker import DEFAULT_MODEL as DITY_MODEL
from app.services.reranker.dity_reranker import DiTyReranker
from app.services.reranker.flashrank_reranker import DEFAULT_MODEL, FlashRankReranker


class TestFlashRankReranker:
    """Тесты для FlashRankReranker."""

    def test_default_model_name(self):
        """Тест: используется модель по умолчанию."""
        with patch("app.services.reranker.flashrank_reranker.Ranker") as mock_ranker:
            mock_ranker.return_value = MagicMock()
            reranker = FlashRankReranker()
            assert reranker.model_name == DEFAULT_MODEL
            assert reranker.max_length == 512
            mock_ranker.assert_called_once_with(
                model_name=DEFAULT_MODEL,
                max_length=512,
            )

    def test_custom_model_name(self):
        """Тест: можно указать свою модель."""
        with patch("app.services.reranker.flashrank_reranker.Ranker") as mock_ranker:
            mock_ranker.return_value = MagicMock()
            reranker = FlashRankReranker(model_name="custom-model", max_length=256)
            assert reranker.model_name == "custom-model"
            assert reranker.max_length == 256

    @pytest.mark.asyncio
    async def test_rerank_returns_list(self):
        """Тест: rerank возвращает список кортежей (index, score)."""
        with patch("app.services.reranker.flashrank_reranker.Ranker") as mock_ranker_class:
            mock_ranker = MagicMock()
            mock_ranker.rank.return_value = [
                {"idx": 2, "score": 0.9},
                {"idx": 0, "score": 0.7},
                {"idx": 1, "score": 0.5},
            ]
            mock_ranker_class.return_value = mock_ranker

            reranker = FlashRankReranker()
            result = await reranker.rerank("query", ["doc0", "doc1", "doc2"])

            assert isinstance(result, list)
            assert len(result) == 3
            assert result[0] == (2, 0.9)
            assert result[1] == (0, 0.7)
            assert result[2] == (1, 0.5)

    @pytest.mark.asyncio
    async def test_rerank_empty_documents(self):
        """Тест: rerank с пустым списком возвращает пустой список."""
        with patch("app.services.reranker.flashrank_reranker.Ranker"):
            reranker = FlashRankReranker()
            result = await reranker.rerank("query", [])
            assert result == []

    @pytest.mark.asyncio
    async def test_rerank_timeout(self):
        """Тест: таймаут 30 секунд работает."""
        with patch("app.services.reranker.flashrank_reranker.Ranker") as mock_ranker_class:
            mock_ranker = MagicMock()

            async def slow_rank(*args, **kwargs):
                await asyncio.sleep(35)
                return [{"idx": 0, "score": 1.0}]

            mock_ranker.rank.side_effect = slow_rank
            mock_ranker_class.return_value = mock_ranker

            reranker = FlashRankReranker()
            result = await reranker.rerank("query", ["doc0"])

            assert result == []


class TestDiTyReranker:
    """Тесты для DiTyReranker."""

    def test_default_model_name(self):
        """Тест: используется модель DiTy по умолчанию."""
        with patch("app.services.reranker.dity_reranker.CrossEncoder") as mock_ce:
            mock_ce.return_value = MagicMock()
            reranker = DiTyReranker()
            assert reranker.model_name == DITY_MODEL
            assert reranker.max_length == 512
            assert reranker.device == "cpu"

    def test_custom_parameters(self):
        """Тест: можно указать свои параметры."""
        with patch("app.services.reranker.dity_reranker.CrossEncoder") as mock_ce:
            mock_ce.return_value = MagicMock()
            reranker = DiTyReranker(
                model_name="custom",
                max_length=1024,
                device="cuda",
            )
            assert reranker.model_name == "custom"
            assert reranker.max_length == 1024
            assert reranker.device == "cuda"

    @pytest.mark.asyncio
    async def test_rerank_returns_sorted_scores(self):
        """Тест: rerank возвращает отсортированные по убыванию скоры."""
        with patch("app.services.reranker.dity_reranker.CrossEncoder") as mock_ce:
            mock_model = MagicMock()
            mock_model.predict.return_value = [0.3, 0.9, 0.5]
            mock_ce.return_value = mock_model

            reranker = DiTyReranker()
            result = await reranker.rerank("query", ["doc0", "doc1", "doc2"])

            assert isinstance(result, list)
            assert len(result) == 3
            assert result[0][0] == 1
            assert result[0][1] == 0.9
            assert result[1][0] == 2
            assert result[2][0] == 0

    @pytest.mark.asyncio
    async def test_rerank_empty_documents(self):
        """Тест: rerank с пустым списком возвращает пустой список."""
        with patch("app.services.reranker.dity_reranker.CrossEncoder"):
            reranker = DiTyReranker()
            result = await reranker.rerank("query", [])
            assert result == []

    @pytest.mark.asyncio
    async def test_rerank_timeout(self):
        """Тест: таймаут 30 секунд работает."""
        with patch("app.services.reranker.dity_reranker.CrossEncoder") as mock_ce:
            mock_model = MagicMock()

            async def slow_predict(*args, **kwargs):
                await asyncio.sleep(35)
                return [1.0]

            mock_model.predict.side_effect = slow_predict
            mock_ce.return_value = mock_model

            reranker = DiTyReranker()
            result = await reranker.rerank("query", ["doc0"])

            assert result == []
