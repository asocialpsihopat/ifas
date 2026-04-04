"""Integration tests for bot handlers."""


class TestBotRouter:
    """Tests for bot router."""

    def test_router_is_aiogram_router(self):
        """Проверка что роутер является экземпляром aiogram Router."""
        from aiogram import Router

        from app.bot.handlers import get_router

        router = get_router()
        assert isinstance(router, Router)
