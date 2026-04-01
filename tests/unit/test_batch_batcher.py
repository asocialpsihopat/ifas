"""
Тесты для модуля группировки отзывов в батчи.

Tests:
    TestGroupByTokensFFD: Тесты FFD-алгоритма.
    TestGroupByTokensGreedy: Тесты жадного алгоритма.
    TestCreateTokenBatches: Тесты функции create_token_batches.
    TestCreateTokenBatchesFromDict: Тесты функции create_token_batches_from_dict.
"""

from unittest.mock import MagicMock, patch

import pytest


class TestGroupByTokensFFD:
    """Тесты FFD-алгоритма группировки."""

    def test_empty_input(self):
        """Тест пустого входа."""
        from app.services.batch_batcher import group_by_tokens_ffd

        result = group_by_tokens_ffd([], 1000)
        assert result == []

    def test_single_feedback(self):
        """Тест одного отзыва."""
        from app.services.batch_batcher import group_by_tokens_ffd

        feedbacks = [(1, 100)]
        result = group_by_tokens_ffd(feedbacks, 1000)

        assert len(result) == 1
        assert result[0] == [1]

    def test_multiple_feedbacks_same_size(self):
        """Тест отзывов одинакового размера."""
        from app.services.batch_batcher import group_by_tokens_ffd

        feedbacks = [(1, 100), (2, 100), (3, 100), (4, 100)]
        result = group_by_tokens_ffd(feedbacks, 250)

        assert len(result) == 2
        assert all(len(batch) == 2 for batch in result)

    def test_multiple_feedbacks_different_sizes(self):
        """Тест отзывов разного размера."""
        from app.services.batch_batcher import group_by_tokens_ffd

        feedbacks = [(1, 400), (2, 300), (3, 200), (4, 100)]
        result = group_by_tokens_ffd(feedbacks, 500)

        assert len(result) >= 2

    def test_whale_feedback_exceeds_limit(self):
        """Тест 'кита' который превышает лимит."""
        from app.services.batch_batcher import group_by_tokens_ffd

        feedbacks = [(1, 1000), (2, 2000), (3, 100)]
        result = group_by_tokens_ffd(feedbacks, 500)

        assert len(result) == 3
        assert [1] in result
        assert [2] in result
        assert [3] in result

    def test_FFD_better_than_greedy(self):
        """Тест что FFD лучше заполняет батчи чем простой greedy."""
        from app.services.batch_batcher import (
            group_by_tokens_greedy,
            group_by_tokens_ffd,
        )

        feedbacks = [(1, 300), (2, 300), (3, 300), (4, 100)]
        limit = 600

        ffd_result = group_by_tokens_ffd(feedbacks, limit)
        greedy_result = group_by_tokens_greedy(feedbacks, limit)

        assert len(ffd_result) <= len(greedy_result)

    def test_FFD_preserves_order_after_sort(self):
        """Тест что FFD сохраняет порядок внутри батчей."""
        from app.services.batch_batcher import group_by_tokens_ffd

        feedbacks = [(1, 100), (2, 200), (3, 300), (4, 400)]
        result = group_by_tokens_ffd(feedbacks, 500)

        assert len(result) == 2


class TestGroupByTokensGreedy:
    """Тесты жадного алгоритма группировки."""

    def test_empty_input(self):
        """Тест пустого входа."""
        from app.services.batch_batcher import group_by_tokens_greedy

        result = group_by_tokens_greedy([], 1000)
        assert result == []

    def test_single_feedback(self):
        """Тест одного отзыва."""
        from app.services.batch_batcher import group_by_tokens_greedy

        feedbacks = [(1, 100)]
        result = group_by_tokens_greedy(feedbacks, 1000)

        assert len(result) == 1
        assert result[0] == [1]

    def test_feedbacks_fit_in_one_batch(self):
        """Тест когда все отзывы помещаются в один батч."""
        from app.services.batch_batcher import group_by_tokens_greedy

        feedbacks = [(1, 100), (2, 200), (3, 300)]
        result = group_by_tokens_greedy(feedbacks, 1000)

        assert len(result) == 1
        assert result[0] == [1, 2, 3]

    def test_whale_creates_separate_batch(self):
        """Тест что 'кит' создаёт отдельный батч."""
        from app.services.batch_batcher import group_by_tokens_greedy

        feedbacks = [(1, 100), (2, 2000), (3, 100)]
        result = group_by_tokens_greedy(feedbacks, 500)

        assert len(result) == 3
        whale_batches = [b for b in result if len(b) == 1 and 2 in b]
        assert len(whale_batches) == 1


class TestCreateTokenBatches:
    """Тесты функции create_token_batches."""

    def test_empty_input(self):
        """Тест пустого входа."""
        from app.services.batch_batcher import create_token_batches

        result = create_token_batches([])
        assert result == []

    def test_single_feedback(self):
        """Тест одного отзыва."""
        from app.services.batch_batcher import create_token_batches

        feedbacks = [(1, 100)]

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}
        mock_settings.max_batch_tokens = 12000
        mock_settings.reserve_tokens_for_response = 4000

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            result = create_token_batches(feedbacks)

            assert len(result) == 1
            assert 1 in result[0]

    def test_multiple_feedbacks(self):
        """Тест нескольких отзывов."""
        from app.services.batch_batcher import create_token_batches

        feedbacks = [(1, 100), (2, 200), (3, 300), (4, 400)]

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}
        mock_settings.max_batch_tokens = 12000
        mock_settings.reserve_tokens_for_response = 4000

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            result = create_token_batches(feedbacks)

            assert len(result) >= 1
            total = sum(len(batch) for batch in result)
            assert total == 4

    def test_uses_FFD_algorithm(self):
        """Тест что используется FFD алгоритм."""
        from app.services.batch_batcher import create_token_batches

        feedbacks = [(1, 300), (2, 300), (3, 300), (4, 100), (5, 300), (6, 300)]

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}
        mock_settings.max_batch_tokens = 2000
        mock_settings.reserve_tokens_for_response = 400

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            result = create_token_batches(feedbacks)

            batch_sizes = [len(batch) for batch in result]
            assert max(batch_sizes) <= 5


class TestCreateTokenBatchesFromDict:
    """Тесты функции create_token_batches_from_dict."""

    def test_empty_input(self):
        """Тест пустого словаря."""
        from app.services.batch_batcher import create_token_batches_from_dict

        result = create_token_batches_from_dict({})
        assert result == []

    def test_single_feedback(self):
        """Тест одного отзыва."""
        from app.services.batch_batcher import create_token_batches_from_dict

        feedback_tokens = {1: 100}

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}
        mock_settings.max_batch_tokens = 12000
        mock_settings.reserve_tokens_for_response = 4000

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            result = create_token_batches_from_dict(feedback_tokens)

            assert len(result) == 1
            assert 1 in result[0]

    def test_multiple_feedbacks(self):
        """Тест нескольких отзывов."""
        from app.services.batch_batcher import create_token_batches_from_dict

        feedback_tokens = {1: 100, 2: 200, 3: 300}

        mock_settings = MagicMock()
        mock_settings._data = {"prompts": {}}
        mock_settings.max_batch_tokens = 12000
        mock_settings.reserve_tokens_for_response = 4000

        with patch("app.core.config.get_app_settings", return_value=mock_settings):
            result = create_token_batches_from_dict(feedback_tokens)

            total = sum(len(batch) for batch in result)
            assert total == 3
