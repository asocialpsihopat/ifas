"""Загрузчик шаблонов и сообщений для бота."""

from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

BASE_DIR = Path(__file__).parent.parent.parent
TEMPLATES_DIR = BASE_DIR / "templates" / "bot"
CONFIG_DIR = BASE_DIR / "config"

_bot_messages: dict[str, Any] | None = None


def get_bot_messages() -> dict[str, Any]:
    """Загружает сообщения бота из YAML конфига."""
    global _bot_messages
    if _bot_messages is None:
        messages_path = CONFIG_DIR / "bot_messages.yaml"
        with open(messages_path, encoding="utf-8") as f:
            _bot_messages = yaml.safe_load(f)
    return _bot_messages


def get_bot_messages_value(path: str, default: str = "") -> str:
    """Получает значение из конфига по пути (например, 'help.intro')."""
    messages = get_bot_messages()
    keys = path.split(".")
    value = messages
    for key in keys:
        if isinstance(value, dict):
            value = value.get(key)
        else:
            return default
    return value if value else default


env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=select_autoescape(["html", "xml"]),
)


def render_bot_template(template_name: str, **kwargs: Any) -> str:
    """Рендерит шаблон бота с переданными параметрами."""
    template = env.get_template(template_name)
    messages = get_bot_messages()
    return template.render(messages=messages, **kwargs)
