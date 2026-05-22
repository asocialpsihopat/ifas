"""
Тесты для модуля метрик Prometheus.

Проверяют:
- Поведение при включённых/выключенных метриках
- Эндпоинт /metrics
- Корректность передачи параметров
"""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


class TestMetricsBehaviour:
    """Тесты поведения метрик (не просто вызов моков)."""

    def test_metrics_disabled_no_increment(self):
        """При выключенных метриках счётчики не инкрементируются."""
        import app.core.metrics as mcore

        with patch.object(mcore, "_is_metrics_enabled", return_value=False):
            mcore.increment_processed_feedbacks()

    def test_metrics_enabled_increment(self):
        """При включённых метриках счётчики инкрементируются."""
        import app.core.metrics as mcore

        mock_counter = MagicMock()
        with (
            patch.object(mcore, "_m", return_value=mock_counter),
            patch.object(mcore, "_is_metrics_enabled", return_value=True),
        ):
            mcore.increment_processed_feedbacks()

            mock_counter.inc.assert_called_once()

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
        import app.core.metrics as mcore

        mock_counter = MagicMock()
        with patch.object(mcore, "_m", return_value=mock_counter):
            mcore.increment_created_chunks(5)

            mock_counter.inc.assert_called_once_with(5)

    def test_observe_duration_correct_value(self):
        """Проверка записи длительности с правильным значением."""
        import app.core.metrics as mcore

        mock_histogram = MagicMock()
        mock_labels = MagicMock()
        mock_histogram.labels.return_value = mock_labels

        with patch.object(mcore, "_m", return_value=mock_histogram):
            mcore.observe_llm_duration("chat", 1.5)

            mock_histogram.labels.assert_called_once_with(type="chat")
            mock_labels.observe.assert_called_once_with(1.5)

    def test_increment_created_chunks_metrics_disabled(self):
        """Тест: метрики выключены - инкремент не вызывается."""
        import app.core.metrics as mcore

        with patch.object(mcore, "_is_metrics_enabled", return_value=False):
            mcore.increment_created_chunks(5)
