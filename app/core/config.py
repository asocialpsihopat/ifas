"""
Модуль конфигурации приложения.

Содержит классы для работы с настройками приложения из переменных окружения
и YAML-конфигурационных файлов.

Classes:
    Settings: Настройки из переменных окружения.
    AppSettings: Настройки из YAML файлов.
"""

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Настройки приложения из переменных окружения.

    Атрибуты:
        openai_api_key: API ключ для OpenAI/DeepSeek.
        openai_base_url: Базовый URL для API.
        openai_model: Название модели для чата.
        openai_embedding_model: Название модели для эмбеддингов.
        openai_embedding_dim: Размерность эмбеддингов.
        postgres_host: Хост PostgreSQL.
        postgres_port: Порт PostgreSQL.
        postgres_user: Имя пользователя PostgreSQL.
        postgres_password: Пароль PostgreSQL.
        postgres_db: Имя базы данных.
        redis_host: Хост Redis.
        redis_port: Порт Redis.
        redis_db: Номер базы данных Redis.
        celery_broker_url: URL брокера Celery.
        celery_result_backend: URL бэкенда результатов Celery.
        telegram_bot_token: Токен Telegram бота.
        admin_username: Имя администратора для HTTP Basic Auth.
        admin_password: Пароль администратора.
        app_host: Хост для запуска приложения.
        app_port: Порт для запуска приложения.
        debug: Режим отладки.
        log_level: Уровень логирования.
    """

    # OpenAI / DeepSeek API (via OpenRouter)
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(default="https://openrouter.ai/v1", alias="OPENAI_BASE_URL")
    openai_model: str = Field(default="deepseek/deepseek-chat", alias="OPENAI_MODEL")
    openai_embedding_model: str = Field(
        default="qwen/qwen3-embedding-8B", alias="OPENAI_EMBEDDING_MODEL"
    )
    openai_embedding_dim: int = Field(default=4096, alias="OPENAI_EMBEDDING_DIM")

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
    admin_password: str = Field(default="", alias="ADMIN_PASSWORD")

    # Application
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    debug: bool = Field(default=False, alias="DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # LLM Control
    llm_enabled: bool = Field(default=False, alias="LLM_ENABLED")
    llm_debug: bool = Field(default=False, alias="LLM_DEBUG")
    llm_debug_dir: str = Field(default="./debug", alias="LLM_DEBUG_DIR")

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

    class Config:
        # Pydantic настройки для загрузки из .env файла
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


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

        # Загружаем данные из YAML файла
        config_file = Path(config_path)
        if config_file.exists():
            with open(config_file) as f:
                self._data = yaml.safe_load(f) or {}

    @property
    def app(self) -> dict:
        """Возвращает настройки приложения."""
        return self._data.get("app", {})

    @property
    def database(self) -> dict:
        """Возвращает настройки базы данных."""
        return self._data.get("database", {})

    @property
    def vector(self) -> dict:
        """Возвращает настройки векторного поиска."""
        return self._data.get("vector", {})

    @property
    def rag(self) -> dict:
        """Возвращает настройки RAG."""
        return self._data.get("rag", {})

    @property
    def telegram(self) -> dict:
        """Возвращает настройки Telegram."""
        return self._data.get("telegram", {})

    @property
    def csv(self) -> dict:
        """Возвращает настройки CSV."""
        return self._data.get("csv", {})

    @property
    def processing(self) -> dict:
        """Возвращает настройки обработки."""
        return self._data.get("processing", {})

    @property
    def metrics(self) -> dict:
        """Возвращает настройки метрик."""
        return self._data.get("metrics", {})

    @property
    def logging(self) -> dict:
        """Возвращает настройки логирования."""
        return self._data.get("logging", {})

    @property
    def emojis(self) -> dict:
        """Возвращает маппинг emoji для типов чанков и метаданных."""
        return self._data.get("emojis", {})

    @property
    def chunk_type_names(self) -> dict:
        """Возвращает маппинг русских названий для типов чанков."""
        return self._data.get("chunk_type_names", {})

    @property
    def chunking_model(self) -> str:
        """Возвращает модель для разбиения на чанки."""
        return self.processing.get("chunking_model", "deepseek/deepseek-chat")

    @property
    def chunking_reasoning_effort(self) -> str:
        """Возвращает уровень усилия для reasoning модели (low/medium/high)."""
        return self.processing.get("chunking_reasoning_effort", "medium")

    @property
    def chunking_reasoning_exclude(self) -> bool:
        """Возвращает whether reasoning should be excluded from response."""
        return bool(self.processing.get("chunking_reasoning_exclude", False))

    @property
    def chunking_temperature(self) -> float:
        """Возвращает температуру для chunking модели."""
        return float(self.processing.get("chunking_temperature", 0.2))

    @property
    def chunking_max_tokens(self) -> int:
        """Возвращает максимальное количество токенов для chunking модели."""
        return int(self.processing.get("chunking_max_tokens", 16000))

    @property
    def chunking_max_completion_tokens(self) -> int | None:
        """Возвращает лимит на completion токены (без reasoning). None = без лимита."""
        value = self.processing.get("chunking_max_completion_tokens")
        return int(value) if value is not None else None

    @property
    def stage1_enabled(self) -> bool:
        """Включён ли первый этап обработки (базовое чанкирование)."""
        return bool(self.processing.get("stage1_enabled", True))

    @property
    def stage2_enabled(self) -> bool:
        """Включён ли второй этап обработки (детальный анализ)."""
        return bool(self.processing.get("stage2_enabled", True))

    @property
    def stage1_model(self) -> str:
        """Возвращает модель для первого этапа обработки."""
        return self.processing.get("stage1_model", "deepseek/deepseek-chat")

    @property
    def stage2_model(self) -> str:
        """Возвращает модель для второго этапа обработки."""
        return self.processing.get("stage2_model", "deepseek/deepseek-r1-0528")

    @property
    def stage1_temperature(self) -> float:
        """Возвращает температуру для первого этапа."""
        return float(self.processing.get("stage1_temperature", 0.3))

    @property
    def stage2_temperature(self) -> float:
        """Возвращает температуру для второго этапа."""
        return float(self.processing.get("stage2_temperature", 0.5))

    @property
    def stage1_max_tokens(self) -> int:
        """Возвращает максимальное количество токенов для первого этапа."""
        return int(self.processing.get("stage1_max_tokens", 16384))

    @property
    def stage2_max_tokens(self) -> int:
        """Возвращает максимальное количество токенов для второго этапа."""
        return int(self.processing.get("stage2_max_tokens", 16384))

    @property
    def stage1_max_completion_tokens(self) -> int | None:
        """Возвращает лимит на completion токены для первого этапа."""
        value = self.processing.get("stage1_max_completion_tokens")
        return int(value) if value is not None else None

    @property
    def stage2_max_completion_tokens(self) -> int | None:
        """Возвращает лимит на completion токены для второго этапа."""
        value = self.processing.get("stage2_max_completion_tokens")
        return int(value) if value is not None else None

    @property
    def stage1_reasoning_effort(self) -> str:
        """Возвращает уровень reasoning для первого этапа."""
        return self.processing.get("stage1_reasoning_effort", "low")

    @property
    def stage2_reasoning_effort(self) -> str:
        """Возвращает уровень reasoning для второго этапа."""
        return self.processing.get("stage2_reasoning_effort", "high")

    @property
    def chunk_batch_size(self) -> int:
        """Возвращает размер батча для обработки отзывов."""
        return self.processing.get("chunk_batch_size", 5)

    @property
    def embedding_batch_size(self) -> int:
        """Возвращает размер батча для генерации эмбеддингов."""
        return self.processing.get("embedding_batch_size", 1)

    @property
    def embedding(self) -> dict:
        """Возвращает настройки эмбеддингов."""
        return self._data.get("embedding", {})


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
