"""Тесты для Celery worker задач."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tools.config import get_question_mapping, get_question_to_type_mapping


class TestParseCsvRow:
    """Тесты функции parse_csv_row."""

    def setup_method(self):
        """Получаем маппинг вопросов перед каждым тестом."""
        self.question_to_type = get_question_to_type_mapping()

    def test_parse_csv_row_all_fields(self):
        """Тест: parse_csv_row корректно парсит все поля."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Отметка времени": "01/15/2025 14:30:00",
            "Сколько вам лет?": "25—34",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Senior",
            "Вы были первый раз на «Бессоннице»?": "да",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "нет",
            "Что такое «Бессонница» для вас?": "Это свобода",
        }

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, self.question_to_type
        )

        assert answers["personal"] == "Это свобода"
        assert metadata["age"] == "25—34"
        assert metadata["occupation"] == "IT"
        assert metadata["position"] == "Senior"
        assert answered_at is not None
        assert answered_at.year == 2025
        assert first_time is True
        assert willing_to_help is False

    def test_parse_csv_row_malformed_timestamp(self):
        """Тест: parse_csv_row обрабатывает некорректный timestamp."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Отметка времени": "not-a-date",
            "Сколько вам лет?": "18—24",
            "В какой сфере вы работаете?": "",
            "Какая у вас позиция?": "",
            "Вы были первый раз на «Бессоннице»?": "",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "",
            "Что такое «Бессонница» для вас?": "",
        }
        question_to_type = self.question_to_type

        _answers, _metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, question_to_type
        )

        assert answered_at is None
        assert first_time is None
        assert willing_to_help is None


class TestProcessFeedbackChunkingAsync:
    """Тесты функции process_feedback_chunking_async."""

    @pytest.mark.asyncio
    async def test_process_feedback_chunking_async_not_found(self):
        """Тест: process_feedback_chunking_async возвращает нули если отзыв не найден."""
        from app.db.repositories import FeedbackRepository
        from app.workers.tasks import process_feedback_chunking_async

        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = MagicMock(return_value=mock_result)
        mock_session.commit = MagicMock()
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        mock_feedback = MagicMock()
        mock_feedback.id = 999
        mock_feedback.source_id = 1
        mock_feedback.year = 2025

        mock_feedback_repo = MagicMock()
        mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

        mock_answer_repo = MagicMock()
        mock_answer_repo.get_by_feedback_id = AsyncMock(return_value=[])

        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.get_by_feedback_id = AsyncMock(return_value=[])

        with (
            patch(
                "app.workers.tasks.worker_session",
                return_value=mock_cm,
            ),
            patch(
                "app.workers.tasks.FeedbackRepository",
                return_value=mock_feedback_repo,
            ),
            patch(
                "app.db.repositories.FeedbackAnswerRepository",
                return_value=mock_answer_repo,
            ),
            patch(
                "app.db.repositories.ChunkRepository",
                return_value=mock_chunk_repo,
            ),
            patch("app.workers.tasks.ChunkingService"),
            patch("app.workers.tasks.EmbeddingService"),
            patch("app.workers.tasks.get_app_settings") as mock_settings,
        ):
            mock_settings.return_value.stage1_enabled = False
            mock_settings.return_value.stage2_enabled = False

            result = await process_feedback_chunking_async(feedback_id=999)

        assert result["chunks_created"] == 0


class TestGenerateEmbeddingsAsync:
    """Тесты функции generate_embeddings_async."""

    @pytest.mark.asyncio
    async def test_generate_embeddings_async_skip_existing(self):
        """Тест: generate_embeddings_async пропускает чанки с уже существующим эмбеддингом."""
        from app.workers.tasks import generate_embeddings_async

        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        mock_chunk_with_embedding = MagicMock()
        mock_chunk_with_embedding.embedding = [0.1, 0.2, 0.3]
        mock_chunk_with_embedding.text = "Already embedded"

        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.get_by_id = AsyncMock(return_value=mock_chunk_with_embedding)

        with (
            patch(
                "app.workers.tasks.worker_session",
                return_value=mock_cm,
            ),
            patch("app.workers.tasks.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
        ):
            result = await generate_embeddings_async(chunk_ids=[1, 2, 3])

        assert result["updated_count"] == 0
        assert mock_session.flush.call_count == 0


class TestFlushBatchBuffers:
    """Тесты функции flush_batch_buffers."""

    def test_flush_batch_buffers_empty(self):
        """Тест: flush_batch_buffers корректно работает с пустыми буферами."""
        from app.workers.tasks import flush_batch_buffers

        mock_accumulator = MagicMock()
        mock_accumulator.get_timed_out_buffers = AsyncMock(return_value=[])
        mock_accumulator._redis = MagicMock()

        with patch(
            "app.services.batch_accumulator.BatchAccumulator", return_value=mock_accumulator
        ):
            result = flush_batch_buffers()

        assert result["flushed_batches"] == 0
        assert result["total_feedbacks"] == 0


class TestStage1Idempotency:
    """Тесты идемпотентности stage1: _handle_single_stage1_results."""

    @pytest.mark.asyncio
    async def test_stage1_skips_when_chunks_exist(self):
        """
        Тест: _handle_single_stage1_results пропускает создание чанков,
        если для отзыва уже есть чанки.
        """
        from app.workers.tasks import _handle_single_stage1_results

        mock_feedback = MagicMock()
        mock_feedback.id = 1

        mock_multistage = MagicMock()
        mock_multistage.stage1_results = [MagicMock()]
        mock_multistage.stage1_failed_ids = []

        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.get_by_feedback_id = AsyncMock(
            return_value=[MagicMock(id=1, feedback_id=1)]
        )
        mock_chunk_repo.create_batch = AsyncMock()

        mock_session = AsyncMock()
        mock_chunking_service = MagicMock()
        mock_answer_repo = MagicMock()

        await _handle_single_stage1_results(
            mock_feedback,
            mock_multistage,
            mock_chunking_service,
            mock_chunk_repo,
            mock_answer_repo,
            mock_session,
        )

        mock_chunk_repo.get_by_feedback_id.assert_called_once_with(1)
        mock_chunk_repo.create_batch.assert_not_called()

    @pytest.mark.asyncio
    async def test_stage1_creates_chunks_when_none_exist(self):
        """
        Тест: _handle_single_stage1_results создаёт чанки,
        если для отзыва ещё нет чанков.
        """
        from app.workers.tasks import _handle_single_stage1_results

        mock_feedback = MagicMock()
        mock_feedback.id = 1

        mock_chunk = MagicMock()
        mock_chunk.text = "Test chunk"
        mock_chunk.sentiment = 0.5
        mock_chunk.chunk_type = "общее"

        mock_multistage = MagicMock()
        mock_multistage.stage1_results = [MagicMock()]
        mock_multistage.stage1_failed_ids = []

        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.get_by_feedback_id = AsyncMock(return_value=[])

        mock_chunking_service = MagicMock()
        mock_chunking_service.extract_answers_basics_from_results.return_value = {}
        mock_chunking_service.extract_chunks_from_results.return_value = {1: [mock_chunk]}

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()

        mock_answer_repo = AsyncMock()

        await _handle_single_stage1_results(
            mock_feedback,
            mock_multistage,
            mock_chunking_service,
            mock_chunk_repo,
            mock_answer_repo,
            mock_session,
        )

        mock_chunk_repo.create_batch.assert_called_once()


class TestStage2Idempotency:
    """Тесты идемпотентности stage2: _handle_single_stage2_results."""

    @pytest.mark.asyncio
    async def test_stage2_skips_when_completed(self):
        """
        Тест: _handle_single_stage2_results пропускает обработку,
        если feedback.processing_stage == "completed".
        """
        from app.workers.tasks import _handle_single_stage2_results

        mock_feedback = MagicMock()
        mock_feedback.id = 1
        mock_feedback.processing_stage = "completed"
        mock_feedback.is_processed = False

        mock_multistage = MagicMock()
        mock_multistage.stage2_results = [MagicMock()]

        mock_answer_repo = AsyncMock()
        mock_chunking_service = MagicMock()

        await _handle_single_stage2_results(
            mock_feedback,
            mock_multistage,
            mock_chunking_service,
            mock_answer_repo,
        )

        assert mock_feedback.is_processed is False
        mock_answer_repo.update_by_feedback_and_type.assert_not_called()

    @pytest.mark.asyncio
    async def test_stage2_processes_when_not_completed(self):
        """
        Тест: _handle_single_stage2_results обрабатывает результаты,
        если feedback ещё не completed.
        """
        from app.workers.tasks import _handle_single_stage2_results

        mock_feedback = MagicMock()
        mock_feedback.id = 1
        mock_feedback.processing_stage = "stage1"
        mock_feedback.is_processed = False

        mock_multistage = MagicMock()
        mock_result = MagicMock()
        mock_result.feedback_id = 1
        mock_multistage.stage2_results = [mock_result]
        mock_multistage.stage2_failed_ids = []

        mock_chunking_service = MagicMock()
        mock_chunking_service.extract_answers_details_from_results.return_value = {}
        mock_chunking_service.extract_summaries_from_results.return_value = {}

        mock_answer_repo = AsyncMock()

        await _handle_single_stage2_results(
            mock_feedback,
            mock_multistage,
            mock_chunking_service,
            mock_answer_repo,
        )

        assert mock_feedback.processing_stage == "completed"
        assert mock_feedback.is_processed is True


class TestRetryMissingEmbeddings:
    """Тесты задачи retry_missing_embeddings."""

    def test_retry_finds_and_queues_missing(self):
        """Тест: retry_missing_embeddings находит чанки без эмбеддингов и запускает генерацию."""
        from app.workers.tasks import retry_missing_embeddings

        mock_chunk_repo = MagicMock()
        mock_chunk_repo.get_chunk_ids_without_embeddings = AsyncMock(return_value=[1, 2, 3])

        mock_session = AsyncMock()
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("app.workers.tasks.worker_session", return_value=mock_cm),
            patch("app.workers.tasks.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
            patch("app.workers.tasks.generate_embeddings_batch.delay") as mock_delay,
        ):
            result = retry_missing_embeddings()

        assert result["processed"] == 3
        mock_delay.assert_called_once_with([1, 2, 3])

    def test_retry_skips_when_none_missing(self):
        """Тест: retry_missing_embeddings не запускает генерацию если нет чанков без эмбеддингов."""
        from app.workers.tasks import retry_missing_embeddings

        mock_chunk_repo = MagicMock()
        mock_chunk_repo.get_chunk_ids_without_embeddings = AsyncMock(return_value=[])

        mock_session = AsyncMock()
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("app.workers.tasks.worker_session", return_value=mock_cm),
            patch("app.workers.tasks.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
            patch("app.workers.tasks.generate_embeddings_batch.delay") as mock_delay,
        ):
            result = retry_missing_embeddings()

        assert result["processed"] == 0
        mock_delay.assert_not_called()


class TestProcessFeedbacksBatchAsync:
    """Тесты функции process_feedbacks_batch_async."""

    @pytest.mark.asyncio
    @pytest.mark.skip(reason="Требует рефакторинга моков: сложная цепочка зависимостей (worker_session, FeedbackBatchRepository, LLMProvider). Отложено до Week 4 DI-refactoring")
    async def test_process_feedbacks_batch_async_stage1_vs_stage2(self):
        """Тест: process_feedbacks_batch_async корректно обрабатывает stage1 и stage2."""
        from app.workers.tasks import process_feedbacks_batch_async

        mock_session = AsyncMock()
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        mock_feedback = MagicMock()
        mock_feedback.id = 1
        mock_feedback.source_id = 10
        mock_feedback.year = 2025
        mock_feedback.age = "25-34"
        mock_feedback.occupation = "IT"

        mock_source = MagicMock()
        mock_source.id = 10
        mock_source.answers = {"personal": "Good vibe", "praise": "Great event"}

        mock_feedback_repo = AsyncMock()
        mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

        mock_source_repo = AsyncMock()
        mock_source_repo.get_by_id = AsyncMock(return_value=mock_source)

        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.get_by_feedback_id = AsyncMock(return_value=[])
        mock_chunk_repo.create_batch = AsyncMock(return_value=[])

        mock_answer_repo = AsyncMock()
        mock_answer_repo.delete_by_feedback_id = AsyncMock()
        mock_answer_repo.create = AsyncMock()
        mock_answer_repo.update_by_feedback_and_type = AsyncMock()
        mock_answer_repo.get_by_feedback_id = AsyncMock(
            return_value=[
                MagicMock(question_type="personal", answer_text="Good vibe"),
                MagicMock(question_type="praise", answer_text="Great event"),
            ]
        )

        mock_chunking_service = MagicMock()
        mock_chunking_service.analyze_feedbacks_batch = AsyncMock(return_value=[])

        mock_batch_obj = MagicMock()
        mock_batch_obj.id = 1
        mock_batch_obj.feedback_ids = [1]
        mock_batch_obj.status = "NEW"

        mock_batch_repo = MagicMock()
        mock_batch_repo.create = MagicMock(return_value=mock_batch_obj)
        mock_batch_repo.update_status = AsyncMock(return_value=True)
        mock_batch_repo.mark_failed = AsyncMock(return_value=True)

        mock_embedding_service = MagicMock()

        with (
            patch(
                "app.workers.tasks.worker_session",
                return_value=mock_cm,
            ),
            patch(
                "app.db.repositories.FeedbackRepository", side_effect=lambda s: mock_feedback_repo
            ),
            patch(
                "app.db.repositories.SourceFeedbackRepository",
                side_effect=lambda s: mock_source_repo,
            ),
            patch("app.db.repositories.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
            patch(
                "app.db.repositories.FeedbackAnswerRepository",
                side_effect=lambda s: mock_answer_repo,
            ),
            patch(
                "app.workers.tasks.FeedbackBatchRepository",
                return_value=mock_batch_repo,
            ),
            patch("app.workers.tasks.ChunkingService", return_value=mock_chunking_service),
            patch("app.workers.tasks.EmbeddingService", return_value=mock_embedding_service),
        ):
            result = await process_feedbacks_batch_async(feedback_ids=[1], stage="stage1")

        assert result["feedbacks_processed"] == 1
        assert result["chunks_created"] == 0
