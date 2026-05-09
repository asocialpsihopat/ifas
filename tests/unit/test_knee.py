"""
Unit-тесты для knee detection (определение порога релевантности).

Tests:
    TestFindKneePointDFDT: Тесты алгоритма DFDT.
"""


from app.utils.knee import find_knee_point, suggest_cutoff


class TestFindKneePointDFDT:
    """Тесты для find_knee_point с алгоритмом DFDT."""

    def test_sharp_drop_detected(self):
        """Резкий сброс после 5-й позиции — должно найти колено."""
        scores = [0.94, 0.88, 0.85, 0.57, 0.56, 0.07]
        result = find_knee_point(scores)
        assert result == 5

    def test_gradual_decline_no_knee(self):
        """Плавное снижение без резкого перепада — нет колена."""
        scores = [0.9, 0.7, 0.5, 0.3, 0.1]
        result = find_knee_point(scores)
        assert result is None

    def test_all_equal_no_knee(self):
        """Все значения одинаковые — нет колена."""
        scores = [0.5, 0.5, 0.5]
        result = find_knee_point(scores)
        assert result is None

    def test_empty_list(self):
        """Пустой список — нет колена."""
        scores = []
        result = find_knee_point(scores)
        assert result is None

    def test_single_element(self):
        """Один элемент — недостаточно данных."""
        scores = [0.5]
        result = find_knee_point(scores)
        assert result is None

    def test_two_elements(self):
        """Два элемента — недостаточно для определения."""
        scores = [0.9, 0.1]
        result = find_knee_point(scores)
        assert result is None

    def test_mixed_scores_with_cliff(self):
        """Резкий обрыв после 2-й позиции."""
        scores = [0.99, 0.98, 0.97, 0.01]
        result = find_knee_point(scores)
        assert result == 3

    def test_sensitivity_low_detects_more(self):
        """Низкая чувствительность (0.5) находит больше колен."""
        scores = [0.9, 0.8, 0.7, 0.6, 0.1]
        result = find_knee_point(scores, sensitivity=0.5)
        assert result is not None

    def test_sensitivity_high_detects_less(self):
        """Высокая чувствительность (5.0) пропускает умеренные перепады."""
        scores = [0.9, 0.8, 0.7, 0.6, 0.1]
        result = find_knee_point(scores, sensitivity=5.0)
        assert result is None

    def test_plateau_at_start(self):
        """Плато в начале, затем резкий сброс."""
        scores = [0.95, 0.94, 0.93, 0.1, 0.05, 0.02]
        result = find_knee_point(scores)
        assert result is not None

    def test_plateau_at_end(self):
        """Плато в конце — значительное первое падение."""
        scores = [0.9, 0.5, 0.3, 0.2, 0.19, 0.18]
        result = find_knee_point(scores)
        assert result == 1

    def test_moderate_drop_detected_with_low_sensitivity(self):
        """Умеренное падение обнаруживается при low sensitivity."""
        scores = [0.9, 0.85, 0.8, 0.75, 0.5]
        result = find_knee_point(scores, sensitivity=0.5)
        assert result is not None


class TestSuggestCutoff:
    """Тесты для suggest_cutoff."""

    def test_with_top_k_limit(self):
        """Ограничение top_k — результат зависит от среза."""
        scores = [0.94, 0.88, 0.85, 0.57, 0.56, 0.07, 0.05, 0.03]
        result = suggest_cutoff(scores, top_k=5)
        assert result == 3

    def test_no_knee_returns_none(self):
        """Нет колена — возвращает None."""
        scores = [0.9, 0.7, 0.5, 0.3, 0.1]
        result = suggest_cutoff(scores, top_k=10)
        assert result is None

    def test_empty_scores(self):
        """Пустой список."""
        result = suggest_cutoff([], top_k=10)
        assert result is None

    def test_explicit_knee_with_limit(self):
        """Явное колено с ограничением top_k."""
        scores = [0.94, 0.88, 0.85, 0.57, 0.56, 0.07]
        result = suggest_cutoff(scores, top_k=30)
        assert result == 5
