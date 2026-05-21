"""
HTTP-клиент для взаимодействия с REST API IFAS.

Предоставляет BotAPIClient — тонкую обёртку над httpx.AsyncClient
с retry, таймаутами и пользовательскими исключениями.

Classes:
    BotAPIError: Исключение при ошибке вызова API.
    BotAPIClient: HTTP-клиент для всех эндпоинтов IFAS API.

Functions:
    init_client: Инициализировать глобальный клиент.
    get_client: Получить глобальный клиент.
    close_client: Закрыть глобальный клиент.
"""

from __future__ import annotations

from typing import Any

import httpx
from prometheus_client import Counter, Histogram
from structlog import get_logger

logger = get_logger(__name__)

bot_api_errors = Counter("bot_api_errors_total", "API errors from bot", ["endpoint", "error_type"])
bot_api_duration = Histogram(
    "bot_api_duration_seconds",
    "API call duration",
    ["endpoint"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0),
)

_client: BotAPIClient | None = None


class BotAPIError(Exception):
    """Ошибка при вызове REST API IFAS.

    Attributes:
        message: Человекочитаемое описание ошибки.
        status_code: HTTP-статус ответа (None если соединение не установлено).
        body: Тело ответа (если есть).
    """

    def __init__(self, message: str, status_code: int | None = None, body: Any = None) -> None:
        self.message = message
        self.status_code = status_code
        self.body = body
        super().__init__(self.message)


class BotAPIClient:
    """Тонкий HTTP-клиент к REST API IFAS.

    Все методы возвращают dict-ы, преобразованные из JSON-ответа API
    в формат, ожидаемый bot-хендлерами и форматтерами.

    Args:
        base_url: Базовый URL API (например, http://app:8000/api/v1).
        timeout: Таймаут запроса в секундах.
    """

    def __init__(self, base_url: str, timeout: int = 30) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
        )

    async def close(self) -> None:
        """Закрыть HTTP-клиент и освободить соединения."""
        await self._client.aclose()

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any] | list[Any]:
        """Выполнить HTTP-запрос с retry на таймаут/connect error."""
        url = f"{self._base_url}{path}"
        max_attempts = 3
        last_error: Exception | None = None
        endpoint = path.split("?", maxsplit=1)[0].split("/")[1] if path.strip("/") else "unknown"

        import time

        start = time.monotonic()

        for attempt in range(max_attempts):
            try:
                response = await self._client.request(method, url, **kwargs)
            except (httpx.TimeoutException, httpx.ConnectError) as e:
                last_error = e
                logger.warning("api_retry", url=url, attempt=attempt + 1, error=str(e))
                if attempt < max_attempts - 1:
                    continue
                bot_api_errors.labels(endpoint=endpoint, error_type="connection_error").inc()
                bot_api_duration.labels(endpoint=endpoint).observe(time.monotonic() - start)
                raise BotAPIError("connection_error", status_code=504) from e

            if response.status_code == 404:
                bot_api_errors.labels(endpoint=endpoint, error_type="not_found").inc()
                bot_api_duration.labels(endpoint=endpoint).observe(time.monotonic() - start)
                raise BotAPIError("not_found", status_code=404)
            if response.status_code == 422:
                bot_api_errors.labels(endpoint=endpoint, error_type="validation_error").inc()
                bot_api_duration.labels(endpoint=endpoint).observe(time.monotonic() - start)
                raise BotAPIError("validation_error", status_code=422, body=response.text)
            if response.status_code in (502, 503):
                last_error = BotAPIError("unavailable", status_code=response.status_code, body=response.text)
                logger.warning("api_retry", url=url, attempt=attempt + 1, status=response.status_code)
                if attempt < max_attempts - 1:
                    continue
                bot_api_errors.labels(endpoint=endpoint, error_type="unavailable").inc()
                bot_api_duration.labels(endpoint=endpoint).observe(time.monotonic() - start)
                raise last_error

            response.raise_for_status()
            bot_api_duration.labels(endpoint=endpoint).observe(time.monotonic() - start)
            return response.json()

        bot_api_errors.labels(endpoint=endpoint, error_type="unexpected").inc()
        bot_api_duration.labels(endpoint=endpoint).observe(time.monotonic() - start)
        raise RuntimeError("unreachable")

    async def get_feedback(self, feedback_id: int) -> dict[str, Any]:
        """Получить детальную информацию об отзыве.

        Args:
            feedback_id: ID отзыва.

        Returns:
            FeedbackDetailResponse как dict с ключами:
                id, year, age, occupation, position, first_time,
                willing_to_help, answers, chunks и др.
        """
        data = await self._request("GET", f"/feedbacks/{feedback_id}")
        assert isinstance(data, dict)
        return data

    async def get_topics_summary(
        self,
        year: int | None = None,
        type: list[str] | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Получить список тем с агрегированными данными.

        Args:
            year: Год (опционально).
            type: Фильтр по типам чанков (опционально).
            limit: Максимум результатов.

        Returns:
            Список тем в формате, ожидаемом format_topics_message:
                topic, total, praise, problem, solution, proposal, personal,
                total_median_sentiment, median_sentiment.
        """
        params: dict[str, Any] = {"limit": limit}
        if year is not None:
            params["year"] = year
        if type:
            params["type"] = type

        data = await self._request("GET", "/topics/cloud", params=params)
        raw_topics = data.get("topics", []) if isinstance(data, dict) else []

        result = []
        for t in raw_topics:
            counts = t.get("counts_by_type", {})
            result.append(
                {
                    "topic": t["topic"],
                    "total": t.get("total_count", 0),
                    "praise": counts.get("praise", 0),
                    "problem": counts.get("problem", 0),
                    "solution": counts.get("solution", 0),
                    "proposal": counts.get("proposal", 0),
                    "personal": counts.get("personal", counts.get("vibe", 0)),
                    "total_median_sentiment": t.get("median_sentiment"),
                    "median_sentiment": t.get("median_sentiment"),
                }
            )
        return result

    async def get_chunks_by_topic(
        self,
        topic_name: str,
        chunk_type: str | None = None,
        limit: int = 10000,
        sort_order: str = "desc",
    ) -> dict[str, Any]:
        """Получить чанки по названию темы.

        Args:
            topic_name: Название темы (display_name).
            chunk_type: Фильтр по типу чанка (опционально).
            limit: Максимум результатов.
            sort_order: Направление сортировки (asc=негативные, desc=позитивные).

        Returns:
            dict с ключами total_count, chunks, unique_feedbacks.
            chunks — плоский список чанков в формате, ожидаемом format_topic_details_message.
        """
        params: dict[str, Any] = {
            "topics": topic_name,
            "per_page": min(limit, 100),
            "sort_order": sort_order,
        }
        if chunk_type:
            params["type"] = [chunk_type]

        data = await self._request("GET", "/chunks/by-topic", params=params)
        if not isinstance(data, dict):
            return {"total_count": 0, "chunks": [], "unique_feedbacks": 0}

        # API возвращает группы (FeedbackGroup). Разворачиваем в плоский список.
        total_groups = data.get("total_count", 0)
        groups = data.get("items", [])

        all_chunks: list[dict[str, Any]] = []
        for group in groups:
            for chunk in group.get("chunks", []):
                all_chunks.append(chunk)

        return {
            "total_count": len(all_chunks),
            "chunks": all_chunks,
            "unique_feedbacks": total_groups,
        }

    async def search(self, query: str, limit: int = 10) -> dict[str, Any]:
        """Выполнить гибридный поиск по чанкам.

        Args:
            query: Поисковый запрос.
            limit: Количество результатов.

        Returns:
            SearchResponse как dict с ключами total_count, items, cutoff_index.
        """
        params: dict[str, Any] = {"q": query, "limit": limit}
        data = await self._request("GET", "/search", params=params)
        assert isinstance(data, dict)
        return data


def init_client() -> BotAPIClient:
    """Инициализировать глобальный клиент API.

    Вызывается при старте бота. Создаёт единственный экземпляр
    BotAPIClient на основе настроек.

    Returns:
        BotAPIClient: Инициализированный клиент.
    """
    global _client  # noqa: PLW0603
    if _client is not None:
        return _client
    from app.core.config import get_settings

    settings = get_settings()
    _client = BotAPIClient(base_url=settings.ifas_api_base_url)
    logger.info("api_client_initialized", base_url=settings.ifas_api_base_url)
    return _client


def get_client() -> BotAPIClient:
    """Получить глобальный клиент API.

    Returns:
        BotAPIClient: Глобальный клиент.

    Raises:
        RuntimeError: Если клиент не инициализирован (init_client не вызван).
    """
    if _client is None:
        raise RuntimeError("BotAPIClient not initialized. Call init_client() first.")
    return _client


async def close_client() -> None:
    """Закрыть глобальный клиент API."""
    global _client  # noqa: PLW0603
    if _client is not None:
        await _client.close()
        _client = None
        logger.info("api_client_closed")
