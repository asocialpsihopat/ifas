"""
Утилиты для работы с LLM.

Содержит декораторы и функции для контроля обращений к LLM.
"""

from collections.abc import Callable
from functools import wraps
from typing import Any, TypeVar

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


def skip_llm_call(default_return: Any = None) -> Callable:
    """
    Декоратор для пропуска вызова LLM когда LLM отключён.

    Если переменная LLM_ENABLED=false, то вместо вызова LLM
    возвращается значение по умолчанию и в лог пишется debug сообщение.

    Args:
        default_return: Значение, возвращаемое при пропуске вызова.
                       По умолчанию None.
                       Может быть tuple: (results, failed_ids, usage)

    Returns:
        Декоратор для async функций.

    Example:
        @skip_llm_call(default_return=[])
        async def chunk_answer(self, ...):
            # LLM вызов
            return chunks
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            settings = get_settings()
            if not settings.llm_enabled:
                logger.debug(
                    "llm_call_skipped",
                    function=func.__module__ + "." + func.__name__,
                    reason="LLM_ENABLED=false",
                )
                return default_return
            return await func(*args, **kwargs)

        return wrapper

    return decorator


def is_llm_enabled() -> bool:
    """
    Проверяет, включен ли LLM.

    Returns:
        bool: True если LLM включён, False в противном случае.
    """
    settings = get_settings()
    return settings.llm_enabled
