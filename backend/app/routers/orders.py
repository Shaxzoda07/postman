from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import AssignmentStatus, Order, OrderStatus, Role, User
from app.models.enums import status_label
from app.schemas import (
    AssignIn,
    OrderCreate,
    OrderDetailOut,
    OrderOut,
    OrderUpdate,
    PublicTrackOut,
    StatusUpdate,
)
from app.services import notifications as notif
from app.services import orders as svc
from app.utils.deps import get_current_user, require_admin
from app.utils.phone import normalize_phone

router = APIRouter(prefix="/api/orders", tags=["orders"])


def to_out(order: Order, detail: bool = False):
    cls = OrderDetailOut if detail else OrderOut
    out = cls.model_validate(order)
    out.telegram_linked = bool(order.customer_telegram_id)
    if detail:
        pending = [a for a in order.assignments if a.assignment_status == AssignmentStatus.pending]
        out.pending_assignment_id = pending[-1].id if pending else None
    return out


@router.get("/track/{tracking_number}", response_model=PublicTrackOut)
def track(tracking_number: str, db: Session = Depends(get_db)):
    """Ochiq endpoint: faqat tracking raqami bilan, shaxsiy ma'lumotlarsiz."""
    order = db.scalar(
        select(Order)
        .where(Order.tracking_number == tracking_number.strip().upper())
        .options(selectinload(Order.history), selectinload(Order.courier))
    )
    if not order:
        raise HTTPException(404, "Bunday tracking raqam topilmadi")
    show_courier = order.courier and order.status in (
        OrderStatus.accepted,
        OrderStatus.in_transit,
        OrderStatus.delivered,
    )
    return PublicTrackOut(
        tracking_number=order.tracking_number,
        status=order.status,
        status_label=status_label(order.status),
        created_at=order.created_at,
        estimated_delivery=order.estimated_delivery,
        courier_name=order.courier.full_name if show_courier else None,
        courier_phone=order.courier.phone if show_courier else None,
        history=order.history,
    )


@router.post("", response_model=OrderDetailOut, status_code=201)
def create_order(
    data: OrderCreate, bg: BackgroundTasks, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    order = svc.create_order(db, data.model_dump(), admin)
    bg.add_task(notif.notify_new_order, order)
    return to_out(order, True)


@router.get("", response_model=list[OrderOut])
def list_orders(
    status: OrderStatus | None = None,
    q: str | None = Query(default=None, max_length=60),
    courier_id: int | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    stmt = select(Order).options(selectinload(Order.courier)).order_by(Order.id.desc())
    if status:
        stmt = stmt.where(Order.status == status)
    if courier_id:
        stmt = stmt.where(Order.courier_id == courier_id)
    if q:
        term = q.strip()
        like = f"%{term}%"
        stmt = stmt.where(
            or_(Order.tracking_number.ilike(like), Order.customer_name.ilike(like), Order.customer_phone.like(f"%{normalize_phone(term) or term}%"))
        )
    return [to_out(o) for o in db.scalars(stmt.offset(skip).limit(limit)).all()]


@router.get("/{order_id}", response_model=OrderDetailOut)
def get_order(order_id: int, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    return to_out(svc.load_order(db, order_id), True)


@router.patch("/{order_id}", response_model=OrderDetailOut)
def update_order(
    order_id: int, data: OrderUpdate, db: Session = Depends(get_db), _admin: User = Depends(require_admin)
):
    order = svc.load_order(db, order_id)
    values = data.model_dump(exclude_unset=True)
    for key, val in values.items():
        if key in ("customer_name", "customer_phone", "delivery_address") and val is None:
            continue
        setattr(order, key, val)
    if values.get("customer_phone"):
        # telefon o'zgarsa, eski Telegram bog'lanishi bekor bo'ladi (boshqa odamga xabar ketmasligi uchun)
        from app.models import CustomerChat

        chat = db.scalar(select(CustomerChat).where(CustomerChat.phone == order.customer_phone))
        order.customer_telegram_id = chat.telegram_id if chat else None
    db.commit()
    return to_out(svc.load_order(db, order_id), True)


@router.patch("/{order_id}/status", response_model=OrderDetailOut)
def update_status(
    order_id: int,
    data: StatusUpdate,
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = svc.load_order(db, order_id)
    updated = svc.set_status(db, order, data.status, user, data.description)
    bg.add_task(notif.notify_status_change, updated, user if user.role == Role.courier else None)
    return to_out(updated, True)


@router.post("/{order_id}/assign", response_model=OrderDetailOut)
def assign(
    order_id: int,
    data: AssignIn,
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    order = svc.load_order(db, order_id)
    courier = db.get(User, data.courier_id)
    if not courier:
        raise HTTPException(404, "Kuryer topilmadi")
    updated, assignment = svc.assign_courier(db, order, courier, admin)
    bg.add_task(notif.notify_assignment, updated, assignment, courier)
    bg.add_task(notif.notify_status_to_customer, updated)
    return to_out(updated, True)
