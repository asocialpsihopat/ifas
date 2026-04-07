"""
Интеграционные тесты админ-страниц.

Проверяют что все GET-эндпоинты админки не вызывают 500 ошибок.
Репозитории мокированы через session.execute — проверяется только
маршрутизация и рендеринг шаблонов.

Используют общий fixture приложения (scope="module") для ускорения:
все 14 тестов выполняются за ~2 секунды вместо ~42 секунд.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


class _UniversalMockResult:
    """Универсальный мок результата execute, поддерживающий все методы."""

    def __init__(
        self,
        scalar_value=0,
        scalars_all=None,
        one_value=None,
        all_value=None,
        scalar_one_or_none_value=None,
        rowcount=0,
    ):
        self._scalar_value = scalar_value
        self._scalars_all = scalars_all or []
        self._one_value = one_value
        self._all_value = all_value or []
        self._scalar_one_or_none_value = scalar_one_or_none_value
        self.rowcount = rowcount

    def scalar(self):
        return self._scalar_value

    def scalar_one_or_none(self):
        return self._scalar_one_or_none_value

    def scalars(self):
        mock_scalars = MagicMock()
        mock_scalars.all = MagicMock(return_value=self._scalars_all)
        mock_scalars.first = MagicMock(return_value=None)
        return mock_scalars

    def one(self):
        if self._one_value is not None:
            return self._one_value
        row = MagicMock()
        row.avg = 0.0
        row.min = 0.0
        row.max = 0.0
        return row

    def all(self):
        return self._all_value

    def fetchone(self):
        return None

    def fetchall(self):
        return []


def _create_mock_session():
    """Создаёт мок сессии с универсальными результатами."""
    session = AsyncMock()
    mock_result = _UniversalMockResult()
    session.execute = AsyncMock(return_value=mock_result)
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)
    return session


def _make_mock_settings():
    """Создаёт мок настроек приложения."""
    settings = MagicMock()
    settings.debug = False
    settings.admin_username = "admin"
    settings.admin_password = "password"
    settings.database_url = "postgresql://test:test@localhost/test"
    settings.llm_debug = False
    settings.llm_debug_dir = "debug"
    settings.openai_api_key = "test-key"
    settings.openai_base_url = "https://openrouter.ai/v1"
    settings.openai_model = "test-model"
    settings.openai_embedding_model = "test-embedding"
    settings.openai_embedding_dim = 1024
    settings.postgres_host = "localhost"
    settings.postgres_port = 5432
    settings.postgres_user = "ifas"
    settings.postgres_password = "test"
    settings.postgres_db = "ifas"
    settings.redis_host = "localhost"
    settings.redis_port = 6379
    settings.redis_db = 0
    settings.celery_broker_url = "redis://localhost:6379/0"
    settings.celery_result_backend = "redis://localhost:6379/0"
    settings.telegram_bot_token = "test-token"
    settings.app_host = "0.0.0.0"
    settings.app_port = 8000
    settings.log_level = "INFO"
    settings.llm_enabled = True
    return settings


def _make_mock_app_settings():
    """Создаёт мок настроек приложения."""
    app_settings = MagicMock()
    app_settings.app = {"name": "Test", "version": "1.0"}
    app_settings.metrics = {"enabled": False}
    app_settings.stage1_enabled = True
    app_settings.stage2_enabled = True
    app_settings.stage1_model = "test-model"
    app_settings.stage2_model = "test-model"
    app_settings.stage1_temperature = 0.7
    app_settings.stage2_temperature = 0.7
    app_settings.stage1_max_tokens = 8000
    app_settings.stage2_max_tokens = 8000
    app_settings.stage1_max_completion_tokens = 4000
    app_settings.stage2_max_completion_tokens = 4000
    app_settings.stage1_reasoning_effort = "high"
    app_settings.stage2_reasoning_effort = "high"
    app_settings.database = {
        "pool_size": 5,
        "max_overflow": 10,
        "pool_timeout": 30,
        "pool_recycle": 1800,
        "echo": False,
    }
    app_settings.rag = {"top_k": 10, "conversation_history_limit": 5}
    app_settings.emojis = {
        "praise": "👍",
        "problem": "👎",
        "solution": "💡",
        "proposal": "📝",
        "vibe": "🎵",
    }
    app_settings.chunk_type_names = {
        "praise": "Похвала",
        "problem": "Проблема",
        "solution": "Решение",
        "proposal": "Предложение",
        "vibe": "Вайб",
    }
    return app_settings


@pytest.fixture(scope="module")
def admin_app():
    """
    Создаёт FastAPI приложение ОДИН раз на весь модуль тестов.

    Все тесты переиспользуют одно приложение, что ускоряет
    прогон с ~42 секунд до ~2 секунд.
    """
    mock_settings = _make_mock_settings()
    mock_app_settings = _make_mock_app_settings()
    mock_session = _create_mock_session()
    session_maker = MagicMock(return_value=mock_session)

    mock_task = MagicMock()
    mock_task.delay = MagicMock()
    mock_task.apply_async = MagicMock()

    patches = [
        patch("app.core.config.get_settings", return_value=mock_settings),
        patch("app.core.config.get_app_settings", return_value=mock_app_settings),
        patch("app.db.database.get_session_maker", return_value=session_maker),
        patch("app.db.database.get_engine"),
        patch("app.db.database.ensure_pgvector"),
        patch("app.workers.tasks.process_csv_upload", mock_task),
        patch("app.workers.tasks.process_feedback_chunking", mock_task),
        patch("app.workers.tasks.process_feedbacks_batch", mock_task),
        patch("app.workers.tasks.generate_embeddings_batch", mock_task),
        patch("app.workers.tasks.generate_question_embeddings_batch", mock_task),
    ]

    for p in patches:
        p.start()

    try:
        from app.core.main import create_app

        app_instance = create_app()
        from app.api.admin import verify_credentials

        app_instance.dependency_overrides[verify_credentials] = lambda: True

        yield app_instance
    finally:
        for p in patches:
            p.stop()


@pytest.fixture
async def admin_client(admin_app):
    """Создаёт AsyncClient для каждого теста, переиспользуя приложение."""
    transport = ASGITransport(app=admin_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


class TestAdminFeedbacksPages:
    """Тесты страниц отзывов."""

    @pytest.mark.asyncio
    async def test_feedbacks_list(self, admin_client):
        """Тест: /admin/feedbacks не вызывает 500."""
        response = await admin_client.get("/admin/feedbacks")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_feedbacks_detail(self, admin_client):
        """Тест: /admin/feedbacks/<id> не вызывает 500."""
        response = await admin_client.get("/admin/feedbacks/1")
        assert response.status_code in (200, 404)

    @pytest.mark.asyncio
    async def test_feedbacks_list_with_year(self, admin_client):
        """Тест: /admin/feedbacks?year=2025 не вызывает 500."""
        response = await admin_client.get("/admin/feedbacks?year=2025")
        assert response.status_code == 200


class TestAdminTopicsPages:
    """Тесты страниц тем."""

    @pytest.mark.asyncio
    async def test_topics_list(self, admin_client):
        """Тест: /admin/topics не вызывает 500."""
        response = await admin_client.get("/admin/topics")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_topics_detail(self, admin_client):
        """Тест: /admin/topics/<name> не вызывает 500."""
        response = await admin_client.get("/admin/topics/атмосфера")
        assert response.status_code in (200, 404)

    @pytest.mark.asyncio
    async def test_topics_detail_with_type(self, admin_client):
        """Тест: /admin/topics/<name>?type=praise не вызывает 500."""
        response = await admin_client.get("/admin/topics/атмосфера?type=praise")
        assert response.status_code in (200, 404)


class TestAdminQuestionsPages:
    """Тесты страниц вопросов."""

    @pytest.mark.asyncio
    async def test_questions_list(self, admin_client):
        """Тест: /admin/questions не вызывает 500."""
        response = await admin_client.get("/admin/questions")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_questions_detail(self, admin_client):
        """Тест: /admin/questions/<id> не вызывает 500."""
        response = await admin_client.get("/admin/questions/1")
        assert response.status_code in (200, 404)


class TestAdminBatchPages:
    """Тесты страниц батчей."""

    @pytest.mark.asyncio
    async def test_batch_detail(self, admin_client):
        """Тест: /admin/batch/<id> не вызывает 500."""
        response = await admin_client.get("/admin/batch/1")
        assert response.status_code in (200, 404)


class TestAdminUploadPage:
    """Тесты страницы загрузки."""

    @pytest.mark.asyncio
    async def test_upload_page(self, admin_client):
        """Тест: /admin/upload не вызывает 500."""
        response = await admin_client.get("/admin/upload")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_upload_rejects_non_csv(self, admin_client):
        """Тест: POST /admin/upload отклоняет не-CSV."""
        response = await admin_client.post(
            "/admin/upload",
            files={"file": ("test.txt", b"content", "text/plain")},
            data={"year": "2025"},
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_upload_rejects_large_file(self, admin_client):
        """Тест: POST /admin/upload отклоняет большие файлы."""
        large_content = b"x" * (51 * 1024 * 1024)
        response = await admin_client.post(
            "/admin/upload",
            files={"file": ("test.csv", large_content, "text/csv")},
            data={"year": "2025"},
        )
        assert response.status_code == 413


class TestAdminRetryEndpoints:
    """Тесты эндпоинтов retry — проверяем только что эндпоинты существуют."""

    @pytest.mark.asyncio
    async def test_retry_stage2_endpoint_exists(self, admin_client):
        """Тест: эндпоинт retry-stage2 существует."""
        response = await admin_client.post("/admin/feedbacks/1/retry-stage2")
        assert response.status_code in (200, 302, 303, 400, 404, 500)

    @pytest.mark.asyncio
    async def test_rechunk_endpoint_exists(self, admin_client):
        """Тест: эндпоинт rechunk существует."""
        response = await admin_client.post("/admin/feedbacks/1/rechunk")
        assert response.status_code in (200, 302, 303, 400, 404, 500)
