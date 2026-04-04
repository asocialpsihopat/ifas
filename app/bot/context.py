"""
Контекст разговора для Telegram бота.

Содержит класс для управления историей разговоров и
хранения источников (чанков) для последних ответов.

Classes:
    ConversationContext: Управление контекстом разговора.
"""

import json

import json

import json

import json

import redis.asyncio as redis


class ConversationContext:
    """
    Управляет контекстом разговора для пользователей Telegram.

    Хранит в Redis:
    - Историю последних сообщений (вопрос-ответ)
    - ID чанков, использованных в последнем ответе

    Attributes:
        _redis_url: URL для подключения к Redis.
        _redis: Асинхронный клиент Redis.
    """

    def __init__(self, redis_url: str) -> None:
        """
        Инициализирует контекст.

        Args:
            redis_url: URL для подключения к Redis.
        """
        self._redis_url = redis_url
        self._redis: redis.Redis | None = None

    async def _get_redis(self) -> redis.Redis:
        """
        Получает или создает асинхронное подключение к Redis.

        Returns:
            redis.Redis: Асинхронный клиент Redis.
        """
        if self._redis is None:
            self._redis = redis.from_url(self._redis_url, decode_responses=True, max_connections=10)
        return self._redis

    async def add_message(self, user_id: int, question: str, answer: str) -> None:
        """
        Добавляет пару вопрос-ответ в историю разговора.

        Хранит до 10 последних сообщений (5 вопросов-ответов).

        Args:
            user_id: ID пользователя Telegram.
            question: Текст вопроса.
            answer: Текст ответа.
        """
        r = await self._get_redis()
        key = f"conversation:{user_id}"

        # Формат: JSON {"q": "...", "a": "..."}
        message = json.dumps({"q": question, "a": answer}, ensure_ascii=False)

        # Добавляем в начало списка
        await r.lpush(key, message)
        # Обрезаем до 10 элементов (5 вопросов-ответов)
        await r.ltrim(key, 0, 9)
        # Устанавливаем TTL 1 час
        await r.expire(key, 3600)

    async def get_history(self, user_id: int) -> list[tuple[str, str]]:
        """
        Получает историю разговора для пользователя.

        Args:
            user_id: ID пользователя.

        Returns:
            list[tuple[str, str]]: Список кортежей (вопрос, ответ).
        """
        r = await self._get_redis()
        key = f"conversation:{user_id}"

        messages = await r.lrange(key, 0, -1)

        history = []
        for msg in messages:
            try:
                data = json.loads(msg)
                history.append((data["q"], data["a"]))
            except (json.JSONDecodeError, KeyError):
                # Обратная совместимость со старым форматом "question|answer"
                parts = msg.split("|", 1)
                if len(parts) == 2:
                    history.append((parts[0], parts[1]))

        return history

    async def clear_history(self, user_id: int) -> None:
        """
        Очищает историю разговора для пользователя.

        Args:
            user_id: ID пользователя.
        """
        r = await self._get_redis()
        key = f"conversation:{user_id}"
        await r.delete(key)

    async def set_last_sources(self, user_id: int, chunk_ids: list[int]) -> None:
        """
        Сохраняет ID чанков, использованных в последнем ответе.

        Args:
            user_id: ID пользователя.
            chunk_ids: Список ID чанков.
        """
        r = await self._get_redis()
        key = f"sources:{user_id}"

        # Удаляем старые источники
        await r.delete(key)

        # Добавляем новые
        if chunk_ids:
            await r.sadd(key, *[str(cid) for cid in chunk_ids])
            # TTL 1 час
            await r.expire(key, 3600)

    async def get_last_sources(self, user_id: int) -> list[int]:
        """
        Получает ID чанков из последнего ответа.

        Args:
            user_id: ID пользователя.

        Returns:
            list[int]: Список ID чанков.
        """
        r = await self._get_redis()
        key = f"sources:{user_id}"

        sources = await r.smembers(key)

        return [int(s) for s in sources]

    async def close(self) -> None:
        """Закрывает соединение с Redis."""
        if self._redis:
            await self._redis.close()
