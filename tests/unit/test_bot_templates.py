"""Тесты загрузчика шаблонов и сообщений бота."""

from unittest.mock import patch

import pytest


class TestGetBotMessages:
    """Тесты функции get_bot_messages."""

    def test_loads_from_yaml(self):
        """Тест: сообщения загружаются из YAML."""
        from app.bot.templates import get_bot_messages

        messages = get_bot_messages()
        assert isinstance(messages, dict)
        assert "errors" in messages

    def test_returns_cached_value(self):
        """Тест: повторный вызов возвращает кэшированное значение."""
        from app.bot import templates

        # Сбросим кэш
        templates._bot_messages = None

        first = templates.get_bot_messages()
        second = templates.get_bot_messages()

        assert first is second
        templates._bot_messages = None


class TestRenderBotTemplate:
    """Тесты функции render_bot_template."""

    def test_render_raises_not_found(self):
        """Тест: несуществующий шаблон вызывает TemplateNotFound."""
        from jinja2.exceptions import TemplateNotFound

        from app.bot.templates import render_bot_template

        with patch("app.bot.templates.get_bot_messages", return_value={"greeting": "Hi"}):
            with pytest.raises(TemplateNotFound):
                render_bot_template("nonexistent.html")
