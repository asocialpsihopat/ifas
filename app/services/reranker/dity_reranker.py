"""
Реализация реранкера на базе DiTy/cross-encoder-russian-msmarco.

Использует sentence-transformers CrossEncoder с ONNX-бэкендом для ускорения инференса.
Параметры производительности (threads, batch_size, inter_op_threads,
graph_optimization_level) настраиваются через .env с fallback на config/settings.yaml.
"""

import asyncio
import os
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

from app.core.logging import get_logger
from app.services.reranker.base import BaseReranker

logger = get_logger(__name__)

# OMP_NUM_THREADS нужно установить до импорта onnxruntime / sentence-transformers,
# чтобы BLAS/MKL библиотеки не создавали лишние потоки.
# Значение по умолчанию 1 = не плодить потоки через OpenMP;
# ONNX Runtime управляет потоками сам через intra/inter_op_num_threads.
_omp_threads = os.environ.get(
    "IFAS_OMP_NUM_THREADS",
    os.environ.get("OMP_NUM_THREADS", "1"),
)
os.environ.setdefault("OMP_NUM_THREADS", _omp_threads)

DEFAULT_MODEL = "DiTy/cross-encoder-russian-msmarco"
ONNX_EXPORT_PATH = Path("/app/models/dity-onnx")


class DiTyReranker(BaseReranker):
    """
    Реализация реранкера с использованием DiTy Russian MS MARCO.

    Использует ONNX-бэкенд sentence-transformers для ускорения инференса на CPU.
    Если в /app/models/dity-onnx/ есть предварительно экспортированная ONNX-модель
    (собрана с EXPORT_ONNX=true), загружается она (INT8 dynamic quantized).
    Иначе — ленивый экспорт с HF Hub.

    Attributes:
        model_name: Название модели на HuggingFace.
        max_length: Максимальная длина последовательности.
        device: Устройство для инференса (cpu, cuda).
        threads: Количество потоков ONNX Runtime (intra_op_num_threads).
        batch_size: Размер батча для predict.
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        max_length: int = 512,
        device: str = "cpu",
    ) -> None:
        """
        Инициализирует реранкер с ONNX-бэкендом.

        Параметры threads, batch_size, inter_op_threads, graph_optimization_level
        читаются из:
          1. env IFAS_RERANKER_* (см. конкретные переменные)
          2. config/settings.yaml → reranker.*
          3. Хардкоднутые значения

        Args:
            model_name: Название модели на HuggingFace (запасной вариант,
                если нет предварительного экспорта).
            max_length: Максимальная длина последовательности.
            device: Устройство для инференса.
        """
        import onnxruntime as ort
        from sentence_transformers import CrossEncoder

        self.model_name = model_name
        self.max_length = max_length
        self.device = device
        self.timeout = 120.0
    
        # Env-driven config: env → settings.yaml → defaults
        # get_app_settings() is mocked in conftest.py; isinstance check
        # protects against MagicMock.get() returning mock values.
        from app.core.config import SettingsSection, get_app_settings

        rc = get_app_settings().reranker
        if isinstance(rc, dict):
            self.threads = int(
                os.environ.get(
                    "IFAS_RERANKER_THREADS",
                    str(rc.get("threads", 2)),
                )
            )
            self.batch_size = int(
                os.environ.get(
                    "IFAS_RERANKER_BATCH_SIZE",
                    str(rc.get("batch_size", 32)),
                )
            )
            self.inter_op_threads = int(
                os.environ.get(
                    "IFAS_RERANKER_INTER_OP_THREADS",
                    str(rc.get("inter_op_threads", 1)),
                )
            )
            raw_opt_level = os.environ.get(
                "IFAS_RERANKER_GRAPH_OPT_LEVEL",
                str(rc.get("graph_optimization_level", "all")),
            )
        elif isinstance(rc, SettingsSection):
            self.threads = int(os.environ.get("IFAS_RERANKER_THREADS", str(rc.threads)))
            self.batch_size = int(os.environ.get("IFAS_RERANKER_BATCH_SIZE", str(rc.batch_size)))
            self.inter_op_threads = int(os.environ.get("IFAS_RERANKER_INTER_OP_THREADS", str(rc.inter_op_threads)))
            raw_opt_level = os.environ.get("IFAS_RERANKER_GRAPH_OPT_LEVEL", str(rc.graph_optimization_level))
        else:
            self.threads = int(os.environ.get("IFAS_RERANKER_THREADS", "2"))
            self.batch_size = int(os.environ.get("IFAS_RERANKER_BATCH_SIZE", "32"))
            self.inter_op_threads = int(os.environ.get("IFAS_RERANKER_INTER_OP_THREADS", "1"))
            raw_opt_level = os.environ.get("IFAS_RERANKER_GRAPH_OPT_LEVEL", "all")
    
        model_path = (
            str(ONNX_EXPORT_PATH)
            if ONNX_EXPORT_PATH.is_dir() and (ONNX_EXPORT_PATH / "model.onnx").exists()
            else model_name
        )
    
        level_map = {
            "disable": ort.GraphOptimizationLevel.ORT_DISABLE_ALL,
            "basic": ort.GraphOptimizationLevel.ORT_ENABLE_BASIC,
            "extended": ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED,
            "all": ort.GraphOptimizationLevel.ORT_ENABLE_ALL,
        }
        try:
            graph_opt_level = level_map.get(
                raw_opt_level.lower() if isinstance(raw_opt_level, str) else "",
                ort.GraphOptimizationLevel.ORT_ENABLE_ALL,
            )
        except (AttributeError, ValueError):
            graph_opt_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    
        session_options = ort.SessionOptions()
        session_options.graph_optimization_level = graph_opt_level
        session_options.intra_op_num_threads = self.threads
        session_options.inter_op_num_threads = self.inter_op_threads
        session_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        session_options.enable_cpu_mem_arena = True
    
        logger.info(
            "loading_reranker_model",
            model=model_path,
            backend="onnx",
            threads=self.threads,
            inter_op_threads=self.inter_op_threads,
            graph_optimization_level=raw_opt_level,
            batch_size=self.batch_size,
        )
    
        self.model = CrossEncoder(
            model_name_or_path=model_path,
            backend="onnx",
            max_length=max_length,
            model_kwargs={
                "provider": "CPUExecutionProvider",
                "provider_options": {"intra_op_num_threads": self.threads},
                "session_options": session_options,
            },
        )
    
        logger.info("reranker_model_loaded", model=model_path)

    async def rerank(self, query: str, documents: list[str]) -> list[tuple[int, float]]:
        """
        Выполняет реранкинг документов.

        Выполняет predict в отдельном потоке, чтобы не блокировать event loop.

        Args:
            query: Поисковый запрос.
            documents: Список текстов документов.

        Returns:
            list[tuple[int, float]]: Список (индекс, скор), отсортированный по убыванию.
        """
        if not documents:
            return []

        pairs = [[query, doc] for doc in documents]

        batch_size = getattr(self, "batch_size", 32)
        try:
            scores = await asyncio.wait_for(
                asyncio.to_thread(
                    self.model.predict,
                    pairs,
                    batch_size=batch_size,
                    show_progress_bar=False,
                ),
                timeout=self.timeout,
            )
        except TimeoutError:
            logger.error("rerank_timeout", query=query, num_docs=len(documents))
            return []

        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

        return [(idx, float(scores[idx])) for idx in ranked_indices]
