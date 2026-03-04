"""
Тесты для модуля метрик Prometheus.
"""

import pytest
from unittest.mock import patch, MagicMock


class TestMetrics:
    """Тесты для функций метрик."""

    def test_increment_processed_feedbacks(self):
        """Тест инкремента счетчика обработанных отзывов."""
        with patch("app.api.metrics.PROCESSED_FEEDBACKS") as mock_counter:
            mock_counter.inc = MagicMock()

            from app.api.metrics import increment_processed_feedbacks

            increment_processed_feedbacks()

            mock_counter.inc.assert_called_once()

    def test_increment_created_chunks(self):
        """Тест инкремента счетчика созданных чанков."""
        with patch("app.api.metrics.CREATED_CHUNKS") as mock_counter:
            mock_counter.inc = MagicMock()

            from app.api.metrics import increment_created_chunks

            increment_created_chunks(5)

            mock_counter.inc.assert_called_once_with(5)

    def test_increment_created_chunks_default(self):
        """Тест инкремента счетчика чанков с значением по умолчанию."""
        with patch("app.api.metrics.CREATED_CHUNKS") as mock_counter:
            mock_counter.inc = MagicMock()

            from app.api.metrics import increment_created_chunks

            increment_created_chunks()

            mock_counter.inc.assert_called_once_with(1)

    def test_increment_llm_requests(self):
        """Тест инкремента счетчика запросов к LLM."""
        with patch("app.api.metrics.LLM_REQUESTS") as mock_counter:
            mock_labels = MagicMock()
            mock_counter.labels.return_value = mock_labels
            mock_labels.inc = MagicMock()

            from app.api.metrics import increment_llm_requests

            increment_llm_requests("chat")

            mock_counter.labels.assert_called_once_with(type="chat")
            mock_labels.inc.assert_called_once()

    def test_increment_rag_requests(self):
        """Тест инкремента счетчика RAG запросов."""
        with patch("app.api.metrics.RAG_REQUESTS") as mock_counter:
            mock_counter.inc = MagicMock()

            from app.api.metrics import increment_rag_requests

            increment_rag_requests()

            mock_counter.inc.assert_called_once()

    def test_increment_errors(self):
        """Тест инкремента счетчика ошибок."""
        with patch("app.api.metrics.ERRORS") as mock_counter:
            mock_labels = MagicMock()
            mock_counter.labels.return_value = mock_labels
            mock_labels.inc = MagicMock()

            from app.api.metrics import increment_errors

            increment_errors("database")

            mock_counter.labels.assert_called_once_with(type="database")
            mock_labels.inc.assert_called_once()

    def test_observe_llm_duration(self):
        """Тест записи длительности запроса к LLM."""
        with patch("app.api.metrics.LLM_REQUEST_DURATION") as mock_histogram:
            mock_labels = MagicMock()
            mock_histogram.labels.return_value = mock_labels
            mock_labels.observe = MagicMock()

            from app.api.metrics import observe_llm_duration

            observe_llm_duration("chat", 1.5)

            mock_histogram.labels.assert_called_once_with(type="chat")
            mock_labels.observe.assert_called_once_with(1.5)

    def test_observe_rag_duration(self):
        """Тест записи длительности RAG запроса."""
        with patch("app.api.metrics.RAG_REQUEST_DURATION") as mock_histogram:
            mock_histogram.observe = MagicMock()

            from app.api.metrics import observe_rag_duration

            observe_rag_duration(2.0)

            mock_histogram.observe.assert_called_once_with(2.0)

    def test_metrics_endpoint(self):
        """Тест эндпоинта метрик."""
        from fastapi.testclient import TestClient
        from unittest.mock import patch

        with patch("app.api.metrics.generate_latest") as mock_generate:
            mock_generate.return_value = b"# HELP test\n# TYPE test counter\ntest 1"

            from app.api.metrics import router
            from fastapi import FastAPI

            app = FastAPI()
            app.include_router(router)

            client = TestClient(app)
            response = client.get("/metrics")

            assert response.status_code == 200
            assert response.content == b"# HELP test\n# TYPE test counter\ntest 1"

    def test_increment_processed_feedbacks_metrics_disabled(self):
        """Тест: метрики выключены - инкремент не вызывается."""
        from app.api.metrics import increment_processed_feedbacks
        import app.api.metrics as metrics_module

        original_processed = metrics_module.PROCESSED_FEEDBACKS
        metrics_module.PROCESSED_FEEDBACKS = None

        try:
            increment_processed_feedbacks()
        finally:
            metrics_module.PROCESSED_FEEDBACKS = original_processed

    def test_increment_created_chunks_metrics_disabled(self):
        """Тест: метрики выключены - инкремент не вызывается."""
        from app.api.metrics import increment_created_chunks
        import app.api.metrics as metrics_module

        original_chunks = metrics_module.CREATED_CHUNKS
        metrics_module.CREATED_CHUNKS = None

        try:
            increment_created_chunks(5)
        finally:
            metrics_module.CREATED_CHUNKS = original_chunks
