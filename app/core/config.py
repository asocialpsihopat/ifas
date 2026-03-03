import os
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(default="https://api.deepseek.com/v1", alias="OPENAI_BASE_URL")
    openai_model: str = Field(default="deepseek-chat", alias="OPENAI_MODEL")
    openai_embedding_model: str = Field(default="text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL")
    openai_embedding_dim: int = Field(default=1536, alias="OPENAI_EMBEDDING_DIM")

    postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_user: str = Field(default="ifas", alias="POSTGRES_USER")
    postgres_password: str = Field(default="", alias="POSTGRES_PASSWORD")
    postgres_db: str = Field(default="ifas", alias="POSTGRES_DB")

    redis_host: str = Field(default="localhost", alias="REDIS_HOST")
    redis_port: int = Field(default=6379, alias="REDIS_PORT")
    redis_db: int = Field(default=0, alias="REDIS_DB")

    celery_broker_url: str = Field(default="", alias="CELERY_BROKER_URL")
    celery_result_backend: str = Field(default="", alias="CELERY_RESULT_BACKEND")

    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")

    admin_username: str = Field(default="admin", alias="ADMIN_USERNAME")
    admin_password: str = Field(default="", alias="ADMIN_PASSWORD")

    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    debug: bool = Field(default=False, alias="DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def database_url(self) -> str:
        return f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @property
    def database_url_sync(self) -> str:
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


class AppSettings:
    def __init__(self, config_path: str = "config/settings.yaml"):
        self._config_path = config_path
        self._data = {}
        if Path(config_path).exists():
            with open(config_path) as f:
                self._data = yaml.safe_load(f) or {}

    @property
    def app(self) -> dict:
        return self._data.get("app", {})

    @property
    def database(self) -> dict:
        return self._data.get("database", {})

    @property
    def vector(self) -> dict:
        return self._data.get("vector", {})

    @property
    def rag(self) -> dict:
        return self._data.get("rag", {})

    @property
    def telegram(self) -> dict:
        return self._data.get("telegram", {})

    @property
    def csv(self) -> dict:
        return self._data.get("csv", {})

    @property
    def processing(self) -> dict:
        return self._data.get("processing", {})

    @property
    def metrics(self) -> dict:
        return self._data.get("metrics", {})

    @property
    def logging(self) -> dict:
        return self._data.get("logging", {})


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_app_settings() -> AppSettings:
    return AppSettings()
