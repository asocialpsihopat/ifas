"""
Кастомные исключения для работы с LLM провайдерами.

Classes:
    LLMError: Базовое исключение для ошибок LLM.
    LLMBalanceError: Ошибка при недостаточном балансе (HTTP 402).
    LLMRateLimitError: Ошибка при превышении лимита запросов (HTTP 429).
    LLMConnectionError: Ошибка подключения к LLM сервису.
    LLMAuthenticationError: Ошибка аутентификации (HTTP 401).
    LLMServerError: Ошибка на стороне сервера LLM (HTTP 5xx).
"""


class LLMError(Exception):
    """
    Базовое исключение для ошибок работы с LLM провайдерами.

    Все исключения LLM наследуются от этого класса.
    """

    def __init__(self, message: str, status_code: int | None = None):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class LLMBalanceError(LLMError):
    """
    Ошибка при недостаточном балансе.

    Возникает при HTTP 402 Insufficient Balance.
    Означает, что на счете недостаточно средств для выполнения запроса.
    """

    def __init__(self, message: str = "Insufficient balance"):
        super().__init__(message, status_code=402)


class LLMRateLimitError(LLMError):
    """
    Ошибка при превышении лимита запросов.

    Возникает при HTTP 429 Too Many Requests.
    Означает, что отправлено слишком много запросов за короткое время.
    """

    def __init__(self, message: str = "Rate limit exceeded"):
        super().__init__(message, status_code=429)


class LLMConnectionError(LLMError):
    """
    Ошибка подключения к LLM сервису.

    Возникает при проблемах с сетевым подключением,
    таймаутах или недоступности сервиса.
    """

    def __init__(self, message: str = "Failed to connect to LLM service"):
        super().__init__(message, status_code=None)


class LLMAuthenticationError(LLMError):
    """
    Ошибка аутентификации.

    Возникает при HTTP 401 Unauthorized.
    Означает, что API ключ недействителен или отсутствует.
    """

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, status_code=401)


class LLMServerError(LLMError):
    """
    Ошибка на стороне сервера LLM.

    Возникает при HTTP 5xx ошибках.
    Означает внутреннюю ошибку сервиса LLM.
    """

    def __init__(self, message: str = "LLM server error", status_code: int | None = None):
        super().__init__(message, status_code=status_code)
