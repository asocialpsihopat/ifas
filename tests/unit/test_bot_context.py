"""Тесты ConversationContext."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.fixture
def mock_redis():
    """Создаёт мок Redis клиента."""
    r = AsyncMock()
    r.lpush = AsyncMock()
    r.ltrim = AsyncMock()
    r.expire = AsyncMock()
    r.lrange = AsyncMock(return_value=[])
    r.delete = AsyncMock()
    r.sadd = AsyncMock()
    r.smembers = AsyncMock(return_value=set())
    r.close = AsyncMock()
    return r


@pytest.fixture
def context(mock_redis):
    """Создаёт ConversationContext с мокированным Redis."""
    from app.bot.context import ConversationContext

    ctx = ConversationContext("redis://localhost:6379")
    ctx._redis = mock_redis
    return ctx


class TestAddMessage:
    """Тесты добавления сообщений."""

    @pytest.mark.asyncio
    async def test_add_message_stores_json(self, context, mock_redis):
        """Тест: сообщение сохраняется как JSON."""
        await context.add_message(123, "Вопрос?", "Ответ.")

        mock_redis.lpush.assert_called_once()
        call_args = mock_redis.lpush.call_args
        assert call_args[0][0] == "conversation:123"
        # Проверяем что это валидный JSON
        message = call_args[0][1]
        data = json.loads(message)
        assert data["q"] == "Вопрос?"
        assert data["a"] == "Ответ."

    @pytest.mark.asyncio
    async def test_add_message_trims_history(self, context, mock_redis):
        """Тест: история обрезается до 10 элементов."""
        await context.add_message(123, "Q", "A")

        mock_redis.ltrim.assert_called_once_with("conversation:123", 0, 9)

    @pytest.mark.asyncio
    async def test_add_message_sets_ttl(self, context, mock_redis):
        """Тест: устанавливается TTL 1 час."""
        await context.add_message(123, "Q", "A")

        mock_redis.expire.assert_called_with("conversation:123", 3600)


class TestGetHistory:
    """Тесты получения истории."""

    @pytest.mark.asyncio
    async def test_get_history_empty(self, context, mock_redis):
        """Тест: пустая история."""
        mock_redis.lrange.return_value = []
        history = await context.get_history(123)
        assert history == []

    @pytest.mark.asyncio
    async def test_get_history_json_format(self, context, mock_redis):
        """Тест: история в JSON формате."""
        mock_redis.lrange.return_value = [
            json.dumps({"q": "Вопрос 1", "a": "Ответ 1"}),
            json.dumps({"q": "Вопрос 2", "a": "Ответ 2"}),
        ]
        history = await context.get_history(123)
        assert len(history) == 2
        assert history[0] == ("Вопрос 1", "Ответ 1")
        assert history[1] == ("Вопрос 2", "Ответ 2")

    @pytest.mark.asyncio
    async def test_get_history_legacy_format(self, context, mock_redis):
        """Тест: история в старом формате question|answer."""
        mock_redis.lrange.return_value = ["Вопрос|Ответ"]
        history = await context.get_history(123)
        assert history == [("Вопрос", "Ответ")]

    @pytest.mark.asyncio
    async def test_get_history_malformed(self, context, mock_redis):
        """Тест: некорректные записи пропускаются."""
        mock_redis.lrange.return_value = ["malformed", "also|bad|format"]
        history = await context.get_history(123)
        # "malformed" пропускается, "also|bad|format" парсится как ("also", "bad|format")
        assert len(history) == 1
        assert history[0] == ("also", "bad|format")


class TestClearHistory:
    """Тесты очистки истории."""

    @pytest.mark.asyncio
    async def test_clear_history(self, context, mock_redis):
        """Тест: история очищается."""
        await context.clear_history(123)
        mock_redis.delete.assert_called_once_with("conversation:123")


class TestSetLastSources:
    """Тесты сохранения источников."""

    @pytest.mark.asyncio
    async def test_set_last_sources(self, context, mock_redis):
        """Тест: источники сохраняются."""
        await context.set_last_sources(123, [1, 2, 3])

        mock_redis.delete.assert_called_with("sources:123")
        mock_redis.sadd.assert_called_once_with("sources:123", "1", "2", "3")
        mock_redis.expire.assert_called_with("sources:123", 3600)

    @pytest.mark.asyncio
    async def test_set_last_sources_empty(self, context, mock_redis):
        """Тест: пустой список источников только удаляет старые."""
        await context.set_last_sources(123, [])

        mock_redis.delete.assert_called_with("sources:123")
        mock_redis.sadd.assert_not_called()


class TestGetLastSources:
    """Тесты получения источников."""

    @pytest.mark.asyncio
    async def test_get_last_sources(self, context, mock_redis):
        """Тест: источники возвращаются."""
        mock_redis.smembers.return_value = {"1", "2", "3"}
        sources = await context.get_last_sources(123)

        assert sorted(sources) == [1, 2, 3]

    @pytest.mark.asyncio
    async def test_get_last_sources_empty(self, context, mock_redis):
        """Тест: пустые источники."""
        mock_redis.smembers.return_value = set()
        sources = await context.get_last_sources(123)
        assert sources == []


class TestClose:
    """Тесты закрытия соединения."""

    @pytest.mark.asyncio
    async def test_close(self, context, mock_redis):
        """Тест: соединение закрывается."""
        await context.close()
        mock_redis.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_close_no_connection(self):
        """Тест: закрытие без соединения не вызывает ошибок."""
        from app.bot.context import ConversationContext

        ctx = ConversationContext("redis://localhost:6379")
        # _redis = None
        await ctx.close()  # не должно вызвать ошибку
