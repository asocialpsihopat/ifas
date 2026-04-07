"""
Хелперы для работы с reasoning в OpenRouter.

Параметр reasoning позволяет моделям выводить промежуточные шаги
рассуждений перед финальным ответом.

Подробнее: https://openrouter.ai/docs/guides/best-practices/reasoning-tokens

Functions:
    build_reasoning_extra_body: Строит extra_body для включения reasoning.
"""

from typing import Any


def build_reasoning_extra_body(
    enabled: bool,
    effort: str = "medium",
) -> dict[str, Any]:
    """
    Строит extra_body для параметра reasoning в OpenRouter.

    Args:
        enabled: Включить ли reasoning.
        effort: Уровень reasoning. Возможные значения:
            - "xhigh": максимальный (~95% max_tokens)
            - "high": высокий (~80% max_tokens)
            - "medium": средний (~50% max_tokens)
            - "low": низкий (~20% max_tokens)
            - "minimal": минимальный (~10% max_tokens)
            - "none": отключить

    Returns:
        dict с параметрами reasoning для extra_body.
        Пустой dict если enabled=False.

    Example:
        >>> build_reasoning_extra_body(True, "medium")
        {"reasoning": {"enabled": True, "effort": "medium"}}

        >>> build_reasoning_extra_body(False)
        {}
    """
    if not enabled:
        return {}

    return {
        "reasoning": {
            "enabled": True,
            "effort": effort,
        }
    }
