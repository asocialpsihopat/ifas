"""
Тесты для DeepSeekProvider — провайдера LLM для DeepSeek API.

Проверяют:
- Генерацию эмбеддингов (обычный и fallback пути)
- Обработку ошибок API
- Извлечение feedback IDs
- Получение номера промпта
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from openai import APIConnectionError, APIStatusError, RateLimitError

from app.db.dto import FeedbackInput


class TestDeepSeekProviderEmbed:
    """Тесты для embed и embed_batch."""

    @pytest.mark.asyncio
    async def test_embed_success(self):
        """Тест: успешная генерация эмбеддинга."""
        from app.llm.deepseek.provider import DeepSeekProvider

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [MagicMock(embedding=[0.1] * 1024)]
        mock_client.embeddings.create = AsyncMock(return_value=mock_response)

        provider = DeepSeekProvider.__new__(DeepSeekProvider)
        provider._client = mock_client
        provider._embedding_model = "test-embedding"

        result = await provider.embed("test text")

        assert result.embedding == [0.1] * 1024
        mock_client.embeddings.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_embed_empty_text(self):
        """Тест: embed с пустым текстом возвращает пустой эмбеддинг."""
        from app.llm.deepseek.provider import DeepSeekProvider

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [MagicMock(embedding=[0.0] * 1024)]
        mock_client.embeddings.create = AsyncMock(return_value=mock_response)

        provider = DeepSeekProvider.__new__(DeepSeekProvider)
        provider._client = mock_client
        provider._embedding_model = "test-embedding"

        result = await provider.embed("")

        assert result.embedding == [0.0] * 1024

    @pytest.mark.asyncio
    async def test_embed_fallback_on_string_response(self):
        """Тест: fallback при строковом ответе вместо массива."""
        from app.llm.deepseek.provider import DeepSeekProvider

        mock_client = MagicMock()

        def raise_attribute_error(*args, **kwargs):
            raise AttributeError("'str' object has no attribute 'data'")

        mock_client.embeddings.create = AsyncMock(side_effect=raise_attribute_error)

        with patch(
            "app.llm.deepseek.embedding_handler.embed_text_fallback",
            new_callable=AsyncMock,
        ) as mock_fallback:
            mock_fallback.return_value = MagicMock(embedding=[0.5] * 1024)

            provider = DeepSeekProvider.__new__(DeepSeekProvider)
            provider._client = mock_client
            provider._embedding_model = "test-embedding"

            result = await provider.embed("test")

            assert result.embedding == [0.5] * 1024
            mock_fallback.assert_called_once()

    @pytest.mark.asyncio
    async def test_embed_raises_on_other_attribute_error(self):
        """Тест: AttributeError без 'str' и 'data' пробрасывается."""
        from app.llm.deepseek.provider import DeepSeekProvider

        mock_client = MagicMock()
        mock_client.embeddings.create = AsyncMock(side_effect=AttributeError("other error"))

        provider = DeepSeekProvider.__new__(DeepSeekProvider)
        provider._client = mock_client
        provider._embedding_model = "test-embedding"

        with pytest.raises(AttributeError, match="other error"):
            await provider.embed("test")

    @pytest.mark.asyncio
    async def test_embed_batch_success(self):
        """Тест: успешная генерация батча эмбеддингов."""
        from app.llm.deepseek.provider import DeepSeekProvider

        mock_client = MagicMock()

        with patch(
            "app.llm.deepseek.embedding_handler.embed_texts_batch",
            new_callable=AsyncMock,
        ) as mock_batch:
            mock_batch.return_value = [
                MagicMock(embedding=[0.1] * 1024),
                MagicMock(embedding=[0.2] * 1024),
            ]

            provider = DeepSeekProvider.__new__(DeepSeekProvider)
            provider._client = mock_client
            provider._embedding_model = "test-embedding"

            results = await provider.embed_batch(["text1", "text2"])

            assert len(results) == 2
            assert results[0].embedding == [0.1] * 1024

    @pytest.mark.asyncio
    async def test_embed_batch_empty(self):
        """Тест: embed_batch с пустым списком возвращает пустой список."""
        from app.llm.deepseek.provider import DeepSeekProvider

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        results = await provider.embed_batch([])

        assert results == []


class TestDeepSeekProviderHandleApiError:
    """Тесты для _handle_api_error."""

    def test_handle_rate_limit_error(self):
        """Тест: RateLimitError преобразуется в LLMRateLimitError."""
        from app.llm.deepseek.provider import DeepSeekProvider
        from app.llm.exceptions import LLMRateLimitError

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        error = RateLimitError(
            "rate limited",
            response=MagicMock(status_code=429),
            body="{}",
        )

        with pytest.raises(LLMRateLimitError):
            provider._handle_api_error(error)

    def test_handle_auth_error(self):
        """Тест: 401 преобразуется в LLMAuthenticationError."""
        from app.llm.deepseek.provider import DeepSeekProvider
        from app.llm.exceptions import LLMAuthenticationError

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        error = APIStatusError(
            "unauthorized",
            response=MagicMock(status_code=401),
            body="{}",
        )

        with pytest.raises(LLMAuthenticationError):
            provider._handle_api_error(error)

    def test_handle_payment_required_error(self):
        """Тест: 402 преобразуется в LLMBalanceError."""
        from app.llm.deepseek.provider import DeepSeekProvider
        from app.llm.exceptions import LLMBalanceError

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        error = APIStatusError(
            "payment required",
            response=MagicMock(status_code=402),
            body="{}",
        )

        with pytest.raises(LLMBalanceError):
            provider._handle_api_error(error)

    def test_handle_connection_error(self):
        """Тест: APIConnectionError преобразуется в LLMConnectionError."""
        from app.llm.deepseek.provider import DeepSeekProvider
        from app.llm.exceptions import LLMConnectionError

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        error = APIConnectionError(message="connection failed", request=MagicMock())

        with pytest.raises(LLMConnectionError):
            provider._handle_api_error(error)

    def test_handle_server_error(self):
        """Тест: 500+ ошибки преобразуются в LLMServerError."""
        from app.llm.deepseek.provider import DeepSeekProvider
        from app.llm.exceptions import LLMServerError

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        error = APIStatusError(
            "server error",
            response=MagicMock(status_code=500),
            body="{}",
        )

        with pytest.raises(LLMServerError):
            provider._handle_api_error(error)


class TestDeepSeekProviderExtractFeedbackIds:
    """Тесты для _extract_feedback_ids."""

    def test_extract_from_dicts(self):
        """Тест: извлечение из списка словарей."""
        from app.llm.deepseek.provider import DeepSeekProvider

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        items = [
            {"feedback_id": 1},
            {"feedback_id": 2},
            {"feedback_id": 3},
        ]

        result = provider._extract_feedback_ids(items)

        assert result == [1, 2, 3]

    def test_extract_from_feedback_input(self):
        """Тест: извлечение из FeedbackInput объектов."""
        from app.llm.deepseek.provider import DeepSeekProvider

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        items = [
            FeedbackInput(feedback_id=10, year=2025, answers={}),
            FeedbackInput(feedback_id=20, year=2025, answers={}),
        ]

        result = provider._extract_feedback_ids(items)

        assert result == [10, 20]

    def test_extract_mixed(self):
        """Тест: извлечение из смешанного списка."""
        from app.llm.deepseek.provider import DeepSeekProvider

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        items = [
            {"feedback_id": 1},
            FeedbackInput(feedback_id=2, year=2025, answers={}),
            {"feedback_id": 3},
        ]

        result = provider._extract_feedback_ids(items)

        assert result == [1, 2, 3]

    def test_extract_empty(self):
        """Тест: пустой список."""
        from app.llm.deepseek.provider import DeepSeekProvider

        provider = DeepSeekProvider.__new__(DeepSeekProvider)

        result = provider._extract_feedback_ids([])

        assert result == []


class TestDeepSeekProviderGetPromptNumber:
    """Тесты для _get_next_prompt_number."""

    def test_returns_incrementing_numbers(self):
        """Тест: возвращает инкрементные номера."""
        import tempfile
        from pathlib import Path

        from app.llm.deepseek.provider import _get_next_prompt_number

        with tempfile.TemporaryDirectory() as tmpdir:
            counter_file = Path(tmpdir) / ".prompt_counter"
            with patch(
                "app.llm.deepseek.provider.DEBUG_COUNTER_FILE",
                counter_file,
            ):
                n1 = _get_next_prompt_number()
                n2 = _get_next_prompt_number()

                assert n2 == n1 + 1

    def test_starts_from_one(self):
        """Тест: начинает с 1 при отсутствии файла."""
        import tempfile
        from pathlib import Path

        from app.llm.deepseek.provider import _get_next_prompt_number

        with tempfile.TemporaryDirectory() as tmpdir:
            counter_file = Path(tmpdir) / ".prompt_counter"
            with patch(
                "app.llm.deepseek.provider.DEBUG_COUNTER_FILE",
                counter_file,
            ):
                n = _get_next_prompt_number()

                assert n == 1
