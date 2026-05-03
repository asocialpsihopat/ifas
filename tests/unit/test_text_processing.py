"""Тесты для утилит обработки текста."""

from app.utils.text_processing import normalize_text, lemmatize_text, find_substring_position


def test_normalize_text():
    """Тест нормализации текста."""
    # Обычный текст
    assert normalize_text("Привет Мир") == "привет мир"
    
    # Двойные пробелы
    assert normalize_text("текст  с   пробелами") == "текст с пробелами"
    
    # Пробелы по краям
    assert normalize_text("  текст  ") == "текст"
    
    # Пустая строка
    assert normalize_text("") == ""
    
    # None (если передаётся)
    assert normalize_text(None) == ""  # type: ignore


def test_lemmatize_text():
    """Тест лемматизации текста."""
    # Простое слово
    result = lemmatize_text("бежит")
    assert "бежать" in result
    
    # Все слова сохраняются (включая предлоги и частицы)
    result = lemmatize_text("без проблем")
    assert "без" in result  # предлог сохраняется
    assert "проблема" in result  # лемма от "проблем"
    
    # Названия (лемматизируются)
    result = lemmatize_text("Первая Обсерватория")
    assert "первый" in result
    assert "обсерватория" in result
    
    # Числительные и годы
    result = lemmatize_text("в 2024 году")
    assert "в" in result  # предлог сохраняется
    assert "2024" in result
    assert "год" in result
    
    # Неизвестное слово
    result = lemmatize_text("xyzabc")
    assert "xyzabc" in result
    
    # Пустая строка
    assert lemmatize_text("") == ""


def test_find_substring_position():
    """Тест поиска позиции подстроки."""
    # Точное совпадение
    start, end = find_substring_position("привет мир", "мир")
    assert start == 7
    assert end == 10
    
    # Не найдено
    start, end = find_substring_position("привет", "мир")
    assert start is None
    assert end is None
    
    # С нормализацией (регистр)
    start, end = find_substring_position("Привет Мир", "мир")
    # Должно найти приблизительно
    assert start is not None
    assert end is not None
    
    # Пустые строки
    start, end = find_substring_position("", "мир")
    assert start is None
    assert end is None
    
    # None
    start, end = find_substring_position(None, "мир")  # type: ignore
    assert start is None
    assert end is None
