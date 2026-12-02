"""Buyurtma biznes-logikasi. Telegram xabarlari commit'dan KEYIN yuboriladi (services/notifications)."""
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import AssignmentStatus, CourierAssignment, CustomerChat, Order, OrderStatus, Role, User
from app.models.enums import FINAL_STATUSES, status_label
from app.models.order import OrderHistory
from app.utils.tracking import generate_tracking_number

# Kuryer o'zi o'zgartira oladigan holatlar
COURIER_ALLOWED = {
    OrderStatus.accepted: {OrderStatus.in_transit, OrderStatus.delivered},
    OrderStatus.in_transit: {OrderStatus.delivered},
}


def now() -> datetime:
    return datetime.now(timezone.utc)


def add_history(db: Session, order: Order, status: OrderStatus, by: str, description: str | None = None):
    db.add(
        OrderHistory(order_id=order.id, status=status, description=description or status_label(status), changed_by=by)
    )


def load_order(db: Session, order_id: int) -> Order:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.history), selectinload(Order.assignments), selectinload(Order.courier))
    )
    if not order:
        raise HTTPException(404, "Buyurtma topilmadi")
    return order


def create_order(db: Session, data: dict, creator: User) -> Order:
    phone = data["customer_phone"]
    chat = db.scalar(select(CustomerChat).where(CustomerChat.phone == phone))
    order = Order(
        tracking_number=generate_tracking_number(db),
        status=OrderStatus.new,
        customer_telegram_id=chat.telegram_id if chat else None,
        **data,
    )
    db.add(order)
    db.flush()
    add_history(db, order, OrderStatus.new, creator.full_name)
    db.commit()
    return load_order(db, order.id)


def set_status(db: Session, order: Order, new_status: OrderStatus, actor: User, description: str | None = None) -> Order:
    if order.status in FINAL_STATUSES:
        raise HTTPException(400, "Yakunlangan buyurtma holatini o'zgartirib bo'lmaydi")
    if new_status == order.status:
        raise HTTPException(400, "Buyurtma allaqachon shu holatda")

    if actor.role == Role.courier:
        if order.courier_id != actor.id:
            raise HTTPException(403, "Bu buyurtma sizga biriktirilmagan")
        if new_status not in COURIER_ALLOWED.get(order.status, set()):
            raise HTTPException(400, "Bu holatga o'tish mumkin emas")
    else:
        if new_status == OrderStatus.assigned:
            raise HTTPException(400, "Kuryerga biriktirish uchun 'assign' amalidan foydalaning")
        if new_status in (OrderStatus.accepted, OrderStatus.in_transit, OrderStatus.delivered) and not order.courier_id:
            raise HTTPException(400, "Avval kuryer biriktiring")

    order.status = new_status
    add_history(db, order, new_status, actor.full_name, description)

    active = _active_assignment(order)
    if active:
        if new_status == OrderStatus.delivered:
            active.assignment_status = AssignmentStatus.completed
            active.completed_at = now()
        elif new_status == OrderStatus.cancelled:
            active.assignment_status = AssignmentStatus.cancelled
    db.commit()
    return load_order(db, order.id)


def _active_assignment(order: Order) -> CourierAssignment | None:
    for a in reversed(order.assignments):
        if a.assignment_status in (AssignmentStatus.pending, AssignmentStatus.accepted):
            return a
    return None


def assign_courier(db: Session, order: Order, courier: User, actor: User) -> tuple[Order, CourierAssignment]:
    if order.status in FINAL_STATUSES:
        raise HTTPException(400, "Yakunlangan buyurtmaga kuryer biriktirib bo'lmaydi")
    if order.status in (OrderStatus.in_transit,):
        raise HTTPException(400, "Buyurtma yo'lda, kuryerni almashtirib bo'lmaydi")
    if courier.role != Role.courier or not courier.is_active:
        raise HTTPException(400, "Faol kuryer tanlang")

    prev = _active_assignment(order)
    if prev:
        prev.assignment_status = AssignmentStatus.cancelled

    assignment = CourierAssignment(order_id=order.id, courier_id=courier.id, assignment_status=AssignmentStatus.pending)
    db.add(assignment)
    order.courier_id = courier.id
    order.status = OrderStatus.assigned
    db.flush()
    add_history(db, order, OrderStatus.assigned, actor.full_name, f"Kuryer biriktirildi: {courier.full_name}")
    db.commit()
    return load_order(db, order.id), assignment


def accept_assignment(db: Session, assignment_id: int, courier: User) -> tuple[Order, CourierAssignment]:
    a = db.get(CourierAssignment, assignment_id)
    if not a or a.courier_id != courier.id:
        raise HTTPException(404, "Topshiriq topilmadi")
    if a.assignment_status != AssignmentStatus.pending:
        raise HTTPException(400, "Bu topshiriq allaqachon ko'rib chiqilgan")
    order = load_order(db, a.order_id)
    if order.status != OrderStatus.assigned or order.courier_id != courier.id:
        raise HTTPException(400, "Topshiriq endi amal qilmaydi")
    a.assignment_status = AssignmentStatus.accepted
    a.accepted_at = now()
    order.status = OrderStatus.accepted
    add_history(db, order, OrderStatus.accepted, courier.full_name)
    db.commit()
    return load_order(db, order.id), a


def reject_assignment(db: Session, assignment_id: int, courier: User, reason: str) -> tuple[Order, CourierAssignment]:
    a = db.get(CourierAssignment, assignment_id)
    if not a or a.courier_id != courier.id:
        raise HTTPException(404, "Topshiriq topilmadi")
    if a.assignment_status != AssignmentStatus.pending:
        raise HTTPException(400, "Bu topshiriq allaqachon ko'rib chiqilgan")
    order = load_order(db, a.order_id)
    a.assignment_status = AssignmentStatus.rejected
    a.reject_reason = reason
    order.courier_id = None
    order.status = OrderStatus.preparing
    add_history(db, order, OrderStatus.preparing, courier.full_name, f"Kuryer rad etdi: {reason}")
    db.commit()
    return load_order(db, order.id), a


def link_customer_phone(db: Session, phone: str, telegram_id: int) -> int:
    """Telegram'da tasdiqlangan kontakt bo'yicha shu telefondagi barcha buyurtmalarni bog'laydi."""
    chat = db.scalar(select(CustomerChat).where(CustomerChat.phone == phone))
    if chat:
        chat.telegram_id = telegram_id
    else:
        db.add(CustomerChat(phone=phone, telegram_id=telegram_id))
    orders = db.scalars(select(Order).where(Order.customer_phone == phone)).all()
    for o in orders:
        o.customer_telegram_id = telegram_id
    db.commit()
    return len(orders)
