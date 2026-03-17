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
            mock_settings.return_value.openai_base_url = "https://openrouter.ai/v1"
            mock_settings.return_value.openai_model = "deepseek/deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "qwen/qwen3-embedding-8B"
            mock_settings.return_value.openai_embedding_dim = 1024

            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI"):
                provider = DeepSeekProvider(
                    api_key="test-key",
                    base_url="https://openrouter.ai/v1",
                    model="deepseek/deepseek-chat",
                    embedding_model="qwen/qwen3-embedding-8B",
                )

                assert provider._model == "deepseek/deepseek-chat"
                assert provider._embedding_model == "qwen/qwen3-embedding-8B"

    @pytest.mark.asyncio
    async def test_chat_with_messages(self):
        """Тест отправки сообщений в чат."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://openrouter.ai/v1"
            mock_settings.return_value.openai_model = "deepseek/deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "qwen/qwen3-embedding-8B"
            mock_settings.return_value.openai_embedding_dim = 1024

            from app.llm.base import ChatMessage
            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI") as mock_client_class:
                mock_client = MagicMock()
                mock_client_class.return_value = mock_client

                mock_response = MagicMock()
                mock_response.choices[0].message.content = "Test response"
                mock_response.model = "deepseek/deepseek-chat"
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
                assert result.model == "deepseek/deepseek-chat"

    @pytest.mark.asyncio
    async def test_embed_single_text(self):
        """Тест генерации эмбеддинга для одного текста."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://openrouter.ai/v1"
            mock_settings.return_value.openai_model = "deepseek/deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "qwen/qwen3-embedding-8B"
            mock_settings.return_value.openai_embedding_dim = 4096

            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI") as mock_client_class:
                mock_client = MagicMock()
                mock_client_class.return_value = mock_client

                mock_response = MagicMock()
                mock_response.json.return_value = {"data": [{"embedding": [0.1, 0.2, 0.3]}]}
                mock_response.raise_for_status = MagicMock()
                mock_client.post = AsyncMock(return_value=mock_response)

                provider = DeepSeekProvider(api_key="test-key")
                provider._embedding_client = mock_client

                result = await provider.embed("Test text")

                assert result.embedding == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_batch_empty(self):
        """Тест генерации эмбеддингов для пустого списка."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://openrouter.ai/v1"
            mock_settings.return_value.openai_model = "deepseek/deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "qwen/qwen3-embedding-8B"
            mock_settings.return_value.openai_embedding_dim = 1024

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
            mock_settings.return_value.openai_base_url = "https://openrouter.ai/v1"
            mock_settings.return_value.openai_model = "deepseek/deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "qwen/qwen3-embedding-8B"
            mock_settings.return_value.openai_embedding_dim = 4096

            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI") as mock_client_class:
                mock_client = MagicMock()
                mock_client_class.return_value = mock_client

                mock_response = MagicMock()
                mock_response.json.return_value = {
                    "data": [
                        {"embedding": [0.1, 0.2, 0.3]},
                        {"embedding": [0.4, 0.5, 0.6]},
                    ]
                }
                mock_response.raise_for_status = MagicMock()
                mock_client.post = AsyncMock(return_value=mock_response)

                provider = DeepSeekProvider(api_key="test-key")
                provider._embedding_client = mock_client

                result = await provider.embed_batch(["Text 1", "Text 2"])

                assert len(result) == 2


class TestGetLLMProvider:
    """Тесты для фабричной функции get_llm_provider."""

    def test_get_llm_provider_returns_instance(self):
        """Тест возврата экземпляра провайдера."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://openrouter.ai/v1"
            mock_settings.return_value.openai_model = "deepseek/deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "qwen/qwen3-embedding-8B"
            mock_settings.return_value.openai_embedding_dim = 1024

            with patch("app.llm.deepseek.openai.AsyncOpenAI"):
                from app.llm.deepseek import get_llm_provider

                provider = get_llm_provider()

                assert provider is not None


class TestDeepSeekProviderErrorHandling:
    """Тесты для обработки ошибок в DeepSeek провайдере."""

    @pytest.fixture
    def provider(self):
        """Фикстура для создания провайдера с замоканным клиентом."""
        with patch("app.llm.deepseek.get_settings") as mock_settings:
            mock_settings.return_value.openai_api_key = "test-key"
            mock_settings.return_value.openai_base_url = "https://openrouter.ai/v1"
            mock_settings.return_value.openai_model = "deepseek/deepseek-chat"
            mock_settings.return_value.openai_embedding_model = "qwen/qwen3-embedding-8B"
            mock_settings.return_value.openai_embedding_dim = 4096

            from app.llm.deepseek import DeepSeekProvider

            with patch("app.llm.deepseek.openai.AsyncOpenAI") as mock_client_class:
                mock_client = MagicMock()
                mock_client_class.return_value = mock_client
                provider = DeepSeekProvider(api_key="test-key")
                provider._client = mock_client

                mock_embedding_client = MagicMock()
                provider._embedding_client = mock_embedding_client

                return provider

    @pytest.mark.asyncio
    async def test_chat_raises_balance_error_on_402(self, provider):
        """Тест: chat поднимает LLMBalanceError при HTTP 402."""
        from openai import APIStatusError

        from app.llm.base import ChatMessage
        from app.llm.exceptions import LLMBalanceError

        provider._client.chat.completions.create = AsyncMock(
            side_effect=APIStatusError(
                message="Insufficient balance",
                response=MagicMock(status_code=402),
                body=None,
            )
        )

        with pytest.raises(LLMBalanceError):
            await provider.chat([ChatMessage(role="user", content="test")])

    @pytest.mark.asyncio
    async def test_chat_raises_rate_limit_error_on_429(self, provider):
        """Тест: chat поднимает LLMRateLimitError при HTTP 429."""
        from openai import APIStatusError

        from app.llm.base import ChatMessage
        from app.llm.exceptions import LLMRateLimitError

        provider._client.chat.completions.create = AsyncMock(
            side_effect=APIStatusError(
                message="Rate limit exceeded",
                response=MagicMock(status_code=429),
                body=None,
            )
        )

        with pytest.raises(LLMRateLimitError):
            await provider.chat([ChatMessage(role="user", content="test")])

    @pytest.mark.asyncio
    async def test_chat_raises_auth_error_on_401(self, provider):
        """Тест: chat поднимает LLMAuthenticationError при HTTP 401."""
        from openai import APIStatusError

        from app.llm.base import ChatMessage
        from app.llm.exceptions import LLMAuthenticationError

        provider._client.chat.completions.create = AsyncMock(
            side_effect=APIStatusError(
                message="Authentication failed",
                response=MagicMock(status_code=401),
                body=None,
            )
        )

        with pytest.raises(LLMAuthenticationError):
            await provider.chat([ChatMessage(role="user", content="test")])

    @pytest.mark.asyncio
    async def test_chat_raises_server_error_on_500(self, provider):
        """Тест: chat поднимает LLMServerError при HTTP 500."""
        from openai import APIStatusError

        from app.llm.base import ChatMessage
        from app.llm.exceptions import LLMServerError

        provider._client.chat.completions.create = AsyncMock(
            side_effect=APIStatusError(
                message="Internal server error",
                response=MagicMock(status_code=500),
                body=None,
            )
        )

        with pytest.raises(LLMServerError):
            await provider.chat([ChatMessage(role="user", content="test")])

    @pytest.mark.asyncio
    async def test_chat_raises_server_error_on_503(self, provider):
        """Тест: chat поднимает LLMServerError при HTTP 503."""
        from openai import APIStatusError

        from app.llm.base import ChatMessage
        from app.llm.exceptions import LLMServerError

        provider._client.chat.completions.create = AsyncMock(
            side_effect=APIStatusError(
                message="Service unavailable",
                response=MagicMock(status_code=503),
                body=None,
            )
        )

        with pytest.raises(LLMServerError):
            await provider.chat([ChatMessage(role="user", content="test")])

    @pytest.mark.asyncio
    async def test_embed_raises_connection_error(self, provider):
        """Тест: embed поднимает LLMConnectionError при ошибке подключения."""
        import httpx

        from app.llm.exceptions import LLMConnectionError

        provider._embedding_client.post = AsyncMock(
            side_effect=httpx.RequestError("Connection timeout")
        )

        with pytest.raises(LLMConnectionError):
            await provider.embed("test text")

    @pytest.mark.asyncio
    async def test_embed_raises_balance_error_on_402(self, provider):
        """Тест: embed поднимает LLMBalanceError при HTTP 402."""
        import httpx

        from app.llm.exceptions import LLMBalanceError

        mock_response = MagicMock()
        mock_response.status_code = 402
        provider._embedding_client.post = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                message="Insufficient balance",
                request=MagicMock(),
                response=mock_response,
            )
        )

        with pytest.raises(LLMBalanceError):
            await provider.embed("test text")

    @pytest.mark.asyncio
    async def test_embed_batch_raises_rate_limit_error(self, provider):
        """Тест: embed_batch поднимает LLMRateLimitError при HTTP 429."""
        import httpx

        from app.llm.exceptions import LLMRateLimitError

        mock_response = MagicMock()
        mock_response.status_code = 429
        provider._embedding_client.post = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                message="Rate limit exceeded",
                request=MagicMock(),
                response=mock_response,
            )
        )

        with pytest.raises(LLMRateLimitError):
            await provider.embed_batch(["text1", "text2"])

    @pytest.mark.asyncio
    async def test_chat_error_preserves_original_exception(self, provider):
        """Тест: кастомное исключение сохраняет связь с оригинальной ошибкой."""
        from openai import APIStatusError

        from app.llm.base import ChatMessage
        from app.llm.exceptions import LLMBalanceError

        original_error = APIStatusError(
            message="Insufficient balance",
            response=MagicMock(status_code=402),
            body=None,
        )
        provider._client.chat.completions.create = AsyncMock(side_effect=original_error)

        with pytest.raises(LLMBalanceError) as exc_info:
            await provider.chat([ChatMessage(role="user", content="test")])

        assert exc_info.value.__cause__ is original_error
