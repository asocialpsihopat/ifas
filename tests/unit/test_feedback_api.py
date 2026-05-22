"""
Тесты для API эндпоинтов фронтенда (feedback.py).
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.db.models import Chunk, ChunkTopic, Feedback, FeedbackAnswer, Topic


class TestListFeedbacks:
    """Тесты для GET /api/feedbacks."""

    @pytest.mark.asyncio
    async def test_without_filters(self):
        """Тест: список отзывов без фильтров."""
        from app.api.feedback import list_feedbacks

        # Мокаем сессию и репозитории
        mock_session = MagicMock()

        feedback_data = [
            {
                "id": 1,
                "year": 2025,
                "age": "18—24",
                "occupation": "IT",
                "position": "Junior",
                "first_time": True,
                "willing_to_help": False,
                "answered_at": None,
                "is_processed": True,
                "processing_stage": "completed",
                "overall_sentiment": 0.5,
                "headline": "Test",
                "main_topics": ["test"],
                "is_detailed": True,
                "writing_style": "emotional",
                "chunks_count": 5,
                "response_length": 500,
            }
        ]

        with patch("app.api.feedback.FeedbackRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_feedbacks_with_filters = AsyncMock(return_value=(feedback_data, 1))
            mock_repo_cls.return_value = mock_repo

            with patch("app.api.feedback.FeedbackAnswerRepository") as mock_ans_repo_cls:
                mock_ans_repo = MagicMock()
                mock_ans_repo.get_by_feedback_id = AsyncMock(return_value=[])
                mock_ans_repo_cls.return_value = mock_ans_repo

                result = await list_feedbacks(
                    year=2025,
                    type=None,
                    age=None,
                    occupation=None,
                    position=None,
                    first_time=None,
                    willing_to_help=None,
                    is_detailed=None,
                    page=1,
                    per_page=50,
                    sort_by="id",
                    sort_order="asc",
                    session=mock_session,
                )

                assert result.total == 1
                assert len(result.feedbacks) == 1
                assert result.feedbacks[0].id == 1
                assert result.page == 1
                assert result.per_page == 50

    @pytest.mark.asyncio
    async def test_with_type_filter(self):
        """Тест: фильтрация по типу ответа."""
        from app.api.feedback import list_feedbacks

        mock_session = MagicMock()

        with patch("app.api.feedback.FeedbackRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_feedbacks_with_filters = AsyncMock(return_value=([], 0))
            mock_repo_cls.return_value = mock_repo

            await list_feedbacks(
                year=2025,
                type="praise",
                age=None,
                occupation=None,
                position=None,
                first_time=None,
                willing_to_help=None,
                is_detailed=None,
                page=1,
                per_page=50,
                sort_by="id",
                sort_order="asc",
                session=mock_session,
            )

            # Проверяем, что get_feedbacks_with_filters вызван с правильными параметрами
            call_args = mock_repo.get_feedbacks_with_filters.call_args
            assert call_args[1]["type"] == ["praise"]
            assert call_args[1]["year"] == 2025

    @pytest.mark.asyncio
    async def test_pagination(self):
        """Тест: пагинация работает корректно."""
        from app.api.feedback import list_feedbacks

        mock_session = MagicMock()

        feedback_data = [
            {
                "id": i,
                "year": 2025,
                "age": None,
                "occupation": None,
                "position": None,
                "first_time": None,
                "willing_to_help": None,
                "answered_at": None,
                "is_processed": True,
                "processing_stage": "completed",
                "overall_sentiment": 0.0,
                "headline": None,
                "main_topics": [],
                "is_detailed": None,
                "writing_style": None,
                "chunks_count": 0,
                "response_length": 0,
            }
            for i in range(1, 51)  # 50 items
        ]

        with patch("app.api.feedback.FeedbackRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_feedbacks_with_filters = AsyncMock(return_value=(feedback_data, 100))
            mock_repo_cls.return_value = mock_repo

            with patch("app.api.feedback.FeedbackAnswerRepository") as mock_ans_repo_cls:
                mock_ans_repo = MagicMock()
                # Настраиваем get_by_feedback_id как асинхронный мок
                mock_ans_repo.get_by_feedback_id = AsyncMock(return_value=[])
                mock_ans_repo_cls.return_value = mock_ans_repo

                result = await list_feedbacks(
                    year=2025,
                    type=None,
                    age=None,
                    occupation=None,
                    position=None,
                    first_time=None,
                    willing_to_help=None,
                    is_detailed=None,
                    page=2,
                    per_page=50,
                    sort_by="id",
                    sort_order="asc",
                    session=mock_session,
                )

                assert result.total == 100
                assert result.page == 2
                assert result.per_page == 50


class TestFeedbackDetail:
    """Тесты для GET /api/feedbacks/{id}."""

    @pytest.mark.asyncio
    async def test_success(self):
        """Тест: успешное получение деталей отзыва."""
        from app.api.feedback import get_feedback_detail

        mock_session = MagicMock()

        mock_answer = {
            "question_type": "personal",
            "answer_text": "Great vibe!",
            "headline": "Great vibe",
            "sentiment": 0.9,
            "is_detailed": False,
            "detailed_topics": None,
        }

        with patch("app.api.feedback.FeedbackRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_by_id_with_relations = AsyncMock(
                return_value={
                    "id": 1,
                    "year": 2025,
                    "age": "18—24",
                    "occupation": "IT",
                    "position": "Junior",
                    "first_time": True,
                    "willing_to_help": False,
                    "answered_at": None,
                    "is_processed": True,
                    "processing_stage": "completed",
                    "overall_sentiment": 0.5,
                    "headline": "Test",
                    "main_topics": ["test"],
                    "is_detailed": True,
                    "writing_style": "emotional",
                    "response_length": 500,
                    "answers": [mock_answer],
                    "chunks": [
                        {
                            "id": 100,
                            "chunk_type": "personal",
                            "text": "Great vibe!",
                            "sentiment": 0.9,
                            "topics": ["atmosphere"],
                            "position": 0,
                            "start_char": 0,
                            "end_char": 12,
                        }
                    ],
                }
            )
            mock_repo_cls.return_value = mock_repo

            with patch("app.api.feedback.get_app_settings") as mock_settings:
                mock_settings.return_value.csv.get.return_value = {
                    "personal": "Что такое «Бессонница» для вас?",
                    "praise": "Что было круто?",
                    "problem": "Что не понравилось?",
                    "solution": "Как решить проблемы?",
                    "proposal": "Идеи на следующий год?",
                }

                result = await get_feedback_detail(feedback_id=1, session=mock_session)

                assert result.id == 1
                assert len(result.answers) == 1
                assert result.answers[0].question_type == "personal"
                assert result.answers[0].question_text != ""
                assert len(result.chunks) == 1
                assert result.chunks[0].id == 100
                assert result.chunks[0].topics == ["atmosphere"]

    @pytest.mark.asyncio
    async def test_not_found(self):
        """Тест: 404 для несуществующего отзыва."""
        from app.api.feedback import get_feedback_detail

        mock_session = MagicMock()

        with patch("app.api.feedback.FeedbackRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_by_id_with_relations = AsyncMock(return_value=None)
            mock_repo_cls.return_value = mock_repo

            with pytest.raises(HTTPException) as exc_info:
                await get_feedback_detail(feedback_id=999, session=mock_session)

            assert exc_info.value.status_code == 404


class TestTopicsCloud:
    """Тесты для GET /api/topics/cloud."""

    @pytest.mark.asyncio
    async def test_basic(self):
        """Тест: базовое получение облака тем."""
        from app.api.feedback import get_topics_cloud

        mock_session = MagicMock()

        topics_data = [
            {
                "topic": "туалеты",
                "total": 112,
                "praise": 11,
                "problem": 68,
                "solution": 25,
                "proposal": 8,
                "personal": 0,
                "total_median_sentiment": -0.4,
                "praise_median_sentiment": None,
                "problem_median_sentiment": -0.5,
                "solution_median_sentiment": 0.1,
                "proposal_median_sentiment": 0.2,
                "personal_median_sentiment": None,
            }
        ]

        with patch("app.api.feedback.AnalyticsRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_topics_summary = AsyncMock(return_value=(topics_data, 1))
            mock_repo_cls.return_value = mock_repo

            result = await get_topics_cloud(
                year=None,
                type=None,
                filter_topics=None,
                sentiment_min=None,
                sentiment_max=None,
                min_count=1,
                limit=100,
                session=mock_session,
            )

            assert len(result.topics) == 1
            assert result.topics[0].topic == "туалеты"
            assert result.topics[0].total_count == 112
            assert result.topics[0].counts_by_type["problem"] == 68

    @pytest.mark.asyncio
    async def test_with_type_filter(self):
        """Тест: фильтрация по одному типу в облаке тем."""
        from app.api.feedback import get_topics_cloud

        mock_session = MagicMock()

        topics_data = [
            {
                "topic": "туалеты",
                "total": 112,
                "praise": 11,
                "problem": 68,
                "solution": 25,
                "proposal": 8,
                "personal": 0,
                "total_median_sentiment": -0.4,
            },
            {
                "topic": "атмосфера",
                "total": 50,
                "praise": 30,
                "problem": 5,
                "solution": 10,
                "proposal": 5,
                "personal": 0,
                "total_median_sentiment": 0.7,
            },
        ]

        with patch("app.api.feedback.AnalyticsRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_topics_summary = AsyncMock(return_value=(topics_data, 2))
            mock_repo_cls.return_value = mock_repo

            result = await get_topics_cloud(
                year=None,
                type=["problem"],
                filter_topics=None,
                sentiment_min=None,
                sentiment_max=None,
                min_count=5,
                limit=50,
                session=mock_session,
            )

            assert len(result.topics) == 2

    @pytest.mark.asyncio
    async def test_with_multiple_types_filter(self):
        """Тест: фильтрация по нескольким типам — тема включается если есть хотя бы один тип."""
        from app.api.feedback import get_topics_cloud

        mock_session = MagicMock()

        topics_data = [
            {
                "topic": "туалеты",
                "total": 112,
                "praise": 11,
                "problem": 68,
                "solution": 25,
                "proposal": 8,
                "personal": 0,
                "total_median_sentiment": -0.4,
            },
            {
                "topic": "атмосфера",
                "total": 50,
                "praise": 30,
                "problem": 5,
                "solution": 10,
                "proposal": 5,
                "personal": 0,
                "total_median_sentiment": 0.7,
            },
            {
                "topic": "отдых",
                "total": 40,
                "praise": 0,
                "problem": 0,
                "solution": 0,
                "proposal": 0,
                "personal": 40,
                "total_median_sentiment": 0.8,
            },
        ]

        with patch("app.api.feedback.AnalyticsRepository") as mock_repo_cls:
            mock_repo = MagicMock()
            mock_repo.get_topics_summary = AsyncMock(return_value=(topics_data, 3))
            mock_repo_cls.return_value = mock_repo

            result = await get_topics_cloud(
                year=None,
                type=["praise", "problem"],
                filter_topics=None,
                sentiment_min=None,
                sentiment_max=None,
                min_count=1,
                limit=100,
                session=mock_session,
            )

            assert len(result.topics) == 2
            topic_names = [t.topic for t in result.topics]
            assert "туалеты" in topic_names
            assert "атмосфера" in topic_names
            assert "отдых" not in topic_names

    @pytest.mark.asyncio
    async def test_with_invalid_type(self):
        """Тест: ошибка при недопустимом типе."""
        from app.api.feedback import get_topics_cloud
        from fastapi import HTTPException

        mock_session = MagicMock()

        with pytest.raises(HTTPException) as exc_info:
            await get_topics_cloud(
                year=None,
                type=["invalid_type"],
                min_count=1,
                limit=100,
                session=mock_session,
            )

        assert exc_info.value.status_code == 422
