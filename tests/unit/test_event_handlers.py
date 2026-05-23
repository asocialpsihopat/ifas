"""Тесты для обработчиков доменных событий."""

from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest

from app.events import ChunkCreated, EventEmitter, QuestionCreated, get_event_emitter


class TestSetupEventHandlers:
    """Тесты настройки обработчиков событий."""

    def test_setup_event_handlers_subscribes(self):
        """Тест: setup_event_handlers подписывает обработчики на события."""
        from app.events.handlers import setup_event_handlers

        emitter = get_event_emitter()
        initial_handlers = dict(emitter._handlers)

        setup_event_handlers()

        after_handlers = emitter._handlers

        assert ChunkCreated in after_handlers
        assert QuestionCreated in after_handlers

        assert (
            len(after_handlers.get(ChunkCreated, []))
            >= len(initial_handlers.get(ChunkCreated, [])) + 1
        )
        assert (
            len(after_handlers.get(QuestionCreated, []))
            >= len(initial_handlers.get(QuestionCreated, [])) + 1
        )


class TestHandleChunkCreated:
    """Тесты обработчика события создания чанка."""

    @pytest.mark.asyncio
    async def test_handle_chunk_created_dispatches_task(self):
        """Тест: handle_chunk_created запускает Celery task для генерации эмбеддинга."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=42,
            text="Test chunk text",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.now(),
            lemma_text="",
        )

        with patch("app.workers.tasks.generate_embeddings_batch") as mock_task:
            await handle_chunk_created(event)

            mock_task.delay.assert_called_once_with([42])

    @pytest.mark.asyncio
    async def test_handle_chunk_created_handles_exception(self):
        """Тест: handle_chunk_created обрабатывает исключения без падения."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=99,
            text="Test",
            feedback_id=1,
            chunk_type="problem",
            timestamp=datetime.now(),
            lemma_text="",
        )

        with (
            patch("app.workers.tasks.generate_embeddings_batch") as mock_task,
            patch("app.events.handlers.logger") as mock_logger,
        ):
            mock_task.delay.side_effect = ConnectionError("Redis unavailable")

            await handle_chunk_created(event)

            mock_task.delay.assert_called_once_with([99])
            mock_logger.warning.assert_called_once()


class TestHandleQuestionCreated:
    """Тесты обработчика события создания вопроса."""

    def test_handle_question_created_dispatches_task(self):
        """Тест: handle_question_created запускает Celery task для генерации эмбеддинга вопроса."""
        from app.events.handlers import handle_question_created

        event = QuestionCreated(
            question_id=7,
            text="Какой ваш любимый вопрос?",
            timestamp=datetime.now(),
        )

        with patch("app.workers.tasks.generate_question_embeddings_batch") as mock_task:
            handle_question_created(event)

            mock_task.delay.assert_called_once_with([7])

    def test_handle_question_created_handles_exception(self):
        """Тест: handle_question_created обрабатывает исключения без падения."""
        from app.events.handlers import handle_question_created

        event = QuestionCreated(
            question_id=10,
            text="Test question",
            timestamp=datetime.now(),
        )

        with (
            patch("app.workers.tasks.generate_question_embeddings_batch") as mock_task,
            patch("app.events.handlers.logger") as mock_logger,
        ):
            mock_task.delay.side_effect = RuntimeError("Task queue full")

            handle_question_created(event)

            mock_task.delay.assert_called_once_with([10])
            mock_logger.warning.assert_called_once()
            mock_logger.warning.assert_called_once()


class TestEventEmitter:
    """Тесты эмиттера событий."""

    @pytest.mark.asyncio
    async def test_emit_calls_handlers(self):
        """Тест: emit вызывает всех подписанных обработчиков."""
        emitter = EventEmitter()

        call_log = []

        def handler1(event):
            call_log.append(("handler1", event.chunk_id))

        def handler2(event):
            call_log.append(("handler2", event.chunk_id))

        emitter.subscribe(ChunkCreated, handler1)
        emitter.subscribe(ChunkCreated, handler2)

        event = ChunkCreated(
            chunk_id=5,
            text="Test",
            feedback_id=1,
            chunk_type="personal",
            timestamp=datetime.now(),
            lemma_text="",
        )

        await emitter.emit(event)

        assert call_log == [("handler1", 5), ("handler2", 5)]

    @pytest.mark.asyncio
    async def test_emit_handles_handler_exception(self):
        """Тест: emit продолжает работу при ошибке одного из обработчиков."""
        emitter = EventEmitter()

        call_log = []

        def good_handler(event):
            call_log.append("good")

        def bad_handler(event):
            raise ValueError("Handler error")

        emitter.subscribe(ChunkCreated, good_handler)
        emitter.subscribe(ChunkCreated, bad_handler)

        event = ChunkCreated(
            chunk_id=1,
            text="Test",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.now(),
            lemma_text="",
        )

        await emitter.emit(event)

        assert "good" in call_log

    @pytest.mark.asyncio
    async def test_emit_no_handlers(self):
        """Тест: emit без подписчиков не вызывает ошибок."""
        emitter = EventEmitter()

        event = QuestionCreated(
            question_id=1,
            text="Test",
            timestamp=datetime.now(),
        )

        # Должно выполниться без исключений
        await emitter.emit(event)

        # Убеждаемся что handlers действительно пуст
        assert len(emitter._handlers) == 0

        # Убеждаемся что handlers действительно пуст
        assert len(emitter._handlers) == 0

    @pytest.mark.asyncio
    async def test_subscribe_multiple_event_types(self):
        """Тест: подписка на разные типы событий."""
        emitter = EventEmitter()

        chunk_handler_called = []
        question_handler_called = []

        emitter.subscribe(ChunkCreated, lambda e: chunk_handler_called.append(e.chunk_id))
        emitter.subscribe(QuestionCreated, lambda e: question_handler_called.append(e.question_id))

        chunk_event = ChunkCreated(
            chunk_id=1,
            text="Test",
            feedback_id=1,
            chunk_type="personal",
            timestamp=datetime.now(),
            lemma_text="",
        )
        question_event = QuestionCreated(
            question_id=2,
            text="Test?",
            timestamp=datetime.now(),
        )

        await emitter.emit(chunk_event)
        await emitter.emit(question_event)

        assert chunk_handler_called == [1]
        assert question_handler_called == [2]


class TestHandleChunkCreatedBm25:
    """Тесты обработчика BM25-обновления в handle_chunk_created."""

    @pytest.mark.asyncio
    async def test_handle_chunk_created_skips_bm25_when_no_lemma_text(self):
        """Тест: при отсутствии lemma_text BM25 не обновляется."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=42,
            text="Test chunk",
            feedback_id=1,
            chunk_type="praise",
            lemma_text="",
            timestamp=datetime.now(),
        )

        with patch("app.workers.tasks.generate_embeddings_batch"):
            with patch("app.services.bm25_index.get_bm25_index") as mock_bm25:
                await handle_chunk_created(event)

                mock_bm25.assert_not_called()

    @pytest.mark.asyncio
    async def test_handle_chunk_created_updates_bm25(self):
        """Тест: при наличии lemma_text вызывается BM25 add_chunk."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=42,
            text="Test chunk",
            feedback_id=1,
            chunk_type="praise",
            lemma_text="test chunk lemma text",
            timestamp=datetime.now(),
        )

        mock_bm25_index = AsyncMock()
        mock_bm25_index.add_chunk = AsyncMock()

        with patch("app.workers.tasks.generate_embeddings_batch"):
            with patch(
                "app.services.bm25_index.get_bm25_index", return_value=mock_bm25_index
            ) as mock_get:
                await handle_chunk_created(event)

                mock_get.assert_called_once()
                mock_bm25_index.add_chunk.assert_called_once_with(42, "test chunk lemma text")

    @pytest.mark.asyncio
    async def test_handle_chunk_created_bm25_failure_is_handled(self):
        """Тест: ошибка в BM25 логируется но не крашит обработчик."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=42,
            text="Test chunk",
            feedback_id=1,
            chunk_type="praise",
            lemma_text="test lemma",
            timestamp=datetime.now(),
        )

        mock_bm25_index = AsyncMock()
        mock_bm25_index.add_chunk = AsyncMock(side_effect=RuntimeError("BM25 error"))

        with patch("app.workers.tasks.generate_embeddings_batch"):
            with patch(
                "app.services.bm25_index.get_bm25_index", return_value=mock_bm25_index
            ):
                with patch("app.events.handlers.logger") as mock_logger:
                    await handle_chunk_created(event)

                    mock_logger.warning.assert_called()
                    warning_calls = list(mock_logger.warning.call_args_list)
                    assert len(warning_calls) >= 1
