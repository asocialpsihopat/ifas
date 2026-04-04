"""
Модуль аккумулятора батчей для потоковой обработки.

Использует Redis для накопления отзывов перед отправкой на обработку.
Буфер автоматически отправляется при достижении лимита токенов или по таймауту.

Classes:
    BatchAccumulator: Аккумулятор для потоковой обработки отзывов.
"""

import json
import time
from typing import Any

import redis

from app.core.config import get_app_settings, get_settings


class BatchAccumulator:
    """
    Аккумулятор для потоковой обработки отзывов через Redis.

    Хранит накапливаемые отзывы в Redis хэше до достижения лимита
    токенов или таймаута. Обеспечивает атомарность операций через
    Lua-скрипты.

    Attributes:
        redis_client: Синхронный Redis клиент.
        settings: Настройки приложения.
        buffer_prefix: Префикс ключа буфера в Redis.

    Example:
        accumulator = BatchAccumulator()
        should_flush, flushed_ids = accumulator.add_feedback(feedback_id, tokens)
        if should_flush:
            process_feedbacks_batch_async.delay(flushed_ids, stage="stage1")
    """

    BUFFER_PREFIX = "batch_buffer:stage1"

    def __init__(self, redis_client: redis.Redis | None = None) -> None:
        """
        Инициализирует аккумулятор.

        Args:
            redis_client: Опциональный Redis клиент (создаётся автоматически).
        """
        if redis_client is not None:
            self._redis = redis_client
        else:
            settings = get_settings()
            self._redis = redis.from_url(settings.redis_url, decode_responses=True)
        self._settings = get_app_settings()

    @property
    def buffer_prefix(self) -> str:
        """Возвращает префикс ключа буфера."""
        return self.BUFFER_PREFIX

    def _get_buffer_key(self) -> str:
        """Возвращает ключ текущего буфера."""
        return self.buffer_prefix

    def _get_scan_pattern(self) -> str:
        """Возвращает паттерн для сканирования всех буферов."""
        return f"{self.buffer_prefix}:*"

    def add_feedback(
        self,
        feedback_id: int,
        tokens: int,
    ) -> tuple[bool, list[int] | None]:
        """
        Добавляет отзыв в буфер.

        Атомарно проверяет лимит токенов и добавляет отзыв.
        Если добавление превышает лимит - сначала отправляет текущий буфер.

        Args:
            feedback_id: ID добавляемого отзыва.
            tokens: Количество токенов в отзыве.

        Returns:
            tuple[bool, list[int] | None]:
                - (True, feedback_ids) если буфер был отправлен
                - (False, None) если отзыв добавлен в буфер
        """
        buffer_key = self._get_buffer_key()
        max_tokens = self._settings.max_batch_tokens
        reserve = self._settings.reserve_tokens_for_response

        lua_script = """
        local key = KEYS[1]
        local feedback_id = ARGV[1]
        local new_tokens = tonumber(ARGV[2])
        local max_tokens = tonumber(ARGV[3])
        local reserve = tonumber(ARGV[4])
        local now = tonumber(ARGV[5])

        -- Получаем текущие данные
        local data = redis.call('HMGET', key, 'feedback_ids', 'total_tokens', 'first_added')
        local feedback_ids = data[1]
        local total_tokens = tonumber(data[2] or 0)
        local first_added = tonumber(data[3] or 0)

        -- Парсим feedback_ids
        if feedback_ids then
            feedback_ids = cjson.decode(feedback_ids)
        else
            feedback_ids = {}
        end

        -- Проверяем нужен ли flush
        local effective_limit = max_tokens - reserve
        if total_tokens + new_tokens > effective_limit and #feedback_ids > 0 then
            -- Flush текущего буфера
            redis.call('DEL', key)
            return {1, cjson.encode(feedback_ids)}
        end

        -- Добавляем новый отзыв
        table.insert(feedback_ids, tonumber(feedback_id))
        total_tokens = total_tokens + new_tokens
        if first_added == 0 then
            first_added = now
        end

        -- Сохраняем
        redis.call('HMSET', key,
            'feedback_ids', cjson.encode(feedback_ids),
            'total_tokens', tostring(total_tokens),
            'first_added', tostring(first_added))
        redis.call('EXPIRE', key, 3600)

        return {0, '{}'}
        """

        result = self._redis.eval(
            lua_script,
            1,
            buffer_key,
            str(feedback_id),
            str(tokens),
            str(max_tokens),
            str(reserve),
            str(int(time.time())),
        )

        if result[0] == 1:
            flushed_ids = json.loads(result[1])
            return True, flushed_ids

        return False, None

    def flush_buffer(self, buffer_key: str | None = None) -> list[int] | None:
        """
        Принудительно отправляет буфер и очищает его.

        Args:
            buffer_key: Опциональный ключ буфера (по умолчанию текущий).

        Returns:
            list[int] | None: Список feedback_ids или None если буфер пуст.
        """
        key = buffer_key or self._get_buffer_key()

        data = self._redis.hmget(key, "feedback_ids", "total_tokens")
        feedback_ids_json = data[0]

        if not feedback_ids_json:
            return None

        feedback_ids = json.loads(feedback_ids_json)

        self._redis.delete(key)

        return feedback_ids

    def get_buffer_info(self, buffer_key: str | None = None) -> dict[str, Any] | None:
        """
        Возвращает информацию о текущем буфере.

        Args:
            buffer_key: Опциональный ключ буфера.

        Returns:
            dict | None: Информация о буфере или None если пуст.
        """
        key = buffer_key or self._get_buffer_key()

        data = self._redis.hmget(key, "feedback_ids", "total_tokens", "first_added")

        if not data[0]:
            return None

        feedback_ids = json.loads(data[0])

        return {
            "feedback_ids": feedback_ids,
            "total_tokens": int(data[1]) if data[1] else 0,
            "feedback_count": len(feedback_ids),
            "first_added": int(data[2]) if data[2] else 0,
        }

    def get_timed_out_buffers(self) -> list[tuple[str, list[int]]]:
        """
        Возвращает все буферы, превысившие таймаут, БЕЗ удаления.

        Сканирует все буферы и возвращает те, у которых
        с момента first_added прошло больше batch_timeout_seconds.
        Ключи НЕ удаляются — вызывающий код должен удалить их
        самостоятельно после успешной отправки задач.

        Returns:
            list[tuple[str, list[int]]]: Список кортежей (ключ, feedback_ids).
        """
        timeout = self._settings.batch_timeout_seconds
        current_time = int(time.time())
        result: list[tuple[str, list[int]]] = []

        cursor = 0
        pattern = self._get_scan_pattern()

        while True:
            cursor, keys = self._redis.scan(cursor, match=pattern, count=100)

            for key in keys:
                data = self._redis.hmget(key, "first_added", "feedback_ids")

                if not data[0] or not data[1]:
                    continue

                first_added = int(data[0])
                if current_time - first_added >= timeout:
                    feedback_ids = json.loads(data[1])
                    result.append((key, feedback_ids))

            if cursor == 0:
                break

        return result

    def get_timed_out_buffers(self) -> list[tuple[str, list[int]]]:
        """
        Возвращает все буферы, превысившие таймаут, БЕЗ удаления.

        Сканирует все буферы и возвращает те, у которых
        с момента first_added прошло больше batch_timeout_seconds.
        Ключи НЕ удаляются — вызывающий код должен удалить их
        самостоятельно после успешной отправки задач.

        Returns:
            list[tuple[str, list[int]]]: Список кортежей (ключ, feedback_ids).
        """
        timeout = self._settings.batch_timeout_seconds
        current_time = int(time.time())
        result: list[tuple[str, list[int]]] = []

        cursor = 0
        pattern = self._get_scan_pattern()

        while True:
            cursor, keys = self._redis.scan(cursor, match=pattern, count=100)

            for key in keys:
                data = self._redis.hmget(key, "first_added", "feedback_ids")

                if not data[0] or not data[1]:
                    continue

                first_added = int(data[0])
                if current_time - first_added >= timeout:
                    feedback_ids = json.loads(data[1])
                    result.append((key, feedback_ids))

            if cursor == 0:
                break

        return result

    def flush_timed_out_buffers(self) -> list[list[int]]:
        """
        Отправляет все буферы, превысившие таймаут.

        Сканирует все буферы и отправляет те, у которых
        с момента first_added прошло больше batch_timeout_seconds.

        Returns:
            list[list[int]]: Список списков feedback_ids отправленных буферов.
        """
        timed_out = self.get_timed_out_buffers()
        flushed: list[list[int]] = []
        for key, feedback_ids in timed_out:
            self._redis.delete(key)
            flushed.append(feedback_ids)
        return flushed

    def get_all_buffer_keys(self) -> list[str]:
        """
        Возвращает список всех ключей буферов.

        Returns:
            list[str]: Список ключей буферов.
        """
        keys = []
        cursor = 0
        pattern = self._get_scan_pattern()

        while True:
            cursor, found_keys = self._redis.scan(cursor, match=pattern, count=100)
            keys.extend(found_keys)

            if cursor == 0:
                break

        return keys

    def clear_all_buffers(self) -> int:
        """
        Очищает все буферы.

        Returns:
            int: Количество удалённых буферов.
        """
        keys = self.get_all_buffer_keys()
        if keys:
            return self._redis.delete(*keys)
        return 0
