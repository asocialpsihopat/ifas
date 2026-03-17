"""
Тест конфигурации Alembic.

Проверяет что alembic настроен корректно.
"""

import os
from configparser import ConfigParser
from pathlib import Path


def test_alembic_ini_exists():
    """Проверяет что alembic.ini существует."""
    assert Path("alembic.ini").exists()


def test_alembic_migrations_folder_exists():
    """Проверяет что папка миграций существует."""
    assert Path("alembic_migrations").exists()
    assert Path("alembic_migrations/env.py").exists()


def test_alembic_migrations_have_version_files():
    """Проверяет что есть файлы миграций."""
    versions = Path("alembic_migrations/versions").glob("*.py")
    versions = [v for v in versions if v.name != "__init__.py"]
    assert len(versions) > 0, "No migration files found"


def test_alembic_script_location():
    """Проверяет что script_location указывает на alembic_migrations."""
    config = ConfigParser()
    config.read("alembic.ini")
    assert config.get("alembic", "script_location") == "alembic_migrations"


def test_database_url_env():
    """Проверяет что DATABASE_URL установлен или есть значение по умолчанию."""
    url = os.getenv("DATABASE_URL")
    assert url is not None or Path(".env").exists()


def test_initial_migration_has_all_tables():
    """Проверяет что в миграции есть все нужные таблицы."""
    migration_file = Path("alembic_migrations/versions/002_initial_schema.py")
    content = migration_file.read_text()

    tables = [
        "raw_feedbacks",
        "feedbacks",
        "chunks",
        "problem_solution_mappings",
        "questions",
    ]

    for table in tables:
        assert table in content, f"Table {table} not found in migration"


def test_initial_migration_creates_vector_extension():
    """Проверяет что миграция создаёт расширение vector."""
    migration_file = Path("alembic_migrations/versions/002_initial_schema.py")
    content = migration_file.read_text()

    assert "CREATE EXTENSION IF NOT EXISTS vector" in content
