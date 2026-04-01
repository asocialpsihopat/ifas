"""
Тесты для модуля аккумулятора батчей.

Tests:
    TestBatchAccumulator: Тесты класса BatchAccumulator.
"""

import json
from unittest.mock import MagicMock, patch

import pytest


class TestBatchAccumulator:
    """Тесты для класса BatchAccumulator."""

    @pytest.fixture
    def mock_redis(self):
        """Создаёт мок Redis клиента."""
        redis = MagicMock()
        redis.eval = MagicMock(return_value=[0, "{}"])
        redis.hmget = MagicMock(return_value=[None, None, None])
        redis.delete = MagicMock()
        redis.scan = MagicMock(return_value=(0, []))
        return redis

    @pytest.fixture
    def mock_settings(self):
        """Создаёт мок настроек."""
        settings = MagicMock()
        settings.max_batch_tokens = 12000
        settings.reserve_tokens_for_response = 4000
        settings.batch_timeout_seconds = 30
        return settings

    def test_add_feedback_new_buffer(self, mock_redis, mock_settings):
        """Тест добавления первого отзыва в пустой буфер."""
        mock_redis.eval = MagicMock(return_value=[0, "{}"])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            should_flush, flushed_ids = accumulator.add_feedback(1, 100)

            assert should_flush is False
            assert flushed_ids is None
            mock_redis.eval.assert_called_once()

    def test_add_feedback_triggers_flush(self, mock_redis, mock_settings):
        """Тест что добавление триггерит flush при превышении лимита."""
        mock_redis.eval = MagicMock(return_value=[1, "[1, 2, 3]"])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            should_flush, flushed_ids = accumulator.add_feedback(4, 5000)

            assert should_flush is True
            assert flushed_ids == [1, 2, 3]

    def test_flush_buffer(self, mock_redis, mock_settings):
        """Тест принудительного flush."""
        mock_redis.hmget = MagicMock(return_value=["[1, 2, 3]", "500", "1234567890"])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            result = accumulator.flush_buffer()

            assert result == [1, 2, 3]
            mock_redis.delete.assert_called_once()

    def test_flush_buffer_empty(self, mock_redis, mock_settings):
        """Тест flush пустого буфера."""
        mock_redis.hmget = MagicMock(return_value=[None, None, None])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            result = accumulator.flush_buffer()

            assert result is None

    def test_get_buffer_info(self, mock_redis, mock_settings):
        """Тест получения информации о буфере."""
        mock_redis.hmget = MagicMock(return_value=["[1, 2, 3]", "500", "1234567890"])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            info = accumulator.get_buffer_info()

            assert info is not None
            assert info["feedback_ids"] == [1, 2, 3]
            assert info["total_tokens"] == 500
            assert info["feedback_count"] == 3

    def test_get_buffer_info_empty(self, mock_redis, mock_settings):
        """Тест получения информации о пустом буфере."""
        mock_redis.hmget = MagicMock(return_value=[None, None, None])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            info = accumulator.get_buffer_info()

            assert info is None

    def test_flush_timed_out_buffers(self, mock_redis, mock_settings):
        """Тест flush буферов по таймауту."""
        import time

        old_time = int(time.time()) - 60
        current_time = int(time.time())

        def scan_side_effect(cursor, match=None, count=None):
            if cursor == 0:
                return (1, ["batch_buffer:stage1:1"])
            return (0, ["batch_buffer:stage1:2"])

        def hmget_side_effect(*keys):
            key = keys[0] if keys else None
            if key == "batch_buffer:stage1:1":
                return [str(old_time), "[1, 2]"]
            elif key == "batch_buffer:stage1:2":
                return [str(current_time), "[3, 4]"]
            return [None, None]

        mock_redis.scan = MagicMock(side_effect=scan_side_effect)
        mock_redis.hmget = MagicMock(side_effect=hmget_side_effect)

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            flushed = accumulator.flush_timed_out_buffers()

            assert len(flushed) == 1
            assert flushed[0] == [1, 2]

    def test_flush_timed_out_buffers_empty(self, mock_redis, mock_settings):
        """Тест flush когда нет буферов."""
        mock_redis.scan = MagicMock(return_value=(0, []))

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            flushed = accumulator.flush_timed_out_buffers()

            assert flushed == []

    def test_get_all_buffer_keys(self, mock_redis, mock_settings):
        """Тест получения всех ключей буферов."""
        mock_redis.scan = MagicMock(return_value=(0, ["key1", "key2"]))

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            keys = accumulator.get_all_buffer_keys()

            assert len(keys) == 2
            assert "key1" in keys
            assert "key2" in keys

    def test_clear_all_buffers(self, mock_redis, mock_settings):
        """Тест очистки всех буферов."""
        mock_redis.scan = MagicMock(return_value=(0, ["key1", "key2"]))
        mock_redis.delete = MagicMock(return_value=2)

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            count = accumulator.clear_all_buffers()

            assert count == 2
            mock_redis.delete.assert_called_once_with("key1", "key2")

    def test_clear_all_buffers_empty(self, mock_redis, mock_settings):
        """Тест очистки когда нет буферов."""
        mock_redis.scan = MagicMock(return_value=(0, []))

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            count = accumulator.clear_all_buffers()

            assert count == 0
            mock_redis.delete.assert_not_called()


class TestBatchAccumulatorIntegration:
    """Интеграционные тесты с fakeredis."""

    @pytest.mark.integration
    @pytest.mark.skip(reason="fakeredis не поддерживает Lua скрипты")
    def test_add_feedback_sequence(self):
        """Тест последовательного добавления отзывов."""
        pass

    @pytest.mark.integration
    @pytest.mark.skip(reason="fakeredis не поддерживает Lua скрипты")
    def test_buffer_timeout(self):
        """Тест таймаута буфера."""
        pass
