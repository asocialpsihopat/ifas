"""
Главный модуль запуска Telegram бота.

Содержит функцию main() для запуска бота в режиме polling.
"""

import asyncio

from aiogram import Dispatcher
from aiogram.fsm.storage.redis import RedisStorage

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.bot.handlers import get_bot, get_router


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
    
    logger.info("starting_bot")
    
    # Запускаем polling
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
