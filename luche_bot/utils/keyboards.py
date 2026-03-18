"""
utils/keyboards.py — Клавиатуры и кнопки для бота.
"""

from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
    WebAppInfo
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from bot.config import config


# ── Главное меню ──────────────────────────────────────────────

def main_menu_kb() -> ReplyKeyboardMarkup:
    """Кнопка открытия Web App (каталог)."""
    kb = ReplyKeyboardBuilder()
    kb.add(KeyboardButton(
        text="🛍️ Открыть каталог",
        web_app=WebAppInfo(url=config.WEBAPP_URL)
    ))
    return kb.as_markup(resize_keyboard=True)


# ── Оформление заказа ─────────────────────────────────────────

def checkout_kb(order_id: int, amount: int) -> InlineKeyboardMarkup:
    """Кнопки оплаты и отмены заказа."""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="💳 Оплатить онлайн",
        callback_data=f"pay:{order_id}:{amount}"
    ))
    builder.add(InlineKeyboardButton(
        text="❌ Отменить заказ",
        callback_data=f"cancel_order:{order_id}"
    ))
    builder.adjust(1)
    return builder.as_markup()


def payment_kb() -> InlineKeyboardMarkup:
    """Кнопка оплаты (используется с invoice)."""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="💳 Перейти к оплате", pay=True
    ))
    builder.adjust(1)
    return builder.as_markup()


# ── Админ панель ──────────────────────────────────────────────

def admin_main_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(
        InlineKeyboardButton(text="📋 Заказы", callback_data="admin:orders"),
        InlineKeyboardButton(text="📦 Товары", callback_data="admin:products"),
        InlineKeyboardButton(text="🔄 Синхронизация", callback_data="admin:sync"),
        InlineKeyboardButton(text="📊 Статистика", callback_data="admin:stats"),
    )
    builder.adjust(2)
    return builder.as_markup()


def admin_orders_kb(orders: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for order in orders[:10]:  # Максимум 10 в списке
        status_emoji = {
            "new": "🆕", "paid": "💰", "processing": "⚙️",
            "done": "✅", "cancelled": "❌"
        }.get(order["status"], "❓")
        builder.add(InlineKeyboardButton(
            text=f"{status_emoji} #{order['id']} — {order['full_name'] or 'Без имени'}",
            callback_data=f"admin:order:{order['id']}"
        ))
    builder.add(InlineKeyboardButton(text="◀️ Назад", callback_data="admin:main"))
    builder.adjust(1)
    return builder.as_markup()


def admin_order_status_kb(order_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    statuses = [
        ("🆕 Новый", "new"), ("💰 Оплачен", "paid"),
        ("⚙️ В обработке", "processing"), ("✅ Выполнен", "done"),
        ("❌ Отменён", "cancelled")
    ]
    for label, status in statuses:
        builder.add(InlineKeyboardButton(
            text=label,
            callback_data=f"admin:setstatus:{order_id}:{status}"
        ))
    builder.add(InlineKeyboardButton(
        text="✉️ Написать клиенту",
        callback_data=f"admin:write:{order_id}"
    ))
    builder.add(InlineKeyboardButton(text="◀️ Назад", callback_data="admin:orders"))
    builder.adjust(2)
    return builder.as_markup()


def cancel_state_kb() -> ReplyKeyboardMarkup:
    """Кнопка отмены действия."""
    kb = ReplyKeyboardBuilder()
    kb.add(KeyboardButton(text="❌ Отмена"))
    return kb.as_markup(resize_keyboard=True, one_time_keyboard=True)
