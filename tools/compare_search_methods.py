#!/usr/bin/env python3
"""
Скрипт для сравнительного тестирования методов поиска.

Позволяет сравнить качество и скорость различных методов поиска:
- vector_only: только векторный поиск (pgvector)
- bm25_only: только полнотекстовый поиск (BM25)
- hybrid: гибридный поиск с RRF (Reciprocal Rank Fusion)
- hybrid_rerank: гибридный поиск с RRF и реранкингом

Usage:
    python tools/compare_search_methods.py --query "ваш запрос" [опции]

Options:
    --query TEXT        Текст запроса (обязательно)
    --methods LIST      Методы через запятую: vector_only,bm25_only,hybrid,hybrid_rerank
    --top-k INT         Количество результатов для вывода (по умолчанию 10)
    --rrf-k INT         Константа k для RRF (по умолчанию 60)
    --verbose           Выводить полный текст чанков
    --output FILE       Путь для сохранения JSON-отчёта
    --db-host HOST      Хост PostgreSQL (переопределяет настройки)
    --db-port PORT      Порт PostgreSQL (переопределяет настройки)
"""

import argparse
import asyncio
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.database import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from app.db.repositories.repositories import ChunkRepository
from app.services.bm25_index import BM25Index
from app.services.chunking import EmbeddingService
from app.utils.text_processing import lemmatize_text

if TYPE_CHECKING:
    from app.services.reranker.base import BaseReranker

logger = get_logger(__name__)


@dataclass
class MethodResult:
    """Результаты выполнения одного метода поиска."""

    method_name: str
    execution_time_ms: float
    results: list[tuple[int, float]]  # (chunk_id, score)
    chunk_data: list[dict[str, Any]] = field(default_factory=list)


def rrf_fusion(
    vector_results: list[tuple[int, float]],
    bm25_results: list[tuple[int, float]],
    k: int = 60,
    limit: int = 10,
) -> list[tuple[int, float]]:
    """
    Объединяет результаты через Reciprocal Rank Fusion.

    Score = 1/(k + rank_vector) + 1/(k + rank_bm25)

    Args:
        vector_results: Результаты векторного поиска (chunk_id, score).
        bm25_results: Результаты BM25 поиска (chunk_id, score).
        k: Константа для RRF (по умолчанию 60).
        limit: Максимальное количество результатов.

    Returns:
        list[tuple[int, float]]: Отсортированные по RRF score.
    """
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


def format_parallel_table(
    method_results: list[MethodResult],
    top_k: int,
) -> str:
    """
    Форматирует параллельную таблицу сравнения результатов.

    Args:
        method_results: Список результатов методов.
        top_k: Количество топ-результатов.

    Returns:
        str: Отформатированная таблица.
    """
    lines = []
    header = f"{'Ранг':<6}"
    for result in method_results:
        header += f" | {result.method_name:<20}"
    lines.append(header)
    lines.append("-" * len(header))

    for rank in range(1, top_k + 1):
        row = f"{rank:<6}"
        for result in method_results:
            if rank <= len(result.results):
                chunk_id, score = result.results[rank - 1]
                cell = f"id={chunk_id} (score={score:.3f})"
            else:
                cell = "-"
            row += f" | {cell:<20}"
        lines.append(row)

    return "\n".join(lines)


def calculate_intersections(
    method_results: list[MethodResult],
) -> dict[str, dict[str, int]]:
    """
    Вычисляет пересечения chunk_id между методами.

    Args:
        method_results: Список результатов методов.

    Returns:
        dict: Матрица пересечений.
    """
    intersections: dict[str, dict[str, int]] = {}

    for r1 in method_results:
        intersections[r1.method_name] = {}
        set1 = {id for id, _ in r1.results[:10]}
        for r2 in method_results:
            set2 = {id for id, _ in r2.results[:10]}
            intersections[r1.method_name][r2.method_name] = len(set1 & set2)

    return intersections


def format_summary_table(
    method_results: list[MethodResult],
    intersections: dict[str, dict[str, int]],
) -> str:
    """
    Форматирует сводную таблицу результатов.

    Args:
        method_results: Список результатов методов.
        intersections: Матрица пересечений.

    Returns:
        str: Отформатированная сводная таблица.
    """
    lines = []
    header = f"{'Метод':<20} | {'Время (мс)':<10} | {'Результатов':<12} | {'Пересечения'}"
    lines.append(header)
    lines.append("-" * 80)

    for result in method_results:
        row = f"{result.method_name:<20} | {result.execution_time_ms:<10.1f} | {len(result.results):<12} | "
        inters = intersections.get(result.method_name, {})
        inters_str = ", ".join(f"{k}: {v}" for k, v in inters.items() if k != result.method_name)
        row += inters_str
        lines.append(row)

    return "\n".join(lines)


async def get_chunk_details(
    chunk_repo: ChunkRepository,
    chunk_ids: list[int],
) -> list[dict[str, Any]]:
    """
    Получает детальную информацию о чанках.

    Args:
        chunk_repo: Репозиторий чанков.
        chunk_ids: Список ID чанков.

    Returns:
        list[dict]: Список словарей с данными чанков.
    """
    from sqlalchemy import select

    from app.db.models import Chunk

    if not chunk_ids:
        return []

    query = select(Chunk).where(Chunk.id.in_(chunk_ids))
    result = await chunk_repo.session.execute(query)
    chunks = result.scalars().all()

    chunk_map = {c.id: c for c in chunks}
    details = []
    for cid in chunk_ids:
        chunk = chunk_map.get(cid)
        if chunk:
            details.append(
                {
                    "id": chunk.id,
                    "text": chunk.text,
                    "chunk_type": chunk.chunk_type,
                    "sentiment": chunk.sentiment,
                    "feedback_id": chunk.feedback_id,
                }
            )
    return details


async def search_vector_only(
    embedding_service: EmbeddingService,
    chunk_repo: ChunkRepository,
    query: str,
    top_k: int = 500,
) -> tuple[list[tuple[int, float]], float]:
    """
    Выполняет только векторный поиск.

    Args:
        embedding_service: Сервис эмбеддингов.
        chunk_repo: Репозиторий чанков.
        query: Текст запроса.
        top_k: Количество результатов.

    Returns:
        tuple: (результаты, время_выполнения_мс).
    """
    start = time.perf_counter()

    embedding = await embedding_service.embed_text(query)
    if embedding:
        candidates = await chunk_repo.search_by_embedding_with_scores(embedding, top_k=top_k)
        results = [(c.id, score) for c, score in candidates]
    else:
        results = []

    elapsed_ms = (time.perf_counter() - start) * 1000
    return results, elapsed_ms


async def search_bm25_only(
    bm25_index: BM25Index,
    query: str,
    top_k: int = 500,
) -> tuple[list[tuple[int, float]], float]:
    """
    Выполняет только BM25 поиск.

    Args:
        bm25_index: BM25 индекс.
        query: Текст запроса.
        top_k: Количество результатов.

    Returns:
        tuple: (результаты, время_выполнения_мс).
    """
    start = time.perf_counter()

    query_lemma = lemmatize_text(query)
    results = bm25_index.search(query_lemma, top_k=top_k)

    elapsed_ms = (time.perf_counter() - start) * 1000
    return results, elapsed_ms


async def search_hybrid(
    embedding_service: EmbeddingService,
    chunk_repo: ChunkRepository,
    bm25_index: BM25Index,
    query: str,
    top_k: int = 500,
    rrf_k: int = 60,
) -> tuple[list[tuple[int, float]], float]:
    """
    Выполняет гибридный поиск (векторный + BM25) с RRF.

    Args:
        embedding_service: Сервис эмбеддингов.
        chunk_repo: Репозиторий чанков.
        bm25_index: BM25 индекс.
        query: Текст запроса.
        top_k: Количество результатов.
        rrf_k: Константа для RRF.

    Returns:
        tuple: (результаты, время_выполнения_мс).
    """
    start = time.perf_counter()

    # Векторный поиск
    embedding = await embedding_service.embed_text(query)
    vector_results: list[tuple[int, float]] = []
    if embedding:
        candidates = await chunk_repo.search_by_embedding_with_scores(embedding, top_k=500)
        vector_results = [(c.id, score) for c, score in candidates]

    # BM25 поиск
    query_lemma = lemmatize_text(query)
    bm25_results = bm25_index.search(query_lemma, top_k=500)

    # RRF объединение
    results = rrf_fusion(vector_results, bm25_results, k=rrf_k, limit=top_k)

    elapsed_ms = (time.perf_counter() - start) * 1000
    return results, elapsed_ms


async def search_hybrid_rerank(
    embedding_service: EmbeddingService,
    chunk_repo: ChunkRepository,
    bm25_index: BM25Index,
    reranker: "BaseReranker",
    query: str,
    top_k: int = 500,
    rrf_k: int = 60,
    rerank_limit: int = 50,
) -> tuple[list[tuple[int, float]], float]:
    """
    Выполняет гибридный поиск с RRF и реранкингом.

    Args:
        embedding_service: Сервис эмбеддингов.
        chunk_repo: Репозиторий чанков.
        bm25_index: BM25 индекс.
        reranker: Реранкер.
        query: Текст запроса.
        top_k: Количество результатов.
        rrf_k: Константа для RRF.
        rerank_limit: Количество чанков для реранкинга.

    Returns:
        tuple: (результаты, время_выполнения_мс).
    """
    start = time.perf_counter()

    # Гибридный поиск
    embedding = await embedding_service.embed_text(query)
    vector_results: list[tuple[int, float]] = []
    if embedding:
        candidates = await chunk_repo.search_by_embedding_with_scores(embedding, top_k=500)
        vector_results = [(c.id, score) for c, score in candidates]

    query_lemma = lemmatize_text(query)
    bm25_results = bm25_index.search(query_lemma, top_k=500)

    hybrid_results = rrf_fusion(vector_results, bm25_results, k=rrf_k, limit=500)

    # Реранкинг (только топ-N чанков)
    if hybrid_results and reranker:
        try:
            # Берём только первые rerank_limit чанков для реранкинга
            rerank_candidates = hybrid_results[:rerank_limit]

            texts = []
            chunk_id_map: dict[int, int] = {}

            for _idx, (chunk_id, _) in enumerate(rerank_candidates):
                chunk = await chunk_repo.get_by_id(chunk_id)
                if chunk:
                    texts.append(chunk.text)
                    chunk_id_map[len(texts) - 1] = chunk_id

            if texts:
                ranked = await reranker.rerank(query, texts)
                new_results = []
                for idx, new_score in ranked:
                    if idx < len(texts):
                        orig_chunk_id = chunk_id_map[idx]
                        new_results.append((orig_chunk_id, new_score))
                hybrid_results = new_results[:top_k]
        except Exception as e:
            logger.error("reranking_failed", error=str(e))

    elapsed_ms = (time.perf_counter() - start) * 1000
    return hybrid_results[:top_k], elapsed_ms


async def main() -> None:  # noqa: PLR0912, PLR0915
    """Основная функция скрипта."""
    parser = argparse.ArgumentParser(
        description="Скрипт для сравнительного тестирования методов поиска"
    )
    parser.add_argument("--query", required=True, help="Текст запроса")
    parser.add_argument(
        "--methods",
        default="vector_only,bm25_only,hybrid,hybrid_rerank",
        help="Методы через запятую: vector_only,bm25_only,hybrid,hybrid_rerank",
    )
    parser.add_argument("--top-k", type=int, default=10, help="Количество результатов для вывода")
    parser.add_argument("--rrf-k", type=int, default=60, help="Константа k для RRF")
    parser.add_argument(
        "--rerank-limit",
        type=int,
        default=50,
        help="Количество чанков для реранкинга (по умолчанию 50)",
    )
    parser.add_argument("--verbose", action="store_true", help="Выводить полный текст чанков")
    parser.add_argument("--output", help="Путь для сохранения JSON-отчёта")
    parser.add_argument("--db-host", help="Хост PostgreSQL (переопределяет настройки)")
    parser.add_argument("--db-port", type=int, help="Порт PostgreSQL (переопределяет настройки)")

    args = parser.parse_args()

    configure_logging()
    logger = get_logger(__name__)

    # Создание session_maker
    settings = get_settings()

    if args.db_host or args.db_port:
        host = args.db_host if args.db_host else settings.postgres_host
        port = args.db_port if args.db_port else settings.postgres_port
        database_url = f"postgresql+asyncpg://{settings.postgres_user}:{settings.postgres_password}@{host}:{port}/{settings.postgres_db}"
        engine = create_async_engine(database_url, echo=False)
        session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        logger.info("using_custom_db_connection", host=host, port=port)
    else:
        from app.db.database import get_session_maker

        session_maker = get_session_maker()

    # Инициализация компонентов
    bm25_index = BM25Index(session_maker)

    if not bm25_index.corpus:
        await bm25_index.build_index()

    # Парсинг методов
    methods = [m.strip() for m in args.methods.split(",")]
    valid_methods = {"vector_only", "bm25_only", "hybrid", "hybrid_rerank"}
    methods = [m for m in methods if m in valid_methods]

    if not methods:
        print("Ошибка: не указано ни одного валидного метода")
        return

    # Выполнение поиска для каждого метода
    method_results: list[MethodResult] = []

    async with session_maker() as session:
        chunk_repo = ChunkRepository(session)
        embedding_service = EmbeddingService()

        # Предварительная загрузка чанков для методов, которым это нужно
        if "vector_only" in methods:
            print(f"\n{'=' * 80}")
            print("Выполнение: vector_only")
            print(f"{'=' * 80}")

            results, elapsed_ms = await search_vector_only(
                embedding_service, chunk_repo, args.query, top_k=500
            )
            method_result = MethodResult(
                method_name="vector_only",
                execution_time_ms=elapsed_ms,
                results=results[: args.top_k],
            )
            method_results.append(method_result)

            # Получаем детали чанков
            chunk_ids = [id for id, _ in method_result.results]
            method_result.chunk_data = await get_chunk_details(chunk_repo, chunk_ids)

        if "bm25_only" in methods:
            print(f"\n{'=' * 80}")
            print("Выполнение: bm25_only")
            print(f"{'=' * 80}")

            results, elapsed_ms = await search_bm25_only(bm25_index, args.query, top_k=500)
            method_result = MethodResult(
                method_name="bm25_only",
                execution_time_ms=elapsed_ms,
                results=results[: args.top_k],
            )
            method_results.append(method_result)

            chunk_ids = [id for id, _ in method_result.results]
            method_result.chunk_data = await get_chunk_details(chunk_repo, chunk_ids)

        if "hybrid" in methods:
            print(f"\n{'=' * 80}")
            print(f"Выполнение: hybrid (k={args.rrf_k})")
            print(f"{'=' * 80}")

            results, elapsed_ms = await search_hybrid(
                embedding_service,
                chunk_repo,
                bm25_index,
                args.query,
                top_k=500,
                rrf_k=args.rrf_k,
            )
            method_result = MethodResult(
                method_name="hybrid",
                execution_time_ms=elapsed_ms,
                results=results[: args.top_k],
            )
            method_results.append(method_result)

            chunk_ids = [id for id, _ in method_result.results]
            method_result.chunk_data = await get_chunk_details(chunk_repo, chunk_ids)

        if "hybrid_rerank" in methods:
            print(f"\n{'=' * 80}")
            print(f"Выполнение: hybrid_rerank (k={args.rrf_k})")
            print(f"{'=' * 80}")

            try:
                import time as time_module

                from app.services.reranker.qwen3_reranker import get_reranker

                load_start = time_module.perf_counter()
                reranker = get_reranker()
                load_time_ms = (time_module.perf_counter() - load_start) * 1000
                logger.info("reranker_load_time", load_time_ms=load_time_ms)
                print(f"Время загрузки реранкера: {load_time_ms:.1f} мс")
            except Exception as e:
                logger.error("reranker_init_failed", error=str(e))
                print(f"Ошибка инициализации реранкера: {e}")
                reranker = None

            if reranker:
                results, elapsed_ms = await search_hybrid_rerank(
                    embedding_service,
                    chunk_repo,
                    bm25_index,
                    reranker,
                    args.query,
                    top_k=500,
                    rrf_k=args.rrf_k,
                    rerank_limit=args.rerank_limit,
                )
                method_result = MethodResult(
                    method_name="hybrid_rerank",
                    execution_time_ms=elapsed_ms,
                    results=results[: args.top_k],
                )
                method_results.append(method_result)

                chunk_ids = [id for id, _ in method_result.results]
                method_result.chunk_data = await get_chunk_details(chunk_repo, chunk_ids)

    # Вывод результатов для каждого метода
    for method_result in method_results:
        print(f"\n{'=' * 80}")
        print(f"Метод: {method_result.method_name}")
        print(f"Время выполнения: {method_result.execution_time_ms:.1f} мс")
        print(f"Результатов: {len(method_result.results)}")
        print(f"{'=' * 80}")

        if not method_result.results:
            print("Результаты не найдены")
            continue

        print(
            f"{'Ранг':<6} | {'chunk_id':<10} | {'score':<12} | {'Тип':<10} | {'Сентимент':<10} | {'Текст'}"
        )
        print("-" * 100)

        for rank, (chunk_id, score) in enumerate(method_result.results, 1):
            chunk_info = next((c for c in method_result.chunk_data if c["id"] == chunk_id), None)
            if chunk_info:
                text_preview = chunk_info["text"] if args.verbose else chunk_info["text"][:100]
                print(
                    f"{rank:<6} | {chunk_id:<10} | {score:<12.4f} | "
                    f"{chunk_info['chunk_type']:<10} | {chunk_info['sentiment']:<10.2f} | {text_preview}"
                )

                if args.verbose:
                    print(f"{'':6} | Полный текст: {chunk_info['text']}")
                    print()

    # Параллельная таблица сравнения
    if len(method_results) > 1:
        print(f"\n{'=' * 80}")
        print("ПАРАЛЛЕЛЬНАЯ ТАБЛИЦА СРАВНЕНИЯ")
        print(f"{'=' * 80}")
        print(format_parallel_table(method_results, args.top_k))

    # Сводная таблица
    print(f"\n{'=' * 80}")
    print("СВОДНАЯ ТАБЛИЦА")
    print(f"{'=' * 80}")
    intersections = calculate_intersections(method_results)
    print(format_summary_table(method_results, intersections))

    # Сохранение в JSON
    if args.output:
        output_data = {
            "query": args.query,
            "methods": args.methods,
            "top_k": args.top_k,
            "rrf_k": args.rrf_k,
            "results": [],
        }

        for method_result in method_results:
            method_data = {
                "method": method_result.method_name,
                "execution_time_ms": method_result.execution_time_ms,
                "results_count": len(method_result.results),
                "chunks": [],
            }

            for rank, (chunk_id, score) in enumerate(method_result.results, 1):
                chunk_info = next((c for c in method_result.chunk_data if c["id"] == chunk_id), {})
                method_data["chunks"].append(
                    {
                        "rank": rank,
                        "chunk_id": chunk_id,
                        "score": score,
                        "text": chunk_info.get("text", ""),
                        "chunk_type": chunk_info.get("chunk_type", ""),
                        "sentiment": chunk_info.get("sentiment", 0.0),
                        "feedback_id": chunk_info.get("feedback_id", None),
                    }
                )

            output_data["results"].append(method_data)

        output_path = Path(args.output)
        output_path.write_text(json.dumps(output_data, ensure_ascii=False, indent=2))
        print(f"\nРезультаты сохранены: {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
