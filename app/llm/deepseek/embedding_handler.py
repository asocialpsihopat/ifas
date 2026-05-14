"""Обработчик эмбеддингов LLM.

Отвечает за:
- Генерацию эмбеддингов для одного текста
- Генерацию эмбеддингов для батча текстов
- Fallback через httpx при ошибке парсинга ответа
"""

import time

import httpx

from app.core import metrics as app_metrics
from app.core.logging import get_logger
from app.llm.base import EmbeddingResult

logger = get_logger(__name__)

TARGET_EMBEDDING_DIM = 1024


async def embed_text(
    client,
    embedding_model: str,
    text: str,
    create_fn,
) -> EmbeddingResult:
    """
    Генерирует эмбеддинг для одного текста.

    Args:
        client: OpenAI client.
        embedding_model: Название модели эмбеддингов.
        text: Текст для векторизации.
        create_fn: Async callable для вызова embeddings API.

    Returns:
        EmbeddingResult: Векторное представление.
    """
    start_time = time.time()
    response = await create_fn(text, TARGET_EMBEDDING_DIM)

    if isinstance(response, str):
        import json

        data = json.loads(response)
        embedding = data["data"][0]["embedding"]
    else:
        embedding = response.data[0].embedding

    duration = time.time() - start_time
    app_metrics.increment_llm_requests("embedding")
    app_metrics.observe_llm_duration("embedding", duration)

    return EmbeddingResult(embedding=embedding, model=embedding_model)


async def embed_text_fallback(
    client,
    embedding_model: str,
    text: str,
) -> EmbeddingResult:
    """Fallback через httpx при ошибке парсинга ответа."""
    start_time = time.time()
    base_url = str(client.base_url).rstrip("/")
    async with httpx.AsyncClient() as http_client:
        resp = await http_client.post(
            f"{base_url}/embeddings",
            headers={
                "Authorization": f"Bearer {client.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": embedding_model,
                "input": text,
                "dimensions": TARGET_EMBEDDING_DIM,
            },
        )
        data = resp.json()
        embedding = data["data"][0]["embedding"]

    duration = time.time() - start_time
    app_metrics.increment_llm_requests("embedding")
    app_metrics.observe_llm_duration("embedding", duration)

    return EmbeddingResult(embedding=embedding, model=embedding_model)


async def embed_texts_batch(
    client,
    embedding_model: str,
    texts: list[str],
    create_fn,
) -> list[EmbeddingResult]:
    """
    Генерирует эмбеддинги для списка текстов.

    Args:
        client: OpenAI client.
        embedding_model: Название модели эмбеддингов.
        texts: Список текстов для векторизации.
        create_fn: Async callable для вызова embeddings API.

    Returns:
        list[EmbeddingResult]: Список векторных представлений.
    """
    start_time = time.time()
    response = await create_fn(texts, TARGET_EMBEDDING_DIM)

    if isinstance(response, str):
        import json

        data = json.loads(response)
        items = data["data"]
    else:
        items = response.data

    duration = time.time() - start_time
    app_metrics.increment_llm_requests("embedding_batch")
    app_metrics.observe_llm_duration("embedding_batch", duration)

    results = []
    for item in items:
        embedding_value = item.embedding if hasattr(item, "embedding") else item["embedding"]
        results.append(EmbeddingResult(embedding=embedding_value, model=embedding_model))

    return results


async def embed_texts_batch_fallback(
    client,
    embedding_model: str,
    texts: list[str],
) -> list[EmbeddingResult]:
    """Fallback через httpx при ошибке парсинга ответа."""
    start_time = time.time()
    base_url = str(client.base_url).rstrip("/")
    async with httpx.AsyncClient() as http_client:
        resp = await http_client.post(
            f"{base_url}/embeddings",
            headers={
                "Authorization": f"Bearer {client.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": embedding_model,
                "input": texts,
                "dimensions": TARGET_EMBEDDING_DIM,
            },
        )
        data = resp.json()
        items = data["data"]

    duration = time.time() - start_time
    app_metrics.increment_llm_requests("embedding_batch")
    app_metrics.observe_llm_duration("embedding_batch", duration)

    return [EmbeddingResult(embedding=item["embedding"], model=embedding_model) for item in items]
