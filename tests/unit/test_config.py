from unittest.mock import patch

import pytest

from app.core.config import AppSettings, Settings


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
    ef_search: 64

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

processing:
  chunk_batch_size: 50
  embedding_batch_size: 100
  celery_concurrency: 8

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
        assert app_settings.rag["top_k"] == 20
        assert app_settings.telegram["commands"]["help"] == "Помощь"
        assert app_settings.csv["encoding"] == "utf-16"
        assert app_settings.processing["celery_concurrency"] == 8
        assert app_settings.metrics["enabled"] is False
        assert app_settings.logging["level"] == "DEBUG"

    def test_defaults_when_no_file(self, tmp_path):
        app_settings = AppSettings(str(tmp_path / "nonexistent.yaml"))

        assert app_settings.app.get("name") is None
        assert app_settings.database.get("pool_size") is None
        assert app_settings.vector.get("dimension") is None

    def test_load_from_yaml_file_not_found(self, tmp_path):
        """Тест: файл не найден - используются пустые настройки."""
        app_settings = AppSettings(str(tmp_path / "nonexistent.yaml"))

        assert app_settings.app == {}
        assert app_settings.database == {}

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


class TestAppSettingsEmbedding:
    """Tests for embedding-related settings."""

    def test_embedding_config(self, tmp_path):
        """Тест: настройки эмбеддингов."""
        yaml_content = """
app:
  name: Test

embedding:
  use_instruction_prefix: true
  chunk_instructions:
    praise: "This is praise."
    problem: "This is problem."
  question_instruction: "Find relevant."

processing:
  chunking_model: "deepseek/deepseek-r1"
  chunking_reasoning_effort: "high"
  chunk_batch_size: 10
  embedding_batch_size: 32
"""
        config_file = tmp_path / "settings.yaml"
        config_file.write_text(yaml_content)

        app_settings = AppSettings(str(config_file))

        assert app_settings.embedding["use_instruction_prefix"] is True
        assert app_settings.embedding["chunk_instructions"]["praise"] == "This is praise."
        assert app_settings.embedding["question_instruction"] == "Find relevant."

    def test_chunking_model_defaults(self, tmp_path):
        """Тест: значения по умолчанию для chunking модели."""
        yaml_content = """
app:
  name: Test
"""
        config_file = tmp_path / "settings.yaml"
        config_file.write_text(yaml_content)

        app_settings = AppSettings(str(config_file))

        assert app_settings.chunking_model == "deepseek/deepseek-chat"
        assert app_settings.chunking_reasoning_effort == "medium"
        assert app_settings.chunk_batch_size == 5
        assert app_settings.embedding_batch_size == 1

    def test_chunking_model_configured(self, tmp_path):
        """Тест: настроенная chunking модель."""
        yaml_content = """
app:
  name: Test

processing:
  chunking_model: "deepseek/deepseek-r1"
  chunking_reasoning_effort: "low"
  chunk_batch_size: 10
  embedding_batch_size: 64
"""
        config_file = tmp_path / "settings.yaml"
        config_file.write_text(yaml_content)

        app_settings = AppSettings(str(config_file))

        assert app_settings.chunking_model == "deepseek/deepseek-r1"
        assert app_settings.chunking_reasoning_effort == "low"
        assert app_settings.chunk_batch_size == 10
        assert app_settings.embedding_batch_size == 64
