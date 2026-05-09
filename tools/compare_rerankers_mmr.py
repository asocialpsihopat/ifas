#!/usr/bin/env python3
"""
Скрипт для сравнительного тестирования реранкеров.

Позволяет сравнить скорость и качество различных реранкеров:
- Без реранкера (только hybrid RRF)
- FlashRank TinyBERT (ms-marco-TinyBERT-L-2-v2, ~4MB, быстрый)
- FlashRank MiniLM (ms-marco-MiniLM-L-12-v2, ~34MB, баланс скорости и качества)
- FlashRank MultiBERT (ms-marco-MultiBERT-L-12, ~150MB, multilingual)
- DiTy (русский, точнее на русском тексте, но медленнее)

=== Важные замечания ===

1. Мемоизация: Скрипт использует кэширование реранкеров. При первом вызове
   метода (flashrank/dity) модель загружается, при последующих — переиспользуется.
   Однако при каждом новом запуске скрипта (docker compose exec ...) модель
   загружается заново, так как каждый вызов создаёт новый Python-процесс.

2. Отличие от основного приложения: Этот скрипт создаёт собственные инстансы
   реранкеров и НЕ использует реранкер, инициализированный при старте основного
   приложения (app/core/main.py). Для тестирования реранкера в контексте API
   используйте эндпоинт /api/search с параметром use_reranker=true.

3. Диагностика проблем:
   - Если реранкер медленно работает при первом вызове — это нормально,
     модель загружается из интернета и кэшируется в ~/.cache/huggingface/
   - Для повторного запуска без перезагрузки модели используйте API приложения:
     curl "http://localhost:8000/api/search?q=запрос&use_reranker=true"

Usage:
    python tools/compare_rerankers.py --query "ваш запрос" [опции]

    # Запуск внутри Docker:
    docker compose exec app python3 -m tools.compare_rerankers --query "платные туалеты"

    # Сравнить все методы:
    docker compose exec app python3 -m tools.compare_rerankers --query "туалеты" --methods none,flashrank-tiny,flashrank-minilm,flashrank-multi,dity

Options:
    --query TEXT        Текст запроса (обязательно)
    --top-k INT         Количество результатов (по умолчанию 10)
    --rrf-k INT         Константа k для RRF (по умолчанию 60)
    --rerank-limit INT  Количество чанков для реранкинга (по умолчанию 50)
    --verbose           Выводить полный текст чанков
    --methods LIST      Методы через запятую: none,flashrank-tiny,flashrank-minilm,flashrank-multi,dity
"""

import argparse
import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.database import async_sessionmaker, create_async_engine
from app.db.repositories.repositories import ChunkRepository
from app.services.bm25_index import BM25Index
from app.services.chunking import EmbeddingService
from app.utils.knee import find_knee_point
from app.utils.text_processing import lemmatize_text

logger = get_logger(__name__)

_reranker_cache: dict[str, Any] = {}
_hybrid_cache: dict[int, int] = {}


def build_hybrid_position_map(hybrid_results: list[tuple[int, float]]) -> dict[int, int]:
    """Создаёт map: chunk_id -> position (1-based) для гибридных результатов."""
    return {chunk_id: pos for pos, (chunk_id, _) in enumerate(hybrid_results, 1)}


def calculate_stats(
    method_results: list[tuple[int, float]],
    hybrid_map: dict[int, int],
    top_k: int,
) -> dict[str, float]:
    """Рассчитывает статистику для метода относительно гибридных результатов."""
    if not hybrid_map:
        return {"avg_position_shift": 0.0, "top10_in_top50": 0, "top10_in_top100": 0}

    method_top = {cid for cid, _ in method_results[:top_k]}
    hybrid_top_50 = set(hybrid_map.keys()) & set(range(1, 51))
    hybrid_top_100 = set(hybrid_map.keys()) & set(range(1, 101))

    in_top50 = len(method_top & hybrid_top_50)
    in_top100 = len(method_top & hybrid_top_100)

    position_shifts = []
    for rank, (chunk_id, _) in enumerate(method_results[:top_k], 1):
        if chunk_id in hybrid_map:
            old_pos = hybrid_map[chunk_id]
            position_shifts.append(old_pos - rank)

    avg_shift = sum(position_shifts) / len(position_shifts) if position_shifts else 0.0

    return {
        "avg_position_shift": avg_shift,
        "top10_in_top50": in_top50,
        "top10_in_top100": in_top100,
    }


FLASHRANK_MODELS = {
    "flashrank-tiny": "ms-marco-TinyBERT-L-2-v2",
    "flashrank-minilm": "ms-marco-MiniLM-L-12-v2",
    "flashrank-multi": "ms-marco-MultiBERT-L-12",
}


def get_reranker(reranker_type: str) -> Any:
    """
    Получает или создаёт реранкер с мемоизацией.

    Созданные инстансы кэшируются в рамках одного запуска скрипта.
    Это позволяет избежать повторной загрузки модели при последовательных запросах.

    Args:
        reranker_type: Тип реранкера (flashrank-tiny, flashrank-minilm, flashrank-multi, dity)

    Returns:
        Инициализированный реранкер
    """
    if reranker_type in _reranker_cache:
        return _reranker_cache[reranker_type]

    if reranker_type in FLASHRANK_MODELS:
        from app.services.reranker.flashrank_reranker import FlashRankReranker

        model_name = FLASHRANK_MODELS[reranker_type]
        reranker = FlashRankReranker(model_name=model_name)
    elif reranker_type == "dity":
        from app.services.reranker.dity_reranker import DiTyReranker

        reranker = DiTyReranker()
    else:
        raise ValueError(f"Unknown reranker type: {reranker_type}")

    _reranker_cache[reranker_type] = reranker
    return reranker


@dataclass
class MethodResult:
    """Результаты выполнения одного метода."""

    method_name: str
    execution_time_ms: float
    results: list[tuple[int, float]]
    chunk_data: list[dict[str, Any]] = field(default_factory=list)


def rrf_fusion(
    vector_results: list[tuple[int, float]],
    bm25_results: list[tuple[int, float]],
    k: int = 60,
    limit: int = 10,
) -> list[tuple[int, float]]:
    """Объединяет результаты через Reciprocal Rank Fusion."""
    vector_map = {chunk_id: rank for rank, (chunk_id, _) in enumerate(vector_results, 1)}
    bm25_map = {chunk_id: rank for rank, (chunk_id, _) in enumerate(bm25_results, 1)}

    all_ids = set(vector_map.keys()) | set(bm25_map.keys())
    rrf_scores: dict[int, float] = {}

    for chunk_id in all_ids:
        rank_v = vector_map.get(chunk_id, 1000)
        rank_b = bm25_map.get(chunk_id, 1000)
        score = 1.0 / (k + rank_v) + 1.0 / (k + rank_b)
        rrf_scores[chunk_id] = score

    sorted_results = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
    return sorted_results[:limit]


async def get_chunk_details(
    chunk_repo: ChunkRepository,
    chunk_ids: list[int],
) -> list[dict[str, Any]]:
    """Получает детальную информацию о чанках."""
    from sqlalchemy import select

    from app.db.models import Chunk

    if not chunk_ids:
        return []

    query = select(Chunk).where(Chunk.id.in_(chunk_ids))
    result = await chunk_repo.session.execute(query)
    chunks = result.scalars().all()

    chunk_map = {c.id: c for c in chunks}
    return [
        {"id": chunk_map[cid].id, "text": chunk_map[cid].text}
        for cid in chunk_ids
        if cid in chunk_map
    ]


async def search_hybrid(
    embedding_service: EmbeddingService,
    chunk_repo: ChunkRepository,
    bm25_index: BM25Index,
    query: str,
    top_k: int = 500,
    rrf_k: int = 60,
) -> tuple[list[tuple[int, float]], float]:
    """Выполняет гибридный поиск без реранкера."""
    start = time.perf_counter()

    embedding = await embedding_service.embed_text(query)
    vector_results = []
    if embedding:
        candidates = await chunk_repo.search_by_embedding_with_scores(embedding, top_k=500)
        vector_results = [(c.id, score) for c, score in candidates]

    query_lemma = lemmatize_text(query)
    bm25_results = bm25_index.search(query_lemma, top_k=500)

    results = rrf_fusion(vector_results, bm25_results, k=rrf_k, limit=top_k)
    elapsed_ms = (time.perf_counter() - start) * 1000

    return results, elapsed_ms


async def search_with_reranker(
    embedding_service: EmbeddingService,
    chunk_repo: ChunkRepository,
    bm25_index: BM25Index,
    reranker: Any,
    query: str,
    top_k: int = 500,
    rrf_k: int = 60,
    rerank_limit: int = 50,
) -> tuple[list[tuple[int, float]], float]:
    """Выполняет гибридный поиск с реранкером."""
    start = time.perf_counter()

    embedding = await embedding_service.embed_text(query)
    vector_results = []
    if embedding:
        candidates = await chunk_repo.search_by_embedding_with_scores(embedding, top_k=500)
        vector_results = [(c.id, score) for c, score in candidates]

    query_lemma = lemmatize_text(query)
    bm25_results = bm25_index.search(query_lemma, top_k=500)

    hybrid_results = rrf_fusion(vector_results, bm25_results, k=rrf_k, limit=500)

    if hybrid_results and reranker:
        rerank_candidates = hybrid_results[:rerank_limit]
        texts = []
        chunk_id_map = {}

        for idx, (chunk_id, _) in enumerate(rerank_candidates):
            chunk = await chunk_repo.get_by_id(chunk_id)
            if chunk:
                texts.append(chunk.text)
                chunk_id_map[idx] = chunk_id

        if texts:
            ranked = await reranker.rerank(query, texts)
            new_results = []
            for idx, new_score in ranked:
                if idx < len(texts):
                    orig_chunk_id = chunk_id_map[idx]
                    new_results.append((orig_chunk_id, new_score))
            hybrid_results = new_results[:top_k]

    elapsed_ms = (time.perf_counter() - start) * 1000
    return hybrid_results[:top_k], elapsed_ms


async def main() -> None:
    parser = argparse.ArgumentParser(description="Сравнение реранкеров")
    parser.add_argument("--query", required=True, help="Текст запроса")
    parser.add_argument("--top-k", type=int, default=30, help="Количество результатов")
    parser.add_argument("--rrf-k", type=int, default=60, help="Константа k для RRF")
    parser.add_argument(
        "--rerank-limit", type=int, default=50, help="Количество чанков для реранкинга"
    )
    parser.add_argument("--verbose", action="store_true", help="Выводить полный текст")
    parser.add_argument(
        "--methods",
        default="none,flashrank-tiny,flashrank-minilm,flashrank-multi,dity",
        help="Методы: none,flashrank-tiny,flashrank-minilm,flashrank-multi,dity",
    )
    parser.add_argument(
        "--mmr",
        action="store_true",
        default=True,
        help="Применить MMR для сокращения кандидатов",
    )
    parser.add_argument(
        "--mmr-top-k",
        type=int,
        default=30,
        help="Количество кандидатов после MMR",
    )

    args = parser.parse_args()

    configure_logging()

    settings = get_settings()
    database_url = f"postgresql+asyncpg://{settings.postgres_user}:{settings.postgres_password}@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"
    engine = create_async_engine(database_url, echo=False)
    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    bm25_index = BM25Index(session_maker)
    if not bm25_index.corpus:
        await bm25_index.build_index()

    methods = [m.strip() for m in args.methods.split(",")]

    async with session_maker() as session:
        chunk_repo = ChunkRepository(session)
        embedding_service = EmbeddingService()

        results = []
        hybrid_results = None

        if "none" in methods:
            print(f"\n{'=' * 80}")
            print("Метод: Без реранкера (только hybrid RRF)")
            print(f"{'=' * 80}")
            res, elapsed = await search_hybrid(
                embedding_service, chunk_repo, bm25_index, args.query
            )
            print(f"Время: {elapsed:.1f} мс")
            hybrid_results = res
            results.append(("Без реранкера", elapsed, res))

        if "flashrank-tiny" in methods:
            print(f"\n{'=' * 80}")
            print("Метод: FlashRank TinyBERT")
            print(f"{'=' * 80}")
            try:
                reranker = get_reranker("flashrank-tiny")
                res, elapsed = await search_with_reranker(
                    embedding_service,
                    chunk_repo,
                    bm25_index,
                    reranker,
                    args.query,
                    rerank_limit=args.rerank_limit,
                )
                print(f"Время: {elapsed:.1f} мс")
                results.append(("FlashRank TinyBERT", elapsed, res))
            except Exception as e:
                print(f"Ошибка: {e}")

        if "flashrank-minilm" in methods:
            print(f"\n{'=' * 80}")
            print("Метод: FlashRank MiniLM")
            print(f"{'=' * 80}")
            try:
                reranker = get_reranker("flashrank-minilm")
                res, elapsed = await search_with_reranker(
                    embedding_service,
                    chunk_repo,
                    bm25_index,
                    reranker,
                    args.query,
                    rerank_limit=args.rerank_limit,
                )
                print(f"Время: {elapsed:.1f} мс")
                results.append(("FlashRank MiniLM", elapsed, res))
            except Exception as e:
                print(f"Ошибка: {e}")

        if "flashrank-multi" in methods:
            print(f"\n{'=' * 80}")
            print("Метод: FlashRank MultiBERT")
            print(f"{'=' * 80}")
            try:
                reranker = get_reranker("flashrank-multi")
                res, elapsed = await search_with_reranker(
                    embedding_service,
                    chunk_repo,
                    bm25_index,
                    reranker,
                    args.query,
                    rerank_limit=args.rerank_limit,
                )
                print(f"Время: {elapsed:.1f} мс")
                results.append(("FlashRank MultiBERT", elapsed, res))
            except Exception as e:
                print(f"Ошибка: {e}")

        if "dity" in methods:
            print(f"\n{'=' * 80}")
            print("Метод: DiTy Russian")
            print(f"{'=' * 80}")
            try:
                reranker = get_reranker("dity")
                res, elapsed = await search_with_reranker(
                    embedding_service,
                    chunk_repo,
                    bm25_index,
                    reranker,
                    args.query,
                    rerank_limit=args.rerank_limit,
                )
                print(f"Время: {elapsed:.1f} мс")
                results.append(("DiTy", elapsed, res))
            except Exception as e:
                print(f"Ошибка: {e}")

        print(f"\n{'=' * 80}")
        print("СВОДНАЯ ТАБЛИЦА")
        print(f"{'=' * 80}")

        hybrid_map = build_hybrid_position_map(hybrid_results) if hybrid_results else {}

        print(
            f"{'Метод':<22} | {'Время (мс)':<12} | {'В топ-50':<10} | {'В топ-100':<10} | {'Ср. сдвиг':<10}"
        )
        print("-" * 80)

        for name, elapsed, res in results:
            if name == "Без реранкера":
                print(f"{name:<22} | {elapsed:<12.1f} | {'-':<10} | {'-':<10} | {'-':<10}")
            else:
                stats = calculate_stats(res, hybrid_map, args.top_k)
                top50 = stats["top10_in_top50"]
                top100 = stats["top10_in_top100"]
                shift = stats["avg_position_shift"]
                print(
                    f"{name:<22} | {elapsed:<12.1f} | {top50:<10} | {top100:<10} | {shift:<10.1f}"
                )

        all_method_maps = {}
    for method_name, _, res in results:
        all_method_maps[method_name] = {cid: pos for pos, (cid, _) in enumerate(res, 1)}

    method_order = [
        "Без реранкера",
        "FlashRank TinyBERT",
        "FlashRank MiniLM",
        "FlashRank MultiBERT",
        "DiTy",
    ]

    for name, _elapsed, res in results:
        chunk_ids = [id for id, _ in res[: args.top_k]]
        chunks = await get_chunk_details(chunk_repo, chunk_ids)

        # Knee detection
        from app.core.config import get_app_settings

        knee_config = get_app_settings().reranker.get("knee", {})
        sensitivity = knee_config.get("sensitivity", 0.5)
        early_bias = knee_config.get("early_bias", 0.3)
        scores = [score for _, score in res[: args.top_k]]
        cutoff_index = find_knee_point(scores, sensitivity=sensitivity, early_bias=early_bias)

        print(f"\n=== {name} (топ {args.top_k}) ===")

        for rank, (chunk_id, score) in enumerate(res[: args.top_k], 1):
            chunk = next((c for c in chunks if c["id"] == chunk_id), None)
            text = chunk["text"][:80] if chunk else ""

            positions = []
            for m in method_order:
                if m == name:
                    positions.append(f"{rank}")
                elif m in all_method_maps:
                    pos = all_method_maps[m].get(chunk_id, -1)
                    positions.append(str(pos) if pos > 0 else "-")

            pos_str = f"({', '.join(positions)})"

            # Add prefix for results below cutoff
            prefix = "  " if cutoff_index and rank > cutoff_index else ""
            print(f"{prefix}{rank:2}. id={chunk_id} score={score:.4f} | {pos_str} | {text}")

        if cutoff_index:
            print(f"--- Рекомендуемое отсечение (knee) после позиции {cutoff_index} ---")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
