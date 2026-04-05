"""
Утилиты для расчёта статистики.

Предоставляет функции для вычисления sum/avg/median/min/max
из набора числовых значений.
"""


def calc_stats(values: list[float | int]) -> dict:
    """
    Вычисляет статистику для набора значений.

    Args:
        values: Список числовых значений.

    Returns:
        dict: Словарь с ключами sum, avg, median, min, max.
              Все значения None если входной список пуст.
    """
    if not values:
        return {"sum": None, "avg": None, "median": None, "min": None, "max": None}
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    median = (
        sorted_vals[n // 2] if n % 2 == 1 else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2
    )
    return {
        "sum": sum(values),
        "avg": sum(values) / n,
        "median": median,
        "min": sorted_vals[0],
        "max": sorted_vals[-1],
    }


def calc_stats_int(values: list[float | int]) -> dict:
    """
    Вычисляет статистику и округляет до целых.

    Args:
        values: Список числовых значений.

    Returns:
        dict: Словарь с округлёнными sum/avg/median/min/max.
    """
    stats = calc_stats(values)
    if stats["sum"] is not None:
        stats["sum"] = round(stats["sum"])
        stats["avg"] = round(stats["avg"])
        stats["median"] = round(stats["median"])
        stats["min"] = round(stats["min"])
        stats["max"] = round(stats["max"])
    return stats
