"""
Утилита для определения точки колена (knee point) в данных.

Использует Vectara Knee Reranking (L-Method + Quality Ratio) для автоматического
определения порога релевантности в отсортированных результатах поиска.

Алгоритм Vectara Knee Reranking:
    Vectara Documentation: https://docs.vectara.com/docs/api-reference/search-apis/knee-detection

L-Method использует глобальный регрессионный анализ для поиска точки раздела
между релевантными и нерелевантными результатами, что лучше защищает от
ложных срабатываний и адаптируется к разным распределениям скоров.
"""

from collections.abc import Sequence


def _linear_regression(x: list[float], y: list[float]) -> tuple[float, float]:
    """
    Линейная регрессия, возвращает (slope, intercept).

    Args:
        x: Список значений x.
        y: Список значений y.

    Returns:
        tuple[float, float]: (slope, intercept)
    """
    n = len(x)
    if n == 0:
        return 0.0, 0.0

    sum_x = sum(x)
    sum_y = sum(y)
    sum_xy = sum(xi * yi for xi, yi in zip(x, y, strict=True))
    sum_x2 = sum(xi * xi for xi in x)

    denominator = n * sum_x2 - sum_x * sum_x
    if abs(denominator) < 1e-10:
        return 0.0, sum_y / n if n > 0 else 0.0

    slope = (n * sum_xy - sum_x * sum_y) / denominator
    intercept = (sum_y - slope * sum_x) / n

    return slope, intercept


def find_knee_point(
    scores: Sequence[float],
    sensitivity: float = 0.5,
    early_bias: float = 0.3,
) -> int | None:
    """
    Находит точку колена с помощью Vectara Knee Reranking (L-Method + Quality Ratio).

    Алгоритм:
    1. Нормализовать скоры в [0, 1].
    2. Для каждой возможной точки раздела k (от 1 до len(scores)-2):
       a. Разделить скоры на левую (0..k) и правую (k+1..n) части.
       b. Аппроксимировать каждую часть линейной регрессией (best-fit line).
       c. Вычислить общую ошибку аппроксимации (RMSE левой и правой частей).
    3. Найти точку k с минимальной общей ошибкой (кандидат на колено).
    4. Вычислить Quality Ratio = (средний скор слева) / (средний скор справа + epsilon).
    5. Вычислить Decay Factor = (скор в точке k) / (скор в точке 0).
    6. Если Quality Ratio > (2.0 - sensitivity) И Decay Factor < (0.5 + 0.5 * early_bias):
       вернуть k (позиция колена).
    7. Иначе вернуть None.

    Args:
        scores: Список скоров, отсортированных по убыванию.
        sensitivity (0.0-1.0): Чувствительность. Выше = строже фильтр.
            quality_threshold = 2.0 - sensitivity
        early_bias (0.0-1.0): Штраф за позднее колено. Выше = склонность к раннему отсечению.
            decay_threshold = 0.5 + 0.5 * early_bias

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
    if len(scores) < 4:
        return None

    min_s = min(scores)
    max_s = max(scores)

    if max_s == min_s:
        return None

    normalized = [(s - min_s) / (max_s - min_s) for s in scores]
    n = len(normalized)

    best_k = 1
    best_error = float("inf")

    for k in range(1, n - 1):
        left = normalized[: k + 1]
        right = normalized[k + 1 :]

        left_x = list(range(len(left)))
        left_slope, left_intercept = _linear_regression(left_x, left)
        left_pred = [left_slope * x_val + left_intercept for x_val in left_x]
        left_error = sum(
            (l_val - p_val) ** 2 for l_val, p_val in zip(left, left_pred, strict=True)
        ) / len(left)

        right_x = list(range(len(right)))
        right_slope, right_intercept = _linear_regression(right_x, right)
        right_pred = [right_slope * x_val + right_intercept for x_val in right_x]
        right_error = sum(
            (r_val - p_val) ** 2 for r_val, p_val in zip(right, right_pred, strict=True)
        ) / len(right)

        total_error = left_error + right_error

        if total_error < best_error:
            best_error = total_error
            best_k = k

    pre_knee_avg = sum(normalized[: best_k + 1]) / (best_k + 1)
    post_knee_avg = sum(normalized[best_k + 1 :]) / (n - best_k - 1) if n - best_k - 1 > 0 else 0
    quality_ratio = pre_knee_avg / (post_knee_avg + 1e-10)

    decay_factor = normalized[best_k] / (normalized[0] + 1e-10)

    quality_threshold = 2.0 - sensitivity
    decay_threshold = 0.5 + 0.5 * early_bias

    if quality_ratio > quality_threshold and decay_factor < decay_threshold:
        return best_k + 1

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
