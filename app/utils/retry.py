"""
Утилиты для работы с асинхронным кодом.

Содержит декораторы для retry логики.
"""

import asyncio
import functools
from collections.abc import Callable
from typing import Any, TypeVar

from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


def async_retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,),
):
    """
    Декоратор для повторного выполнения асинхронной функции при ошибках.

    Args:
        max_attempts: Максимальное количество попыток.
        delay: Начальная задержка между попытками в секундах.
        backoff: Множитель для увеличения задержки после каждой попытки.
        exceptions: Кортеж исключений, при которых нужно делать retry.

    Example:
        @async_retry(max_attempts=3, delay=1.0, backoff=2.0)
        async def unstable_function():
            await something()
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            current_delay = delay
            last_exception = None

            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt == max_attempts:
                        logger.error(
                            "retry_exhausted",
                            operation=func.__name__,
                            attempts=max_attempts,
                            error=str(e),
                        )
                        raise

                    logger.warning(
                        "retry_attempt",
                        operation=func.__name__,
                        attempt=attempt,
                        max_attempts=max_attempts,
                        delay=current_delay,
                        error=str(e),
                    )

                    await asyncio.sleep(current_delay)
                    current_delay *= backoff

            raise last_exception

        return wrapper

    return decorator
