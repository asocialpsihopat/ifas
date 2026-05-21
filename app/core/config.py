"""
Модуль конфигурации приложения.

Содержит классы для работы с настройками приложения из переменных окружения
и YAML-конфигурационных файлов.

Classes:
    Settings: Настройки из переменных окружения.
    AppSettings: Настройки из YAML файлов.
    LLMStageSettings: Настройки для одного этапа LLM.
    LLMSettings: Настройки LLM для всех этапов.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMEmbeddingSettings(BaseModel):
    """
    Настройки для модели эмбеддингов.

    Attributes:
        model: Название модели эмбеддингов.
        dimension: Размерность векторов (количество измерений).
        provider: Опционально: провайдер для эмбеддингов (например, "qwen").
    """

    model: str = "qwen/qwen3-embedding-8B"
    dimension: int = 1024
    provider: str | None = None


class LLMStageSettings(BaseModel):
    """
    Настройки для одного этапа LLM-обработки.

    Attributes:
        enabled: Включён ли этап обработки.
        model: Название модели (например, deepseek/deepseek-v4-flash).
        provider: Провайдер в OpenRouter (опционально, для форсинга конкретного провайдера).
        reasoning_enabled: Включить ли reasoning.
        reasoning_effort: Уровень reasoning (medium, high, low).
        temperature: Температура генерации.
        max_completion_tokens: Максимальное количество completion токенов.
    """

    enabled: bool = True
    model: str
    provider: str | None = None
    reasoning_enabled: bool = False
    reasoning_effort: str = "low"
    temperature: float = 0.7
    max_completion_tokens: int | None = None


class LLMSettings(BaseModel):
    """
    Настройки LLM для всех этапов обработки.

    Attributes:
        base_url: Базовый URL для всех LLM API запросов.
        stage1: Настройки для Stage 1 (базовое чанкирование).
        stage2: Настройки для Stage 2 (детальный анализ).
        embedding: Настройки для модели эмбеддингов.
        rag: Настройки для RAG-диалога (будущее).
    """

    base_url: str = "https://openrouter.ai/api/v1"
    stage1: LLMStageSettings = Field(
        default_factory=lambda: LLMStageSettings(
            model="deepseek/deepseek-v4-flash",
            reasoning_enabled=True,
            reasoning_effort="medium",
            temperature=0.3,
        )
    )
    stage2: LLMStageSettings = Field(
        default_factory=lambda: LLMStageSettings(
            model="deepseek/deepseek-v4-flash",
            reasoning_enabled=True,
            reasoning_effort="medium",
            temperature=0.5,
        )
    )
    embedding: LLMEmbeddingSettings = Field(default_factory=LLMEmbeddingSettings)
    rag: LLMStageSettings = Field(
        default_factory=lambda: LLMStageSettings(
            model="deepseek/deepseek-v4-flash",
            reasoning_enabled=False,
            temperature=0.7,
        )
    )


class Settings(BaseSettings):
    """
    Настройки приложения из переменных окружения.

    Атрибуты:
        openai_api_key: API ключ для OpenRouter.
        postgres_host: Хост PostgreSQL.
        postgres_port: Порт PostgreSQL.
        postgres_user: Имя пользователя PostgreSQL.
        postgres_password: Пароль PostgreSQL.
        postgres_db: Имя базы данных PostgreSQL.
        redis_host: Хост Redis.
        redis_port: Порт Redis.
        redis_db: Номер базы данных Redis.
        celery_broker_url: URL брокера Celery.
        celery_result_backend: URL бэкенда результатов Celery.
        telegram_bot_token: Токен Telegram бота.
        admin_username: Имя администратора (legacy HTTP Basic Auth — не используется).
        admin_password: Пароль администратора (используется для JWT-аутентификации).
        app_host: Хост для запуска приложения.
        app_port: Порт для запуска приложения.
        debug: Режим отладки.
        log_level: Уровень логирования.
        llm_enabled: Включить LLM-обработку.
        llm_debug: Режим отладки LLM (сохранение промптов/ответов).
        llm_debug_dir: Директория для debug-файлов LLM.
        reranker_enabled: Включить реранкер.
        ifas_api_base_url: Базовый URL API для бота.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    # OpenAI / DeepSeek API (via OpenRouter)
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")

    # PostgreSQL
    postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_user: str = Field(default="ifas", alias="POSTGRES_USER")
    postgres_password: str = Field(default="", alias="POSTGRES_PASSWORD")
    postgres_db: str = Field(default="ifas", alias="POSTGRES_DB")

    # Redis
    redis_host: str = Field(default="localhost", alias="REDIS_HOST")
    redis_port: int = Field(default=6379, alias="REDIS_PORT")
    redis_db: int = Field(default=0, alias="REDIS_DB")

    # Celery
    celery_broker_url: str = Field(default="", alias="CELERY_BROKER_URL")
    celery_result_backend: str = Field(default="", alias="CELERY_RESULT_BACKEND")

    # Telegram
    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")

    # Admin
    admin_username: str = Field(default="admin", alias="ADMIN_USERNAME")
    admin_password: str = Field(default="", min_length=1, alias="ADMIN_PASSWORD")

    # JWT
    jwt_secret: str = Field(default="", alias="JWT_SECRET")

    # Application
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    debug: bool = Field(default=False, alias="DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # LLM Control
    llm_enabled: bool = Field(default=False, alias="LLM_ENABLED")
    llm_debug: bool = Field(default=False, alias="LLM_DEBUG")
    llm_debug_dir: str = Field(default="./debug", alias="LLM_DEBUG_DIR")

    # Reranker Control
    reranker_enabled: bool = Field(default=True, alias="RERANKER_ENABLED")

    # Bot API
    ifas_api_base_url: str = Field(
        default="http://localhost:8000/api/v1", alias="IFAS_API_BASE_URL"
    )

    @property
    def database_url(self) -> str:
        """Возвращает асинхронный URL для подключения к PostgreSQL."""
        return f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @property
    def database_url_sync(self) -> str:
        """Возвращает синхронный URL для подключения к PostgreSQL."""
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @property
    def redis_url(self) -> str:
        """Возвращает URL для подключения к Redis."""
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"


class AppSettings:
    """
    Настройки приложения из YAML конфигурационных файлов.

    Атрибуты:
        _config_path: Путь к конфигурационному YAML файлу.
        _data: Загруженные данные из YAML.
    """

    def __init__(self, config_path: str = "config/settings.yaml"):
        """
        Инициализация настроек из YAML файла.

        Args:
            config_path: Путь к конфигурационному файлу.
        """
        self._config_path = config_path
        self._data: dict = {}

        # Загружаем config/settings.yaml
        config_file = Path(config_path)
        if config_file.exists():
            with open(config_file) as f:
                self._data = yaml.safe_load(f) or {}

        # Загружаем config/prompts.yaml в _data["prompts"]
        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                self._data["prompts"] = yaml.safe_load(f) or {}

    @property
    def app(self) -> dict[str, Any]:
        """Возвращает настройки приложения."""
        return self._data.get("app", {})  # type: ignore[no-any-return]  # TODO: типизировать AppSettings dataclass

    @property
    def default_year(self) -> int:
        """Возвращает год по умолчанию для фильтров."""
        return int(self.app.get("default_year", 2025))  # type: ignore[return-value]

    @property
    def cloud_display_limit(self) -> int:
        """Возвращает лимит тем для облака тегов."""
        return int(self.app.get("cloud_display_limit", 100))  # type: ignore[return-value]

    @property
    def database(self) -> dict[str, Any]:
        """Возвращает настройки базы данных."""
        return self._data.get("database", {})  # type: ignore[no-any-return]  # TODO: типизировать DatabaseSettings

    @property
    def vector(self) -> dict[str, Any]:
        """Возвращает настройки векторного поиска."""
        return self._data.get("vector", {})  # type: ignore[no-any-return]  # TODO: типизировать VectorSettings

    @property
    def rag(self) -> dict[str, Any]:
        """Возвращает настройки RAG."""
        return self._data.get("rag", {})  # type: ignore[no-any-return]  # TODO: типизировать RagSettings

    @property
    def telegram(self) -> dict[str, Any]:
        """Возвращает настройки Telegram."""
        return self._data.get("telegram", {})  # type: ignore[no-any-return]  # TODO: типизировать TelegramSettings

    @property
    def csv(self) -> dict:
        """Возвращает настройки CSV."""
        return self._data.get("csv", {})  # type: ignore[no-any-return]  # TODO: типизировать CsvSettings

    @property
    def processing(self) -> dict[str, Any]:
        """Возвращает настройки обработки."""
        return self._data.get("processing", {})  # type: ignore[no-any-return]  # TODO: типизировать ProcessingSettings

    @property
    def metrics(self) -> dict[str, Any]:
        """Возвращает настройки метрик."""
        return self._data.get("metrics", {})  # type: ignore[no-any-return]  # TODO: типизировать MetricsSettings

    @property
    def logging(self) -> dict[str, Any]:
        """Возвращает настройки логирования."""
        return self._data.get("logging", {})  # type: ignore[no-any-return]  # TODO: типизировать LoggingSettings

    @property
    def emojis(self) -> dict[str, Any]:
        """Возвращает маппинг emoji для типов чанков и метаданных."""
        return self._data.get("emojis", {})  # type: ignore[no-any-return]  # TODO: типизировать EmojisSettings

    @property
    def chunk_type_names(self) -> dict[str, Any]:
        """Возвращает маппинг русских названий для типов чанков."""
        return self._data.get("chunk_type_names", {})  # type: ignore[no-any-return]  # TODO: типизировать ChunkTypeNames

    @property
    def colors(self) -> dict[str, Any]:
        """Возвращает настройки цветов для чанков и сентимента."""
        return self._data.get("colors", {})  # type: ignore[no-any-return]  # TODO: типизировать ColorsSettings

    @property
    def llm(self) -> LLMSettings:
        """Возвращает настройки LLM для всех этапов."""
        data = self._data.get("llm", {})
        return LLMSettings.model_validate(data)

    @property
    def stage1_enabled(self) -> bool:
        """Включён ли первый этап обработки (базовое чанкирование)."""
        return self.llm.stage1.enabled

    @property
    def stage2_enabled(self) -> bool:
        """Включён ли второй этап обработки (детальный анализ)."""
        return self.llm.stage2.enabled

    @property
    def vector_dimension(self) -> int:
        """Возвращает размерность векторов из настроек embedding модели."""
        return self.llm.embedding.dimension

    @property
    def chunk_batch_size(self) -> int:
        """Возвращает размер батча для обработки отзывов."""
        return int(self.processing.get("chunk_batch_size", 5))  # type: ignore[return-value]  # TODO: типизировать на уровне processing

    @property
    def embedding_batch_size(self) -> int:
        """Возвращает размер батча для генерации эмбеддингов."""
        return int(self.processing.get("embedding_batch_size", 1))  # type: ignore[return-value]  # TODO: типизировать на уровне processing

    @property
    def embedding(self) -> dict:
        """Возвращает настройки эмбеддингов."""
        return self._data.get("embedding", {})  # type: ignore[no-any-return]  # TODO: типизировать EmbeddingSettings

    @property
    def batch_processing(self) -> dict[str, Any]:
        """Возвращает настройки динамического батчинга."""
        return self._data.get("batch_processing", {})  # type: ignore[no-any-return]

    @property
    def max_batch_tokens(self) -> int:
        """
        Возвращает максимальное количество токенов в одном батче.

        Включает: overhead (system + template + schema) + тексты ответов + reserve.
        """
        return int(self.batch_processing.get("max_batch_tokens", 12000))

    @property
    def reserve_tokens_for_response(self) -> int:
        """Возвращает резерв токенов для ответа LLM (completion tokens)."""
        return int(self.batch_processing.get("reserve_tokens_for_response", 4000))

    @property
    def stage2_max_batch_tokens(self) -> int:
        """Возвращает максимальное количество токенов для stage2 батча."""
        return int(self.batch_processing.get("stage2_max_batch_tokens", self.max_batch_tokens))

    @property
    def stage2_reserve_tokens(self) -> int:
        """Возвращает резерв токенов для stage2 ответа LLM."""
        return int(
            self.batch_processing.get("stage2_reserve_tokens", self.reserve_tokens_for_response)
        )

    @property
    def batch_timeout_seconds(self) -> int:
        """Возвращает таймаут в секундах для flush буфера."""
        return int(self.batch_processing.get("batch_timeout_seconds", 30))

    @property
    def token_estimation_method(self) -> str:
        """
        Возвращает метод оценки токенов.

        Возможные значения:
        - "tiktoken": точный подсчёт с помощью tiktoken (рекомендуется)
        - "chars": приблизительный подсчёт по количеству символов (для отладки)
        """
        return str(self.batch_processing.get("token_estimation_method", "tiktoken"))

    @property
    def celery(self) -> dict:
        """Возвращает настройки Celery."""
        return self._data.get("celery", {})  # type: ignore[no-any-return]

    @property
    def celery_worker_concurrency(self) -> int:
        """Возвращает количество параллельных воркеров Celery."""
        return int(self.celery.get("worker_concurrency", 4))

    @property
    def celery_worker_prefetch_multiplier(self) -> int:
        """Возвращает коэффициент предварительной загрузки задач Celery."""
        return int(self.celery.get("worker_prefetch_multiplier", 4))

    @property
    def cors(self) -> dict[str, Any]:
        """Возвращает настройки CORS."""
        return self._data.get("cors", {})  # type: ignore[no-any-return]

    @property
    def cors_allowed_origins(self) -> list[str]:
        """Возвращает список разрешённых CORS origins."""
        return list(self.cors.get("allowed_origins", ["*"]))  # type: ignore[return-value]

    @property
    def reranker(self) -> dict[str, Any]:
        """Возвращает настройки реранкера."""
        return self._data.get("reranker", {})  # type: ignore[no-any-return]


@lru_cache
def get_settings() -> Settings:
    """
    Возвращает кэшированный экземпляр настроек.

    Returns:
        Settings: Экземпляр настроек из переменных окружения.
    """
    return Settings()


@lru_cache
def get_app_settings() -> AppSettings:
    """
    Возвращает кэшированный экземпляр YAML настроек.

    Returns:
        AppSettings: Экземпляр настроек из YAML файлов.
    """
    return AppSettings()
