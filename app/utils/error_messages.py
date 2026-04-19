"""
Утилиты для загрузки сообщений об ошибках.

Provides:
    get_error_message: Функция для получения сообщения об ошибке по ключу.
"""

from pathlib import Path
from typing import Any

import yaml


class ErrorMessageLoader:
    """Загрузчик сообщений об ошибках из YAML."""

    _messages: dict[str, Any] | None = None

    @classmethod
    def _load(cls) -> dict[str, Any]:
        """Загружает сообщения из YAML файла."""
        if cls._messages is None:
            messages_path = Path("config/error_messages.yaml")
            if messages_path.exists():
                with open(messages_path) as f:
                    cls._messages = yaml.safe_load(f) or {}
            else:
                cls._messages = {}
        return cls._messages

    @classmethod
    def get(cls, category: str, key: str) -> str:
        """
        Получает сообщение об ошибке.

        Args:
            category: Категория (llm, database, common).
            key: Ключ сообщения.

        Returns:
            Текст сообщения или пустая строка если не найдено.
        """
        messages = cls._load()
        return str(messages.get(category, {}).get(key, ""))  # type: ignore[no-any-return]  # TODO: типизировать messages через TypedDict


def get_error_message(category: str, key: str) -> str:
    """
    Получает сообщение об ошибке.

    Args:
        category: Категория (llm, database, common).
        key: Ключ сообщения.

    Returns:
        Текст сообщения.
    """
    return ErrorMessageLoader.get(category, key)
