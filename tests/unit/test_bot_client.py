"""Tests for BotAPIClient (HTTP client to the REST API)."""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.bot.client import BotAPIClient, BotAPIError, close_client, get_client, init_client


@pytest.fixture(autouse=True)
def reset_client():
    """Reset global client before each test."""
    import app.bot.client as client_module

    client_module._client = None
    yield
    client_module._client = None


class TestInitClient:
    """Tests for init_client / get_client / close_client."""

    def test_init_client_creates_instance(self):
        """init_client creates a BotAPIClient from settings."""
        mock_settings = MagicMock()
        mock_settings.ifas_api_base_url = "http://test:8000/api/v1"

        with patch("app.core.config.get_settings", return_value=mock_settings):
            client = init_client()

        assert isinstance(client, BotAPIClient)

    def test_get_client_without_init_raises(self):
        """get_client raises RuntimeError if not initialized."""
        with pytest.raises(RuntimeError, match="not initialized"):
            get_client()

    def test_get_client_after_init_returns_instance(self):
        """get_client returns the initialized instance."""
        with patch("app.core.config.get_settings") as mock_get_settings:
            mock_settings = MagicMock()
            mock_settings.ifas_api_base_url = "http://test:8000/api/v1"
            mock_get_settings.return_value = mock_settings
            client = init_client()

        assert get_client() is client

    @pytest.mark.asyncio
    async def test_close_client(self):
        """close_client closes the HTTP client."""
        with patch("app.core.config.get_settings") as mock_get_settings:
            mock_settings = MagicMock()
            mock_settings.ifas_api_base_url = "http://test:8000/api/v1"
            mock_get_settings.return_value = mock_settings
            client = init_client()

        with patch.object(client, "close", AsyncMock()) as mock_close:
            await close_client()

        mock_close.assert_called_once()


class TestBotAPIClientRequest:
    """Tests for BotAPIClient._request."""

    @pytest.mark.asyncio
    async def test_successful_request(self):
        """_request returns JSON for 200."""
        client = BotAPIClient("http://test:8000/api/v1")

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"key": "value"}
        mock_response.raise_for_status.return_value = None

        with patch.object(client._client, "request", AsyncMock(return_value=mock_response)):
            result = await client._request("GET", "/test")

        assert result == {"key": "value"}

    @pytest.mark.asyncio
    async def test_404_raises_not_found(self):
        """_request raises BotAPIError with status_code=404."""
        client = BotAPIClient("http://test:8000/api/v1")

        mock_response = MagicMock()
        mock_response.status_code = 404

        with patch.object(client._client, "request", AsyncMock(return_value=mock_response)):
            with pytest.raises(BotAPIError) as exc:
                await client._request("GET", "/test")

        assert exc.value.status_code == 404
        assert exc.value.message == "not_found"

    @pytest.mark.asyncio
    async def test_422_raises_validation_error(self):
        """_request raises BotAPIError for 422."""
        client = BotAPIClient("http://test:8000/api/v1")

        mock_response = MagicMock()
        mock_response.status_code = 422
        mock_response.text = "bad request"

        with patch.object(client._client, "request", AsyncMock(return_value=mock_response)):
            with pytest.raises(BotAPIError) as exc:
                await client._request("GET", "/test")

        assert exc.value.status_code == 422
        assert exc.value.message == "validation_error"

    @pytest.mark.asyncio
    async def test_502_raises_unavailable(self):
        """_request raises BotAPIError for 502."""
        client = BotAPIClient("http://test:8000/api/v1")

        mock_response = MagicMock()
        mock_response.status_code = 502
        mock_response.text = "upstream error"

        with patch.object(client._client, "request", AsyncMock(return_value=mock_response)):
            with pytest.raises(BotAPIError) as exc:
                await client._request("GET", "/test")

        assert exc.value.status_code == 502
        assert exc.value.message == "unavailable"

    @pytest.mark.asyncio
    async def test_timeout_retry(self):
        """_request retries on timeout."""
        client = BotAPIClient("http://test:8000/api/v1")

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"ok": True}
        mock_response.raise_for_status.return_value = None

        mock = AsyncMock()
        mock.side_effect = [httpx.TimeoutException("timeout"), mock_response]

        with patch.object(client._client, "request", mock):
            result = await client._request("GET", "/test")

        assert result == {"ok": True}
        assert mock.call_count == 2

    @pytest.mark.asyncio
    async def test_timeout_exhausted(self):
        """_request raises after max attempts exhausted on timeout."""
        client = BotAPIClient("http://test:8000/api/v1")

        mock = AsyncMock()
        mock.side_effect = httpx.TimeoutException("timeout")

        with patch.object(client._client, "request", mock):
            with pytest.raises(BotAPIError) as exc:
                await client._request("GET", "/test")

        assert exc.value.message == "connection_error"
        assert exc.value.status_code == 504
        assert mock.call_count == 3

    @pytest.mark.asyncio
    async def test_502_retry(self):
        """_request retries on 502."""
        client = BotAPIClient("http://test:8000/api/v1")

        mock_response_502 = MagicMock()
        mock_response_502.status_code = 502
        mock_response_502.text = "bad gateway"

        mock_response_200 = MagicMock()
        mock_response_200.status_code = 200
        mock_response_200.json.return_value = {"ok": True}
        mock_response_200.raise_for_status.return_value = None

        mock = AsyncMock()
        mock.side_effect = [mock_response_502, mock_response_200]

        with patch.object(client._client, "request", mock):
            result = await client._request("GET", "/test")

        assert result == {"ok": True}
        assert mock.call_count == 2

    @pytest.mark.asyncio
    async def test_502_exhausted(self):
        """_request raises on 502 after max attempts."""
        client = BotAPIClient("http://test:8000/api/v1")

        mock_response = MagicMock()
        mock_response.status_code = 502
        mock_response.text = "bad gateway"

        mock = AsyncMock()
        mock.side_effect = [mock_response, mock_response, mock_response]

        with patch.object(client._client, "request", mock):
            with pytest.raises(BotAPIError) as exc:
                await client._request("GET", "/test")

        assert exc.value.message == "unavailable"
        assert exc.value.status_code == 502
        assert mock.call_count == 3


class TestBotAPIClientGetFeedback:
    """Tests for BotAPIClient.get_feedback."""

    @pytest.mark.asyncio
    async def test_get_feedback_returns_dict(self):
        """get_feedback returns the feedback dict."""
        client = BotAPIClient("http://test:8000/api/v1")

        with patch.object(
            client, "_request", AsyncMock(return_value={"id": 1, "year": 2025})
        ) as mock_request:
            result = await client.get_feedback(1)

        mock_request.assert_called_once_with("GET", "/feedbacks/1")
        assert result == {"id": 1, "year": 2025}


class TestBotAPIClientGetTopicsSummary:
    """Tests for BotAPIClient.get_topics_summary."""

    @pytest.mark.asyncio
    async def test_no_filters(self):
        """get_topics_summary without filters."""
        client = BotAPIClient("http://test:8000/api/v1")

        api_response = {
            "topics": [
                {
                    "topic": "еда",
                    "total_count": 10,
                    "median_sentiment": 0.5,
                    "counts_by_type": {
                        "praise": 5,
                        "problem": 2,
                        "solution": 1,
                        "proposal": 0,
                        "personal": 2,
                    },
                    "median_sentiment_by_type": {
                        "praise": 0.8,
                        "problem": -0.3,
                        "solution": 0.0,
                        "proposal": None,
                        "personal": 0.2,
                    },
                }
            ]
        }

        with patch.object(client, "_request", AsyncMock(return_value=api_response)):
            result = await client.get_topics_summary()

        assert len(result) == 1
        assert result[0]["topic"] == "еда"
        assert result[0]["total"] == 10
        assert result[0]["praise"] == 5
        assert result[0]["problem"] == 2
        assert result[0]["total_median_sentiment"] == 0.5
        assert result[0]["median_sentiment"] == 0.5

    @pytest.mark.asyncio
    async def test_with_filters(self):
        """get_topics_summary with type and year."""
        client = BotAPIClient("http://test:8000/api/v1")

        with patch.object(client, "_request", AsyncMock(return_value={"topics": []})) as mock_request:
            result = await client.get_topics_summary(year=2025, type=["praise", "problem"])

        mock_request.assert_called_once_with(
            "GET", "/topics/cloud", params={"limit": 100, "year": 2025, "type": ["praise", "problem"]}
        )
        assert result == []

    @pytest.mark.asyncio
    async def test_empty_response(self):
        """get_topics_summary handles empty response."""
        client = BotAPIClient("http://test:8000/api/v1")

        with patch.object(client, "_request", AsyncMock(return_value={})):
            result = await client.get_topics_summary()

        assert result == []


class TestBotAPIClientGetChunksByTopic:
    """Tests for BotAPIClient.get_chunks_by_topic."""

    @pytest.mark.asyncio
    async def test_with_chunks(self):
        """get_chunks_by_topic flattens groups into chunks list."""
        client = BotAPIClient("http://test:8000/api/v1")

        api_response = {
            "total_count": 2,  # feedback groups
            "items": [
                {
                    "feedback_id": 200,
                    "min_sentiment": -0.3,
                    "max_sentiment": 0.5,
                    "chunks": [
                        {
                            "id": 1,
                            "text": "test1",
                            "chunk_type": "praise",
                            "sentiment": 0.5,
                            "topics": ["еда"],
                            "feedback_id": 200,
                            "start_char": 0,
                            "end_char": 5,
                            "answered_at": "2025-01-01",
                            "answer": None,
                        },
                    ],
                },
                {
                    "feedback_id": 201,
                    "min_sentiment": -0.3,
                    "max_sentiment": 0.5,
                    "chunks": [
                        {
                            "id": 2,
                            "text": "test2",
                            "chunk_type": "problem",
                            "sentiment": -0.3,
                            "topics": ["еда"],
                            "feedback_id": 201,
                            "start_char": 0,
                            "end_char": 5,
                            "answered_at": "2025-01-02",
                            "answer": None,
                        },
                    ],
                },
            ],
        }

        with patch.object(client, "_request", AsyncMock(return_value=api_response)):
            result = await client.get_chunks_by_topic(topic_name="еда")

        assert result["total_count"] == 2  # chunk count
        assert result["unique_feedbacks"] == 2  # feedback group count
        assert len(result["chunks"]) == 2

    @pytest.mark.asyncio
    async def test_empty_response(self):
        """get_chunks_by_topic handles empty response."""
        client = BotAPIClient("http://test:8000/api/v1")

        with patch.object(client, "_request", AsyncMock(return_value={})):
            result = await client.get_chunks_by_topic(topic_name="nothing")

        assert result["total_count"] == 0
        assert result["unique_feedbacks"] == 0
        assert result["chunks"] == []

    @pytest.mark.asyncio
    async def test_with_chunk_type(self):
        """get_chunks_by_topic passes type and sort_order params."""
        client = BotAPIClient("http://test:8000/api/v1")

        with patch.object(client, "_request", AsyncMock(return_value={})) as mock_request:
            await client.get_chunks_by_topic(topic_name="еда", chunk_type="praise", sort_order="asc")

        mock_request.assert_called_once_with(
            "GET", "/chunks/by-topic",
            params={"topics": "еда", "per_page": 100, "sort_order": "asc", "type": ["praise"]},
        )

    @pytest.mark.asyncio
    async def test_unique_feedbacks_dedup(self):
        """get_chunks_by_topic deduplicates feedback_ids from groups."""
        client = BotAPIClient("http://test:8000/api/v1")

        api_response = {
            "total_count": 2,
            "items": [
                {
                    "feedback_id": 100,
                    "min_sentiment": -0.3,
                    "max_sentiment": 0.5,
                    "chunks": [
                        {"feedback_id": 100, "id": 1, "text": "a", "chunk_type": "praise", "sentiment": 0, "topics": [], "start_char": 0, "end_char": 1, "answered_at": None, "answer": None},
                        {"feedback_id": 100, "id": 2, "text": "b", "chunk_type": "problem", "sentiment": 0, "topics": [], "start_char": 0, "end_char": 1, "answered_at": None, "answer": None},
                    ],
                },
                {
                    "feedback_id": 101,
                    "min_sentiment": -0.3,
                    "max_sentiment": 0.5,
                    "chunks": [
                        {"feedback_id": 101, "id": 3, "text": "c", "chunk_type": "personal", "sentiment": 0, "topics": [], "start_char": 0, "end_char": 1, "answered_at": None, "answer": None},
                    ],
                },
            ],
        }

        with patch.object(client, "_request", AsyncMock(return_value=api_response)):
            result = await client.get_chunks_by_topic(topic_name="test")

        assert result["unique_feedbacks"] == 2
        assert result["total_count"] == 3


class TestBotAPIClientSearch:
    """Tests for BotAPIClient.search."""

    @pytest.mark.asyncio
    async def test_search_returns_dict(self):
        """search returns the search response dict."""
        client = BotAPIClient("http://test:8000/api/v1")

        with patch.object(
            client, "_request", AsyncMock(return_value={"total_count": 1, "items": [], "cutoff_index": None})
        ) as mock_request:
            result = await client.search("test query")

        mock_request.assert_called_once_with(
            "GET", "/search", params={"q": "test query", "limit": 10}
        )
        assert result["total_count"] == 1


class TestBotAPIClientClose:
    """Tests for BotAPIClient.close."""

    @pytest.mark.asyncio
    async def test_close_calls_aclose(self):
        """close calls _client.aclose."""
        client = BotAPIClient("http://test:8000/api/v1")

        with patch.object(client._client, "aclose", AsyncMock()) as mock_aclose:
            await client.close()

        mock_aclose.assert_called_once()
