"""
handlers/orders.py — Создание заказов, уведомления администратору.
handlers/payments.py — Обработка платежей через Telegram Payments API.
"""

from aiogram import Router, F
from aiogram.types import (
    Message, CallbackQuery,
    LabeledPrice, PreCheckoutQuery
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import logging
import json
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from database.models import (
    create_order, update_order_status, get_order,
    get_cart, cart_clear, update_user_contacts
)
from utils.keyboards import checkout_kb, payment_kb, main_menu_kb
from bot.config import config

router = Router()
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
#  FSM: ввод контактных данных
# ─────────────────────────────────────────────────────────────

class OrderStates(StatesGroup):
    waiting_name = State()
    waiting_phone = State()


# ─────────────────────────────────────────────────────────────
#  Обработка данных из Web App
# ─────────────────────────────────────────────────────────────

@router.message(F.web_app_data)
async def handle_webapp_order(message: Message, state: FSMContext):
    """
    Получает данные из Telegram Web App.
    Ожидает JSON: {action: "checkout", items: [...], total: ...}
    """
    try:
        data = json.loads(message.web_app_data.data)
    except Exception:
        await message.answer("❌ Ошибка обработки данных корзины.")
        return

    action = data.get("action")

    if action == "checkout":
        items = data.get("items", [])
        total = data.get("total", 0)

        if not items:
            await message.answer("❌ Корзина пуста.")
            return

        # Сохраняем данные заказа в FSM
        await state.update_data(items=items, total=total)

        await message.answer(
            "📝 <b>Оформление заказа</b>\n\n"
            "Введите ваше <b>ФИО</b>:",
            parse_mode="HTML",
            reply_markup=None
        )
        await state.set_state(OrderStates.waiting_name)


@router.message(OrderStates.waiting_name)
async def process_name(message: Message, state: FSMContext):
    full_name = message.text.strip()
    if len(full_name) < 3:
        await message.answer("Пожалуйста, введите корректное ФИО.")
        return

    await state.update_data(full_name=full_name)
    await message.answer(
        f"✅ Имя: <b>{full_name}</b>\n\n"
        "Введите ваш <b>номер телефона</b>:",
        parse_mode="HTML"
    )
    await state.set_state(OrderStates.waiting_phone)


@router.message(OrderStates.waiting_phone)
async def process_phone(message: Message, state: FSMContext):
    phone = message.text.strip()
    data = await state.get_data()
    full_name = data["full_name"]
    items = data["items"]
    total = data["total"]

    # Сохраняем контакты пользователя
    await update_user_contacts(message.from_user.id, full_name, phone)

    # Преобразуем items для БД
    db_items = []
    for item in items:
        db_items.append({
            "product_id": item.get("id", ""),
            "name": item.get("name", ""),
            "quantity": item.get("quantity", 1),
            "price": item.get("price", 0),
            "total": item.get("quantity", 1) * item.get("price", 0)
        })

    # Создаём заказ в БД
    order_id = await create_order(
        user_id=message.from_user.id,
        full_name=full_name,
        phone=phone,
        items=db_items,
        total=total
    )

    await state.clear()

    # ── Показываем подтверждение с кнопками оплаты ────────────
    items_text = "\n".join([
        f"  • {i['name']} × {i['quantity']} — {i['total']:.0f} ₽"
        for i in db_items
    ])

    await message.answer(
        f"🛒 <b>Заказ #{order_id} оформлен!</b>\n\n"
        f"👤 {full_name}\n📞 {phone}\n\n"
        f"<b>Товары:</b>\n{items_text}\n\n"
        f"💰 <b>Итого: {total:.0f} ₽</b>",
        parse_mode="HTML",
        reply_markup=checkout_kb(order_id, int(total))
    )

    # ── Уведомление администратору ─────────────────────────────
    await notify_admin_new_order(
        message.bot, order_id, full_name, phone,
        message.from_user.id, message.from_user.username,
        db_items, total
    )


async def notify_admin_new_order(bot, order_id: int, full_name: str,
                                  phone: str, user_id: int, username: str,
                                  items: list, total: float):
    """Отправляет уведомление о новом заказе администратору."""
    items_text = "\n".join([
        f"  • {i['name']} × {i['quantity']} = {i['total']:.0f} ₽"
        for i in items
    ])
    uname = f"@{username}" if username else f"ID: {user_id}"

    text = (
        f"🔔 <b>Новый заказ #{order_id}</b>\n\n"
        f"👤 <b>ФИО:</b> {full_name}\n"
        f"📞 <b>Телефон:</b> {phone}\n"
        f"🆔 <b>Telegram:</b> {uname} ({user_id})\n\n"
        f"<b>Товары:</b>\n{items_text}\n\n"
        f"💰 <b>Сумма: {total:.0f} ₽</b>\n"
        f"📊 <b>Статус:</b> 🆕 Новый"
    )
    try:
        await bot.send_message(config.ADMIN_ID, text, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления админу: {e}")


# ─────────────────────────────────────────────────────────────
#  Telegram Payments
# ─────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("pay:"))
async def initiate_payment(callback: CallbackQuery):
    """Отправляет инвойс для оплаты."""
    _, order_id_str, amount_str = callback.data.split(":")
    order_id = int(order_id_str)
    amount = int(amount_str)

    if amount <= 0:
        await callback.answer("❌ Сумма заказа некорректна.", show_alert=True)
        return

    # Получаем детали заказа
    order = await get_order(order_id)
    if not order:
        await callback.answer("❌ Заказ не найден.", show_alert=True)
        return

    # Формируем список товаров для инвойса
    prices = [
        LabeledPrice(
            label=item["product_name"],
            amount=int(item["price"] * item["quantity"] * 100)  # в копейках
        )
        for item in order["items"]
    ]

    await callback.message.answer_invoice(
        title=f"Заказ LUCHE #{order_id}",
        description=f"Оплата заказа от {order['full_name']}",
        payload=f"order_{order_id}",
        provider_token=config.PAYMENT_PROVIDER_TOKEN,
        currency="RUB",
        prices=prices,
        reply_markup=payment_kb(),
        start_parameter=f"order_{order_id}"
    )
    await callback.answer()


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    """Подтверждение перед списанием (обязательный шаг Telegram Payments)."""
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def successful_payment(message: Message):
    """Обработка успешной оплаты."""
    payment = message.successful_payment
    payload = payment.invoice_payload  # "order_123"
    charge_id = payment.telegram_payment_charge_id

    try:
        order_id = int(payload.replace("order_", ""))
        await update_order_status(order_id, "paid", charge_id)

        await message.answer(
            f"✅ <b>Оплата прошла успешно!</b>\n\n"
            f"Заказ #{order_id} оплачен.\n"
            f"Мы свяжемся с вами в ближайшее время.",
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )

        # Уведомление админу об оплате
        await message.bot.send_message(
            config.ADMIN_ID,
            f"💰 <b>Заказ #{order_id} ОПЛАЧЕН!</b>\n"
            f"Charge ID: <code>{charge_id}</code>",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Ошибка обработки платежа: {e}")


@router.callback_query(F.data.startswith("cancel_order:"))
async def cancel_order(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    await update_order_status(order_id, "cancelled")
    await callback.message.edit_text(
        f"❌ Заказ #{order_id} отменён.",
        reply_markup=None
    )
    await callback.answer("Заказ отменён")
