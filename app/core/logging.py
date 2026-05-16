"""
Модуль логирования приложения.

Содержит функции для настройки структурированного логирования с использованием
библиотеки structlog. Поддерживает вывод в формате JSON и текстовом формате.

Functions:
    configure_logging: Настраивает структурированное логирование.
    get_logger: Возвращает настроенный логгер для использования в приложении.
"""

import logging
import sys
from typing import Any, cast

import structlog

from app.core.config import get_app_settings

_SENSITIVE_KEYS = frozenset({
    "api_key", "api_secret", "password", "token", "secret",
    "authorization", "access_token", "refresh_token",
    "openai_key", "telegram_token",
})


def _filter_sensitive_data(logger, method_name: str, event_dict: dict) -> dict:
    """Маскирует значения чувствительных полей в логах."""
    for key in list(event_dict.keys()):
        if isinstance(key, str) and key.lower() in _SENSITIVE_KEYS:
            event_dict[key] = "***"
        elif isinstance(event_dict.get(key), dict):
            event_dict[key] = _filter_sensitive_data(logger, method_name, event_dict[key])
    return event_dict


def configure_logging() -> None:
    """
    Настраивает структурированное логирование для приложения.

    Загружает настройки из конфигурационного YAML файла и конфигурирует
    библиотеку structlog для вывода логов в JSON или текстовом формате.
    """
    # Получаем настройки приложения
    app_settings = get_app_settings()
    log_settings = app_settings.logging

    # Определяем уровень логирования
    log_level = log_settings.get("level", "INFO").upper()
    log_format = log_settings.get("format", "json")

    # Настраиваем процессоры structlog
    # Порядок важен - каждый процессор трансформирует данные
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        _filter_sensitive_data,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    # Добавляем рендерер в зависимости от формата
    if log_format == "json":
        # JSON формат для продакшена и machine parsing
        processors.append(structlog.processors.JSONRenderer())
    else:
        # Текстовый формат для разработки
        processors.append(structlog.dev.ConsoleRenderer())

    # Конфигурируем structlog
    # TODO: рассмотреть использование Protocol для более строгой типизации (вариант 2)
    structlog.configure(
        processors=cast(Any, processors),  # type: ignore[assignment]
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,  # Кэшируем логгер для производительности
    )

    # Настраиваем стандартный logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level),
    )


def get_logger(name: str | None = None, **initial_context: Any) -> structlog.stdlib.BoundLogger:
    """
    Возвращает настроенный логгер для указанного имени.

    Args:
        name: Имя логгера (обычно __name__ модуля).
        **initial_context: Дополнительные контекстные данные для всех логов.

    Returns:
        Настроенный экземпляр логгера structlog.

    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("message_sent", user_id=123)

        >>> logger = get_logger(__name__, request_id="abc-123")
        >>> logger.info("request_processed")  # автоматически включает request_id
    """
    logger = cast(structlog.stdlib.BoundLogger, structlog.get_logger(name))
    if initial_context:
        logger = logger.bind(**initial_context)
    return logger
