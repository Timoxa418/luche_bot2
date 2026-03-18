"""
bot/bot.py — Точка входа LUCHE Bot.
Инициализирует бота, регистрирует хэндлеры, запускает фоновые задачи.
"""

import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from bot.config import config
from database.models import init_db
from handlers import start, orders, admin
from services.sync_service import start_auto_sync

# ── Настройка логирования ─────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("luche_bot.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)


async def main():
    logger.info("🚀 Запуск LUCHE Bot...")

    # 1. Инициализируем БД
    await init_db()

    # 2. Создаём бота и диспетчер
    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    # 3. Регистрируем роутеры
    dp.include_router(start.router)
    dp.include_router(orders.router)
    dp.include_router(admin.router)

    # 4. Запускаем фоновую синхронизацию
    asyncio.create_task(start_auto_sync())

    # 5. Запускаем бота
    logger.info("✅ Бот запущен. Ожидание сообщений...")
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
