"""
Тесты для модуля аккумулятора батчей.

Tests:
    TestBatchAccumulator: Тесты класса BatchAccumulator.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestBatchAccumulator:
    """Тесты для класса BatchAccumulator."""

    @pytest.fixture
    def mock_redis(self):
        """Создаёт асинхронный мок Redis клиента."""
        redis = AsyncMock()
        redis.eval = AsyncMock(return_value=[0, "{}"])
        redis.hmget = AsyncMock(return_value=[None, None, None])
        redis.delete = AsyncMock()
        redis.scan = AsyncMock(return_value=(0, []))
        return redis

    @pytest.fixture
    def mock_settings(self):
        """Создаёт мок настроек."""
        settings = MagicMock()
        settings.max_batch_tokens = 12000
        settings.reserve_tokens_for_response = 4000
        settings.batch_timeout_seconds = 30
        return settings

    @pytest.mark.asyncio
    async def test_add_feedback_new_buffer(self, mock_redis, mock_settings):
        """Тест добавления первого отзыва в пустой буфер."""
        mock_redis.eval = AsyncMock(return_value=[0, "{}"])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            should_flush, flushed_ids = await accumulator.add_feedback(1, 100)

            assert should_flush is False
            assert flushed_ids is None
            mock_redis.eval.assert_called_once()

    @pytest.mark.asyncio
    async def test_add_feedback_triggers_flush(self, mock_redis, mock_settings):
        """Тест что добавление триггерит flush при превышении лимита."""
        mock_redis.eval = AsyncMock(return_value=[1, "[1, 2, 3]"])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            should_flush, flushed_ids = await accumulator.add_feedback(4, 5000)

            assert should_flush is True
            assert flushed_ids == [1, 2, 3]

    @pytest.mark.asyncio
    async def test_flush_buffer(self, mock_redis, mock_settings):
        """Тест принудительного flush."""
        mock_redis.hmget = AsyncMock(return_value=["[1, 2, 3]", "500", "1234567890"])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            result = await accumulator.flush_buffer()

            assert result == [1, 2, 3]
            mock_redis.delete.assert_called_once()

    @pytest.mark.asyncio
    async def test_flush_buffer_empty(self, mock_redis, mock_settings):
        """Тест flush пустого буфера."""
        mock_redis.hmget = AsyncMock(return_value=[None, None, None])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            result = await accumulator.flush_buffer()

            assert result is None

    @pytest.mark.asyncio
    async def test_get_buffer_info(self, mock_redis, mock_settings):
        """Тест получения информации о буфере."""
        mock_redis.hmget = AsyncMock(return_value=["[1, 2, 3]", "500", "1234567890"])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            info = await accumulator.get_buffer_info()

            assert info is not None
            assert info["feedback_ids"] == [1, 2, 3]
            assert info["total_tokens"] == 500
            assert info["feedback_count"] == 3

    @pytest.mark.asyncio
    async def test_get_buffer_info_empty(self, mock_redis, mock_settings):
        """Тест получения информации о пустом буфере."""
        mock_redis.hmget = AsyncMock(return_value=[None, None, None])

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            info = await accumulator.get_buffer_info()

            assert info is None

    @pytest.mark.asyncio
    async def test_flush_timed_out_buffers(self, mock_redis, mock_settings):
        """Тест flush буферов по таймауту."""
        import time

        current_time = int(time.time())
        old_time = current_time - 60

        mock_redis.scan = AsyncMock(return_value=(0, ["batch_buffer:stage1:1"]))
        mock_redis.hmget = AsyncMock(
            return_value=[str(old_time), "[1, 2]"]
        )

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            flushed = await accumulator.flush_timed_out_buffers()

            assert len(flushed) == 1
            assert flushed[0] == [1, 2]

    @pytest.mark.asyncio
    async def test_flush_timed_out_buffers_empty(self, mock_redis, mock_settings):
        """Тест flush когда нет буферов."""
        mock_redis.scan = AsyncMock(return_value=(0, []))

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            flushed = await accumulator.flush_timed_out_buffers()

            assert flushed == []

    @pytest.mark.asyncio
    async def test_get_all_buffer_keys(self, mock_redis, mock_settings):
        """Тест получения всех ключей буферов."""
        mock_redis.scan = AsyncMock(return_value=(0, ["key1", "key2"]))

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            keys = await accumulator.get_all_buffer_keys()

            assert len(keys) == 2
            assert "key1" in keys
            assert "key2" in keys

    @pytest.mark.asyncio
    async def test_clear_all_buffers(self, mock_redis, mock_settings):
        """Тест очистки всех буферов."""
        mock_redis.scan = AsyncMock(return_value=(0, ["key1", "key2"]))
        mock_redis.delete = AsyncMock(return_value=2)

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            count = await accumulator.clear_all_buffers()

            assert count == 2
            mock_redis.delete.assert_called_once_with("key1", "key2")

    @pytest.mark.asyncio
    async def test_clear_all_buffers_empty(self, mock_redis, mock_settings):
        """Тест очистки когда нет буферов."""
        mock_redis.scan = AsyncMock(return_value=(0, []))

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            count = await accumulator.clear_all_buffers()

            assert count == 0
            mock_redis.delete.assert_not_called()


class TestBatchAccumulatorSequence:
    """Тесты последовательной работы с буфером через mock Redis."""

    @pytest.mark.asyncio
    async def test_add_feedback_sequence(self):
        """Тест последовательного добавления отзывов до триггера flush."""
        mock_redis = AsyncMock()
        mock_redis.eval = AsyncMock(side_effect=[
            [0, "{}"],       # add 1: buffer not full
            [0, "{}"],       # add 2: buffer not full
            [1, "[1,2,3]"],  # add 3: buffer full, flush
        ])

        mock_settings = MagicMock()
        mock_settings.max_batch_tokens = 12000
        mock_settings.reserve_tokens_for_response = 4000
        mock_settings.batch_timeout_seconds = 30

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)

            should_flush, flushed_ids = await accumulator.add_feedback(1, 100)
            assert should_flush is False
            assert flushed_ids is None

            should_flush, flushed_ids = await accumulator.add_feedback(2, 200)
            assert should_flush is False
            assert flushed_ids is None

            should_flush, flushed_ids = await accumulator.add_feedback(3, 15000)
            assert should_flush is True
            assert flushed_ids == [1, 2, 3]
            assert mock_redis.eval.call_count == 3

    @pytest.mark.asyncio
    async def test_buffer_timeout(self):
        """Тест таймаута буфера: flush по превышению времени ожидания."""
        import time

        mock_redis = AsyncMock()
        mock_redis.scan = AsyncMock(return_value=(0, ["batch_buffer:stage1"]))
        mock_redis.hmget = AsyncMock(
            return_value=[str(int(time.time()) - 60), '[1, 2, 3]']
        )
        mock_redis.delete = AsyncMock()

        mock_settings = MagicMock()
        mock_settings.max_batch_tokens = 12000
        mock_settings.reserve_tokens_for_response = 4000
        mock_settings.batch_timeout_seconds = 30

        with patch("app.services.batch_accumulator.get_app_settings", return_value=mock_settings):
            from app.services.batch_accumulator import BatchAccumulator

            accumulator = BatchAccumulator(redis_client=mock_redis)
            buffers = await accumulator.get_timed_out_buffers()

            assert len(buffers) == 1
            key, ids = buffers[0]
            assert key == "batch_buffer:stage1"
            assert ids == [1, 2, 3]

            flushed = await accumulator.flush_timed_out_buffers()
            assert len(flushed) == 1
            assert flushed[0] == [1, 2, 3]
            mock_redis.delete.assert_called_once_with("batch_buffer:stage1")
