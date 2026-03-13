"""
Утилиты для транслитерации кириллицы.

Использует библиотеку cyrtranslit для двусторонней транслитерации
между русским и латинским алфавитами.
"""

from cyrtranslit import to_cyrillic as _to_cyrillic
from cyrtranslit import to_latin as _to_latin

LANGUAGE_CODE = "ru"


def to_latin(text: str) -> str:
    """Транслитерирует русский текст в латиницу.

    Args:
        text: Текст на русском языке.

    Returns:
        Текст латинскими буквами.
    """
    if not text:
        return text
    return _to_latin(text, LANGUAGE_CODE)


def to_cyrillic(text: str) -> str:
    """Транслитерирует латинский текст в кириллицу.

    Args:
        text: Текст латинскими буквами.

    Returns:
        Текст русскими буквами.
    """
    if not text:
        return text
    return _to_cyrillic(text, LANGUAGE_CODE)
