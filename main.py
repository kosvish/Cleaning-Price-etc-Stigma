import asyncio
import logging
from aiogram import Bot, Dispatcher
from config import TOKEN
from handlers import cleaning_calc # Подключаем наш хендлер

# Настройка логов, чтобы видеть ошибки в консоли
logging.basicConfig(level=logging.INFO)

async def main():
    # Создаем объекты бота и диспетчера
    bot = Bot(token=TOKEN)
    dp = Dispatcher()

    # Регистрируем роутер из папки handlers
    dp.include_router(cleaning_calc.router)

    # Удаляем вебхуки (на всякий случай) и запускаем поллинг
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())