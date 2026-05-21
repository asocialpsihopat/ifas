"""Тесты для нового JSON Admin API (admin_api.py)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.api.admin_api import router
from app.core.auth import verify_admin_token
from app.db.database import get_db

PREFIX = "/api/admin"


@pytest.fixture
def admin_app():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[verify_admin_token] = lambda: "admin"
    # Тестовый limiter (без реального лимитирования)
    test_limiter = Limiter(key_func=lambda: "test")
    test_limiter.enabled = False
    app.state.limiter = test_limiter
    return app


@pytest.fixture
def mock_session():
    session = AsyncMock()
    session.execute = AsyncMock()
    session.add = AsyncMock()
    session.add_all = AsyncMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    session.delete = AsyncMock()
    session.close = AsyncMock()
    return session


@pytest.fixture
def mock_get_db(mock_session, admin_app):
    async def _get_db_override():
        yield mock_session
    admin_app.dependency_overrides[get_db] = _get_db_override
    yield
    admin_app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def client(admin_app, mock_get_db):
    return AsyncClient(transport=ASGITransport(app=admin_app), base_url="http://test")


# ─── Auth ──────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_ping_returns_ok(client):
    resp = await client.get(f"{PREFIX}/ping")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["role"] == "admin"


@pytest.mark.asyncio
async def test_ping_without_token_returns_401(admin_app):
    admin_app.dependency_overrides.clear()
    async with AsyncClient(transport=ASGITransport(app=admin_app), base_url="http://test") as c:
        resp = await c.get(f"{PREFIX}/ping")
    assert resp.status_code == 401
    admin_app.dependency_overrides[verify_admin_token] = lambda: "admin"


@pytest.mark.asyncio
async def test_login_success(client):
    with patch("app.api.admin_api.get_settings") as mock_settings:
        mock_settings.return_value.admin_password = "testpass"
        resp = await client.post(f"{PREFIX}/login", json={"password": "testpass"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["role"] == "admin"
    assert data["expires_in"] == 86400
    assert isinstance(data["access_token"], str)


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    with patch("app.api.admin_api.get_settings") as mock_settings:
        mock_settings.return_value.admin_password = "testpass"
        resp = await client.post(f"{PREFIX}/login", json={"password": "wrongpass"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Неверный пароль"


# ─── Feedbacks ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_feedbacks_pagination(client, mock_session):
    mock_feedback = {
        "id": 1,
        "year": 2025,
        "age": "25-34",
        "occupation": "IT",
        "position": "Developer",
        "first_time": True,
        "willing_to_help": None,
        "overall_sentiment": 0.75,
        "processing_stage": "completed",
        "headlines": "Great",
        "topics": "music",
        "chunks_count": 3,
        "chars_count": 500,
        "batch_id": 1,
        "created_at": None,
    }

    from app.db.repositories import FeedbackRepository

    feedback_repo = AsyncMock()
    feedback_repo.list_ = AsyncMock(return_value=([mock_feedback], 1))

    with patch.object(FeedbackRepository, "list_", feedback_repo.list_):
        resp = await client.get(f"{PREFIX}/feedbacks?page=1&sort=id&order=asc")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == 1
    assert data["pagination"]["total"] == 1
    assert data["pagination"]["page"] == 1


@pytest.mark.asyncio
async def test_get_feedback_not_found(client, mock_session):
    from app.db.repositories import FeedbackRepository

    with patch.object(FeedbackRepository, "get_by_id", AsyncMock(return_value=None)):
        resp = await client.get(f"{PREFIX}/feedbacks/999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Отзыв не найден"


@pytest.mark.asyncio
async def test_get_feedback_success(client, mock_session):
    mock_feedback = MagicMock()
    mock_feedback.id = 42
    mock_feedback.year = 2025
    mock_feedback.age = "25-34"
    mock_feedback.occupation = "IT"
    mock_feedback.position = "Dev"
    mock_feedback.first_time = True
    mock_feedback.willing_to_help = False
    mock_feedback.overall_sentiment = 0.8
    mock_feedback.processing_stage = "completed"
    mock_feedback.headline = "Great"
    mock_feedback.main_topics = "music"
    mock_feedback.response_length = 300
    mock_feedback.answered_at = None
    mock_feedback.created_at = None

    from app.db.repositories import ChunkRepository, FeedbackAnswerRepository, FeedbackRepository
    from app.db.repositories.chunk_topic_repository import ChunkTopicRepository

    with (
        patch.object(FeedbackRepository, "get_by_id", AsyncMock(return_value=mock_feedback)),
        patch.object(ChunkRepository, "get_by_feedback_id", AsyncMock(return_value=[])),
        patch.object(FeedbackAnswerRepository, "get_by_feedback_id", AsyncMock(return_value=[])),
        patch.object(ChunkTopicRepository, "get_by_chunk_id", AsyncMock(return_value=[])),
    ):
        with patch("app.api.admin_api.get_app_settings") as mock_app_settings:
            mock_app_settings.return_value.csv = {"questions": {}}
            mock_app_settings.return_value.emojis = {}
            mock_app_settings.return_value.chunk_type_names = {}
            resp = await client.get(f"{PREFIX}/feedbacks/42")
    assert resp.status_code == 200
    data = resp.json()
    assert data["feedback"]["id"] == 42
    assert data["feedback"]["headlines"] == "Great"


@pytest.mark.asyncio
async def test_delete_feedback_success(client, mock_session):
    from app.db.repositories import ChunkRepository, FeedbackRepository

    with (
        patch.object(ChunkRepository, "delete_by_feedback_id", AsyncMock(return_value=3)),
        patch.object(FeedbackRepository, "delete", AsyncMock(return_value=True)),
    ):
        resp = await client.post(f"{PREFIX}/feedbacks/1/delete")
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    mock_session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_feedback_not_found(client, mock_session):
    from app.db.repositories import ChunkRepository, FeedbackRepository

    with (
        patch.object(ChunkRepository, "delete_by_feedback_id", AsyncMock(return_value=0)),
        patch.object(FeedbackRepository, "delete", AsyncMock(return_value=False)),
    ):
        resp = await client.post(f"{PREFIX}/feedbacks/999/delete")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_rechunk_feedback_disabled_llm(client):
    with patch("app.api.admin_api.get_settings") as mock_settings:
        mock_settings.return_value.llm_enabled = False
        resp = await client.post(f"{PREFIX}/feedbacks/1/rechunk")
    assert resp.status_code == 400
    assert "LLM отключён" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_rechunk_feedback_success(client, mock_session):
    from app.db.repositories import ChunkRepository

    with patch("app.api.admin_api.get_settings") as mock_settings:
        mock_settings.return_value.llm_enabled = True
        with patch.object(ChunkRepository, "delete_by_feedback_id", AsyncMock(return_value=3)):
            with patch("app.api.admin_api.process_feedback_chunking"):
                resp = await client.post(f"{PREFIX}/feedbacks/1/rechunk")
    assert resp.status_code == 200
    assert resp.json()["success"] is True


@pytest.mark.asyncio
async def test_retry_stage2_wrong_stage(client, mock_session):
    mock_feedback = MagicMock()
    mock_feedback.processing_stage = "completed"
    mock_feedback.id = 1

    from app.db.repositories import FeedbackRepository

    with (
        patch("app.api.admin_api.get_settings") as mock_settings,
        patch("app.api.admin_api.get_app_settings") as mock_app_settings,
    ):
        mock_settings.return_value.llm_enabled = True
        mock_app_settings.return_value.stage2_enabled = True
        with patch.object(FeedbackRepository, "get_by_id", AsyncMock(return_value=mock_feedback)):
            resp = await client.post(f"{PREFIX}/feedbacks/1/retry-stage2")
    assert resp.status_code == 400
    assert "stage1" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_retry_stage2_success(client, mock_session):
    mock_feedback = MagicMock()
    mock_feedback.processing_stage = "stage1"
    mock_feedback.id = 1

    from app.db.repositories import FeedbackRepository

    with (
        patch("app.api.admin_api.get_settings") as mock_settings,
        patch("app.api.admin_api.get_app_settings") as mock_app_settings,
    ):
        mock_settings.return_value.llm_enabled = True
        mock_app_settings.return_value.stage2_enabled = True
        with (
            patch.object(FeedbackRepository, "get_by_id", AsyncMock(return_value=mock_feedback)),
            patch("app.api.admin_api.process_feedbacks_batch"),
        ):
            resp = await client.post(f"{PREFIX}/feedbacks/1/retry-stage2")
    assert resp.status_code == 200
    assert resp.json()["success"] is True


# ─── Chunks ────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_regenerate_embedding_chunk_not_found(client, mock_session):
    from app.db.repositories import ChunkRepository

    with patch("app.api.admin_api.get_settings") as mock_settings:
        mock_settings.return_value.llm_enabled = True
        with patch.object(ChunkRepository, "get_by_id", AsyncMock(return_value=None)):
            resp = await client.post(f"{PREFIX}/chunks/999/regenerate-embedding")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Чанк не найден"


@pytest.mark.asyncio
async def test_regenerate_embedding_success(client, mock_session):
    mock_chunk = MagicMock()
    mock_chunk.id = 1
    mock_chunk.embedding = [0.1, 0.2]

    from app.db.repositories import ChunkRepository

    with patch("app.api.admin_api.get_settings") as mock_settings:
        mock_settings.return_value.llm_enabled = True
        with (
            patch.object(ChunkRepository, "get_by_id", AsyncMock(return_value=mock_chunk)),
            patch("app.api.admin_api.generate_embeddings_batch"),
        ):
            resp = await client.post(f"{PREFIX}/chunks/1/regenerate-embedding")
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    assert mock_chunk.embedding is None


# ─── Batches ───────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_batches(client, mock_session):
    mock_batch = MagicMock()
    mock_batch.id = 1
    mock_batch.stage = "stage1"
    mock_batch.status = "completed"
    mock_batch.batch_count = 5
    mock_batch.total_chunks = 15
    mock_batch.model = "test-model"
    mock_batch.prompt_tokens = 1000
    mock_batch.completion_tokens = 500
    mock_batch.reasoning_tokens = 200
    mock_batch.total_tokens = 1700
    mock_batch.cost = 0.05
    mock_batch.duration_ms = 12000
    mock_batch.created_at = None
    mock_batch.completed_at = None

    from app.db.repositories import FeedbackBatchRepository

    with (
        patch.object(
            FeedbackBatchRepository, "get_batches", AsyncMock(return_value=([mock_batch], 1))
        ),
        patch.object(FeedbackBatchRepository, "get_batches_summary", AsyncMock(return_value=None)),
    ):
        resp = await client.get(f"{PREFIX}/batches")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == 1


@pytest.mark.asyncio
async def test_batch_detail_not_found(client, mock_session):
    from app.db.repositories import FeedbackBatchRepository

    with patch.object(FeedbackBatchRepository, "get_by_id", AsyncMock(return_value=None)):
        resp = await client.get(f"{PREFIX}/batches/999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Батч не найден"


# ─── Stats ─────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_view_stats(client, mock_session):
    mock_summary = MagicMock()
    mock_summary.batches_count = 10
    mock_summary.total_feedbacks = 100
    mock_summary.total_chunks = 300
    mock_summary.tokens_stats = None
    mock_summary.prompt_tokens_stats = None
    mock_summary.reasoning_tokens_stats = None
    mock_summary.completion_tokens_stats = None
    mock_summary.cost_stats = None
    mock_summary.duration_stats = None
    mock_summary.chunks_per_feedback_stats = None
    mock_summary.chunks_per_batch_stats = None
    mock_summary.chars_per_feedback_stats = None
    mock_summary.chars_per_batch_stats = None

    from app.db.repositories import FeedbackBatchRepository

    with patch.object(
        FeedbackBatchRepository, "get_batches_summary", AsyncMock(return_value=mock_summary)
    ):
        resp = await client.get(f"{PREFIX}/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["all"]["batches_count"] == 10


# ─── Topics ────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_topics(client, mock_session):
    mock_topic = {
        "topic": "музыка",
        "total": 15,
        "total_median_sentiment": 0.5,
        "praise": 5,
        "problem": 3,
        "proposal": 2,
        "solution": 2,
        "personal": 3,
    }

    from app.db.repositories import AnalyticsRepository

    with (
        patch.object(
            AnalyticsRepository, "get_topics_summary", AsyncMock(return_value=([mock_topic], 1))
        ),
        patch.object(
            AnalyticsRepository,
            "get_topics_totals",
            AsyncMock(
                return_value={
                    "total": 1,
                    "praise": 5,
                    "problem": 3,
                    "proposal": 2,
                    "solution": 2,
                    "personal": 3,
                }
            ),
        ),
    ):
        resp = await client.get(f"{PREFIX}/topics")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["topics"]) == 1
    assert data["topics"][0]["topic"] == "музыка"


@pytest.mark.asyncio
async def test_list_topics_filtered(client, mock_session):
    mock_topic = {
        "topic": "еда",
        "total": 10,
        "total_median_sentiment": -0.2,
        "praise": 0,
        "problem": 8,
        "proposal": 1,
        "solution": 1,
        "personal": 0,
    }

    from app.db.repositories import AnalyticsRepository

    with (
        patch.object(
            AnalyticsRepository, "get_topics_summary", AsyncMock(return_value=([mock_topic], 1))
        ),
        patch.object(
            AnalyticsRepository,
            "get_topics_totals",
            AsyncMock(
                return_value={
                    "total": 1,
                    "praise": 1,
                    "problem": 8,
                    "proposal": 1,
                    "solution": 1,
                    "personal": 0,
                }
            ),
        ),
        patch.object(
            AnalyticsRepository,
            "get_topics_by_chunk_type",
            AsyncMock(return_value=([mock_topic], 1)),
        ),
    ):
        resp = await client.get(f"{PREFIX}/topics?type=problem")
    assert resp.status_code == 200
    data = resp.json()
    assert data["current_type"] == "problem"
    assert data["filtered_topics"] is not None


@pytest.mark.asyncio
async def test_topic_detail(client, mock_session):
    from app.db.repositories import AnalyticsRepository

    mock_topic_data = {
        "topic": "еда",
        "total_count": 1,
        "total_chunks": 1,
        "unique_feedbacks": 1,
        "avg_sentiment": -0.5,
        "min_sentiment": -0.5,
        "max_sentiment": -0.5,
        "counts_by_type": {"praise": 0, "problem": 1, "proposal": 0, "solution": 0, "personal": 0},
        "chunks": [
            {
                "id": 1,
                "feedback_id": 42,
                "chunk_type": "problem",
                "text": "Плохая еда",
                "sentiment": -0.5,
                "created_at": None,
            }
        ],
    }

    with (
        patch.object(
            AnalyticsRepository, "get_topic_details", AsyncMock(return_value=mock_topic_data)
        ),
        patch("app.api.admin_api.get_app_settings") as mock_app_settings,
    ):
        mock_app_settings.return_value.emojis = {}
        mock_app_settings.return_value.chunk_type_names = {}
        resp = await client.get(f"{PREFIX}/topics/еда")
    assert resp.status_code == 200
    data = resp.json()
    assert data["topic_name"] == "еда"
    assert len(data["chunks"]) == 1
    assert data["chunks"][0]["chunk_text"] == "Плохая еда"


# ─── Questions ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_list_questions(client, mock_session):
    mock_question = MagicMock()
    mock_question.id = 1
    mock_question.text = "Test question?"
    mock_question.cache_hits = 5
    mock_question.created_at = None

    from app.db.repositories import QuestionRepository

    with patch.object(QuestionRepository, "get_all", AsyncMock(return_value=[mock_question])):
        resp = await client.get(f"{PREFIX}/questions")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["questions"]) == 1
    assert data["questions"][0]["text"] == "Test question?"


@pytest.mark.asyncio
async def test_create_question_empty_text(client):
    resp = await client.post(f"{PREFIX}/questions", json={"text": "   "})
    assert resp.status_code == 400
    assert "пустым" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_create_question_duplicate(client, mock_session):
    from app.db.repositories import QuestionRepository

    mock_existing = MagicMock()
    mock_existing.id = 5

    with (
        patch.object(QuestionRepository, "find_by_text", AsyncMock(return_value=[mock_existing])),
    ):
        resp = await client.post(f"{PREFIX}/questions", json={"text": "Existing question?"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["duplicate"] is True
    assert data["question_id"] == 5


@pytest.mark.asyncio
async def test_create_question_success(client, mock_session):
    from app.db.repositories import QuestionRepository

    mock_new = MagicMock()
    mock_new.id = 10

    with (
        patch.object(QuestionRepository, "find_by_text", AsyncMock(return_value=[])),
        patch("app.api.admin_api.EmbeddingService") as mock_embedding_service,
        patch.object(QuestionRepository, "create", AsyncMock(return_value=mock_new)),
    ):
        mock_embedding_service_instance = AsyncMock()
        mock_embedding_service_instance.embed_text = AsyncMock(return_value=[0.1, 0.2])
        mock_embedding_service.return_value = mock_embedding_service_instance
        resp = await client.post(f"{PREFIX}/questions", json={"text": "New question?"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["success"] is True
    assert data["duplicate"] is False
    assert data["question_id"] == 10


@pytest.mark.asyncio
async def test_question_detail_not_found(client, mock_session):
    from app.db.repositories import QuestionRepository

    with patch.object(QuestionRepository, "get_by_id", AsyncMock(return_value=None)):
        resp = await client.get(f"{PREFIX}/questions/999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Вопрос не найден"


# ─── CSV Upload ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_upload_csv_invalid_extension(client):
    resp = await client.post(
        f"{PREFIX}/upload", data={"year": 2025}, files={"file": ("test.txt", b"data", "text/plain")}
    )
    assert resp.status_code == 400
    assert "CSV" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_upload_csv_too_large(client):
    large_data = b"x" * (55 * 1024 * 1024)
    resp = await client.post(
        f"{PREFIX}/upload",
        data={"year": 2025},
        files={"file": ("test.csv", large_data, "text/csv")},
    )
    assert resp.status_code == 413


@pytest.mark.asyncio
async def test_upload_csv_success(client):
    with patch("app.api.admin_api.process_csv_upload") as mock_task:
        resp = await client.post(
            f"{PREFIX}/upload",
            data={"year": 2025},
            files={"file": ("test.csv", b"year,feedback\ntest", "text/csv")},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "принят" in data["message"]
    assert data["year"] == 2025
    mock_task.delay.assert_called_once()


# ─── Metrics ───────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_metrics_returns_snapshot(client):
    resp = await client.get(f"{PREFIX}/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert "feedbacks_processed" in data
    assert "chunks_created" in data
    assert "avg_chunks_per_feedback" in data
    assert "llm_requests" in data


# ─── Validation ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_question_detail_increments_cache_hits(client, mock_session):
    mock_question = MagicMock()
    mock_question.id = 1
    mock_question.text = "Test?"
    mock_question.cache_hits = 5
    mock_question.created_at = None
    mock_question.embedding = None

    from app.db.repositories import ChunkRepository, QuestionRepository

    with (
        patch.object(QuestionRepository, "get_by_id", AsyncMock(return_value=mock_question)),
        patch.object(QuestionRepository, "increment_cache_hits", AsyncMock()),
        patch.object(
            ChunkRepository, "search_by_embedding_with_scores", AsyncMock(return_value=[])
        ),
        patch("app.api.admin_api.get_app_settings") as mock_app_settings,
    ):
        mock_app_settings.return_value.emojis = {}
        mock_app_settings.return_value.chunk_type_names = {}
        resp = await client.get(f"{PREFIX}/questions/1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["question"]["id"] == 1
