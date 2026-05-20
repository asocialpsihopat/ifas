"""
Главный модуль запуска Telegram бота.

Содержит функцию main() для запуска бота в режиме polling.
"""

import asyncio

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.client import close_client, init_client
from app.bot.handlers import get_bot, get_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger


async def main() -> None:
    configure_logging()
    logger = get_logger(__name__)

    settings = get_settings()

    if not settings.telegram_bot_token:
        logger.error("telegram_bot_token_not_set")
        return

    init_client()

    bot = get_bot()
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(get_router())

    logger.info("starting_bot")

    try:
        await dp.start_polling(bot)
    finally:
        await close_client()
        logger.info("bot_shutdown_complete")


if __name__ == "__main__":
    asyncio.run(main())
