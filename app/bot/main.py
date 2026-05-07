"""
Главный модуль запуска Telegram бота.

Содержит функцию main() для запуска бота в режиме polling.
"""

import asyncio

from aiogram import Dispatcher
from aiogram.fsm.storage.redis import RedisStorage

from app.bot.handlers import get_bot, get_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger


async def main() -> None:
    """
    Запускает Telegram бота в режиме polling.

    Инициализирует логирование, создает бота и диспетчер,
    регистрирует обработчики и начинает опрос обновлений.
    """
    # Настраиваем логирование
    configure_logging()
    logger = get_logger(__name__)

    # Получаем настройки
    settings = get_settings()

    # Проверяем наличие токена
    if not settings.telegram_bot_token:
        logger.error("telegram_bot_token_not_set")
        return

    # Создаем бота и диспетчер
    bot = get_bot()
    dp = Dispatcher(storage=RedisStorage.from_url(settings.redis_url))

    # Регистрируем обработчики
    dp.include_router(get_router())

    # Shutdown handler для закрытия соединений
    async def on_shutdown(**kwargs) -> None:
        from app.bot.handlers import get_conversation_context

        await get_conversation_context().close()
        logger.info("bot_shutdown_complete")

    dp.shutdown.register(on_shutdown)

    logger.info("starting_bot")

    # Запускаем polling
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
