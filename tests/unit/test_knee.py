"""
Unit-тесты для knee detection (определение порога релевантности).

Tests:
    TestFindKneePoint: Тесты алгоритма Kneedle.
"""

import pytest

from app.utils.knee import find_knee_point, suggest_cutoff


class TestFindKneePoint:
    """Тесты для find_knee_point."""

    def test_explicit_knee(self):
        """Явное колено: резкий перепад между 0.8 и 0.1."""
        scores = [0.9, 0.8, 0.1, 0.05]
        result = find_knee_point(scores)
        assert result == 2

    def test_plateau(self):
        """Плавный спуск без явного колена."""
        scores = [0.9, 0.7, 0.5, 0.3]
        result = find_knee_point(scores)
        assert result is None

    def test_all_same(self):
        """Все значения одинаковые - нет перегиба."""
        scores = [0.5, 0.5, 0.5]
        result = find_knee_point(scores)
        assert result is None

    def test_empty_list(self):
        """Пустой список - нет колена."""
        scores = []
        result = find_knee_point(scores)
        assert result is None

    def test_single_element(self):
        """Один элемент - недостаточно данных."""
        scores = [0.5]
        result = find_knee_point(scores)
        assert result is None

    def test_two_elements(self):
        """Два элемента - недостаточно для определения."""
        scores = [0.9, 0.1]
        result = find_knee_point(scores)
        assert result is None

    def test_gradual_decline_no_knee(self):
        """Постепенное снижение без перегиба."""
        scores = [1.0, 0.9, 0.8, 0.7, 0.6]
        result = find_knee_point(scores)
        assert result is None

    def test_sharp_drop_in_middle(self):
        """Резкий сброс в середине."""
        scores = [0.95, 0.9, 0.85, 0.1, 0.05, 0.02]
        result = find_knee_point(scores)
        assert result == 2

    def test_sensitivity_high(self):
        """Высокая чувствительность (менее строгая) - находит колено."""
        scores = [0.9, 0.85, 0.8, 0.1]
        result = find_knee_point(scores, sensitivity=0.3)
        assert result is not None

    def test_sensitivity_low(self):
        """Низкая чувствительность (более строгая) - не находит."""
        scores = [0.9, 0.85, 0.8, 0.75]
        result = find_knee_point(scores, sensitivity=3.0)
        assert result is None


class TestSuggestCutoff:
    """Тесты для suggest_cutoff."""

    def test_with_top_k_limit(self):
        """Ограничение top_k."""
        scores = [0.9, 0.8, 0.1, 0.05, 0.01, 0.005]
        result = suggest_cutoff(scores, top_k=5)
        assert result == 2

    def test_no_knee_returns_none(self):
        """Нет колена - возвращает None."""
        scores = [0.9, 0.7, 0.5, 0.3]
        result = suggest_cutoff(scores, top_k=10)
        assert result is None

    def test_empty_scores(self):
        """Пустой список."""
        result = suggest_cutoff([], top_k=10)
        assert result is None

    def test_explicit_knee_with_limit(self):
        """Явное колено с ограничением top_k."""
        scores = [0.9, 0.8, 0.1, 0.05]
        result = suggest_cutoff(scores, top_k=30)
        assert result == 2