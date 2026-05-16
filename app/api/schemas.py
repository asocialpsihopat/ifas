"""
Базовые Pydantic схемы для API (response envelope, пагинация).

Обеспечивает единый формат ответов для всех эндпоинтов:

Успех:
    {"success": true, "data": ..., "pagination": {...}}

Ошибка:
    {"success": false, "error": {"code": "...", "message": "..."}}

Classes:
    ApiResponse: Стандартный response envelope.
    ErrorDetail: Детали ошибки.
    PaginationParams: Параметры пагинации (запрос).
    PaginationResponse: Результат пагинации (ответ).
"""

from typing import Any

from pydantic import BaseModel, Field


class PaginationParams(BaseModel):
    """Параметры пагинации для запроса."""

    page: int = Field(default=1, ge=1, description="Номер страницы")
    per_page: int = Field(default=50, ge=1, le=100, description="Элементов на странице")


class PaginationResponse(BaseModel):
    """Информация о пагинации в ответе."""

    total: int = Field(description="Общее количество элементов")
    page: int = Field(description="Текущая страница")
    per_page: int = Field(description="Элементов на странице")
    total_pages: int = Field(description="Всего страниц")


class ApiResponse(BaseModel):
    """Стандартный response envelope."""

    success: bool = Field(default=True, description="Успешность запроса")
    data: Any = Field(default=None, description="Данные ответа")
    pagination: PaginationResponse | None = Field(default=None, description="Пагинация")


class ErrorDetail(BaseModel):
    """Детали ошибки."""

    code: str = Field(description="Код ошибки")
    message: str = Field(description="Сообщение об ошибке")


class ErrorResponse(BaseModel):
    """Ответ с ошибкой."""

    success: bool = Field(default=False)
    error: ErrorDetail
