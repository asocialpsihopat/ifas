"""
Тесты для Telegram бота.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestConversationContext:
    """Тесты для ConversationContext."""
    
    @pytest.mark.asyncio
    async def test_add_message(self, mock_redis: AsyncMock):
        """Тест добавления сообщения в историю."""
        from app.bot.context import ConversationContext
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis
            
            await context.add_message(123, "Question?", "Answer.")
            
            mock_redis.lpush.assert_called_once()
            mock_redis.ltrim.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_history(self, mock_redis: AsyncMock):
        """Тест получения истории."""
        from app.bot.context import ConversationContext
        
        mock_redis.lrange = AsyncMock(
            return_value=["Question1|Answer1", "Question2|Answer2"]
        )
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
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
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis
            
            await context.set_last_sources(123, [1, 2, 3])
            
            mock_redis.sadd.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_last_sources(self, mock_redis: AsyncMock):
        """Тест получения источников."""
        from app.bot.context import ConversationContext
        
        mock_redis.smembers = AsyncMock(return_value={"1", "2", "3"})
        
        with patch('redis.asyncio.from_url', return_value=mock_redis):
            context = ConversationContext("redis://localhost:6379")
            context._redis = mock_redis
            
            sources = await context.get_last_sources(123)
            
            assert sorted(sources) == [1, 2, 3]


class TestBotHandlersText:
    """Тесты для текстовых констант обработчиков."""
    
    def test_help_text_content(self):
        """Тест наличия ключевых команд в справке."""
        with patch('app.services.rag.get_llm_provider') as mock_get_provider:
            mock_get_provider.return_value = MockLLMProvider()
            from app.bot.handlers import HELP_TEXT
        
        assert "/help" in HELP_TEXT
        assert "/sources" in HELP_TEXT
        assert "/feedback_" in HELP_TEXT

    def test_feedback_not_found_content(self):
        """Тест сообщения о ненайденном отзыве."""
        with patch('app.services.rag.get_llm_provider') as mock_get_provider:
            mock_get_provider.return_value = MockLLMProvider()
            from app.bot.handlers import FEEDBACK_NOT_FOUND
        
        assert "не найден" in FEEDBACK_NOT_FOUND

    def test_no_sources_content(self):
        """Тест сообщения об отсутствии источников."""
        with patch('app.services.rag.get_llm_provider') as mock_get_provider:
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
