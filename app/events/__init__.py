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
    - Async processing: обработчики могут быть асинхронными
    - Testability: легко тестировать независимо
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable


EventHandler = Callable[..., Any]


@dataclass
class ChunkCreated:
    """Событие: создан новый чанк."""

    chunk_id: int
    text: str
    feedback_id: int
    chunk_type: str
    timestamp: datetime


@dataclass
class QuestionCreated:
    """Событие: создан новый вопрос."""

    question_id: int
    text: str
    timestamp: datetime


class EventEmitter:
    """
    Простой эмиттер событий.

    Позволяет подписываться на события и emitить их.
    """

    def __init__(self) -> None:
        self._handlers: dict[type, list[EventHandler]] = {}

    def subscribe(self, event_type: type, handler: EventHandler) -> None:
        """Подписывает обработчик на событие."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    def emit(self, event: ChunkCreated | QuestionCreated) -> None:
        """Испускает событие всем подписанным обработчикам."""
        event_type = type(event)
        handlers = self._handlers.get(event_type, [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                # Логируем, но не падаем - события не должны ломать основной поток
                import logging

                logger = logging.getLogger(__name__)
                logger.error(
                    "event_handler_failed",
                    event=event_type.__name__,
                    handler=handler.__name__,
                    error=str(e),
                )


_event_emitter = EventEmitter()


def get_event_emitter() -> EventEmitter:
    """Returns the global event emitter instance."""
    return _event_emitter


def emit(event: ChunkCreated | QuestionCreated) -> None:
    """Упрощённый интерфейс для испускания событий."""
    _event_emitter.emit(event)
