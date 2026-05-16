"""
Модуль доменных событий.

Реализует паттерн Domain Events для асинхронной обработки
после создания сущностей (чанки, вопросы).

Events:
    ChunkCreated: Генерируется после создания чанка
    QuestionCreated: Генерируется после создания вопроса

Handlers:
    on_chunk_created: Запускает генерацию embedding для чанка
    on_question_created: Запускает генерацию embedding для вопроса

Best Practices (2026):
    - Single Responsibility: события отделены от бизнес-логики
    - Loose coupling: издатели не знают о подписчиках
    - Async processing: обработчики выполняются асинхронно
    - Testability: легко тестировать независимо
"""

import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

EventHandler = Callable[..., Any]


@dataclass
class ChunkCreated:
    """Событие: создан новый чанк."""

    chunk_id: int
    text: str
    feedback_id: int
    chunk_type: str
    timestamp: datetime
    lemma_text: str | None = None


@dataclass
class QuestionCreated:
    """Событие: создан новый вопрос."""

    question_id: int
    text: str
    timestamp: datetime


EventHandler = Callable[..., Coroutine[Any, Any, None] | None]


class EventEmitter:
    """
    Асинхронный эмиттер событий.

    Позволяет подписываться на события, emitить их и ожидать
    выполнения всех обработчиков.
    """

    def __init__(self) -> None:
        self._handlers: dict[type, list[EventHandler]] = {}

    def subscribe(self, event_type: type, handler: EventHandler) -> None:
        """Подписывает обработчик на событие."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    async def emit(self, event_obj: ChunkCreated | QuestionCreated) -> None:
        """Испускает событие всем подписанным обработчикам."""
        event_type = type(event_obj)
        handlers = self._handlers.get(event_type, [])
        if not handlers:
            return
        results = []
        for handler in handlers:
            try:
                result = handler(event_obj)
                if asyncio.iscoroutine(result):
                    results.append(result)
            except Exception as e:
                logger.error(
                    "event_handler_failed",
                    event_type=event_type.__name__,
                    handler_name=handler.__name__,
                    error=str(e),
                )
        if results:
            await asyncio.gather(*results, return_exceptions=True)


_event_emitter = EventEmitter()


def get_event_emitter() -> EventEmitter:
    """Returns the global event emitter instance."""
    return _event_emitter


async def emit(event: ChunkCreated | QuestionCreated) -> None:
    """Упрощённый асинхронный интерфейс для испускания событий."""
    await _event_emitter.emit(event)
