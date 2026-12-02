from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Order, OrderStatus, Role, User
from app.schemas import CourierCreate, CourierOut, CourierUpdate
from app.utils.deps import require_admin
from app.utils.security import hash_password

router = APIRouter(prefix="/api/couriers", tags=["couriers"])

ACTIVE = (OrderStatus.assigned, OrderStatus.accepted, OrderStatus.in_transit)


def _with_stats(db: Session, users: list[User]) -> list[CourierOut]:
    rows = db.execute(select(Order.courier_id, Order.status, func.count()).where(Order.courier_id.is_not(None)).group_by(Order.courier_id, Order.status)).all()
    stats: dict[int, dict] = {}
    for cid, st, cnt in rows:
        s = stats.setdefault(cid, {"total": 0, "delivered": 0, "active": 0})
        s["total"] += cnt
        if st == OrderStatus.delivered:
            s["delivered"] += cnt
        if st in ACTIVE:
            s["active"] += cnt
    out = []
    for u in users:
        s = stats.get(u.id, {})
        item = CourierOut.model_validate(u)
        item.total_orders, item.delivered_orders, item.active_orders = s.get("total", 0), s.get("delivered", 0), s.get("active", 0)
        out.append(item)
    return out


@router.get("", response_model=list[CourierOut])
def list_couriers(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    users = db.scalars(select(User).where(User.role == Role.courier).order_by(User.id.desc())).all()
    return _with_stats(db, list(users))


@router.post("", response_model=CourierOut, status_code=201)
def create_courier(data: CourierCreate, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "Bu email allaqachon mavjud")
    if data.telegram_id and db.scalar(select(User.id).where(User.telegram_id == data.telegram_id)):
        raise HTTPException(409, "Bu Telegram ID boshqa foydalanuvchiga biriktirilgan")
    user = User(
        full_name=data.full_name.strip(), email=email, password_hash=hash_password(data.password),
        role=Role.courier, telegram_id=data.telegram_id, phone=data.phone,
    )
    db.add(user)
    db.commit()
    return _with_stats(db, [user])[0]


@router.patch("/{courier_id}", response_model=CourierOut)
def update_courier(courier_id: int, data: CourierUpdate, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    user = db.get(User, courier_id)
    if not user or user.role != Role.courier:
        raise HTTPException(404, "Kuryer topilmadi")
    values = data.model_dump(exclude_unset=True)
    if "email" in values and values["email"]:
        email = values["email"].lower()
        if db.scalar(select(User.id).where(User.email == email, User.id != user.id)):
            raise HTTPException(409, "Bu email allaqachon mavjud")
        user.email = email
    if "telegram_id" in values:
        tg = values["telegram_id"]
        if tg and db.scalar(select(User.id).where(User.telegram_id == tg, User.id != user.id)):
            raise HTTPException(409, "Bu Telegram ID boshqa foydalanuvchiga biriktirilgan")
        user.telegram_id = tg
    if values.get("full_name"):
        user.full_name = values["full_name"].strip()
    if "phone" in values:
        user.phone = values["phone"]
    if values.get("password"):
        user.password_hash = hash_password(values["password"])
    if values.get("is_active") is not None:
        user.is_active = values["is_active"]
    db.commit()
    return _with_stats(db, [user])[0]
