"""
handlers/admin.py — Панель администратора.
Доступна только пользователю с ADMIN_ID.
"""

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import BaseFilter
import logging
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from database.models import (
    get_orders, get_order, update_order_status,
    get_stats, get_products_count
)
from services.sync_service import sync_products, get_last_sync
from utils.keyboards import (
    admin_main_kb, admin_orders_kb,
    admin_order_status_kb, cancel_state_kb
)
from bot.config import config

router = Router()
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
#  Фильтр: только администратор
# ─────────────────────────────────────────────────────────────

class IsAdmin(BaseFilter):
    async def __call__(self, event) -> bool:
        user_id = (
            event.from_user.id
            if hasattr(event, "from_user") else 0
        )
        return user_id == config.ADMIN_ID


router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


# ─────────────────────────────────────────────────────────────
#  FSM: написать клиенту
# ─────────────────────────────────────────────────────────────

class WriteClientState(StatesGroup):
    waiting_message = State()


# ─────────────────────────────────────────────────────────────
#  Команда /admin — главное меню
# ─────────────────────────────────────────────────────────────

@router.message(Command("admin"))
async def admin_menu(message: Message):
    await message.answer(
        "🔐 <b>Панель администратора LUCHE</b>\n\n"
        "Выберите раздел:",
        parse_mode="HTML",
        reply_markup=admin_main_kb()
    )


# ── Callback: главное меню ────────────────────────────────────

@router.callback_query(F.data == "admin:main")
async def cb_admin_main(callback: CallbackQuery):
    await callback.message.edit_text(
        "🔐 <b>Панель администратора LUCHE</b>\n\nВыберите раздел:",
        parse_mode="HTML",
        reply_markup=admin_main_kb()
    )
    await callback.answer()


# ── Callback: заказы ─────────────────────────────────────────

@router.callback_query(F.data == "admin:orders")
async def cb_admin_orders(callback: CallbackQuery):
    orders = await get_orders(limit=20)
    if not orders:
        await callback.message.edit_text(
            "📋 Заказов пока нет.",
            reply_markup=admin_main_kb()
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"📋 <b>Заказы</b> (последние {len(orders)}):",
        parse_mode="HTML",
        reply_markup=admin_orders_kb(orders)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:order:"))
async def cb_admin_order_detail(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[-1])
    order = await get_order(order_id)

    if not order:
        await callback.answer("❌ Заказ не найден", show_alert=True)
        return

    status_labels = {
        "new": "🆕 Новый", "paid": "💰 Оплачен",
        "processing": "⚙️ В обработке", "done": "✅ Выполнен",
        "cancelled": "❌ Отменён"
    }
    status = status_labels.get(order["status"], order["status"])

    items_text = "\n".join([
        f"  • {i['product_name']} × {i['quantity']} = {i['total']:.0f} ₽"
        for i in order.get("items", [])
    ])

    text = (
        f"📦 <b>Заказ #{order_id}</b>\n\n"
        f"👤 {order.get('full_name', '—')}\n"
        f"📞 {order.get('phone', '—')}\n"
        f"🆔 User ID: {order['user_id']}\n\n"
        f"<b>Товары:</b>\n{items_text or '—'}\n\n"
        f"💰 <b>Итого:</b> {order['total_amount']:.0f} ₽\n"
        f"📊 <b>Статус:</b> {status}\n"
        f"🕐 {order['created_at'][:16]}"
    )

    await callback.message.edit_text(
        text, parse_mode="HTML",
        reply_markup=admin_order_status_kb(order_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:setstatus:"))
async def cb_set_status(callback: CallbackQuery):
    _, _, order_id_str, status = callback.data.split(":")
    order_id = int(order_id_str)
    await update_order_status(order_id, status)

    status_labels = {
        "new": "🆕 Новый", "paid": "💰 Оплачен",
        "processing": "⚙️ В обработке", "done": "✅ Выполнен",
        "cancelled": "❌ Отменён"
    }
    await callback.answer(
        f"Статус изменён: {status_labels.get(status, status)}",
        show_alert=True
    )
    # Обновляем детали заказа
    await cb_admin_order_detail(callback)


# ── Callback: товары ──────────────────────────────────────────

@router.callback_query(F.data == "admin:products")
async def cb_admin_products(callback: CallbackQuery):
    count = await get_products_count()
    last_sync = get_last_sync()
    await callback.message.edit_text(
        f"📦 <b>Товары</b>\n\n"
        f"Всего в БД: <b>{count}</b>\n"
        f"Последняя синхронизация: <b>{last_sync}</b>",
        parse_mode="HTML",
        reply_markup=admin_main_kb()
    )
    await callback.answer()


# ── Callback: синхронизация ───────────────────────────────────

@router.callback_query(F.data == "admin:sync")
async def cb_admin_sync(callback: CallbackQuery):
    await callback.answer("🔄 Синхронизация запущена...", show_alert=False)
    await callback.message.edit_text(
        "⏳ Синхронизирую товары с МойСклад...",
        reply_markup=None
    )

    updated, errors = await sync_products()

    await callback.message.edit_text(
        f"✅ <b>Синхронизация завершена!</b>\n\n"
        f"Обновлено товаров: <b>{updated}</b>\n"
        f"Ошибок: <b>{errors}</b>",
        parse_mode="HTML",
        reply_markup=admin_main_kb()
    )


# ── Callback: статистика ──────────────────────────────────────

@router.callback_query(F.data == "admin:stats")
async def cb_admin_stats(callback: CallbackQuery):
    stats = await get_stats()
    await callback.message.edit_text(
        f"📊 <b>Статистика LUCHE</b>\n\n"
        f"👥 Пользователей: <b>{stats['users']}</b>\n"
        f"📋 Всего заказов: <b>{stats['total_orders']}</b>\n"
        f"💰 Оплачено заказов: <b>{stats['paid_orders']}</b>\n"
        f"💵 Выручка: <b>{stats['revenue']:.0f} ₽</b>\n"
        f"📦 Товаров в наличии: <b>{stats['products']}</b>",
        parse_mode="HTML",
        reply_markup=admin_main_kb()
    )
    await callback.answer()


# ── Написать клиенту ──────────────────────────────────────────

@router.callback_query(F.data.startswith("admin:write:"))
async def cb_write_client(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[-1])
    order = await get_order(order_id)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    await state.update_data(client_id=order["user_id"], order_id=order_id)
    await callback.message.answer(
        f"✉️ Напишите сообщение клиенту (заказ #{order_id}):",
        reply_markup=cancel_state_kb()
    )
    await state.set_state(WriteClientState.waiting_message)
    await callback.answer()


@router.message(WriteClientState.waiting_message)
async def send_message_to_client(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("Отменено.", reply_markup=None)
        return

    data = await state.get_data()
    client_id = data["client_id"]
    order_id = data["order_id"]

    try:
        await message.bot.send_message(
            client_id,
            f"📩 <b>Сообщение от магазина LUCHE</b>\n"
            f"(по заказу #{order_id}):\n\n{message.text}",
            parse_mode="HTML"
        )
        await message.answer("✅ Сообщение отправлено клиенту.")
    except Exception as e:
        await message.answer(f"❌ Не удалось отправить: {e}")

    await state.clear()
