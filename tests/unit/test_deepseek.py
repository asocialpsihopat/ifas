"""
Тесты для провайдера DeepSeek.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestDeepSeekProvider:
    """Тесты для DeepSeek провайдера."""

    @pytest.mark.asyncio
    async def test_provider_initialization(self):
        """Тест инициализации провайдера с параметрами."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://api.deepseek.com"
            mock_settings.return_value.openai_model = "deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "deepseek-embedding"
            mock_settings.return_value.openai_embedding_dim = 1536

            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI"):
                provider = DeepSeekProvider(
                    api_key="test-key",
                    base_url="https://api.deepseek.com",
                    model="deepseek-chat",
                    embedding_model="deepseek-embedding",
                )

                assert provider._model == "deepseek-chat"
                assert provider._embedding_model == "deepseek-embedding"

    @pytest.mark.asyncio
    async def test_chat_with_messages(self):
        """Тест отправки сообщений в чат."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://api.deepseek.com"
            mock_settings.return_value.openai_model = "deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "deepseek-embedding"
            mock_settings.return_value.openai_embedding_dim = 1536

            from app.llm.base import ChatMessage
            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI") as mock_client_class:
                mock_client = MagicMock()
                mock_client_class.return_value = mock_client

                mock_response = MagicMock()
                mock_response.choices[0].message.content = "Test response"
                mock_response.model = "deepseek-chat"
                mock_response.usage = MagicMock()
                mock_response.usage.prompt_tokens = 10
                mock_response.usage.completion_tokens = 20
                mock_response.usage.total_tokens = 30
                mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

                provider = DeepSeekProvider(api_key="test-key")
                provider._client = mock_client

                messages = [ChatMessage(role="user", content="Hello")]
                result = await provider.chat(messages)

                assert result.content == "Test response"
                assert result.model == "deepseek-chat"

    @pytest.mark.asyncio
    async def test_embed_single_text(self):
        """Тест генерации эмбеддинга для одного текста."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://api.deepseek.com"
            mock_settings.return_value.openai_model = "deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "deepseek-embedding"
            mock_settings.return_value.openai_embedding_dim = 1536

            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI") as mock_client_class:
                mock_client = MagicMock()
                mock_client_class.return_value = mock_client

                mock_response = MagicMock()
                mock_response.data[0].embedding = [0.1, 0.2, 0.3]
                mock_client.embeddings.create = AsyncMock(return_value=mock_response)

                provider = DeepSeekProvider(api_key="test-key")
                provider._client = mock_client

                result = await provider.embed("Test text")

                assert result.embedding == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_batch_empty(self):
        """Тест генерации эмбеддингов для пустого списка."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://api.deepseek.com"
            mock_settings.return_value.openai_model = "deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "deepseek-embedding"
            mock_settings.return_value.openai_embedding_dim = 1536

            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI"):
                provider = DeepSeekProvider(api_key="test-key")

                result = await provider.embed_batch([])

                assert result == []

    @pytest.mark.asyncio
    async def test_embed_batch_multiple(self):
        """Тест генерации эмбеддингов для нескольких текстов."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://api.deepseek.com"
            mock_settings.return_value.openai_model = "deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "deepseek-embedding"
            mock_settings.return_value.openai_embedding_dim = 1536

            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI") as mock_client_class:
                mock_client = MagicMock()
                mock_client_class.return_value = mock_client

                mock_response = MagicMock()
                mock_response.data = [
                    MagicMock(embedding=[0.1, 0.2, 0.3]),
                    MagicMock(embedding=[0.4, 0.5, 0.6]),
                ]
                mock_client.embeddings.create = AsyncMock(return_value=mock_response)

                provider = DeepSeekProvider(api_key="test-key")
                provider._client = mock_client

                result = await provider.embed_batch(["Text 1", "Text 2"])

                assert len(result) == 2


class TestGetLLMProvider:
    """Тесты для фабричной функции get_llm_provider."""

    def test_get_llm_provider_returns_instance(self):
        """Тест возврата экземпляра провайдера."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://api.deepseek.com"
            mock_settings.return_value.openai_model = "deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "deepseek-embedding"
            mock_settings.return_value.openai_embedding_dim = 1536

            with patch("app.llm.deepseek.openai.AsyncOpenAI"):
                from app.llm.deepseek import get_llm_provider

                provider = get_llm_provider()

                assert provider is not None
