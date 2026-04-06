"""
Интерфейсы сервисов (Protocol) для Dependency Injection.

Определяет контракты для зависимостей, что позволяет:
- Подменять реализации в тестах
- Использовать разные провайдеры в production/staging
- Избежать tight coupling между слоями
"""

from typing import Protocol, runtime_checkable

from app.llm.base import (
    ChatResult,
    EmbeddingResult,
    FeedbackResult,
    LLMProvider,
)


@runtime_checkable
class SessionMakerProtocol(Protocol):
    """Протокол фабрики сессий БД."""

    def __call__(self) -> object: ...


@runtime_checkable
class AppSettingsProtocol(Protocol):
    """Протокол настроек приложения."""

    @property
    def stage1_enabled(self) -> bool: ...

    @property
    def stage2_enabled(self) -> bool: ...

    @property
    def stage1_model(self) -> str: ...

    @property
    def stage2_model(self) -> str: ...

    @property
    def stage1_temperature(self) -> float: ...

    @property
    def stage2_temperature(self) -> float: ...

    @property
    def stage1_max_tokens(self) -> int: ...

    @property
    def stage2_max_tokens(self) -> int: ...

    @property
    def stage1_max_completion_tokens(self) -> int: ...

    @property
    def stage2_max_completion_tokens(self) -> int: ...

    @property
    def stage1_reasoning_effort(self) -> str: ...

    @property
    def stage2_reasoning_effort(self) -> str: ...

    @property
    def rag(self) -> dict: ...
