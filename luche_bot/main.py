"""
main.py — Главная точка запуска LUCHE Bot.
Одновременно запускает:
  1. Telegram-бот (aiogram)
  2. Web App сервер (FastAPI на порту 8000)
  3. MCP сервер (FastAPI на порту 8080)
  4. Фоновую синхронизацию с МойСклад
"""

import asyncio
import logging
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import config
from database.models import init_db
from handlers import start, orders, admin
from services.sync_service import start_auto_sync
from webapp_server import start_webapp_server
from mcp.server import start_mcp_server

# ── Логирование ───────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("luche_bot.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)


async def run_bot():
    """Запускает Telegram-бот."""
    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(start.router)
    dp.include_router(orders.router)
    dp.include_router(admin.router)

    logger.info("🤖 Telegram-бот запущен")
    await dp.start_polling(bot, skip_updates=True)


async def main():
    logger.info("=" * 50)
    logger.info("🚀 Запуск LUCHE Bot")
    logger.info(f"   Admin ID:    {config.ADMIN_ID}")
    logger.info(f"   Web App URL: {config.WEBAPP_URL}")
    logger.info(f"   MCP Port:    {config.MCP_PORT}")
    logger.info("=" * 50)

    # 1. Инициализируем БД
    await init_db()

    # 2. Запускаем все компоненты параллельно
    await asyncio.gather(
        run_bot(),
        start_auto_sync(),
        start_webapp_server(port=8000),
        start_mcp_server(),
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("⛔ Бот остановлен")
