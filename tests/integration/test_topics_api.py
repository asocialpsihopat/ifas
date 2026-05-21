"""
Интеграционные тесты для API тем.

"""
import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_get_topics_cloud_basic(async_client: AsyncClient):
    """Базовая проверка эндпоинта topics/cloud."""
    response = await async_client.get("/api/topics/cloud")
    assert response.status_code == 200
    data = response.json()
    assert "topics" in data
    assert isinstance(data["topics"], list)


@pytest.mark.asyncio
async def test_get_topics_cloud_with_year(async_client: AsyncClient):
    """Проверка фильтра по году."""
    response = await async_client.get("/api/topics/cloud?year=2025")
    assert response.status_code == 200
    data = response.json()
    assert "topics" in data


@pytest.mark.asyncio
async def test_get_topics_cloud_with_types(async_client: AsyncClient):
    """Проверка фильтра по типам."""
    response = await async_client.get("/api/topics/cloud?type=praise&type=problem")
    assert response.status_code == 200
    data = response.json()
    assert "topics" in data


@pytest.mark.asyncio
async def test_get_topics_cloud_with_sentiment_range(async_client: AsyncClient):
    """Проверка фильтра по диапазону сентимента."""
    response = await async_client.get("/api/topics/cloud?sentiment_min=-0.5&sentiment_max=0.5")
    assert response.status_code == 200
    data = response.json()
    assert "topics" in data


@pytest.mark.asyncio
async def test_get_topics_cloud_with_combined_filters(async_client: AsyncClient):
    """Проверка комбинированных фильтров."""
    response = await async_client.get(
        "/api/topics/cloud?year=2025&type=praise&sentiment_min=-1&sentiment_max=1"
    )
    assert response.status_code == 200
    data = response.json()
    assert "topics" in data


@pytest.mark.asyncio
async def test_get_topics_cloud_with_cooccurrence_filter(async_client: AsyncClient):
    """Проверка фильтра по совместной встречаемости тем."""
    response = await async_client.get("/api/topics/cloud?filter_topics=организация&limit=50")
    assert response.status_code == 200
    data = response.json()
    assert "topics" in data


@pytest.mark.asyncio
async def test_get_topics_cloud_limit(async_client: AsyncClient):
    """Проверка лимита результатов."""
    response = await async_client.get("/api/topics/cloud?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert len(data["topics"]) <= 10


@pytest.mark.asyncio
async def test_get_topics_cloud_min_count(async_client: AsyncClient):
    """Проверка минимального количества."""
    response = await async_client.get("/api/topics/cloud?min_count=5")
    assert response.status_code == 200
    data = response.json()
    for topic in data["topics"]:
        assert topic["total_count"] >= 5


@pytest.mark.asyncio
async def test_get_chunks_by_topic_basic(async_client: AsyncClient):
    """Базовая проверка эндпоинта chunks/by-topic."""
    response = await async_client.get("/api/chunks/by-topic?topics=организация")
    assert response.status_code == 200
    data = response.json()
    assert "total_count" in data
    assert "items" in data
    assert isinstance(data["items"], list)


@pytest.mark.asyncio
async def test_get_chunks_by_topic_pagination(async_client: AsyncClient):
    """Проверка пагинации."""
    response = await async_client.get(
        "/api/chunks/by-topic?topics=организация&page=1&per_page=5"
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) <= 5


@pytest.mark.asyncio
async def test_get_chunks_by_topic_with_filters(async_client: AsyncClient):
    """Проверка фильтров."""
    response = await async_client.get(
        "/api/chunks/by-topic?topics=организация&year=2025&type=praise"
    )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_get_chunks_by_topic_sentiment_range(async_client: AsyncClient):
    """Проверка диапазона сентимента."""
    response = await async_client.get(
        "/api/chunks/by-topic?topics=организация&sentiment_min=-0.5&sentiment_max=0.5"
    )
    assert response.status_code == 200
    data = response.json()
    for item in data["items"]:
        assert -0.5 <= item["sentiment"] <= 0.5


@pytest.mark.asyncio
async def test_get_chunks_by_topic_multiple_topics(async_client: AsyncClient):
    """Проверка с несколькими темами."""
    response = await async_client.get(
        "/api/chunks/by-topic?topics=организация&topics=музыка"
    )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_get_chunks_by_topic_with_sorting(async_client: AsyncClient):
    """Проверка сортировки."""
    response = await async_client.get(
        "/api/chunks/by-topic?topics=организация&sort_by=sentiment&sort_order=asc"
    )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_get_chunks_by_topic_with_date_sorting(async_client: AsyncClient):
    """Проверка сортировки по дате."""
    response = await async_client.get(
        "/api/chunks/by-topic?topics=организация&sort_by=answered_at&sort_order=desc"
    )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_get_chunks_by_topic_with_types_and_date_sorting(async_client: AsyncClient):
    """Проверка сортировки по дате с фильтром по типам чанков.

    Регрессионный тест: COALESCE(Feedback.answered_at, MAX(chunks.created_at))
    не работал на PostgreSQL при наличии WHERE chunks.chunk_type IN (...),
    потому что feedback.answered_at не был обёрнут в агрегатную функцию.
    """
    response = await async_client.get(
        "/api/chunks/by-topic?topics=организация&type=praise&type=problem&sort_by=answered_at&sort_order=desc"
    )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_get_chunks_by_topic_includes_answered_at(async_client: AsyncClient):
    """Проверка что ответ содержит answered_at."""
    response = await async_client.get("/api/chunks/by-topic?topics=организация")
    assert response.status_code == 200
    data = response.json()
    if data["items"]:
        item = data["items"][0]
        assert "answered_at" in item


@pytest.mark.asyncio
async def test_get_config_includes_sentiment_labels(async_client: AsyncClient):
    """Проверка что конфиг содержит sentiment_labels."""
    response = await async_client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert "sentiment_labels" in data
    assert "positive" in data["sentiment_labels"]
    assert "neutral" in data["sentiment_labels"]
    assert "negative" in data["sentiment_labels"]


@pytest.mark.asyncio
async def test_get_config_includes_chunk_type_names(async_client: AsyncClient):
    """Проверка что конфиг содержит названия типов чанков."""
    response = await async_client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert "chunk_type_names" in data
    assert "praise" in data["chunk_type_names"]
    assert "problem" in data["chunk_type_names"]
    assert "solution" in data["chunk_type_names"]
    assert "proposal" in data["chunk_type_names"]
    assert "personal" in data["chunk_type_names"]
