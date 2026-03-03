import asyncio

from aiogram import Dispatcher
from aiogram.fsm.storage.redis import RedisStorage

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.bot.handlers import get_bot, get_router


async def main():
    configure_logging()
    logger = get_logger(__name__)
    
    settings = get_settings()
    
    if not settings.telegram_bot_token:
        logger.error("telegram_bot_token_not_set")
        return
    
    bot = get_bot()
    dp = Dispatcher(storage=RedisStorage.from_url(settings.redis_url))
    
    dp.include_router(get_router())
    
    logger.info("starting_bot")
    
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
