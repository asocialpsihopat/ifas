"""Integration tests for API endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient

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


class TestAdminAPI:
    """Tests for /admin endpoints."""

    @pytest.mark.asyncio
    async def test_admin_router_requires_auth(self):
        """Тест что админка требует авторизацию."""
        app = create_app()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/admin/")

            assert response.status_code == 401
