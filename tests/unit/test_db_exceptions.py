"""Тесты модуля исключений базы данных."""

import pytest

from app.db.exceptions import DatabaseOperationError


class TestDatabaseOperationError:
    """Тесты исключения DatabaseOperationError."""

    def test_creates_with_message(self):
        """Тест: создаётся с сообщением."""
        error = DatabaseOperationError("Не удалось подключиться")
        assert str(error) == "Не удалось подключиться"

    def test_stores_operation(self):
        """Тест: сохраняет имя операции."""
        error = DatabaseOperationError("Ошибка", operation="get_by_id")
        assert error.operation == "get_by_id"

    def test_stores_original_error(self):
        """Тест: сохраняет оригинальную ошибку."""
        original = ValueError("original")
        error = DatabaseOperationError("Ошибка", original_error=original)
        assert error.original_error is original

    def test_inherits_from_exception(self):
        """Тест: наследуется от Exception."""
        error = DatabaseOperationError("Ошибка")
        assert isinstance(error, Exception)

    def test_can_be_caught_as_exception(self):
        """Тест: можно поймать как Exception."""
        error = DatabaseOperationError("Ошибка")
        try:
            raise error
        except Exception as e:
            assert isinstance(e, DatabaseOperationError)
