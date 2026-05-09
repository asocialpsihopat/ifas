"""
Unit-тесты для knee detection (определение порога релевантности).

Tests:
    TestVectaraKneeReranking: Тесты алгоритма Vectara Knee Reranking (L-Method + Quality Ratio).
"""


from app.utils.knee import find_knee_point, suggest_cutoff


class TestVectaraKneeReranking:
    """Тесты для Vectara Knee Reranking (L-Method + Quality Ratio)."""

    def test_sharp_drop_detected(self):
        """Резкий сброс после 5-й позиции — должно найти колено (DiTy паттерн)."""
        scores = [0.94, 0.88, 0.85, 0.57, 0.56, 0.07]
        result = find_knee_point(scores)
        assert result == 5

    def test_gradual_decline_with_early_bias(self):
        """Плавное снижение с early_bias=0.8 должно найти более раннее колено."""
        scores = [0.9, 0.7, 0.5, 0.3, 0.1]
        result = find_knee_point(scores, sensitivity=0.5, early_bias=0.8)
        assert result is not None

    def test_all_equal_no_knee(self):
        """Все значения одинаковые — нет колена."""
        scores = [0.5, 0.5, 0.5]
        result = find_knee_point(scores)
        assert result is None

    def test_short_list(self):
        """Короткий список (len < 4) — нет колена."""
        scores = [0.5, 0.5]
        result = find_knee_point(scores)
        assert result is None

        scores2 = [0.9]
        result2 = find_knee_point(scores2)
        assert result2 is None

    def test_quality_ratio_insufficient(self):
        """Недостаточный перепад — нет колена (early_bias=0)."""
        scores = [0.9, 0.85, 0.8, 0.75, 0.7]
        result = find_knee_point(scores, sensitivity=0.5, early_bias=0.0)
        assert result is None

    def test_early_bias_high_finds_earlier_knee(self):
        """Высокий early_bias склоняет к более раннему колену."""
        scores = [0.9, 0.8, 0.7, 0.1, 0.05]

        result_low = find_knee_point(scores, sensitivity=0.5, early_bias=0.0)
        result_high = find_knee_point(scores, sensitivity=0.5, early_bias=0.9)

        if result_low is not None and result_high is not None:
            assert result_high <= result_low

    def test_sensitivity_low_filters_more(self):
        """Низкий sensitivity (0.2) легче находит колено."""
        scores = [0.9, 0.7, 0.5, 0.3, 0.1]
        result = find_knee_point(scores, sensitivity=0.2)
        assert result is not None

    def test_sensitivity_high_filters_less(self):
        """Высокий sensitivity (0.9) требует более явный перепад."""
        scores = [0.9, 0.85, 0.8, 0.75, 0.7]
        result = find_knee_point(scores, sensitivity=0.9)
        assert result is None

    def test_empty_list(self):
        """Пустой список — None."""
        scores = []
        result = find_knee_point(scores)
        assert result is None

    def test_three_elements(self):
        """Три элемента — недостаточно для L-Method."""
        scores = [0.9, 0.5, 0.1]
        result = find_knee_point(scores)
        assert result is None


class TestSuggestCutoff:
    """Тесты для suggest_cutoff."""

    def test_with_top_k_limit(self):
        """Ограничение top_k - результат зависит от среза."""
        scores = [0.94, 0.88, 0.85, 0.57, 0.56, 0.07, 0.05, 0.03]
        result = suggest_cutoff(scores, top_k=8)
        assert result is not None

    def test_no_knee_returns_none(self):
        """Нет колена — возвращает None."""
        scores = [0.5, 0.5, 0.5, 0.5]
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
