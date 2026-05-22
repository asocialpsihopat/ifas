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
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class SettingsSection(BaseModel):
    """Базовый класс для всех секций AppSettings с backward-compat dict-интерфейсом.

    Позволяет legacy-коду использовать .get(key, default), obj["key"] и "key" in obj
    без переписывания всех callers. Новый код использует типизированные attribute access.
    """

    model_config = SettingsConfigDict(extra="allow")

    def get(self, key: str, default: Any = None) -> Any:
        """Backward-compat: section.get(key, default) как у dict."""
        if hasattr(self, key):
            return getattr(self, key)
        return self.model_extra.get(key, default) if self.model_extra else default

    def __getitem__(self, key: str) -> Any:
        """Backward-compat: section['key'] как у dict."""
        if hasattr(self, key):
            return getattr(self, key)
        if self.model_extra and key in self.model_extra:
            return self.model_extra[key]
        raise KeyError(key)

    def __contains__(self, key: str) -> bool:
        """Backward-compat: 'key' in section как у dict."""
        return hasattr(self, key) or (self.model_extra is not None and key in self.model_extra)

    def __iter__(self) -> Any:
        """Итерация по ключам (для Jinja2-шаблонов)."""
        return iter(self.model_dump())

    def items(self) -> Any:
        """dict-style items() (для Jinja2-шаблонов)."""
        return self.model_dump().items()


class AppConfig(SettingsSection):
    """Настройки приложения."""

    name: str = "Insomnia Feedback Analysis System"
    version: str = "0.1.0"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8000
    display_timezone: str = "Europe/Moscow"
    default_year: int = 2025
    cloud_display_limit: int = 100


class DatabaseConfig(SettingsSection):
    """Настройки подключения к БД (пул соединений)."""

    pool_size: int = 10
    max_overflow: int = 20
    pool_timeout: int = 30
    pool_recycle: int = 3600
    echo: bool = False


class HNSWConfig(SettingsSection):
    """Настройки HNSW-индекса для pgvector."""

    m: int = 32
    ef_construction: int = 128
    ef_search: int = 200


class VectorConfig(SettingsSection):
    """Настройки векторного поиска."""

    index_type: str = "hnsw"
    hnsw: HNSWConfig = Field(default_factory=HNSWConfig)


class RagConfig(SettingsSection):
    """Настройки RAG-поиска."""

    top_k: int = 10
    conversation_history_limit: int = 5
    insufficient_data_message: str = (
        "Извините, у меня недостаточно данных для ответа на этот вопрос."
    )


class TelegramConfig(SettingsSection):
    """Настройки Telegram-бота."""

    commands: dict[str, str] = Field(default_factory=lambda: {
        "help": "Показать справку",
        "sources": "Показать источники последнего ответа",
        "feedback": "Получить полный отзыв по ID",
    })
    session_ttl: int = 3600
    max_message_length: int = 4000
    scale_positions: int = 6
    topic_display_width: int = 25
    max_topics_per_message: int = 50
    topic_details_limit: int = 10000


class CsvConfig(SettingsSection):
    """Настройки CSV-загрузки."""

    encoding: str = "utf-8"
    delimiter: str = ","
    batch_size: int = 20
    questions: dict[str, str] = Field(default_factory=dict)


class ProcessingConfig(SettingsSection):
    """Настройки обработки отзывов."""

    chunk_batch_size: int = 1
    embedding_batch_size: int = 32


class BatchProcessingConfig(SettingsSection):
    """Настройки динамического батчинга."""

    max_batch_tokens: int = 32000
    reserve_tokens_for_response: int = 128000
    batch_timeout_seconds: int = 30
    stage2_max_batch_tokens: int = 50000
    stage2_reserve_tokens: int = 100000
    token_estimation_method: str = "tiktoken"


class MetricsConfig(SettingsSection):
    """Настройки Prometheus-метрик."""

    enabled: bool = True
    endpoint: str = "/metrics"


class LoggingConfig(SettingsSection):
    """Настройки логирования."""

    format: str = "json"
    level: str = "INFO"


class CorsConfig(SettingsSection):
    """Настройки CORS."""

    allowed_origins: list[str] = Field(default_factory=lambda: ["*"])


class SentimentColorsConfig(SettingsSection):
    """Цвета для сентимента."""

    positive: str = "#22c55e"
    neutral: str = "#6b7280"
    negative: str = "#ef4444"


class SentimentLabelsConfig(SettingsSection):
    """Emoji-метки для сентимента."""

    positive: str = "😍"
    neutral: str = "😐"
    negative: str = "😡"


class ChunksColorsConfig(SettingsSection):
    """Цвета для типов чанков и сентимента."""

    proposal: str = "#3b82f6"
    solution: str = "#14b8a6"
    personal: str = "#f97316"
    sentiment: SentimentColorsConfig = Field(default_factory=SentimentColorsConfig)
    sentiment_labels: SentimentLabelsConfig = Field(default_factory=SentimentLabelsConfig)


class ColorsConfig(SettingsSection):
    """Настройки цветов."""

    chunks: ChunksColorsConfig = Field(default_factory=ChunksColorsConfig)


class EmojisConfig(SettingsSection):
    """Маппинг emoji для типов чанков."""

    praise: str = "👏"
    problem: str = "😡"
    proposal: str = "💡"
    solution: str = "🛠️"
    personal: str = "💖"
    first_time_yes: str = "🌟"
    first_time_no: str = "🔄"


class ChunkTypeNamesConfig(SettingsSection):
    """Маппинг русских названий для типов чанков."""

    personal: str = "личное"
    praise: str = "похвала"
    problem: str = "проблема"
    solution: str = "решение"
    proposal: str = "предложение"


class EmbeddingConfig(SettingsSection):
    """Настройки эмбеддингов (инструкции, RRF, префиксы)."""

    use_instruction_prefix: bool = True
    chunk_instructions: dict[str, str] = Field(default_factory=lambda: {
        "praise": "This is a positive feedback or compliment about the festival.",
        "problem": "This describes a problem, complaint, or issue experienced at the festival.",
        "solution": "This suggests a solution to a problem or an idea how to improve things.",
        "proposal": "This proposes a new idea, feature, or improvement for future festivals.",
        "personal": (
            "This reflects the guest's personal relationship, feelings, "
            "and what the festival means to them."
        ),
    })
    question_instruction: str = (
        "Instruct: Given a user question about the festival, find relevant text passages "
        "from attendee feedback that directly answer or discuss the question."
    )
    rrf_k: int = 60


class CeleryConfig(SettingsSection):
    """Настройки Celery."""

    worker_concurrency: int = 1
    worker_prefetch_multiplier: int = 1


class RerankerConfig(SettingsSection):
    """Настройки реранкера."""

    enabled: bool = True
    model_name: str = "DiTy/cross-encoder-russian-msmarco"
    max_length: int = 512
    device: str = "cpu"
    threads: int = 2
    inter_op_threads: int = 1
    graph_optimization_level: str = "all"
    batch_size: int = 32
    instruction: str = (
        "Given a question about a festival, assess whether the following "
        "attendee feedback passage is relevant to answering it"
    )
    mmr: dict[str, Any] = Field(default_factory=lambda: {
        "lambda": 0.6,
        "top_k": 100,
        "preselection_top": 150,
        "length_bonus": True,
        "length_threshold": 50,
    })
    knee: dict[str, Any] = Field(default_factory=lambda: {
        "sensitivity": 0.5,
        "early_bias": 0.3,
    })


class LLMEmbeddingSettings(SettingsSection):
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


class LLMStageSettings(SettingsSection):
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


class LLMSettings(SettingsSection):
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


_S = TypeVar("_S", bound=SettingsSection)


class AppSettings:
    """
    Настройки приложения из YAML конфигурационных файлов.

    Все секции возвращают типизированные Pydantic-модели.
    Для backward compatibility секции поддерживают .get(key, default), obj["key"], "key" в obj.

    Attributes:
        _raw: Сырые данные из YAML (для отладки).
        prompts: Промпты из config/prompts.yaml.
    """

    def __init__(self, config_path: str = "config/settings.yaml"):
        self._raw: dict = {}

        config_file = Path(config_path)
        if config_file.exists():
            with open(config_file) as f:
                self._raw = yaml.safe_load(f) or {}

        # prompts загружаются отдельно
        self._prompts: dict = {}
        prompts_path = Path("config/prompts.yaml")
        if prompts_path.exists():
            with open(prompts_path) as f:
                self._prompts = yaml.safe_load(f) or {}

    @staticmethod
    def _model_or_empty(model_cls: type[_S], data: dict | None, key: str) -> _S:
        """Валидирует секцию из сырых данных или возвращает пустую модель."""
        section_data = data.get(key, {}) if data else {}
        if isinstance(section_data, dict):
            return model_cls.model_validate(section_data)
        return model_cls()

    @property
    def app(self) -> AppConfig:
        """Настройки приложения."""
        return self._model_or_empty(AppConfig, self._raw, "app")

    @property
    def default_year(self) -> int:
        """Год по умолчанию для фильтров."""
        return self.app.default_year

    @property
    def cloud_display_limit(self) -> int:
        """Лимит тем для облака тегов."""
        return self.app.cloud_display_limit

    @property
    def database(self) -> DatabaseConfig:
        """Настройки базы данных."""
        return self._model_or_empty(DatabaseConfig, self._raw, "database")

    @property
    def vector(self) -> VectorConfig:
        """Настройки векторного поиска."""
        return self._model_or_empty(VectorConfig, self._raw, "vector")

    @property
    def rag(self) -> RagConfig:
        """Настройки RAG."""
        return self._model_or_empty(RagConfig, self._raw, "rag")

    @property
    def telegram(self) -> TelegramConfig:
        """Настройки Telegram."""
        return self._model_or_empty(TelegramConfig, self._raw, "telegram")

    @property
    def csv(self) -> CsvConfig:
        """Настройки CSV."""
        return self._model_or_empty(CsvConfig, self._raw, "csv")

    @property
    def processing(self) -> ProcessingConfig:
        """Настройки обработки."""
        return self._model_or_empty(ProcessingConfig, self._raw, "processing")

    @property
    def metrics(self) -> MetricsConfig:
        """Настройки метрик."""
        return self._model_or_empty(MetricsConfig, self._raw, "metrics")

    @property
    def logging(self) -> LoggingConfig:
        """Настройки логирования."""
        return self._model_or_empty(LoggingConfig, self._raw, "logging")

    @property
    def emojis(self) -> EmojisConfig:
        """Маппинг emoji для типов чанков и метаданных."""
        return self._model_or_empty(EmojisConfig, self._raw, "emojis")

    @property
    def chunk_type_names(self) -> ChunkTypeNamesConfig:
        """Маппинг русских названий для типов чанков."""
        return self._model_or_empty(ChunkTypeNamesConfig, self._raw, "chunk_type_names")

    @property
    def colors(self) -> ColorsConfig:
        """Настройки цветов для чанков и сентимента."""
        return self._model_or_empty(ColorsConfig, self._raw, "colors")

    @property
    def llm(self) -> LLMSettings:
        """Настройки LLM для всех этапов."""
        return self._model_or_empty(LLMSettings, self._raw, "llm")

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
        """Размерность векторов из настроек embedding модели."""
        return self.llm.embedding.dimension

    @property
    def chunk_batch_size(self) -> int:
        """Размер батча для обработки отзывов."""
        return self.processing.chunk_batch_size

    @property
    def embedding_batch_size(self) -> int:
        """Размер батча для генерации эмбеддингов."""
        return self.processing.embedding_batch_size

    @property
    def embedding(self) -> EmbeddingConfig:
        """Настройки эмбеддингов."""
        return self._model_or_empty(EmbeddingConfig, self._raw, "embedding")

    @property
    def batch_processing(self) -> BatchProcessingConfig:
        """Настройки динамического батчинга."""
        return self._model_or_empty(BatchProcessingConfig, self._raw, "batch_processing")

    @property
    def max_batch_tokens(self) -> int:
        """Максимальное количество токенов в одном батче."""
        return self.batch_processing.max_batch_tokens

    @property
    def reserve_tokens_for_response(self) -> int:
        """Резерв токенов для ответа LLM (completion tokens)."""
        return self.batch_processing.reserve_tokens_for_response

    @property
    def stage2_max_batch_tokens(self) -> int:
        """Максимальное количество токенов для stage2 батча."""
        return self.batch_processing.stage2_max_batch_tokens

    @property
    def stage2_reserve_tokens(self) -> int:
        """Резерв токенов для stage2 ответа LLM."""
        return self.batch_processing.stage2_reserve_tokens

    @property
    def batch_timeout_seconds(self) -> int:
        """Таймаут в секундах для flush буфера."""
        return self.batch_processing.batch_timeout_seconds

    @property
    def token_estimation_method(self) -> str:
        """
        Метод оценки токенов.

        Возможные значения:
        - "tiktoken": точный подсчёт с помощью tiktoken (рекомендуется)
        - "chars": приблизительный подсчёт по количеству символов (для отладки)
        """
        return self.batch_processing.token_estimation_method

    @property
    def celery(self) -> CeleryConfig:
        """Настройки Celery."""
        return self._model_or_empty(CeleryConfig, self._raw, "celery")

    @property
    def celery_worker_concurrency(self) -> int:
        """Количество параллельных воркеров Celery."""
        return self.celery.worker_concurrency

    @property
    def celery_worker_prefetch_multiplier(self) -> int:
        """Коэффициент предварительной загрузки задач Celery."""
        return self.celery.worker_prefetch_multiplier

    @property
    def cors(self) -> CorsConfig:
        """Настройки CORS."""
        return self._model_or_empty(CorsConfig, self._raw, "cors")

    @property
    def cors_allowed_origins(self) -> list[str]:
        """Список разрешённых CORS origins."""
        return self.cors.allowed_origins

    @property
    def reranker(self) -> RerankerConfig:
        """Настройки реранкера."""
        return self._model_or_empty(RerankerConfig, self._raw, "reranker")

    @property
    def prompts(self) -> dict[str, Any]:
        """Промпты из config/prompts.yaml."""
        return self._prompts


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
