"""
Тесты для модуля метрик Prometheus.

Проверяют:
- Поведение при включённых/выключённых метриках
- Эндпоинт /metrics
- Корректность передачи параметров
"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


class TestMetricsBehaviour:
    """Тесты поведения метрик (не просто вызов моков)."""

    def test_metrics_disabled_no_increment(self):
        """При выключенных метриках счётчики не инкрементируются."""
        import app.api.metrics as metrics_module
        from app.api.metrics import PROCESSED_FEEDBACKS, increment_processed_feedbacks

        original_func = metrics_module._is_metrics_enabled
        metrics_module._is_metrics_enabled = lambda: False

        original_inc = PROCESSED_FEEDBACKS.inc
        call_count = [0]

        def track_inc(*args, **kwargs):
            call_count[0] += 1

        PROCESSED_FEEDBACKS.inc = track_inc

        try:
            increment_processed_feedbacks()
            assert call_count[0] == 0, "Counter should NOT be incremented when metrics disabled"
        finally:
            metrics_module._is_metrics_enabled = original_func
            PROCESSED_FEEDBACKS.inc = original_inc

    def test_metrics_enabled_increment(self):
        """При включённых метриках счётчики инкрементируются."""
        import app.api.metrics as metrics_module
        from app.api.metrics import PROCESSED_FEEDBACKS, increment_processed_feedbacks

        original_func = metrics_module._is_metrics_enabled
        metrics_module._is_metrics_enabled = lambda: True

        original_inc = PROCESSED_FEEDBACKS.inc
        call_count = [0]

        def track_inc(*args, **kwargs):
            call_count[0] += 1

        PROCESSED_FEEDBACKS.inc = track_inc

        try:
            increment_processed_feedbacks()
            assert call_count[0] == 1, "Counter SHOULD be incremented when metrics enabled"
        finally:
            metrics_module._is_metrics_enabled = original_func
            PROCESSED_FEEDBACKS.inc = original_inc

    def test_metrics_endpoint_returns_200(self):
        """Эндпоинт /metrics возвращает 200."""
        from fastapi import FastAPI

        from app.api.metrics import router

        with patch("app.api.metrics.generate_latest") as mock_generate:
            mock_generate.return_value = b"# HELP test\n# TYPE test counter\ntest 1"

            app = FastAPI()
            app.include_router(router)

            client = TestClient(app)
            response = client.get("/metrics")

            assert response.status_code == 200

    def test_increment_with_correct_value(self):
        """Проверка передачи правильного значения в счётчик."""
        from app.api.metrics import CREATED_CHUNKS, increment_created_chunks

        with patch("app.api.metrics.CREATED_CHUNKS") as mock_counter:
            mock_counter.inc = lambda x: None  # Just accept the call

            # Track actual arguments
            received_args = []
            mock_counter.inc = lambda x: received_args.append(x)

            increment_created_chunks(5)
            assert len(received_args) == 1
            assert received_args[0] == 5

    def test_observe_duration_correct_value(self):
        """Проверка записи длительности с правильным значением."""
        from app.api.metrics import observe_llm_duration

        with patch("app.api.metrics.LLM_REQUEST_DURATION") as mock_histogram:
            received_calls = []
            mock_labels = MagicMock()
            mock_histogram.labels.return_value = mock_labels
            mock_labels.observe = lambda x: received_calls.append(x)

            observe_llm_duration("chat", 1.5)

            assert len(received_calls) == 1
            assert received_calls[0] == 1.5

    def test_increment_created_chunks_metrics_disabled(self):
        """Тест: метрики выключены - инкремент не вызывается."""
        import app.api.metrics as metrics_module
        from app.api.metrics import CREATED_CHUNKS, increment_created_chunks

        original_func = metrics_module._is_metrics_enabled
        metrics_module._is_metrics_enabled = lambda: False

        original_inc = CREATED_CHUNKS.inc
        call_count = [0]

        def track_inc(n=1):
            call_count[0] += 1
            return original_inc(n)

        CREATED_CHUNKS.inc = track_inc

        try:
            increment_created_chunks(5)
            assert call_count[0] == 0, "Counter should NOT be incremented when metrics disabled"
        finally:
            metrics_module._is_metrics_enabled = original_func
            CREATED_CHUNKS.inc = original_inc
