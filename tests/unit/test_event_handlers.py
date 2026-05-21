"""Тесты для обработчиков доменных событий."""

from datetime import datetime
from unittest.mock import patch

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

    def test_handle_chunk_created_dispatches_task(self):
        """Тест: handle_chunk_created запускает Celery task для генерации эмбеддинга."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=42,
            text="Test chunk text",
            feedback_id=1,
            chunk_type="praise",
            timestamp=datetime.now(),
        )

        with patch("app.workers.tasks.generate_embeddings_batch") as mock_task:
            handle_chunk_created(event)

            mock_task.delay.assert_called_once_with([42])

    def test_handle_chunk_created_handles_exception(self):
        """Тест: handle_chunk_created обрабатывает исключения без падения."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=99,
            text="Test",
            feedback_id=1,
            chunk_type="problem",
            timestamp=datetime.now(),
        )

        with (
            patch("app.workers.tasks.generate_embeddings_batch") as mock_task,
            patch("app.events.handlers.logger") as mock_logger,
        ):
            mock_task.delay.side_effect = ConnectionError("Redis unavailable")

            handle_chunk_created(event)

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

    def test_emit_calls_handlers(self):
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
        )

        emitter.emit(event)

        assert call_log == [("handler1", 5), ("handler2", 5)]

    def test_emit_handles_handler_exception(self):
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
        )

        emitter.emit(event)

        assert "good" in call_log

    def test_emit_no_handlers(self):
        """Тест: emit без подписчиков не вызывает ошибок."""
        emitter = EventEmitter()

        event = QuestionCreated(
            question_id=1,
            text="Test",
            timestamp=datetime.now(),
        )

        # Должно выполниться без исключений
        emitter.emit(event)

        # Убеждаемся что handlers действительно пуст
        assert len(emitter._handlers) == 0

        # Убеждаемся что handlers действительно пуст
        assert len(emitter._handlers) == 0

    def test_subscribe_multiple_event_types(self):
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
        )
        question_event = QuestionCreated(
            question_id=2,
            text="Test?",
            timestamp=datetime.now(),
        )

        emitter.emit(chunk_event)
        emitter.emit(question_event)

        assert chunk_handler_called == [1]
        assert question_handler_called == [2]


class TestHandleChunkCreatedBm25:
    """Тесты обработчика BM25-обновления в handle_chunk_created."""

    def test_handle_chunk_created_skips_bm25_when_no_lemma_text(self):
        """Тест: при отсутствии lemma_text BM25 не обновляется."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=42,
            text="Test chunk",
            feedback_id=1,
            chunk_type="praise",
            lemma_text=None,
            timestamp=datetime.now(),
        )

        with patch("app.workers.tasks.generate_embeddings_batch") as mock_task:
            with patch("threading.Thread") as mock_thread:
                handle_chunk_created(event)

                mock_task.delay.assert_called_once_with([42])
                mock_thread.assert_not_called()

    def test_handle_chunk_created_schedules_bm25_update(self):
        """Тест: при наличии lemma_text запускается daemon thread для BM25."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=42,
            text="Test chunk",
            feedback_id=1,
            chunk_type="praise",
            lemma_text="test chunk lemma text",
            timestamp=datetime.now(),
        )

        with patch("app.workers.tasks.generate_embeddings_batch"):
            with patch("threading.Thread") as mock_thread:
                handle_chunk_created(event)

                mock_thread.assert_called_once()
                call_kwargs = mock_thread.call_args.kwargs
                assert call_kwargs.get("target") is not None
                assert call_kwargs.get("daemon") is True
                mock_thread.return_value.start.assert_called_once()

    def test_handle_chunk_created_bm25_thread_failure_is_handled(self):
        """Тест: ошибка в BM25-thread логируется но не крашит обработчик."""
        from app.events.handlers import handle_chunk_created

        event = ChunkCreated(
            chunk_id=42,
            text="Test chunk",
            feedback_id=1,
            chunk_type="praise",
            lemma_text="test lemma",
            timestamp=datetime.now(),
        )

        def bad_thread(*args, **kwargs):
            raise RuntimeError("threading error")

        with patch("app.workers.tasks.generate_embeddings_batch"):
            with patch("threading.Thread", side_effect=bad_thread):
                with patch("app.events.handlers.logger") as mock_logger:
                    handle_chunk_created(event)

                    mock_logger.warning.assert_called()
                    warning_calls = list(mock_logger.warning.call_args_list)
                    assert len(warning_calls) >= 1
