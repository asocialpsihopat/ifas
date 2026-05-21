"""Тесты для админ API эндпоинтов."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.responses import RedirectResponse

from app.api.admin import (
    create_question,
    delete_feedback,
    list_feedbacks,
    list_topics,
    rechunk_feedback,
    regenerate_chunk_embedding,
    retry_stage2,
    upload_csv,
    view_feedback,
)


class TestListFeedbacksPagination:
    """Тесты пагинации списка отзывов."""

    @pytest.mark.asyncio
    async def test_list_feedbacks_pagination(self):
        """Тест: пагинация правильно рассчитывает offset и pages."""
        mock_feedback = MagicMock()
        mock_feedback.id = 1
        mock_feedback.is_processed = True
        mock_feedback.headline = "Test"
        mock_feedback.overall_sentiment = 0.5
        mock_feedback.chunks_count = 3
        mock_feedback.response_length = 100

        mock_batch = MagicMock()
        mock_batch.id = 1
        mock_batch.feedback_ids = [1]

        mock_summary = {"total": 1, "avg_tokens": 100}

        captured_context = {}

        def capture_context(template, context):
            captured_context.update(context)
            return context

        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_feedback_repo = AsyncMock()
            mock_feedback_repo.list_ = AsyncMock(return_value=([mock_feedback], 250))

            mock_batches_repo = AsyncMock()
            mock_batches_repo.get_batches = AsyncMock(return_value=([mock_batch], 1))
            mock_batches_repo.get_batches_summary = AsyncMock(return_value=mock_summary)

            with (
                patch("app.api.admin.FeedbackRepository", side_effect=lambda s: mock_feedback_repo),
                patch(
                    "app.api.admin.FeedbackBatchRepository", side_effect=lambda s: mock_batches_repo
                ),
                patch("app.api.admin.get_current_year", return_value=2025),
                patch("app.api.admin.templates.TemplateResponse", side_effect=capture_context),
            ):
                mock_request = MagicMock()

                await list_feedbacks(
                    request=mock_request,
                    year=None,
                    page=3,
                    message=None,
                    sort="id",
                    order="asc",
                    authenticated=True,
                )

                mock_feedback_repo.list_.assert_called_once()
                call_kwargs = mock_feedback_repo.list_.call_args
                assert call_kwargs.kwargs["offset"] == 200
                assert call_kwargs.kwargs["limit"] == 100

                assert captured_context["pages"] == 3
                assert captured_context["page"] == 3
                assert captured_context["total"] == 250

    @pytest.mark.asyncio
    async def test_list_feedbacks_year_filter(self):
        """Тест: фильтр по году передаётся в репозиторий."""
        mock_feedback = MagicMock()
        mock_feedback.id = 1
        mock_feedback.is_processed = True
        mock_feedback.headline = "Test"
        mock_feedback.overall_sentiment = 0.5
        mock_feedback.chunks_count = 0
        mock_feedback.response_length = 50

        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_feedback_repo = AsyncMock()
            mock_feedback_repo.list_ = AsyncMock(return_value=([mock_feedback], 10))

            mock_batches_repo = AsyncMock()
            mock_batches_repo.get_batches = AsyncMock(return_value=([], 0))
            mock_batches_repo.get_batches_summary = AsyncMock(return_value={})

            with (
                patch("app.api.admin.FeedbackRepository", side_effect=lambda s: mock_feedback_repo),
                patch(
                    "app.api.admin.FeedbackBatchRepository", side_effect=lambda s: mock_batches_repo
                ),
                patch("app.api.admin.get_current_year", return_value=2025),
                patch("app.api.admin.templates.TemplateResponse", side_effect=lambda t, c: c),
            ):
                mock_request = MagicMock()

                context = await list_feedbacks(
                    request=mock_request,
                    year=2023,
                    page=1,
                    message=None,
                    sort="id",
                    order="asc",
                    authenticated=True,
                )

                call_kwargs = mock_feedback_repo.list_.call_args
                assert call_kwargs.kwargs["year"] == 2023


class TestViewFeedback:
    """Тесты просмотра деталей отзыва."""

    @pytest.mark.asyncio
    async def test_view_feedback_404(self):
        """Тест: несуществующий отзыв возвращает 404."""
        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_feedback_repo = AsyncMock()
            mock_feedback_repo.get_by_id = AsyncMock(return_value=None)

            with (
                patch("app.api.admin.FeedbackRepository", side_effect=lambda s: mock_feedback_repo),
                patch("app.api.admin.ChunkRepository", side_effect=lambda s: AsyncMock()),
                patch("app.api.admin.FeedbackAnswerRepository", side_effect=lambda s: AsyncMock()),
            ):
                mock_request = MagicMock()

                with pytest.raises(HTTPException) as exc_info:
                    await view_feedback(
                        request=mock_request,
                        feedback_id=999,
                        authenticated=True,
                    )

                assert exc_info.value.status_code == 404
                assert "не найден" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_view_feedback_with_chunks(self):
        """Тест: отзыв с чанками правильно формирует chunk_map."""
        mock_feedback = MagicMock()
        mock_feedback.id = 1
        mock_feedback.headline = "Test Feedback"
        mock_feedback.overall_sentiment = 0.5
        mock_feedback.is_processed = True
        mock_feedback.processing_stage = "completed"
        mock_feedback.writing_style = "style"
        mock_feedback.main_topics = []

        mock_feedback.is_detailed = True

        mock_chunk1 = MagicMock()
        mock_chunk1.id = 10
        mock_chunk1.text = "Chunk 1"
        mock_chunk1.feedback_id = 1
        mock_chunk1.chunk_type = "praise"
        mock_chunk1.sentiment = 0.8
        mock_chunk1.topics = []
        mock_chunk1.embedding = [0.1]

        mock_chunk2 = MagicMock()
        mock_chunk2.id = 20
        mock_chunk2.text = "Chunk 2"
        mock_chunk2.feedback_id = 1
        mock_chunk2.chunk_type = "problem"
        mock_chunk2.sentiment = -0.5
        mock_chunk2.topics = []
        mock_chunk2.embedding = [0.2]

        mock_relation = MagicMock()
        mock_relation.id = 1
        mock_relation.chunk_id = 10
        mock_relation.related_chunk_id = 20

        mock_answer = MagicMock()
        mock_answer.question_type = "praise"
        mock_answer.answer_text = "Great!"
        mock_answer.headline = None
        mock_answer.sentiment = 0.8
        mock_answer.is_detailed = True
        mock_answer.detailed_topics = []

        captured_context = {}

        def capture_context(template, context):
            captured_context.update(context)
            return context

        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_feedback_repo = AsyncMock()
            mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

            mock_chunk_repo = AsyncMock()
            mock_chunk_repo.get_by_feedback_id = AsyncMock(return_value=[mock_chunk1, mock_chunk2])

            mock_relation_repo = AsyncMock()
            mock_relation_repo.get_by_feedback_id = AsyncMock(return_value=[mock_relation])

            mock_answer_repo = AsyncMock()
            mock_answer_repo.get_by_feedback_id = AsyncMock(return_value=[mock_answer])

            mock_chunk_topic_repo = AsyncMock()
            mock_chunk_topic_repo.get_by_chunk_id = AsyncMock(return_value=[])

            with (
                patch("app.api.admin.FeedbackRepository", side_effect=lambda s: mock_feedback_repo),
                patch("app.api.admin.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
                patch(
                    "app.api.admin.FeedbackAnswerRepository", side_effect=lambda s: mock_answer_repo
                ),
                patch(
                    "app.api.admin.ChunkTopicRepository",
                    side_effect=lambda s: mock_chunk_topic_repo,
                ),
                patch("app.api.admin.get_app_settings") as mock_app_settings,
                patch("app.api.admin.templates.TemplateResponse", side_effect=capture_context),
            ):
                mock_app_settings.return_value.emojis = {}
                mock_app_settings.return_value.chunk_type_names = {}

                mock_request = MagicMock()

                await view_feedback(
                    request=mock_request,
                    feedback_id=1,
                    authenticated=True,
                )

                assert captured_context["chunk_topics_map"][10] == []
                assert captured_context["chunk_topics_map"][20] == []
                assert captured_context["answers"]["praise"] == "Great!"


class TestDeleteFeedback:
    """Тесты удаления отзыва."""

    @pytest.mark.asyncio
    async def test_delete_feedback_cascade(self):
        """Тест: удаление отзыва каскадно удаляет чанки."""
        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_chunk_repo = AsyncMock()
            mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=3)

            mock_feedback_repo = AsyncMock()
            mock_feedback_repo.delete = AsyncMock(return_value=True)

            with (
                patch("app.api.admin.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
                patch("app.api.admin.FeedbackRepository", side_effect=lambda s: mock_feedback_repo),
            ):
                result = await delete_feedback(feedback_id=1, authenticated=True)

                mock_chunk_repo.delete_by_feedback_id.assert_called_once_with(1)
                mock_feedback_repo.delete.assert_called_once_with(1)
                mock_session.commit.assert_awaited_once()
                assert isinstance(result, RedirectResponse)
                assert "delete_success" in result.headers["location"]


class TestRechunkFeedback:
    """Тесты переразбиения отзыва."""

    @pytest.mark.asyncio
    async def test_rechunk_feedback(self):
        """Тест: переразбиение удаляет чанки и запускает задачу."""
        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_chunk_repo = AsyncMock()
            mock_chunk_repo.delete_by_feedback_id = AsyncMock()

            mock_settings = MagicMock()
            mock_settings.llm_enabled = True

            with (
                patch("app.api.admin.get_settings", return_value=mock_settings),
                patch("app.api.admin.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
                patch("app.workers.tasks.process_feedback_chunking") as mock_task,
            ):
                result = await rechunk_feedback(feedback_id=1, authenticated=True)

                mock_chunk_repo.delete_by_feedback_id.assert_called_once_with(1)
                mock_session.commit.assert_awaited_once()
                mock_task.delay.assert_called_once_with(1)
                assert isinstance(result, RedirectResponse)
                assert "rechunk_started" in result.headers["location"]

    @pytest.mark.asyncio
    async def test_rechunk_feedback_not_found(self):
        """Тест: rechunk_feedback не проверяет существование отзыва,
        просто удаляет чанки и запускает задачу."""
        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_chunk_repo = AsyncMock()
            mock_chunk_repo.delete_by_feedback_id = AsyncMock()

            mock_settings = MagicMock()
            mock_settings.llm_enabled = True

            with (
                patch("app.api.admin.get_settings", return_value=mock_settings),
                patch("app.api.admin.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
                patch("app.workers.tasks.process_feedback_chunking") as mock_task,
            ):
                result = await rechunk_feedback(feedback_id=999, authenticated=True)

                mock_task.delay.assert_called_once_with(999)
                assert isinstance(result, RedirectResponse)


class TestUploadCsv:
    """Тесты загрузки CSV."""

    @pytest.mark.asyncio
    async def test_upload_csv_invalid_extension(self):
        """Тест: файл без .csv расширения возвращает 400."""
        mock_file = AsyncMock()
        mock_file.filename = "data.txt"

        with pytest.raises(HTTPException) as exc_info:
            await upload_csv(file=mock_file, year=2025, authenticated=True)

        assert exc_info.value.status_code == 400
        assert "CSV" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_upload_csv_file_too_large(self):
        """Тест: файл больше 50 МБ возвращает 413."""
        mock_file = AsyncMock()
        mock_file.filename = "data.csv"
        large_content = b"x" * (51 * 1024 * 1024)
        mock_file.read = AsyncMock(return_value=large_content)

        with pytest.raises(HTTPException) as exc_info:
            await upload_csv(file=mock_file, year=2025, authenticated=True)

        assert exc_info.value.status_code == 413
        assert "большой" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_upload_csv_success(self):
        """Тест: успешная загрузка CSV запускает задачу."""
        mock_file = AsyncMock()
        mock_file.filename = "data.csv"
        mock_file.read = AsyncMock(return_value=b"col1,col2\nval1,val2")

        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_task = MagicMock()
            mock_task.delay = MagicMock()

            with patch("app.api.admin.process_csv_upload", mock_task):
                result = await upload_csv(file=mock_file, year=2025, authenticated=True)

                mock_task.delay.assert_called_once()
                assert isinstance(result, RedirectResponse)
                assert "upload_success" in result.headers["location"]


class TestCreateQuestion:
    """Тесты создания вопроса."""

    @pytest.mark.asyncio
    async def test_create_question_duplicate(self):
        """Тест: дубликат вопроса перенаправляет с message=duplicate."""
        mock_existing = MagicMock()
        mock_existing.id = 5

        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_question_repo = AsyncMock()
            mock_question_repo.find_by_text = AsyncMock(return_value=[mock_existing])

            with patch(
                "app.api.admin.QuestionRepository", side_effect=lambda s: mock_question_repo
            ):
                result = await create_question(
                    text="Existing question",
                    authenticated=True,
                )

                assert isinstance(result, RedirectResponse)
                assert "duplicate" in result.headers["location"]
                assert "id=5" in result.headers["location"]

    @pytest.mark.asyncio
    async def test_create_question_empty_text(self):
        """Тест: пустой текст вопроса перенаправляет с message=empty."""
        result = await create_question(text="   ", authenticated=True)

        assert isinstance(result, RedirectResponse)
        assert "empty" in result.headers["location"]


class TestRetryStage2:
    """Тесты повтора второго этапа."""

    @pytest.mark.asyncio
    async def test_retry_stage2_invalid_state(self):
        """Тест: retry stage2 при неправильном состоянии возвращает 400."""
        mock_feedback = MagicMock()
        mock_feedback.processing_stage = "completed"

        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_feedback_repo = AsyncMock()
            mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

            mock_settings = MagicMock()
            mock_settings.llm_enabled = True

            mock_app_settings = MagicMock()
            mock_app_settings.stage2_enabled = True

            with (
                patch("app.api.admin.get_settings", return_value=mock_settings),
                patch("app.api.admin.get_app_settings", return_value=mock_app_settings),
                patch("app.api.admin.FeedbackRepository", side_effect=lambda s: mock_feedback_repo),
            ):
                with pytest.raises(HTTPException) as exc_info:
                    await retry_stage2(feedback_id=1, authenticated=True)

                assert exc_info.value.status_code == 400
                assert "stage1" in exc_info.value.detail


class TestListTopics:
    """Тесты списка тем."""

    @pytest.mark.asyncio
    async def test_list_topics_filter_by_type(self):
        """Тест: фильтрация тем по типу chunk_type."""
        mock_topic = MagicMock()
        mock_topic.topic = "атмосфера"
        mock_topic.total = 5
        mock_topic.praise = 3
        mock_topic.problem = 1
        mock_topic.proposal = 1
        mock_topic.solution = 0
        mock_topic.personal = 0
        mock_topic.sentiments = [0.8, 0.6]
        mock_topic.count = 3
        mock_topic.feedback_ids = [1, 2, 3]

        captured_context = {}

        def capture_context(template, context):
            captured_context.update(context)
            return context

        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_topic_repo = AsyncMock()
            mock_topic_repo.get_topics_summary = AsyncMock(return_value=([mock_topic], 1))
            mock_topic_repo.get_topics_by_chunk_type = AsyncMock(return_value=([mock_topic], 1))

            with (
                patch("app.api.admin.AnalyticsRepository", side_effect=lambda s: mock_topic_repo),
                patch("app.api.admin.get_app_settings") as mock_app_settings,
                patch("app.api.admin.templates.TemplateResponse", side_effect=capture_context),
            ):
                mock_app_settings.return_value.emojis = {}
                mock_app_settings.return_value.chunk_type_names = {}

                mock_request = MagicMock()

                await list_topics(
                    request=mock_request,
                    type="praise",
                    page=1,
                    sort="total",
                    order="desc",
                    authenticated=True,
                )

                mock_topic_repo.get_topics_by_chunk_type.assert_called_once_with(
                    "praise", limit=30, offset=0, sort_by="count", sort_order="desc"
                )
                assert captured_context["filtered_topics"] is not None


class TestRegenerateChunkEmbedding:
    """Тесты перегенерации эмбеддинга чанка."""

    @pytest.mark.asyncio
    async def test_regenerate_chunk_embedding(self):
        """Тест: перегенерация обнуляет эмбеддинг и запускает задачу."""
        mock_chunk = MagicMock()
        mock_chunk.id = 10
        mock_chunk.feedback_id = 1
        mock_chunk.embedding = [0.1, 0.2, 0.3]

        with patch("app.api.admin.get_session_maker") as mock_get_session:
            mock_session = AsyncMock()
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
            mock_cm.__aexit__ = AsyncMock(return_value=None)
            mock_get_session.return_value = lambda: mock_cm

            mock_chunk_repo = AsyncMock()
            mock_chunk_repo.get_by_id = AsyncMock(return_value=mock_chunk)

            mock_settings = MagicMock()
            mock_settings.llm_enabled = True

            with (
                patch("app.api.admin.get_settings", return_value=mock_settings),
                patch("app.api.admin.ChunkRepository", side_effect=lambda s: mock_chunk_repo),
                patch("app.workers.tasks.generate_embeddings_batch") as mock_task,
            ):
                result = await regenerate_chunk_embedding(chunk_id=10, authenticated=True)

                assert mock_chunk.embedding is None
                mock_session.commit.assert_awaited_once()
                mock_task.delay.assert_called_once_with([10])
                assert isinstance(result, RedirectResponse)
                assert "embedding_regen_started" in result.headers["location"]
