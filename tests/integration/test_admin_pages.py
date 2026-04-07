"""
Интеграционные тесты админ-страниц.

Проверяют что все GET-эндпоинты админки не вызывают 500 ошибок.
Репозитории мокированы через session.execute — проверяется только
маршрутизация и рендеринг шаблонов.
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
        self._one_value = one_value or MagicMock()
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
        return self._one_value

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


def _create_topic_mock_session():
    """Создаёт мок сессии для topic detail pages."""
    session = AsyncMock()

    # For topic detail: needs counts_by_type in result
    mock_chunks_result = _UniversalMockResult(scalars_all=[])
    mock_count_result = _UniversalMockResult(scalar_value=0)
    mock_sentiment_result = _UniversalMockResult(one_value=MagicMock(avg=0.0, min=0.0, max=0.0))

    call_count = [0]

    async def mock_execute(stmt):
        call_count[0] += 1
        # First call: count, second: unique, third: sentiment, fourth: chunks
        if call_count[0] == 1:
            return mock_count_result
        elif call_count[0] == 2:
            return mock_count_result
        elif call_count[0] == 3:
            return mock_sentiment_result
        else:
            return mock_chunks_result

    session.execute = mock_execute
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)

    return session


@pytest.fixture
def mock_settings():
    """Мок настроек приложения."""
    settings = MagicMock()
    settings.debug = False
    settings.admin_username = "admin"
    settings.admin_password = "password"
    settings.database_url = "postgresql://test:test@localhost/test"
    settings.llm_debug = False
    settings.llm_debug_dir = "debug"
    return settings


@pytest.fixture
def mock_app_settings():
    """Мок настроек приложения."""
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


@pytest.fixture
def admin_client(mock_settings, mock_app_settings):
    """Фикстура: AsyncClient для админки с мокированной сессией."""
    import sys

    for mod in list(sys.modules.keys()):
        if mod.startswith("app.") and not mod.startswith("app.llm.base"):
            del sys.modules[mod]

    mock_session = _create_mock_session()
    session_maker = MagicMock(return_value=mock_session)

    from prometheus_client import REGISTRY

    for collector in list(REGISTRY._collector_to_names.keys()):
        try:
            REGISTRY.unregister(collector)
        except Exception:
            pass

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

        transport = ASGITransport(app=app_instance)
        client = AsyncClient(transport=transport, base_url="http://test")
        yield client
    finally:
        for p in patches:
            p.stop()


class TestAdminFeedbacksPages:
    """Тесты страниц отзывов."""

    @pytest.mark.asyncio
    async def test_feedbacks_list(self, admin_client):
        """Тест: /admin/feedbacks не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/feedbacks")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_feedbacks_detail(self, admin_client):
        """Тест: /admin/feedbacks/<id> не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/feedbacks/1")
            assert response.status_code in (200, 404)

    @pytest.mark.asyncio
    async def test_feedbacks_list_with_year(self, admin_client):
        """Тест: /admin/feedbacks?year=2025 не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/feedbacks?year=2025")
            assert response.status_code == 200


class TestAdminTopicsPages:
    """Тесты страниц тем."""

    @pytest.mark.asyncio
    async def test_topics_list(self, admin_client):
        """Тест: /admin/topics не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/topics")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_topics_detail(self, admin_client):
        """Тест: /admin/topics/<name> не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/topics/атмосфера")
            assert response.status_code in (200, 404)

    @pytest.mark.asyncio
    async def test_topics_detail_with_type(self, admin_client):
        """Тест: /admin/topics/<name>?type=praise не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/topics/атмосфера?type=praise")
            assert response.status_code in (200, 404)


class TestAdminQuestionsPages:
    """Тесты страниц вопросов."""

    @pytest.mark.asyncio
    async def test_questions_list(self, admin_client):
        """Тест: /admin/questions не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/questions")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_questions_detail(self, admin_client):
        """Тест: /admin/questions/<id> не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/questions/1")
            assert response.status_code in (200, 404)


class TestAdminBatchPages:
    """Тесты страниц батчей."""

    @pytest.mark.asyncio
    async def test_batch_detail(self, admin_client):
        """Тест: /admin/batch/<id> не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/batch/1")
            assert response.status_code in (200, 404)


class TestAdminUploadPage:
    """Тесты страницы загрузки."""

    @pytest.mark.asyncio
    async def test_upload_page(self, admin_client):
        """Тест: /admin/upload не вызывает 500."""
        async with admin_client:
            response = await admin_client.get("/admin/upload")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_upload_rejects_non_csv(self, admin_client):
        """Тест: POST /admin/upload отклоняет не-CSV."""
        async with admin_client:
            response = await admin_client.post(
                "/admin/upload",
                files={"file": ("test.txt", b"content", "text/plain")},
                data={"year": "2025"},
            )
            assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_upload_rejects_large_file(self, admin_client):
        """Тест: POST /admin/upload отклоняет большие файлы."""
        async with admin_client:
            large_content = b"x" * (51 * 1024 * 1024)
            response = await admin_client.post(
                "/admin/upload",
                files={"file": ("test.csv", large_content, "text/csv")},
                data={"year": "2025"},
            )
            assert response.status_code == 413


class TestAdminAuth:
    """Тесты аутентификации."""

    @pytest.mark.asyncio
    async def test_requires_auth(self, mock_settings, mock_app_settings):
        """Тест: без auth возвращается 401."""
        import sys

        for mod in list(sys.modules.keys()):
            if mod.startswith("app.") and not mod.startswith("app.llm.base"):
                del sys.modules[mod]

        mock_session = _create_mock_session()
        session_maker = MagicMock(return_value=mock_session)

        from prometheus_client import REGISTRY

        for collector in list(REGISTRY._collector_to_names.keys()):
            try:
                REGISTRY.unregister(collector)
            except Exception:
                pass

        with (
            patch("app.core.config.get_settings", return_value=mock_settings),
            patch("app.core.config.get_app_settings", return_value=mock_app_settings),
            patch("app.db.database.get_session_maker", return_value=session_maker),
            patch("app.db.database.get_engine"),
            patch("app.db.database.ensure_pgvector"),
        ):
            from app.core.main import create_app

            app_instance = create_app()

        transport = ASGITransport(app=app_instance)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/admin/feedbacks")
            assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_rejects_wrong_password(self, mock_settings, mock_app_settings):
        """Тест: неправильный пароль возвращается 401."""
        import sys

        for mod in list(sys.modules.keys()):
            if mod.startswith("app.") and not mod.startswith("app.llm.base"):
                del sys.modules[mod]

        mock_session = _create_mock_session()
        session_maker = MagicMock(return_value=mock_session)

        from prometheus_client import REGISTRY

        for collector in list(REGISTRY._collector_to_names.keys()):
            try:
                REGISTRY.unregister(collector)
            except Exception:
                pass

        with (
            patch("app.core.config.get_settings", return_value=mock_settings),
            patch("app.core.config.get_app_settings", return_value=mock_app_settings),
            patch("app.db.database.get_session_maker", return_value=session_maker),
            patch("app.db.database.get_engine"),
            patch("app.db.database.ensure_pgvector"),
        ):
            from app.core.main import create_app

            app_instance = create_app()

        transport = ASGITransport(app=app_instance)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/admin/feedbacks",
                auth=("admin", "wrong_password"),
            )
            assert response.status_code == 401


class TestAdminRetryEndpoints:
    """Тесты эндпоинтов retry."""

    @pytest.mark.asyncio
    async def test_retry_stage2(self, admin_client):
        """Тест: POST /admin/feedbacks/<id>/retry-stage2 не вызывает 500."""
        async with admin_client:
            response = await admin_client.post("/admin/feedbacks/1/retry-stage2")
            assert response.status_code in (200, 302, 303, 400, 404)

    @pytest.mark.asyncio
    async def test_rechunk(self, admin_client):
        """Тест: POST /admin/feedbacks/<id>/rechunk не вызывает 500."""
        async with admin_client:
            response = await admin_client.post("/admin/feedbacks/1/rechunk")
            assert response.status_code in (200, 302, 303, 400, 404)


class TestAdminDeleteEndpoint:
    """Тесты эндпоинта удаления."""

    @pytest.mark.asyncio
    async def test_delete_feedback(self, admin_client):
        """Тест: POST /admin/feedbacks/<id>/delete не вызывает 500."""
        async with admin_client:
            response = await admin_client.post("/admin/feedbacks/1/delete")
            assert response.status_code in (200, 302, 303, 400, 404)
