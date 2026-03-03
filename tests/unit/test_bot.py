import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestConversationContext:
    @pytest.mark.asyncio
    async def test_add_message(self):
        from app.bot.context import ConversationContext
        
        mock_redis = AsyncMock()
        mock_redis.lpush = AsyncMock()
        mock_redis.ltrim = AsyncMock()
        mock_redis.expire = AsyncMock()
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis
            
            await context.add_message(123, "Question?", "Answer.")
            
            mock_redis.lpush.assert_called_once()
            mock_redis.ltrim.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_history(self):
        from app.bot.context import ConversationContext
        
        mock_redis = AsyncMock()
        mock_redis.lrange = AsyncMock(return_value=["Question1|Answer1", "Question2|Answer2"])
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis
            
            history = await context.get_history(123)
            
            assert len(history) == 2
            assert history[0] == ("Question1", "Answer1")
            assert history[1] == ("Question2", "Answer2")

    @pytest.mark.asyncio
    async def test_set_last_sources(self):
        from app.bot.context import ConversationContext
        
        mock_redis = AsyncMock()
        mock_redis.delete = AsyncMock()
        mock_redis.sadd = AsyncMock()
        mock_redis.expire = AsyncMock()
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis
            
            await context.set_last_sources(123, [1, 2, 3])
            
            mock_redis.sadd.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_last_sources(self):
        from app.bot.context import ConversationContext
        
        mock_redis = AsyncMock()
        mock_redis.smembers = AsyncMock(return_value={"1", "2", "3"})
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis
            
            sources = await context.get_last_sources(123)
            
            assert sorted(sources) == [1, 2, 3]


class TestBotHandlers:
    def test_help_text(self):
        from app.bot.handlers import HELP_TEXT
        
        assert "/help" in HELP_TEXT
        assert "/sources" in HELP_TEXT
        assert "/feedback_" in HELP_TEXT

    def test_feedback_not_found_message(self):
        from app.bot.handlers import FEEDBACK_NOT_FOUND
        
        assert "не найден" in FEEDBACK_NOT_FOUND

    def test_no_sources_message(self):
        from app.bot.handlers import NO_SOURCES
        
        assert "не отвечал" in NO_SOURCES
