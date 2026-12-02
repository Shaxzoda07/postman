"""Telegram bot: mijoz buyurtmani kuzatadi; kuryerlar guruhda tugmalar bilan topshiriqni qabul/rad etadi."""
import asyncio
import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, KeyboardButton, Message, ReplyKeyboardMarkup

from app.config import settings
from app.database import SessionLocal
from app.models import Order, Role, User
from app.models.enums import status_label
from app.services import notifications as notif
from app.services import orders as svc
from app.utils.phone import normalize_phone
from sqlalchemy import select
from sqlalchemy.orm import selectinload

log = logging.getLogger("bot")
router = Router()

BTN_TRACK = "📦 Buyurtmani kuzatish"
BTN_PHONE = "📱 Telefon raqamimni ulash"
BTN_HELP = "ℹ️ Yordam"


class TrackState(StatesGroup):
    waiting_number = State()


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_TRACK)],
            [KeyboardButton(text=BTN_PHONE, request_contact=True)],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
    )


HELP_TEXT = (
    "ℹ️ <b>Qanday foydalaniladi?</b>\n\n"
    "1️⃣ «📦 Buyurtmani kuzatish» tugmasini bosing yoki <code>/track PZ123456</code> yozing.\n"
    "2️⃣ Buyurtma holati va tarixini ko'rasiz.\n"
    "3️⃣ «📱 Telefon raqamimni ulash» tugmasi orqali raqamingizni tasdiqlang — "
    "shundan so'ng buyurtma holati o'zgarganda avtomatik xabar olasiz."
)


async def _db(fn, *args):
    """Sinxron SQLAlchemy chaqiruvlarini event loop'ni to'smasdan bajaradi."""

    def run():
        with SessionLocal() as db:
            return fn(db, *args)

    return await asyncio.to_thread(run)


def _find_order_text(db, number: str) -> str | None:
    order = db.scalar(
        select(Order).where(Order.tracking_number == number.strip().upper()).options(selectinload(Order.history), selectinload(Order.courier))
    )
    if not order:
        return None
    lines = [
        f"📦 <b>{notif.e(order.tracking_number)}</b>",
        f"Holat: <b>{notif.e(status_label(order.status))}</b>",
        f"Yaratilgan: {order.created_at.strftime('%d.%m.%Y %H:%M')}",
    ]
    if order.estimated_delivery:
        lines.append(f"Taxminiy yetkazish: {order.estimated_delivery.strftime('%d.%m.%Y')}")
    if order.courier:
        lines.append(f"Kuryer: {notif.e(order.courier.full_name)}")
    lines.append("\n<b>Tarix:</b>")
    for h in order.history:
        lines.append(f"• {h.created_at.strftime('%d.%m %H:%M')} — {notif.e(status_label(h.status))}")
    return "\n".join(lines)


# ---------------- Mijoz (faqat shaxsiy chat) ----------------
@router.message(CommandStart(), F.chat.type == "private")
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 <b>Parcel</b> botiga xush kelibsiz!\n\n"
        "Buyurtmangizni tracking raqam bilan kuzating va holat o'zgarishidan xabardor bo'ling.",
        reply_markup=main_menu(),
    )


@router.message(Command("help"), F.chat.type == "private")
@router.message(F.text == BTN_HELP, F.chat.type == "private")
async def cmd_help(message: Message):
    await message.answer(HELP_TEXT, reply_markup=main_menu())


async def _ask_number(message: Message, state: FSMContext):
    await state.set_state(TrackState.waiting_number)
    await message.answer("Tracking raqamni yuboring (masalan: <code>PZ123456</code>):")


@router.message(Command("track"), F.chat.type == "private")
async def cmd_track(message: Message, state: FSMContext):
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) == 2:
        await state.clear()
        return await _reply_track(message, parts[1])
    await _ask_number(message, state)


@router.message(F.text == BTN_TRACK, F.chat.type == "private")
async def btn_track(message: Message, state: FSMContext):
    await _ask_number(message, state)


async def _reply_track(message: Message, number: str):
    text = await _db(_find_order_text, number)
    if text is None:
        await message.answer("❌ Bunday tracking raqam topilmadi. Raqamni tekshirib, qayta yuboring.")
    else:
        await message.answer(text, reply_markup=main_menu())


@router.message(TrackState.waiting_number, F.text, F.chat.type == "private")
async def got_number(message: Message, state: FSMContext):
    await state.clear()
    await _reply_track(message, message.text or "")


@router.message(F.contact, F.chat.type == "private")
async def got_contact(message: Message):
    contact = message.contact
    # Xavfsizlik: faqat o'z kontaktini ulash mumkin (boshqa odamnikini emas)
    if not contact or contact.user_id != message.from_user.id:
        return await message.answer("❌ Iltimos, faqat o'zingizning raqamingizni ulashing.")
    phone = normalize_phone(contact.phone_number)
    count = await _db(svc.link_customer_phone, phone, message.from_user.id)
    await message.answer(
        f"✅ Raqamingiz ulandi. Ushbu raqamga bog'liq buyurtmalar: <b>{count}</b> ta.\n"
        "Endi holat o'zgarganda avtomatik xabar olasiz.",
        reply_markup=main_menu(),
    )


# ---------------- Kuryer guruhi: qabul / rad ----------------
def _courier_for(db, telegram_id: int) -> User | None:
    return db.scalar(
        select(User).where(User.telegram_id == telegram_id, User.role == Role.courier, User.is_active.is_(True))
    )


def _handle_courier_action(db, action: str, assignment_id: int, tg_id: int):
    courier = _courier_for(db, tg_id)
    if not courier:
        return None, "Siz tizimda kuryer sifatida ro'yxatdan o'tmagansiz (Telegram ID biriktirilmagan).", None
    from fastapi import HTTPException

    try:
        if action == "acc":
            order, a = svc.accept_assignment(db, assignment_id, courier)
            return courier, None, ("accepted", order)
        order, a = svc.reject_assignment(db, assignment_id, courier, "Telegram orqali rad etildi")
        return courier, None, ("rejected", order)
    except HTTPException as exc:
        return courier, str(exc.detail), None


@router.callback_query(F.data.regexp(r"^(acc|rej):\d+$"))
async def courier_callback(cb: CallbackQuery):
    # Faqat sozlangan kuryer guruhidan kelgan bosishlar qabul qilinadi
    if not cb.message or str(cb.message.chat.id) != str(settings.COURIER_GROUP_ID):
        return await cb.answer("Ruxsat yo'q", show_alert=True)
    action, raw_id = cb.data.split(":")
    courier, error, result = await _db(_handle_courier_action, action, int(raw_id), cb.from_user.id)
    if error or not result:
        return await cb.answer(error or "Xatolik", show_alert=True)
    kind, order = result
    if kind == "accepted":
        await cb.message.edit_reply_markup(reply_markup=None)
        await cb.message.reply(f"✅ {notif.e(courier.full_name)} buyurtmani qabul qildi.")
        await notif.notify_accepted(order, courier)
    else:
        await cb.message.edit_reply_markup(reply_markup=None)
        await cb.message.reply(f"❌ {notif.e(courier.full_name)} topshiriqni rad etdi.")
        await notif.notify_rejected(order, courier, "Telegram orqali rad etildi")
    await cb.answer("Bajarildi")
