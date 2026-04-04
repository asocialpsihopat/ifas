"""
Тесты для провайдера DeepSeek.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from openai import RateLimitError

from app.llm.exceptions import LLMRateLimitError

from app.llm.exceptions import LLMRateLimitError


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
                mock_response.data = [MagicMock(embedding=[0.1, 0.2, 0.3])]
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
        from openai import APIConnectionError
        from openai._models import FinalRequestOptions

        from app.llm.exceptions import LLMConnectionError

        provider._client.embeddings.create = AsyncMock(
            side_effect=APIConnectionError(
                message="Connection timeout",
                request=MagicMock(spec=FinalRequestOptions, url="http://test"),
            )
        )

        with pytest.raises(LLMConnectionError):
            await provider.embed("test text")

    @pytest.mark.asyncio
    async def test_embed_raises_balance_error_on_402(self, provider):
        """Тест: embed поднимает LLMBalanceError при HTTP 402."""
        from openai import APIStatusError

        from app.llm.exceptions import LLMBalanceError

        provider._client.embeddings.create = AsyncMock(
            side_effect=APIStatusError(
                message="Insufficient balance",
                response=MagicMock(status_code=402),
                body=None,
            )
        )

        with pytest.raises(LLMBalanceError):
            await provider.embed("test text")

    @pytest.mark.asyncio
    async def test_embed_batch_raises_rate_limit_error(self, provider):
        """Тест: embed_batch поднимает LLMRateLimitError при HTTP 429."""
        from openai import APIStatusError

        from app.llm.exceptions import LLMRateLimitError

        provider._client.embeddings.create = AsyncMock(
            side_effect=APIStatusError(
                message="Rate limit exceeded",
                response=MagicMock(status_code=429),
                body=None,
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

    @pytest.mark.asyncio
    async def test_embed_retries_on_rate_limit_then_succeeds(self, provider):
        """Тест: embed делает retry при 429, затем succeeds."""
        success_response = MagicMock()
        success_response.data = [MagicMock(embedding=[0.1, 0.2, 0.3])]

        call_count = 0

        async def mock_create(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise RateLimitError(
                    message="Rate limit exceeded",
                    response=MagicMock(status_code=429),
                    body=None,
                )
            return success_response

        provider._client.embeddings.create = mock_create

        with patch("app.llm.deepseek.asyncio.sleep", new_callable=AsyncMock):
            result = await provider.embed("test text")

        assert call_count == 3
        assert result.embedding == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_batch_retries_on_rate_limit_then_succeeds(self, provider):
        """Тест: embed_batch делает retry при 429, затем succeeds."""
        success_response = MagicMock()
        success_response.data = [
            MagicMock(embedding=[0.1]),
            MagicMock(embedding=[0.2]),
        ]

        call_count = 0

        async def mock_create(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise RateLimitError(
                    message="Rate limit exceeded",
                    response=MagicMock(status_code=429),
                    body=None,
                )
            return success_response

        provider._client.embeddings.create = mock_create

        with patch("app.llm.deepseek.asyncio.sleep", new_callable=AsyncMock):
            results = await provider.embed_batch(["text1", "text2"])

        assert call_count == 2
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_embed_retries_on_rate_limit_then_succeeds(self, provider):
        """Тест: embed делает retry при 429, затем succeeds."""
        success_response = MagicMock()
        success_response.data = [MagicMock(embedding=[0.1, 0.2, 0.3])]

        call_count = 0

        async def mock_create(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise RateLimitError(
                    message="Rate limit exceeded",
                    response=MagicMock(status_code=429),
                    body=None,
                )
            return success_response

        provider._client.embeddings.create = mock_create

        with patch("app.llm.deepseek.asyncio.sleep", new_callable=AsyncMock):
            result = await provider.embed("test text")

        assert call_count == 3
        assert result.embedding == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_batch_retries_on_rate_limit_then_succeeds(self, provider):
        """Тест: embed_batch делает retry при 429, затем succeeds."""
        success_response = MagicMock()
        success_response.data = [
            MagicMock(embedding=[0.1]),
            MagicMock(embedding=[0.2]),
        ]

        call_count = 0

        async def mock_create(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise RateLimitError(
                    message="Rate limit exceeded",
                    response=MagicMock(status_code=429),
                    body=None,
                )
            return success_response

        provider._client.embeddings.create = mock_create

        with patch("app.llm.deepseek.asyncio.sleep", new_callable=AsyncMock):
            results = await provider.embed_batch(["text1", "text2"])

        assert call_count == 2
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_embed_retries_on_rate_limit_then_succeeds(self, provider):
        """Тест: embed делает retry при 429, затем succeeds."""
        success_response = MagicMock()
        success_response.data = [MagicMock(embedding=[0.1, 0.2, 0.3])]

        call_count = 0

        async def mock_create(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise RateLimitError(
                    message="Rate limit exceeded",
                    response=MagicMock(status_code=429),
                    body=None,
                )
            return success_response

        provider._client.embeddings.create = mock_create

        with patch("app.llm.deepseek.asyncio.sleep", new_callable=AsyncMock):
            result = await provider.embed("test text")

        assert call_count == 3
        assert result.embedding == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_embed_batch_retries_on_rate_limit_then_succeeds(self, provider):
        """Тест: embed_batch делает retry при 429, затем succeeds."""
        success_response = MagicMock()
        success_response.data = [
            MagicMock(embedding=[0.1]),
            MagicMock(embedding=[0.2]),
        ]

        call_count = 0

        async def mock_create(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise RateLimitError(
                    message="Rate limit exceeded",
                    response=MagicMock(status_code=429),
                    body=None,
                )
            return success_response

        provider._client.embeddings.create = mock_create

        with patch("app.llm.deepseek.asyncio.sleep", new_callable=AsyncMock):
            results = await provider.embed_batch(["text1", "text2"])

        assert call_count == 2
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_embed_raises_rate_limit_after_max_retries(self, provider):
        """Тест: embed поднимает LLMRateLimitError после исчерпания retry."""
        provider._client.embeddings.create = AsyncMock(
            side_effect=RateLimitError(
                message="Rate limit exceeded",
                response=MagicMock(status_code=429),
                body=None,
            )
        )

        with patch("app.llm.deepseek.asyncio.sleep", new_callable=AsyncMock):
            with pytest.raises(LLMRateLimitError):
                await provider.embed("test text")
