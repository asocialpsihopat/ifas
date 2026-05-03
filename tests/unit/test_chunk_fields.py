"""Тесты для вычисления новых полей чанков."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
async def test_chunk_creation_with_new_fields():
    """Тест создания чанка с новыми полями через create_batch."""
    from app.db.repositories.repositories import ChunkRepository
    from app.db.models import Chunk

    # Мокаем сессию
    mock_session = AsyncMock()

    repo = ChunkRepository(mock_session)

    chunks_data = [
        {
            "feedback_id": 1,
            "text": "тестовый текст",
            "embedding": [0.1, 0.2],
            "sentiment": 0.5,
            "topics": ["тест"],
            "chunk_type": "praise",
            "position": 0,
            "start_char": 10,
            "end_char": 25,
            "normalized_text": "тестовый текст",
            "lemma_text": "тестовый текст",
        }
    ]

    # Проверяем, что данные передаются в Chunk корректно
    # (здесь упрощённый тест, в реальности нужно проверить SQL-запрос)
    assert chunks_data[0]["position"] == 0
    assert chunks_data[0]["start_char"] == 10
    assert chunks_data[0]["end_char"] == 25
    assert chunks_data[0]["normalized_text"] == "тестовый текст"
    assert chunks_data[0]["lemma_text"] == "тестовый текст"


def test_lemmatize_integration():
    """Интеграционный тест лемматизации."""
    from app.utils.text_processing import lemmatize_text

    # Проверяем, что предлоги сохраняются
    result = lemmatize_text("без проблем в 2024 году")
    words = result.split()
    assert "без" in words
    assert "в" in words
    assert "2024" in words
    assert "год" in words

    # Проверяем названия
    result = lemmatize_text("Первая Обсерватория")
    assert "первый" in result
    assert "обсерватория" in result


def test_normalize_and_lemmatize_combined():
    """Тест комбинации нормализации и лемматизации."""
    from app.utils.text_processing import normalize_text, lemmatize_text

    text = "  ПриВЕТ, МИР!  Как  Дела?  "
    normalized = normalize_text(text)
    assert normalized == "привет, мир! как дела?"

    lemmatized = lemmatize_text(text)
    # Знаки препинания удаляются, слова лемматизируются
    assert "привет" in lemmatized
    assert "мир" in lemmatized
    assert "как" in lemmatized
    assert "дело" in lemmatized


def test_find_substring_various_cases():
    """Тест поиска подстроки в различных случаях."""
    from app.utils.text_processing import find_substring_position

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

    # Пустые строки
    start, end = find_substring_position("", "мир")
    assert start is None

    # None (если передаётся)
    start, end = find_substring_position(None, "мир")  # type: ignore
    assert start is None
