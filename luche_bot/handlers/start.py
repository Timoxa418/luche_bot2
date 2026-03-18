"""
handlers/start.py — Обработчик команды /start.
"""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from database.models import upsert_user
from utils.keyboards import main_menu_kb

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    """Приветственное сообщение с кнопкой открытия каталога."""
    await upsert_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        last_name=message.from_user.last_name
    )

    await message.answer(
        "👋 Добро пожаловать в магазин <b>LUCHE</b>!\n\n"
        "🛍️ У нас вы найдёте стильную одежду на любой случай.\n"
        "Нажмите кнопку ниже, чтобы открыть каталог.",
        reply_markup=main_menu_kb(),
        parse_mode="HTML"
    )
