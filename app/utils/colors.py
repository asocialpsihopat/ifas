"""
Утилиты для работы с цветами.

Содержит функции для расчёта цветов на основе типа чанка и сентимента.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


@lru_cache(maxsize=1)
def _load_colors() -> dict[str, Any]:
    """Загружает конфигурацию цветов из settings.yaml (кэшируется)."""
    config_path = Path("config/settings.yaml")
    if config_path.exists():
        with open(config_path) as f:
            config: dict[str, Any] = yaml.safe_load(f) or {}
            return config.get("colors", {}).get("chunks", {})  # type: ignore[no-any-return]  # TODO: типизировать colors через TypedDict
    return {}


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Конвертирует HEX цвет в RGB.

    Args:
        hex_color: HEX цвет (например, "#ff0000").

    Returns:
        Кортеж (R, G, B), где каждое значение от 0 до 255.
    """
    hex_color = hex_color.lstrip("#")
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    return (r, g, b)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    """Конвертирует RGB в HEX цвет.

    Args:
        rgb: Кортеж (R, G, B), где каждое значение от 0 до 255.

    Returns:
        HEX цвет (например, "#ff0000").
    """
    return f"#{int(rgb[0]):02x}{int(rgb[1]):02x}{int(rgb[2]):02x}"


def lerp(a: float, b: float, t: float) -> float:
    """Линейная интерполяция.

    Args:
        a: Начальное значение.
        b: Конечное значение.
        t: Параметр интерполяции (от 0 до 1).

    Returns:
        Интерполированное значение.
    """
    return a + (b - a) * t


def interpolate_color(
    color_from: tuple[int, int, int],
    color_to: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    """Линейная интерполяция между двумя RGB цветами.

    Args:
        color_from: Начальный цвет (R, G, B).
        color_to: Конечный цвет (R, G, B).
        t: Параметр интерполяции (от 0 до 1).

    Returns:
        Интерполированный цвет (R, G, B).
    """
    r = int(lerp(color_from[0], color_to[0], t))
    g = int(lerp(color_from[1], color_to[1], t))
    b = int(lerp(color_from[2], color_to[2], t))
    return (r, g, b)


def get_chunk_color(chunk_type: str, sentiment: float) -> str:
    """Возвращает цвет для отображения чанка на основе типа и сентимента.

    Логика:
    - Предложения (proposals): всегда синий (#3b82f6)
    - Решения (solutions): всегда бирюзовый (#14b8a6)
    - Личное (personal): всегда рыжий (#f97316)
    - Похвала/проблема: интерполяция на основе сентимента
        - -1.0 -> красный (#ef4444)
        -  0.0 -> серый (#6b7280)
        - +1.0 -> зелёный (#22c55e)

    Args:
        chunk_type: Тип чанка (proposal/problem/praise/solution/personal/general).
        sentiment: Значение сентимента от -1.0 до 1.0.

    Returns:
        HEX цвет фона для отображения.
    """
    colors: dict[str, Any] = _load_colors()

    # Фиксированные цвета для типов
    if chunk_type == "proposal":
        return str(colors.get("proposal", "#3b82f6"))
    if chunk_type == "solution":
        return str(colors.get("solution", "#14b8a6"))
    if chunk_type == "personal":
        return str(colors.get("personal", "#f97316"))

    # Для похвалы и проблем - интерполяция по сентименту
    sentiment = max(-1.0, min(1.0, sentiment))  # ограничиваем диапазон

    positive = hex_to_rgb(colors.get("sentiment", {}).get("positive", "#22c55e"))
    neutral = hex_to_rgb(colors.get("sentiment", {}).get("neutral", "#6b7280"))
    negative = hex_to_rgb(colors.get("sentiment", {}).get("negative", "#ef4444"))

    if sentiment >= 0:
        # От 0 до 1: интерполяция серый -> зелёный
        interpolated = interpolate_color(neutral, positive, sentiment)
    else:
        # От -1 до 0: интерполяция красный -> серый
        # sentiment = -1 -> t = 0 (красный)
        # sentiment = 0 -> t = 1 (серый)
        t = sentiment + 1.0  # диапазон: от 0 до 1
        interpolated = interpolate_color(negative, neutral, t)

    return rgb_to_hex(interpolated)


def calculate_median(values: list[float]) -> float:
    """Вычисляет медиану списка значений.

    Args:
        values: Список числовых значений.

    Returns:
        Медиана списка. Если список пустой - возвращает 0.0.
    """
    if not values:
        return 0.0
    sorted_values = sorted(values)
    n = len(sorted_values)
    if n % 2 == 0:
        return (sorted_values[n // 2 - 1] + sorted_values[n // 2]) / 2
    return sorted_values[n // 2]


def get_sentiment_color(sentiment: float) -> str:
    """Возвращает цвет для отображения значения сентимента.

    Используется для раскраски суммарных значений.

    Args:
        sentiment: Значение сентимента от -1.0 до 1.0.

    Returns:
        HEX цвет фона.
    """
    colors = _load_colors()

    sentiment = max(-1.0, min(1.0, sentiment))

    positive = hex_to_rgb(colors.get("sentiment", {}).get("positive", "#22c55e"))
    neutral = hex_to_rgb(colors.get("sentiment", {}).get("neutral", "#6b7280"))
    negative = hex_to_rgb(colors.get("sentiment", {}).get("negative", "#ef4444"))

    if sentiment >= 0:
        interpolated = interpolate_color(neutral, positive, sentiment)
    else:
        t = sentiment + 1.0
        interpolated = interpolate_color(negative, neutral, t)

    return rgb_to_hex(interpolated)
