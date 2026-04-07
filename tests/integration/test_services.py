"""
Интеграционные тесты сервисного слоя.

Тестируют реальную бизнес-логику сервисов с мокированными
внешними зависимостями (LLM, БД).
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.db.dto import AnswerTexts, FeedbackInput
from app.llm.base import (
    AnswerDetail,
    ChatResult,
    ChunkResult,
    EmbeddingResult,
    FeedbackResult,
    FeedbackSummary,
)


class TestChunkingServiceIntegration:
    """Интеграционные тесты ChunkingService."""

    @pytest.fixture
    def mock_provider(self):
        """Создаёт мок LLM провайдера."""
        provider = AsyncMock()
        return provider

    @pytest.fixture
    def chunking_service(self, mock_provider):
        """Создаёт ChunkingService с мокированным провайдером."""
        from app.services.chunking import ChunkingService

        return ChunkingService(provider=mock_provider)

    @pytest.mark.asyncio
    async def test_process_feedbacks_multistage_stage1_only(self, chunking_service, mock_provider):
        """Тест: многоэтапная обработка только stage1."""
        # Настраиваем stage1 результат
        stage1_result = FeedbackResult(
            feedback_id=1,
            chunks=[
                ChunkResult(
                    chunk_id="c1",
                    text="Текст чанка",
                    sentiment=0.5,
                    topics=["тема1"],
                    chunk_type="praise",
                )
            ],
            answers_basics={
                "vibe": AnswerDetail(
                    chunk_type="vibe",
                    headline=None,
                    sentiment=0.7,
                    is_detailed=False,
                    detailed_topics=[],
                ),
                "praise": AnswerDetail(
                    chunk_type="praise",
                    headline=None,
                    sentiment=0.9,
                    is_detailed=True,
                    detailed_topics=[],
                ),
            },
            answers_details={},
            feedback_summary=FeedbackSummary(
                overall_sentiment=0.8,
                headline="Хороший отзыв",
                is_detailed=True,
                main_topics=["атмосфера"],
                writing_style="восторженный",
                detailed_topics_overall=["атмосфера"],
            ),
        )
        mock_provider.analyze_feedbacks = AsyncMock(return_value=[stage1_result])

        feedbacks = [
            FeedbackInput(
                feedback_id=1,
                year=2025,
                answers=AnswerTexts(
                    vibe="Круто!",
                    praise="Всё понравилось",
                    problem="",
                    solution="",
                    proposal="",
                ),
            )
        ]

        with patch.object(chunking_service, "_get_app_settings") as mock_settings:
            mock_settings.return_value.stage1_enabled = True
            mock_settings.return_value.stage2_enabled = False
            mock_settings.return_value.stage1_model = "test-model"
            mock_settings.return_value.stage1_temperature = 0.7
            mock_settings.return_value.stage1_max_tokens = 8000
            mock_settings.return_value.stage1_max_completion_tokens = 4000
            mock_settings.return_value.stage1_reasoning_effort = "high"

            result = await chunking_service.process_feedbacks_multistage(feedbacks)

        assert result.stage1_results is not None
        assert len(result.stage1_results) == 1
        assert result.stage2_results is None
        assert result.stage1_results[0].feedback_id == 1

    @pytest.mark.asyncio
    async def test_extract_answers_basics_from_results(self, chunking_service):
        """Тест: извлечение answers_basics из результатов."""
        results = [
            FeedbackResult(
                feedback_id=1,
                chunks=[],
                answers_basics={
                    "vibe": AnswerDetail(
                        chunk_type="vibe",
                        headline=None,
                        sentiment=0.7,
                        is_detailed=False,
                        detailed_topics=[],
                    ),
                },
                answers_details={},
                feedback_summary=FeedbackSummary(
                    overall_sentiment=0.5,
                    headline="",
                    is_detailed=False,
                    main_topics=[],
                    writing_style=None,
                    detailed_topics_overall=[],
                ),
            )
        ]

        basics = chunking_service.extract_answers_basics_from_results(results)

        assert 1 in basics
        assert "vibe" in basics[1]
        assert basics[1]["vibe"].sentiment == 0.7
        assert basics[1]["vibe"].is_detailed is False

    @pytest.mark.asyncio
    async def test_extract_chunks_from_results(self, chunking_service):
        """Тест: извлечение чанков из результатов."""
        results = [
            FeedbackResult(
                feedback_id=1,
                chunks=[
                    ChunkResult(
                        chunk_id="c1",
                        text="Текст",
                        sentiment=0.5,
                        topics=[],
                        chunk_type="praise",
                    ),
                ],
                answers_basics={},
                answers_details={},
                feedback_summary=FeedbackSummary(
                    overall_sentiment=0.5,
                    headline="",
                    is_detailed=False,
                    main_topics=[],
                    writing_style=None,
                    detailed_topics_overall=[],
                ),
            )
        ]

        chunks = chunking_service.extract_chunks_from_results(results)

        assert 1 in chunks
        assert len(chunks[1]) == 1
        assert chunks[1][0].chunk_id == "c1"

    @pytest.mark.asyncio
    async def test_extract_summaries_from_results(self, chunking_service):
        """Тест: извлечение summaries из результатов."""
        results = [
            FeedbackResult(
                feedback_id=1,
                chunks=[],
                answers_basics={},
                answers_details={},
                feedback_summary=FeedbackSummary(
                    overall_sentiment=0.8,
                    headline="Заголовок",
                    is_detailed=True,
                    main_topics=["тема"],
                    writing_style="стиль",
                    detailed_topics_overall=["детали"],
                ),
            )
        ]

        summaries = chunking_service.extract_summaries_from_results(results)

        assert 1 in summaries
        assert summaries[1].headline == "Заголовок"
        assert summaries[1].overall_sentiment == 0.8


class TestEmbeddingServiceIntegration:
    """Интеграционные тесты EmbeddingService."""

    @pytest.fixture
    def mock_provider(self):
        provider = AsyncMock()
        return provider

    @pytest.fixture
    def embedding_service(self, mock_provider):
        from app.services.chunking import EmbeddingService

        return EmbeddingService(provider=mock_provider)

    @pytest.mark.asyncio
    async def test_embed_text(self, embedding_service, mock_provider):
        """Тест: эмбеддинг одного текста."""
        mock_provider.embed = AsyncMock(
            return_value=EmbeddingResult(
                embedding=[0.1, 0.2, 0.3],
                model="test-model",
            )
        )

        result = await embedding_service.embed_text("Тестовый текст")

        assert result == [0.1, 0.2, 0.3]
        mock_provider.embed.assert_called_once()

    @pytest.mark.asyncio
    async def test_embed_texts_batch(self, embedding_service, mock_provider):
        """Тест: эмбеддинг батча текстов."""
        mock_provider.embed_batch = AsyncMock(
            return_value=[
                EmbeddingResult(embedding=[0.1, 0.2], model="test-model"),
                EmbeddingResult(embedding=[0.3, 0.4], model="test-model"),
            ]
        )

        chunks = [
            {"text": "Текст 1", "chunk_type": "praise", "topics": []},
            {"text": "Текст 2", "chunk_type": "problem", "topics": []},
        ]

        result = await embedding_service.embed_texts(chunks)

        assert result is not None
        assert len(result) == 2
        assert result[0] == [0.1, 0.2]

    @pytest.mark.asyncio
    async def test_embed_texts_empty(self, embedding_service):
        """Тест: пустой батч возвращает пустой список."""
        result = await embedding_service.embed_texts([])
        assert result == []


class TestEventSystemIntegration:
    """Интеграционные тесты системы событий."""

    def test_emit_calls_all_registered_handlers(self):
        """Тест: emit вызывает все зарегистрированные обработчики."""
        from app.events import EventEmitter, ChunkCreated
        from datetime import datetime

        emitter = EventEmitter()
        received = []

        def handler1(event):
            received.append(("handler1", event))

        def handler2(event):
            received.append(("handler2", event))

        emitter.subscribe(ChunkCreated, handler1)
        emitter.subscribe(ChunkCreated, handler2)

        event = ChunkCreated(
            chunk_id=1,
            text="Текст",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.now(),
        )
        emitter.emit(event)

        assert len(received) == 2
        assert received[0][0] == "handler1"
        assert received[1][0] == "handler2"

    def test_emit_ignores_unregistered_event_types(self):
        """Тест: emit игнорирует незарегистрированные типы событий."""
        from app.events import EventEmitter, ChunkCreated
        from datetime import datetime

        emitter = EventEmitter()
        call_count = 0

        def handler(event):
            nonlocal call_count
            call_count += 1

        emitter.subscribe(ChunkCreated, handler)

        # Другой тип события — обработчик не должен вызваться
        class OtherEvent:
            pass

        emitter.emit(OtherEvent())
        assert call_count == 0

    def test_handler_exception_does_not_break_others(self):
        """Тест: исключение в одном обработчике не ломает другие."""
        from app.events import EventEmitter, ChunkCreated
        from datetime import datetime

        emitter = EventEmitter()
        received = []

        def failing_handler(event):
            raise ValueError("Ошибка")

        def working_handler(event):
            received.append(event)

        emitter.subscribe(ChunkCreated, failing_handler)
        emitter.subscribe(ChunkCreated, working_handler)

        event = ChunkCreated(
            chunk_id=1,
            text="Текст",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.now(),
        )

        # Исключение в failing_handler не должно сломать working_handler
        emitter.emit(event)
        assert len(received) == 1


class TestRetryDecoratorIntegration:
    """Интеграционные тесты декоратора retry."""

    @pytest.mark.asyncio
    async def test_retry_succeeds_after_failures(self):
        """Тест: retry повторяет вызов до успеха."""
        from app.utils.retry import async_retry

        call_count = 0

        @async_retry(max_attempts=3, delay=0.001, backoff=2.0, exceptions=(ValueError,))
        async def flaky_fn():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Временная ошибка")
            return "успех"

        result = await flaky_fn()
        assert result == "успех"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_retry_raises_after_max_attempts(self):
        """Тест: retry поднимает ошибку после исчерпания попыток."""
        from app.utils.retry import async_retry

        call_count = 0

        @async_retry(max_attempts=2, delay=0.001, backoff=2.0, exceptions=(ValueError,))
        async def always_fails():
            nonlocal call_count
            call_count += 1
            raise ValueError("Постоянная ошибка")

        with pytest.raises(ValueError):
            await always_fails()

        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_does_not_catch_unexpected_exceptions(self):
        """Тест: retry не ловит неожиданные исключения."""
        from app.utils.retry import async_retry

        @async_retry(max_attempts=3, delay=0.001, backoff=2.0, exceptions=(ValueError,))
        async def raises_type_error():
            raise TypeError("Неожиданная ошибка")

        with pytest.raises(TypeError):
            await raises_type_error()


class TestStatisticsUtilsIntegration:
    """Интеграционные тесты утилит статистики."""

    def test_calc_stats_comprehensive(self):
        """Тест: calc_stats вычисляет все метрики."""
        from app.utils.statistics import calc_stats

        values = [10, 20, 30, 40, 50]
        stats = calc_stats(values)

        assert stats["sum"] == 150
        assert stats["avg"] == 30.0
        assert stats["median"] == 30
        assert stats["min"] == 10
        assert stats["max"] == 50

    def test_calc_stats_odd_count(self):
        """Тест: медиана для нечётного количества."""
        from app.utils.statistics import calc_stats

        stats = calc_stats([1, 2, 3, 4, 5])
        assert stats["median"] == 3

    def test_calc_stats_even_count(self):
        """Тест: медиана для чётного количества."""
        from app.utils.statistics import calc_stats

        stats = calc_stats([1, 2, 3, 4])
        assert stats["median"] == 2.5

    def test_calc_stats_single_value(self):
        """Тест: одно значение."""
        from app.utils.statistics import calc_stats

        stats = calc_stats([42])
        assert stats["sum"] == 42
        assert stats["avg"] == 42
        assert stats["median"] == 42
        assert stats["min"] == 42
        assert stats["max"] == 42
