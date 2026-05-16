"""
Модуль для работы с correlation_id.

Обеспечивает сквозную трассировку запросов через все сервисы:
FastAPI → Celery → Worker → LLM

Использует contextvars для потокобезопасной передачи ID.

Functions:
    get_correlation_id: Возвращает текущий correlation_id.
    set_correlation_id: Устанавливает correlation_id.
    generate_correlation_id: Генерирует новый UUID.
"""

import uuid
from contextvars import ContextVar

_correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


def get_correlation_id() -> str:
    """Возвращает текущий correlation_id или пустую строку."""
    return _correlation_id.get()


def set_correlation_id(value: str) -> None:
    """Устанавливает correlation_id для текущего контекста."""
    _correlation_id.set(value)


def generate_correlation_id() -> str:
    """Генерирует новый correlation_id."""
    return uuid.uuid4().hex[:16]
