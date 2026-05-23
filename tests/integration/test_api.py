"""
Интеграционные тесты для сервисного слоя.

Тестируют бизнес-логику с реальными зависимостями,
но без HTTP-слоя и без реальной БД.
"""

from unittest.mock import MagicMock

import pytest


class TestStatisticsUtils:
    """Тесты утилит статистики."""

    def test_calc_stats_with_values(self):
        """Тест: calc_stats вычисляет статистику."""
        from app.utils.statistics import calc_stats

        values = [10, 20, 30, 40, 50]
        stats = calc_stats(values)

        assert stats["sum"] == 150
        assert stats["avg"] == 30.0
        assert stats["median"] == 30
        assert stats["min"] == 10
        assert stats["max"] == 50

    def test_calc_stats_empty(self):
        """Тест: calc_stats возвращает None для пустого списка."""
        from app.utils.statistics import calc_stats

        stats = calc_stats([])

        assert stats["sum"] is None
        assert stats["avg"] is None
        assert stats["median"] is None

    def test_calc_stats_int_rounds(self):
        """Тест: calc_stats_int округляет значения."""
        from app.utils.statistics import calc_stats_int

        values = [10.5, 20.3, 30.7]
        stats = calc_stats_int(values)

        assert stats["sum"] == 62
        assert isinstance(stats["avg"], int)


class TestChunkingService:
    """Тесты сервиса чанкинга."""

    def test_extract_summaries_from_results(self):
        """Тест: извлечение summaries из результатов."""
        from app.services.chunking import ChunkingService

        summary_mock = MagicMock()
        summary_mock.headline = "Test headline"
        summary_mock.overall_sentiment = 0.5
        summary_mock.is_detailed = True
        summary_mock.main_topics = ["topic1"]
        summary_mock.writing_style = "narrative"

        result = MagicMock()
        result.feedback_id = 1
        result.feedback_summary = summary_mock

        service = ChunkingService()
        summaries = service.extract_summaries_from_results([result])

        assert 1 in summaries
        assert summaries[1].headline == "Test headline"

    def test_extract_chunks_from_results(self):
        """Тест: извлечение чанков из результатов."""
        from app.services.chunking import ChunkingService

        chunk_mock = MagicMock()
        chunk_mock.chunk_id = "c1"
        chunk_mock.text = "Test text"
        chunk_mock.sentiment = 0.5
        chunk_mock.topics = ["topic1"]
        chunk_mock.chunk_type = "praise"

        result = MagicMock()
        result.feedback_id = 1
        result.chunks = [chunk_mock]

        service = ChunkingService()
        chunks_by_feedback = service.extract_chunks_from_results([result])

        assert 1 in chunks_by_feedback
        assert len(chunks_by_feedback[1]) == 1


class TestEventEmitter:
    """Тесты системы событий."""

    @pytest.mark.asyncio
    async def test_emit_calls_registered_handlers(self):
        """Тест: emit вызывает обработчики для зарегистрированного типа события."""
        from datetime import datetime

        from app.events import ChunkCreated, EventEmitter

        emitter = EventEmitter()
        received_events = []

        def handler(event):
            received_events.append(event)

        emitter.subscribe(ChunkCreated, handler)

        event = ChunkCreated(
            chunk_id=1,
            text="Test",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.now(),
            lemma_text="",
        )
        await emitter.emit(event)

        assert len(received_events) == 1
        assert received_events[0] is event

    @pytest.mark.asyncio
    async def test_emit_ignores_unregistered_events(self):
        """Тест: emit без обработчиков не вызывает ошибок."""
        from datetime import datetime

        from app.events import ChunkCreated, EventEmitter

        emitter = EventEmitter()

        event = ChunkCreated(
            chunk_id=1,
            text="Test",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.now(),
        )

        # Должно выполниться без исключений
        await emitter.emit(event)


class TestRetryDecorator:
    """Тесты декоратора retry."""

    @pytest.mark.asyncio
    async def test_async_retry_succeeds_on_second_attempt(self):
        """Тест: async_retry повторяет вызов при ошибке."""
        from app.utils.retry import async_retry

        call_count = 0

        @async_retry(max_attempts=3, delay=0.001, backoff=2.0, exceptions=(ValueError,))
        async def flaky_function():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("temporary error")
            return "success"

        result = await flaky_function()
        assert result == "success"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_async_retry_raises_after_max_attempts(self):
        """Тест: async_retry поднимает ошибку после исчерпания попыток."""
        from app.utils.retry import async_retry

        @async_retry(max_attempts=2, delay=0.001, backoff=2.0, exceptions=(ValueError,))
        async def always_fails():
            raise ValueError("permanent error")

        with pytest.raises(ValueError):
            await always_fails()
