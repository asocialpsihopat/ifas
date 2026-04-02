"""
Тесты для Telegram бота.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestConversationContext:
    """Тесты для ConversationContext."""

    @pytest.mark.asyncio
    async def test_add_message(self, mock_redis: AsyncMock):
        """Тест добавления сообщения в историю."""
        from app.bot.context import ConversationContext

        with patch("redis.asyncio.from_url", return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis

            await context.add_message(123, "Question?", "Answer.")

            mock_redis.lpush.assert_called_once()
            mock_redis.ltrim.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_history(self, mock_redis: AsyncMock):
        """Тест получения истории."""
        from app.bot.context import ConversationContext

        mock_redis.lrange = AsyncMock(return_value=["Question1|Answer1", "Question2|Answer2"])

        with patch("redis.asyncio.from_url", return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis

            history = await context.get_history(123)

            assert len(history) == 2
            assert history[0] == ("Question1", "Answer1")

    @pytest.mark.asyncio
    async def test_set_last_sources(self, mock_redis: AsyncMock):
        """Тест сохранения источников."""
        from app.bot.context import ConversationContext

        mock_redis.delete = AsyncMock()
        mock_redis.sadd = AsyncMock()
        mock_redis.expire = AsyncMock()

        with patch("redis.asyncio.from_url", return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis

            await context.set_last_sources(123, [1, 2, 3])

            mock_redis.sadd.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_last_sources(self, mock_redis: AsyncMock):
        """Тест получения источников."""
        from app.bot.context import ConversationContext

        mock_redis.smembers = AsyncMock(return_value={"1", "2", "3"})

        with patch("redis.asyncio.from_url", return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis

            sources = await context.get_last_sources(123)

            assert sorted(sources) == [1, 2, 3]


class TestBotHandlersText:
    """Тесты для текстовых констант обработчиков."""

    def test_help_text_content(self):
        """Тест наличия ключевых команд в справке."""
        with patch("app.services.rag.get_llm_provider") as mock_get_provider:
            mock_get_provider.return_value = MockLLMProvider()
            from app.bot.handlers import HELP_TEXT

        assert "/help" in HELP_TEXT
        assert "/sources" in HELP_TEXT
        assert "/feedback_" in HELP_TEXT

    def test_feedback_not_found_content(self):
        """Тест сообщения о ненайденном отзыве."""
        with patch("app.services.rag.get_llm_provider") as mock_get_provider:
            mock_get_provider.return_value = MockLLMProvider()
            from app.bot.handlers import FEEDBACK_NOT_FOUND

        assert "не найден" in FEEDBACK_NOT_FOUND

    def test_no_sources_content(self):
        """Тест сообщения об отсутствии источников."""
        with patch("app.services.rag.get_llm_provider") as mock_get_provider:
            mock_get_provider.return_value = MockLLMProvider()
            from app.bot.handlers import NO_SOURCES

        assert "не отвечал" in NO_SOURCES


class MockLLMProvider:
    """Мок провайдера LLM для тестов."""

    async def chat(self, messages, system_prompt=None, temperature=0.7):
        return MagicMock(content="Mock response")

    async def embed(self, text: str):
        return MagicMock(embedding=[0.1, 0.2, 0.3])

    async def embed_batch(self, texts: list[str]):
        return [MagicMock(embedding=[0.1, 0.2, 0.3]) for _ in texts]


class TestBotHandlersResponses:
    """Тесты для ответов обработчиков бота."""

    @pytest.mark.asyncio
    async def test_cmd_start_response(self):
        """Тест формата ответа на /start."""
        from app.bot.handlers import HELP_TEXT

        assert "Бессонница" in HELP_TEXT
        assert "/help" in HELP_TEXT

    @pytest.mark.asyncio
    async def test_help_text_contains_all_commands(self):
        """Тест что в справке указаны все команды."""
        from app.bot.handlers import HELP_TEXT

        commands = ["/help", "/sources", "/topics", "/feedback_"]
        for cmd in commands:
            assert cmd in HELP_TEXT

    @pytest.mark.asyncio
    async def test_error_messages(self):
        """Тест формата сообщений об ошибках."""
        from app.bot.handlers import FEEDBACK_NOT_FOUND, NO_SOURCES

        assert len(FEEDBACK_NOT_FOUND) > 0
        assert len(NO_SOURCES) > 0


class TestTopicFormatting:
    """Тесты для форматирования тем."""

    @pytest.mark.asyncio
    async def test_format_topics_message_basic(self):
        """Тест базового форматирования списка тем."""
        from app.bot.handlers import format_topics_message

        topics = [
            {
                "topic": "атмосфера",
                "total": 10,
                "praise": 5,
                "problem": 3,
                "proposal": 2,
                "solution": 0,
                "vibe": 0,
            },
            {
                "topic": "музыка",
                "total": 8,
                "praise": 6,
                "problem": 2,
                "proposal": 0,
                "solution": 0,
                "vibe": 0,
            },
        ]

        message = await format_topics_message(topics, show_scale=False, show_breakdown=True)

        assert "атмосфера" in message
        assert "музыка" in message
        assert "10" in message

    @pytest.mark.asyncio
    async def test_format_topics_message_empty(self):
        """Тест форматирования пустого списка тем."""
        from app.bot.handlers import format_topics_message

        message = await format_topics_message([])
        assert "Нет данных" in message

    @pytest.mark.asyncio
    async def test_format_topics_message_with_sentiment(self):
        """Тест форматирования тем с сентиментом."""
        from app.bot.handlers import format_topics_message

        topics = [
            {
                "topic": "еда",
                "total": 15,
                "praise": 10,
                "problem": 5,
                "proposal": 0,
                "solution": 0,
                "vibe": 0,
                "median_sentiment": 0.7,
            }
        ]

        message = await format_topics_message(topics, include_sentiment=True, show_scale=True)
        assert "еда" in message
        assert "🟢" in message


class TestSentimentScale:
    """Тесты для визуализации сентимента."""

    def test_render_scale_negative(self):
        """Тест шкалы для отрицательного сентимента."""
        from app.bot.handlers import render_scale

        scale = render_scale(-1.0)
        assert "🔴" in scale or "-" in scale

    def test_render_scale_neutral(self):
        """Тест шкалы для нейтрального сентимента."""
        from app.bot.handlers import render_scale

        scale = render_scale(0.0)
        assert "⚪" in scale or "-" in scale

    def test_render_scale_positive(self):
        """Тест шкалы для положительного сентимента."""
        from app.bot.handlers import render_scale

        scale = render_scale(1.0)
        assert "🟢" in scale or "+" in scale


class TestTranslitUtils:
    """Тесты для транслитерации."""

    def test_to_latin(self):
        """Тест транслитерации кириллицы в латиницу."""
        from app.utils.translit import to_latin

        result = to_latin("еда")
        assert result == "yeda"

    def test_to_cyrillic(self):
        """Тест транслитерации латиницы в кириллицу."""
        from app.utils.translit import to_cyrillic

        result = to_cyrillic("yeda")
        assert result == "еда"

    def test_translit_roundtrip(self):
        """Тест round-trip транслитерации."""
        from app.utils.translit import to_cyrillic, to_latin

        original = "атмосфера"
        transliterated = to_latin(original)
        restored = to_cyrillic(transliterated)
        assert restored == original

    def test_translit_with_special_chars(self):
        """Тест транслитерации со специальными символами."""
        from app.utils.translit import to_latin

        result = to_latin("арт-объекты")
        assert "__" in result
