"""
Кастомные исключения для работы с базой данных.

Provides:
    DatabaseError: Базовое исключение для ошибок БД.
    DatabaseConnectionError: Ошибка подключения к БД.
    DatabaseNotFoundError: Запись не найдена в БД.
    DatabaseOperationError: Ошибка выполнения операции с БД.
"""


class DatabaseError(Exception):
    """
    Базовое исключение для ошибок работы с базой данных.

    Все исключения, связанные с БД, должны наследоваться от этого класса.
    """

    def __init__(self, message: str, operation: str | None = None):
        self.message = message
        self.operation = operation
        super().__init__(self.message)


class DatabaseConnectionError(DatabaseError):
    """
    Ошибка подключения к базе данных.

    Возникает при проблемах с подключением (сервер недоступен, таймаут, etc.).
    """

    def __init__(
        self, message: str = "Не удалось подключиться к базе данных", operation: str | None = None
    ):
        super().__init__(message, operation)


class DatabaseNotFoundError(DatabaseError):
    """
    Запись не найдена в базе данных.

    Возникает при попытке получить несуществующую запись.
    """

    def __init__(self, resource: str, resource_id: int | str | None = None):
        self.resource = resource
        self.resource_id = resource_id
        if resource_id is not None:
            message = f"{resource} с ID={resource_id} не найден"
        else:
            message = f"{resource} не найден"
        super().__init__(message, operation=f"get_{resource}")


class DatabaseOperationError(DatabaseError):
    """
    Ошибка выполнения операции с базой данных.

    Возникает при ошибках выполнения запросов (нарушение constraints, etc.).
    """

    def __init__(
        self, message: str, operation: str | None = None, original_error: Exception | None = None
    ):
        self.original_error = original_error
        super().__init__(message, operation)
