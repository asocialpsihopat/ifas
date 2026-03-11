"""Tests for bot formatters (render_scale, format_topics_message)."""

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


class TestFormatTopicsMessage:
    """Tests for format_topics_message function."""

    @pytest.mark.asyncio
    async def test_format_topics_with_parentheses(self):
        """Скобки вокруг разбивки по типам."""
        topics = [
            {
                "topic": "Тест",
                "total": 4,
                "praises": 0,
                "problems": 1,
                "proposals": 0,
                "solutions": 0,
                "philosophy": 3,
                "total_median_sentiment": 0.5,
            },
        ]
        result = await format_topics_message(topics)
        assert "(👏 0, 😡 1, 💡 0, 💭 0, 🤔 3)" in result

    @pytest.mark.asyncio
    async def test_format_topics_header(self):
        """Заголовок с общим количеством тем и упоминаний."""
        topics = [
            {
                "topic": "Тема1",
                "total": 10,
                "praises": 5,
                "problems": 3,
                "proposals": 2,
                "solutions": 0,
                "philosophy": 0,
                "total_median_sentiment": 0.5,
            },
            {
                "topic": "Тема2",
                "total": 5,
                "praises": 2,
                "problems": 1,
                "proposals": 1,
                "solutions": 0,
                "philosophy": 1,
                "total_median_sentiment": -0.3,
            },
        ]
        result = await format_topics_message(topics)
        assert "Всего тем: <b>2</b>" in result
        assert "Всего упоминаний: <b>15</b>" in result

    @pytest.mark.asyncio
    async def test_format_topics_legend(self):
        """Легенда в конце вывода (только когда show_scale=True)."""
        topics = [
            {
                "topic": "Тема",
                "total": 1,
                "praises": 1,
                "problems": 0,
                "proposals": 0,
                "solutions": 0,
                "philosophy": 0,
                "total_median_sentiment": 0.0,
            },
        ]
        result = await format_topics_message(topics)
        assert "Легенда:" in result
        assert "🔴 негатив" in result
        assert "⚪ нейтрально" in result
        assert "🟢 позитив" in result

    @pytest.mark.asyncio
    async def test_format_topics_no_legend_when_scale_hidden(self):
        """Легенда НЕ показывается когда show_scale=False."""
        topics = [
            {
                "topic": "Идея",
                "total": 3,
                "praises": 0,
                "problems": 0,
                "proposals": 3,
                "solutions": 0,
                "philosophy": 0,
            },
        ]
        result = await format_topics_message(topics, show_scale=False)
        assert "Легенда:" not in result

    @pytest.mark.asyncio
    async def test_format_topics_empty(self):
        """Пустой список тем."""
        result = await format_topics_message([])
        assert result == "Нет данных"

    @pytest.mark.asyncio
    async def test_format_topics_limit(self):
        """Лимит количества тем."""
        topics = [
            {
                "topic": f"Тема{i}",
                "total": 1,
                "praises": 0,
                "problems": 0,
                "proposals": 0,
                "solutions": 0,
                "philosophy": 0,
                "total_median_sentiment": 0.0,
            }
            for i in range(20)
        ]
        result = await format_topics_message(topics, limit=5)
        assert "и ещё 15 тем" in result

    @pytest.mark.asyncio
    async def test_format_topics_with_sentiment(self):
        """Формат с med= для похвалы/проблем."""
        topics = [
            {"topic": "Проблема", "total": 5, "median_sentiment": -0.65},
        ]
        result = await format_topics_message(topics, include_sentiment=True)
        assert "med=-0.65" in result

    @pytest.mark.asyncio
    async def test_format_topics_no_scale(self):
        """Формат без шкалы для идей/философии."""
        topics = [
            {
                "topic": "Идея",
                "total": 3,
                "praises": 0,
                "problems": 0,
                "proposals": 3,
                "solutions": 0,
                "philosophy": 0,
            },
        ]
        result = await format_topics_message(topics, show_scale=False)
        assert "Идея" in result
        assert "<b>3</b>" in result
        assert "med=" not in result
