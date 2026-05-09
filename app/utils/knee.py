"""
Утилита для определения точки колена (knee point) в данных.

Использует DFDT (Discrete First Derivative Thresholding) для автоматического
определения порога релевантности в отсортированных результатах поиска.

Алгоритм DFDT:
    Antunes, M., Gomes, D., & Aguiar, R. (2018). Knee/Elbow estimation based on first derivative threshold.
    IEEE BigDataService. DOI: 10.1109/BigDataService.2018.00042

DFDT входит в стандартные библиотеки knee-detection наравне с Kneedle и L-Method.
"""

from collections.abc import Sequence


def find_knee_point(scores: Sequence[float], sensitivity: float = 1.0) -> int | None:
    """
    Находит точку колена с помощью DFDT (Discrete First Derivative Thresholding).

    Алгоритм:
    1. Нормализовать скоры в диапазон [0, 1].
    2. Вычислить дискретную первую производную (разницы между соседними точками).
    3. Найти точку с максимальной скоростью падения (минимальная производная).
    4. Проверить пороговое значение: если min_diff < -sensitivity * std(differences)
       и есть значимое падение, вернуть позицию.

    Args:
        scores: Список скоров, отсортированных по убыванию.
        sensitivity: Множитель для порога (по умолчанию 1.0).
            Меньшее значение = более чувствительный (находит больше колен).
            Большее значение = менее чувствительный (находит только явные перегибы).

    Returns:
        int | None: Индекс последнего значимого результата (точка колена).
        Например, если колено после пятого элемента, возвращает 5.
        None, если колено не обнаружено.

    Examples:
        >>> find_knee_point([0.94, 0.88, 0.85, 0.57, 0.56, 0.07])
        5
        >>> find_knee_point([0.9, 0.7, 0.5, 0.3, 0.1])
        None
    """
    if len(scores) < 3:
        return None

    min_score = min(scores)
    max_score = max(scores)

    if max_score == min_score:
        return None

    normalized = [(s - min_score) / (max_score - min_score) for s in scores]

    differences = [normalized[i + 1] - normalized[i] for i in range(len(normalized) - 1)]

    if not differences:
        return None

    mean_diff = sum(differences) / len(differences)
    variance = sum((d - mean_diff) ** 2 for d in differences) / len(differences)
    std_diff = variance**0.5

    if std_diff < 0.01:
        return None

    threshold = -sensitivity * std_diff

    min_diff = min(differences)

    if min_diff < threshold:
        knee_index = differences.index(min_diff) + 1

        if knee_index < len(scores):
            pre_knee_sum = sum(normalized[:knee_index])
            post_knee_sum = sum(normalized[knee_index:])
            pre_knee_avg = pre_knee_sum / knee_index if knee_index > 0 else 0
            post_knee_avg = post_knee_sum / (len(normalized) - knee_index) if knee_index < len(normalized) else 0

            if pre_knee_avg > post_knee_avg:
                return knee_index

    return None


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
        >>> suggest_cutoff([0.94, 0.88, 0.85, 0.57, 0.56, 0.07])
        5
    """
    limited_scores = scores[:top_k]
    knee = find_knee_point(limited_scores)

    if knee is None:
        return None

    return min(knee, len(scores))
