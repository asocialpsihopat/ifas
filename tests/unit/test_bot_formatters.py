"""Tests for bot formatters (render_scale, format_topics_message)."""

from unittest.mock import MagicMock, patch

import pytest

from app.bot.handlers import format_topics_message, render_scale


class TestRenderScale:
    """Tests for render_scale function."""

    def test_render_scale_length_always_7(self):
        """Длина всегда ровно 7 символов."""
        test_values = [-1.0, -0.67, -0.33, 0.0, 0.33, 0.67, 1.0]
        for sentiment in test_values:
            result = render_scale(sentiment)
            assert len(result) == 7, f"sentiment={sentiment}, result={result!r}, len={len(result)}"

    def test_render_scale_negative_left(self):
        """Для -1.0 emoji в начале (слева)."""
        result = render_scale(-1.0)
        assert result[0] == "🔴"
        assert result[-1] == "─"

    def test_render_scale_near_negative_left(self):
        """Для -0.67 emoji слева от центра."""
        result = render_scale(-0.67)
        assert result[0] == "─"
        assert result[1] == "🔴"

    def test_render_scale_neutral_center(self):
        """Для 0.0 emoji в середине."""
        result = render_scale(0.0)
        assert result[3] == "⚪"
        assert result[0] == "─"
        assert result[-1] == "─"

    def test_render_scale_near_positive_right(self):
        """Для 0.67 emoji справа от центра."""
        result = render_scale(0.67)
        assert result[-1] == "─"
        assert result[-2] == "🟢"

    def test_render_scale_positive_right(self):
        """Для 1.0 emoji в конце (справа)."""
        result = render_scale(1.0)
        assert result[-1] == "🟢"
        assert result[0] == "─"

    def test_render_scale_negative_emoji(self):
        """Отрицательный сентимент использует красный emoji."""
        for sentiment in [-1.0, -0.8, -0.3, -0.1]:
            result = render_scale(sentiment)
            assert "🔴" in result
            assert "🟢" not in result

    def test_render_scale_positive_emoji(self):
        """Положительный сентимент использует зелёный emoji."""
        for sentiment in [1.0, 0.8, 0.3, 0.1]:
            result = render_scale(sentiment)
            assert "🟢" in result
            assert "🔴" not in result

    def test_render_scale_neutral_emoji(self):
        """Нейтральный сентимент использует белый emoji."""
        for sentiment in [0.0]:
            result = render_scale(sentiment)
            assert "⚪" in result


@pytest.fixture
def mock_settings():
    """Mock app settings with emojis."""
    mock = MagicMock()
    mock.emojis = {
        "praise": "👏",
        "problem": "😡",
        "proposal": "💡",
        "solution": "💭",
        "vibe": "✨",
        "first_time_yes": "🌟",
        "first_time_no": "🔄",
    }
    mock.telegram = {
        "max_topics_per_message": 50,
        "scale_positions": 6,
    }
    return mock


@pytest.mark.asyncio
class TestFormatTopicsMessage:
    """Tests for format_topics_message function."""

    async def test_format_topics_with_parentheses(self, mock_settings):
        """Скобки вокруг разбивки по типам."""
        topics = [
            {
                "topic": "Тест",
                "total": 4,
                "praise": 0,
                "problem": 1,
                "proposal": 0,
                "solution": 0,
                "vibe": 3,
                "total_median_sentiment": 0.5,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics)
        assert "(👏 0; 😡 1; 💭 0; 💡 0; ✨ 3)" in result

    async def test_format_topics_header(self, mock_settings):
        """Заголовок с общим количеством тем и упоминаний."""
        topics = [
            {
                "topic": "Тема1",
                "total": 10,
                "praise": 5,
                "problem": 3,
                "proposal": 2,
                "solution": 0,
                "vibe": 0,
                "total_median_sentiment": 0.5,
            },
            {
                "topic": "Тема2",
                "total": 5,
                "praise": 2,
                "problem": 1,
                "proposal": 1,
                "solution": 0,
                "vibe": 1,
                "total_median_sentiment": -0.3,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics)
        assert "Всего тем: <b>2</b>" in result
        assert "Всего упоминаний: <b>15</b>" in result

    async def test_format_topics_legend(self, mock_settings):
        """Легенда в конце вывода (только когда show_scale=True)."""
        topics = [
            {
                "topic": "Тема",
                "total": 1,
                "praise": 1,
                "problem": 0,
                "proposal": 0,
                "solution": 0,
                "vibe": 0,
                "total_median_sentiment": 0.0,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics)
        assert "Легенда:" in result
        assert "🔴 негатив" in result
        assert "⚪ нейтрально" in result
        assert "🟢 позитив" in result

    async def test_format_topics_no_legend_when_scale_hidden(self, mock_settings):
        """Легенда НЕ показывается когда show_scale=False."""
        topics = [
            {
                "topic": "Идея",
                "total": 3,
                "praise": 0,
                "problem": 0,
                "proposal": 3,
                "solution": 0,
                "vibe": 0,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, show_scale=False)
        assert "Легенда:" not in result

    async def test_format_topics_empty(self, mock_settings):
        """Пустой список тем."""
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message([])
        assert result == "Нет данных"

    async def test_format_topics_limit(self, mock_settings):
        """Лимит количества тем."""
        topics = [
            {
                "topic": f"Тема{i}",
                "total": 1,
                "praise": 0,
                "problem": 0,
                "proposal": 0,
                "solution": 0,
                "vibe": 0,
                "total_median_sentiment": 0.0,
            }
            for i in range(20)
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, limit=5)
        assert "и ещё 15 тем" in result

    async def test_format_topics_with_sentiment(self, mock_settings):
        """Формат с шкалой сентимента для похвалы/проблем."""
        topics = [
            {"topic": "Проблема", "total": 5, "median_sentiment": -0.65},
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, include_sentiment=True)
        assert "Проблема" in result
        assert "🔴" in result

    async def test_format_topics_no_scale(self, mock_settings):
        """Формат без шкалы для идей/философии."""
        topics = [
            {
                "topic": "Идея",
                "total": 3,
                "praise": 0,
                "problem": 0,
                "proposal": 3,
                "solution": 0,
                "vibe": 0,
            },
        ]
        with patch("app.bot.handlers.get_app_settings", return_value=mock_settings):
            result = await format_topics_message(topics, show_scale=False)
        assert "Идея" in result
        assert "<b>3</b>" in result
        assert "med=" not in result
