"""Telegram xabarlari. Xato bo'lsa API ishlashda davom etadi (faqat log yoziladi)."""
import html
import logging

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.bot.instance import get_bot
from app.config import settings
from app.models import CourierAssignment, Order, User
from app.models.enums import status_label

log = logging.getLogger("notifications")


def e(value) -> str:
    return html.escape(str(value if value is not None else "—"))


async def _send(chat_id, text: str, reply_markup=None) -> bool:
    bot = get_bot()
    if not bot or not chat_id:
        return False
    try:
        await bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML", reply_markup=reply_markup)
        return True
    except Exception as exc:  # noqa: BLE001
        log.warning("Telegram xabar yuborilmadi (chat=%s): %s", chat_id, exc)
        return False


async def notify_admin_group(text: str, reply_markup=None) -> bool:
    return await _send(settings.ADMIN_GROUP_ID, text, reply_markup)


async def notify_courier_group(text: str, reply_markup=None) -> bool:
    return await _send(settings.COURIER_GROUP_ID, text, reply_markup)


async def notify_customer(order: Order, text: str) -> bool:
    return await _send(order.customer_telegram_id, text)


async def notify_new_order(order: Order):
    await notify_admin_group(
        "📦 <b>Yangi buyurtma</b>\n\n"
        f"🔖 Tracking: <code>{e(order.tracking_number)}</code>\n"
        f"👤 Mijoz: {e(order.customer_name)}\n"
        f"📞 Telefon: {e(order.customer_phone)}\n"
        f"📍 Manzil: {e(order.delivery_address)}\n"
        f"🕒 Sana: {order.created_at.strftime('%d.%m.%Y %H:%M')}"
    )


async def notify_assignment(order: Order, assignment: CourierAssignment, courier: User):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Qabul qilish", callback_data=f"acc:{assignment.id}"),
                InlineKeyboardButton(text="❌ Rad etish", callback_data=f"rej:{assignment.id}"),
            ]
        ]
    )
    await notify_courier_group(
        "🚚 <b>Yangi topshiriq</b>\n\n"
        f"🔖 Tracking: <code>{e(order.tracking_number)}</code>\n"
        f"🧑‍✈️ Kuryer: {e(courier.full_name)}\n"
        f"📍 Manzil: {e(order.delivery_address)}\n"
        f"👤 Mijoz: {e(order.customer_name)}, {e(order.customer_phone)}\n"
        f"📝 Izoh: {e(order.description)}\n"
        f"🕒 Biriktirilgan: {assignment.assigned_at.strftime('%d.%m.%Y %H:%M')}",
        kb,
    )
    await notify_admin_group(
        f"🔗 <code>{e(order.tracking_number)}</code> buyurtma kuryer <b>{e(courier.full_name)}</b> ga biriktirildi."
    )


async def notify_status_to_customer(order: Order):
    await notify_customer(
        order,
        f"📦 Buyurtmangiz <code>{e(order.tracking_number)}</code>\n"
        f"Yangi holat: <b>{e(status_label(order.status))}</b>",
    )


async def notify_accepted(order: Order, courier: User):
    await notify_admin_group(
        f"✅ Kuryer <b>{e(courier.full_name)}</b> <code>{e(order.tracking_number)}</code> buyurtmani qabul qildi."
    )
    await notify_status_to_customer(order)


async def notify_rejected(order: Order, courier: User, reason: str):
    await notify_admin_group(
        f"❌ Kuryer <b>{e(courier.full_name)}</b> <code>{e(order.tracking_number)}</code> topshiriqni rad etdi.\n"
        f"Sabab: {e(reason)}\nBuyurtma qayta biriktirishni kutmoqda."
    )


async def notify_status_change(order: Order, courier: User | None = None):
    if order.status.value == "delivered":
        await notify_admin_group(f"🎉 <code>{e(order.tracking_number)}</code> yetkazib berildi.")
    await notify_status_to_customer(order)
