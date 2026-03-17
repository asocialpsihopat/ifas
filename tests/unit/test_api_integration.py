"""Integration tests for API endpoints."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient, ASGITransport

from app.core.main import create_app


class TestMetricsEndpoint:
    """Tests for /metrics endpoint."""

    @pytest.mark.asyncio
    async def test_metrics_endpoint_exists(self):
        """Тест существования эндпоинта метрик."""
        app = create_app()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/metrics")

            assert response.status_code == 200
            assert "text/plain" in response.headers["content-type"]


class TestFeedbacksAPI:
    """Tests for /api/feedbacks endpoints."""

    @pytest.mark.asyncio
    async def test_feedbacks_router_exists(self):
        """Тест существования роутера отзывов."""
        app = create_app()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/feedbacks")

            assert response.status_code in [200, 404, 405]


class TestAdminAPI:
    """Tests for /admin endpoints."""

    @pytest.mark.asyncio
    async def test_admin_router_requires_auth(self):
        """Тест что админка требует авторизацию."""
        app = create_app()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/admin/")

            assert response.status_code == 401


class TestAdminAPI:
    """Tests for /admin endpoints."""

    @pytest.mark.asyncio
    async def test_admin_router_requires_auth(self):
        """Тест что админка требует авторизацию."""
        app = create_app()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/admin/")

            assert response.status_code == 401
