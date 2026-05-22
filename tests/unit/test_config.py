from unittest.mock import patch

import pytest

from app.core.config import AppConfig, AppSettings, DatabaseConfig, Settings


class TestSettings:
    @patch.dict(
        "os.environ",
        {
            "OPENAI_API_KEY": "test_key",
            "POSTGRES_PASSWORD": "test_pass",
            "TELEGRAM_BOT_TOKEN": "test_token",
            "ADMIN_PASSWORD": "admin_pass",
        },
    )
    def test_settings_from_env(self):
        settings = Settings()

        assert settings.openai_api_key == "test_key"
        assert settings.postgres_password == "test_pass"
        assert settings.telegram_bot_token == "test_token"
        assert settings.admin_password == "admin_pass"

    @patch.dict(
        "os.environ",
        {
            "POSTGRES_USER": "user",
            "POSTGRES_PASSWORD": "pass",
            "POSTGRES_HOST": "localhost",
            "POSTGRES_PORT": "5432",
            "POSTGRES_DB": "testdb",
        },
    )
    def test_database_url(self):
        settings = Settings()

        assert settings.database_url == "postgresql+asyncpg://user:pass@localhost:5432/testdb"
        assert settings.database_url_sync == "postgresql://user:pass@localhost:5432/testdb"

    @patch.dict(
        "os.environ",
        {
            "REDIS_HOST": "redishost",
            "REDIS_PORT": "6380",
            "REDIS_DB": "2",
        },
    )
    def test_redis_url(self):
        settings = Settings()

        assert settings.redis_url == "redis://redishost:6380/2"


class TestAppSettings:
    def test_load_from_yaml(self, tmp_path):
        yaml_content = """
app:
  name: Test App
  version: 1.0.0
  debug: true
  host: "127.0.0.1"
  port: 9000

database:
  pool_size: 5
  max_overflow: 10

vector:
  dimension: 2048
  index_type: "hnsw"
  hnsw:
    m: 32
    ef_construction: 128
    ef_search: 200

rag:
  top_k: 20
  conversation_history_limit: 10

telegram:
  commands:
    help: "Помощь"

csv:
  encoding: "utf-16"
  delimiter: ";"
  batch_size: 100

metrics:
  enabled: false
  endpoint: "/metrics"

logging:
  format: "text"
  level: "DEBUG"
"""
        config_file = tmp_path / "settings.yaml"
        config_file.write_text(yaml_content)

        app_settings = AppSettings(str(config_file))

        assert app_settings.app["name"] == "Test App"
        assert app_settings.app["version"] == "1.0.0"
        assert app_settings.app["debug"] is True
        assert app_settings.database["pool_size"] == 5
        assert app_settings.vector["dimension"] == 2048
        assert app_settings.vector["hnsw"]["m"] == 32
        assert app_settings.vector["hnsw"]["ef_construction"] == 128
        assert app_settings.vector["hnsw"]["ef_search"] == 200
        assert app_settings.rag["top_k"] == 20
        assert app_settings.telegram["commands"]["help"] == "Помощь"
        assert app_settings.csv["encoding"] == "utf-16"
        assert app_settings.metrics["enabled"] is False
        assert app_settings.logging["level"] == "DEBUG"

    def test_defaults_when_no_file(self, tmp_path):
        app_settings = AppSettings(str(tmp_path / "nonexistent.yaml"))

        assert app_settings.app.name == "Insomnia Feedback Analysis System"
        assert app_settings.app.default_year == 2025

    def test_load_from_yaml_file_not_found(self, tmp_path):
        """Тест: файл не найден - используются настройки по умолчанию."""
        app_settings = AppSettings(str(tmp_path / "nonexistent.yaml"))

        assert isinstance(app_settings.app, AppConfig)
        assert isinstance(app_settings.database, DatabaseConfig)

    def test_load_from_yaml_invalid_yaml(self, tmp_path):
        """Тест: невалидный YAML - должно выбросить исключение."""
        import yaml

        invalid_yaml = """
app:
  name: Test App
  invalid yaml here: [,
"""
        config_file = tmp_path / "invalid.yaml"
        config_file.write_text(invalid_yaml)

        with pytest.raises(yaml.parser.ParserError):
            AppSettings(str(config_file))


class TestAppSettingsLLM:
    """Тесты для настроек LLM."""

    def test_llm_defaults(self, tmp_path):
        """Тест: значения по умолчанию для LLM."""
        yaml_content = """
app:
  name: Test
"""
        config_file = tmp_path / "settings.yaml"
        config_file.write_text(yaml_content)

        app_settings = AppSettings(str(config_file))

        assert app_settings.llm.stage1.model == "deepseek/deepseek-v4-flash"
        assert app_settings.llm.stage1.reasoning_effort == "medium"
        assert app_settings.llm.stage1.temperature == 0.3
        assert app_settings.llm.stage1.max_completion_tokens is None
        assert app_settings.llm.stage2.model == "deepseek/deepseek-v4-flash"
        assert app_settings.llm.stage2.reasoning_effort == "medium"
        assert app_settings.llm.stage2.temperature == 0.5
        assert app_settings.llm.stage2.max_completion_tokens is None

    def test_llm_override(self, tmp_path):
        """Тест: переопределение настроек LLM."""
        yaml_content = """
app:
  name: Test

llm:
  stage1:
    model: "deepseek/deepseek-v4-flash"
    reasoning_effort: "low"
    temperature: 0.2
    max_completion_tokens: 32000
  stage2:
    model: "deepseek/deepseek-v4-flash"
    reasoning_effort: "high"
    temperature: 0.7
    max_completion_tokens: 64000
  embedding:
    model: "qwen/qwen3-embedding-8B"
    dimension: 1024
"""
        config_file = tmp_path / "settings.yaml"
        config_file.write_text(yaml_content)

        app_settings = AppSettings(str(config_file))

        assert app_settings.llm.stage1.model == "deepseek/deepseek-v4-flash"
        assert app_settings.llm.stage1.reasoning_effort == "low"
        assert app_settings.llm.stage1.temperature == 0.2
        assert app_settings.llm.stage1.max_completion_tokens == 32000
        assert app_settings.llm.stage2.model == "deepseek/deepseek-v4-flash"
        assert app_settings.llm.stage2.reasoning_effort == "high"
        assert app_settings.llm.stage2.temperature == 0.7
        assert app_settings.llm.stage2.max_completion_tokens == 64000
        assert app_settings.llm.embedding.model == "qwen/qwen3-embedding-8B"
        assert app_settings.llm.embedding.dimension == 1024

    def test_provider_config(self, tmp_path):
        """Тест: опциональный provider в stage1 и stage2."""
        yaml_content = """
app:
  name: Test

llm:
  stage1:
    model: "deepseek/deepseek-v4-flash"
    provider: "deepseek"
  stage2:
    model: "deepseek/deepseek-v4-flash"
    provider: "deepseek"
  embedding:
    model: "qwen/qwen3-embedding-8B"
"""
        config_file = tmp_path / "settings.yaml"
        config_file.write_text(yaml_content)

        app_settings = AppSettings(str(config_file))

        assert app_settings.llm.stage1.model == "deepseek/deepseek-v4-flash"
        assert app_settings.llm.stage1.provider == "deepseek"
        assert app_settings.llm.stage2.provider == "deepseek"
        assert app_settings.llm.embedding.model == "qwen/qwen3-embedding-8B"
        assert app_settings.llm.embedding.provider is None
