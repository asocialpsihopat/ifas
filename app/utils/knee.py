"""
Утилита для определения точки колена (knee point) в данных.

Использует алгоритм Kneedle (Satopaa et al., 2011) для автоматического
определения порога релевантности в отсортированных результатах поиска.
"""

from collections.abc import Sequence


def find_knee_point(scores: Sequence[float], sensitivity: float = 1.0) -> int | None:
    """
    Находит точку колена в отсортированных по убыванию значениях.

    Алгоритм Kneedle (упрощённая версия):
    1. Нормализует значения в диапазон [0, 1].
    2. Строит точки (x=i/n, y=normalized_score[i]).
    3. Вычисляет разницу между линией от первой до последней точки
       и фактическим значением в каждой точке.
    4. Точка с максимальной разницей — колено.

    Args:
        scores: Список скоров, отсортированный по убыванию.
        sensitivity: Чувствительность ( multiplier для порога разницы).
            Большее значение = менее чувствительный (находит только явные колени).
            Меньшее значение = более чувствительный (находит плавные перегибы).
            Рекомендуемое значение: 0.5 - 2.0.

    Returns:
        int | None: Индекс точки колена (не включительно).
        Например, если колено после второго элемента, возвращает 2.
        None, если колено не обнаружено (все значения примерно одинаковы).

    Examples:
        >>> find_knee_point([0.9, 0.8, 0.1, 0.05])
        2
        >>> find_knee_point([0.9, 0.7, 0.5, 0.3])
        None
        >>> find_knee_point([0.5, 0.5, 0.5])
        None
    """
    if not scores or len(scores) < 3:
        return None

    n = len(scores)

    min_score = min(scores)
    max_score = max(scores)

    if max_score == min_score:
        return None

    normalized = [(s - min_score) / (max_score - min_score) for s in scores]

    y_first = normalized[0]
    y_last = normalized[-1]

    diffs = []
    for i in range(n):
        expected = y_first + (y_last - y_first) * (i / (n - 1)) if n > 1 else y_first
        diff = normalized[i] - expected
        diffs.append(diff)

    max_diff = max(diffs) if diffs else 0.0
    threshold = 0.05 * sensitivity

    knee_idx = None
    for i, diff in enumerate(diffs):
        if diff > threshold:
            knee_idx = i + 1
            break

    if max_diff < threshold:
        return None

    return knee_idx


def suggest_cutoff(scores: Sequence[float], top_k: int = 30) -> int | None:
    """
    Предлагает оптимальный порог отсечения для Top-K результатов.

    Комбинирует knee detection с ограничением top_k.

    Args:
        scores: Список скоров, отсортированный по убыванию.
        top_k: Максимальное количество результатов для рассмотрения.

    Returns:
        int | None: Рекомендуемый индекс отсечения (не включительно).
        None, если нет явного колена.

    Examples:
        >>> suggest_cutoff([0.9, 0.8, 0.1, 0.05, 0.01])
        3
    """
    limited_scores = scores[:top_k]
    knee = find_knee_point(limited_scores)

    if knee is None:
        return None

    return min(knee, len(scores))
