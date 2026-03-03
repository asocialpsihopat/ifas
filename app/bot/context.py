from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

import redis.asyncio as redis


class ConversationContext:
    def __init__(self, redis_url: str):
        self._redis_url = redis_url
        self._redis: Optional[redis.Redis] = None

    async def _get_redis(self) -> redis.Redis:
        if self._redis is None:
            self._redis = redis.from_url(self._redis_url, decode_responses=True)
        return self._redis

    async def add_message(self, user_id: int, question: str, answer: str) -> None:
        r = await self._get_redis()
        key = f"conversation:{user_id}"
        
        message = f"{question}|{answer}"
        
        await r.lpush(key, message)
        await r.ltrim(key, 0, 9)
        
        ttl = 3600
        await r.expire(key, ttl)

    async def get_history(self, user_id: int) -> list[tuple[str, str]]:
        r = await self._get_redis()
        key = f"conversation:{user_id}"
        
        messages = await r.lrange(key, 0, -1)
        
        history = []
        for msg in messages:
            parts = msg.split("|", 1)
            if len(parts) == 2:
                history.append((parts[0], parts[1]))
        
        return history

    async def clear_history(self, user_id: int) -> None:
        r = await self._get_redis()
        key = f"conversation:{user_id}"
        await r.delete(key)

    async def set_last_sources(self, user_id: int, chunk_ids: list[int]) -> None:
        r = await self._get_redis()
        key = f"sources:{user_id}"
        
        await r.delete(key)
        if chunk_ids:
            await r.sadd(key, *[str(cid) for cid in chunk_ids])
            await r.expire(key, 3600)

    async def get_last_sources(self, user_id: int) -> list[int]:
        r = await self._get_redis()
        key = f"sources:{user_id}"
        
        sources = await r.smembers(key)
        
        return [int(s) for s in sources]

    async def close(self) -> None:
        if self._redis:
            await self._redis.close()
