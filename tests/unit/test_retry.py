"""Tests for retry utility module."""

import pytest

from app.utils.retry import async_retry


class TestAsyncRetry:
    """Tests for async_retry decorator."""

    @pytest.mark.asyncio
    async def test_successful_function_no_retry(self):
        """Тест: функция выполнилась успешно с первого раза."""
        call_count = 0

        @async_retry(max_attempts=3, delay=0.01)
        async def successful_func():
            nonlocal call_count
            call_count += 1
            return "success"

        result = await successful_func()
        assert result == "success"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_retry_on_exception_then_success(self):
        """Тест: retry после ошибки, затем успех."""
        call_count = 0

        @async_retry(max_attempts=3, delay=0.01)
        async def retry_then_success():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("First attempt failed")
            return "success"

        result = await retry_then_success()
        assert result == "success"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_exhausted_raises_exception(self):
        """Тест: все попытки исчерпаны - исключение поднимается."""

        @async_retry(max_attempts=3, delay=0.01)
        async def always_fails():
            raise ValueError("Always fails")

        with pytest.raises(ValueError, match="Always fails"):
            await always_fails()

    @pytest.mark.asyncio
    async def test_custom_exception_type(self):
        """Тест: только определенные типы исключений вызывают retry."""

        @async_retry(max_attempts=3, delay=0.01, exceptions=(ValueError,))
        async def only_value_error():
            raise TypeError("This should not be retried")

        with pytest.raises(TypeError):
            await only_value_error()

    @pytest.mark.asyncio
    async def test_retry_with_args(self):
        """Тест: retry с аргументами функции."""
        call_count = 0

        @async_retry(max_attempts=3, delay=0.01)
        async def func_with_args(a, b):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("fail")
            return a + b

        result = await func_with_args(1, 2)
        assert result == 3
        assert call_count == 2
