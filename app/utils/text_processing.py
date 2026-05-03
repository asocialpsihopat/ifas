"""Утилиты для обработки текста: нормализация, лемматизация, поиск позиций."""

import re
from typing import Tuple

from pymorphy3 import MorphAnalyzer

# Инициализируем морфологический анализатор один раз
_morph = MorphAnalyzer()


def normalize_text(text: str) -> str:
    """
    Нормализует текст: нижний регистр, одинарные пробелы, обрезка.

    Args:
        text: Исходный текст.

    Returns:
        str: Нормализованный текст.
    """
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def lemmatize_text(text: str) -> str:
    """
    Лемматизирует текст, удаляя только знаки пунктуации.

    Все слова сохраняются, включая предлоги, частицы, местоимения.
    Это нужно для сохранения смысла («без», «в 2024 году», «Первая Обсерватория»).

    Args:
        text: Исходный текст.

    Returns:
        str: Текст с леммами, разделённый пробелами.
    """
    if not text:
        return ""

    words = text.split()
    lemmatized = []

    for word in words:
        # Очищаем слово от знаков пунктуации (оставляем только буквы, цифры, дефис)
        clean_word = re.sub(r'[^\w\-]', '', word)
        if not clean_word:
            continue

        try:
            # Получаем нормальную форму (лемму) через pymorphy3
            parse = _morph.parse(clean_word)[0]
            lemma = parse.normal_form
            lemmatized.append(lemma)
        except Exception:
            # Если не удалось распознать — оставляем исходное очищенное слово
            lemmatized.append(clean_word.lower())

    return " ".join(lemmatized)


def find_substring_position(full_text: str, substring: str) -> Tuple[int | None, int | None]:
    """
    Находит позицию подстроки в тексте.

    Сначала ищет точное совпадение, затем пробует с нормализованными версиями.

    Args:
        full_text: Полный текст для поиска.
        substring: Подстрока для поиска.

    Returns:
        tuple: (start_char, end_char) или (None, None) если не найдено.
    """
    if not full_text or not substring:
        return None, None

    # Пытаемся найти точное совпадение
    pos = full_text.find(substring)
    if pos != -1:
        return pos, pos + len(substring)

    # Если точное не найдено, пробуем с нормализацией
    norm_full = normalize_text(full_text)
    norm_sub = normalize_text(substring)
    pos = norm_full.find(norm_sub)
    if pos != -1:
        # Приблизительная позиция (может отличаться из-за нормализации)
        return pos, pos + len(norm_sub)

    return None, None
