from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Order, OrderStatus, Role, User
from app.utils.deps import require_admin

router = APIRouter(prefix="/api/statistics", tags=["statistics"])

IN_PROGRESS = (OrderStatus.preparing, OrderStatus.assigned, OrderStatus.accepted, OrderStatus.in_transit)
MONTHS = ["Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg", "Sen", "Okt", "Noy", "Dek"]


@router.get("")
def statistics(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    counts = {s: c for s, c in db.execute(select(Order.status, func.count()).group_by(Order.status)).all()}
    total = sum(counts.values())
    couriers_total = db.scalar(select(func.count()).select_from(User).where(User.role == Role.courier)) or 0

    # So'nggi 6 oy (DB'dan mustaqil hisoblash)
    today = datetime.now(timezone.utc)
    keys = []
    y, m = today.year, today.month
    for _ in range(6):
        keys.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    keys.reverse()
    since = datetime(keys[0][0], keys[0][1], 1, tzinfo=timezone.utc)
    created: dict = defaultdict(int)
    delivered: dict = defaultdict(int)
    for created_at, updated_at, st in db.execute(
        select(Order.created_at, Order.updated_at, Order.status).where(Order.created_at >= since)
    ).all():
        created[(created_at.year, created_at.month)] += 1
        if st == OrderStatus.delivered:
            delivered[(updated_at.year, updated_at.month)] += 1
    monthly = [
        {"month": f"{MONTHS[m - 1]} {y}", "created": created[(y, m)], "delivered": delivered[(y, m)]} for y, m in keys
    ]

    performance = []
    for c in db.scalars(select(User).where(User.role == Role.courier)).all():
        rows = dict(db.execute(select(Order.status, func.count()).where(Order.courier_id == c.id).group_by(Order.status)).all())
        performance.append(
            {
                "courier_id": c.id,
                "courier": c.full_name,
                "delivered": rows.get(OrderStatus.delivered, 0),
                "active": sum(rows.get(s, 0) for s in (OrderStatus.assigned, OrderStatus.accepted, OrderStatus.in_transit)),
                "total": sum(rows.values()),
            }
        )
    performance.sort(key=lambda x: -x["delivered"])

    return {
        "total_orders": total,
        "new_orders": counts.get(OrderStatus.new, 0),
        "in_progress": sum(counts.get(s, 0) for s in IN_PROGRESS),
        "delivered": counts.get(OrderStatus.delivered, 0),
        "cancelled": counts.get(OrderStatus.cancelled, 0),
        "pending": counts.get(OrderStatus.new, 0) + counts.get(OrderStatus.preparing, 0),
        "total_couriers": couriers_total,
        "by_status": {s.value: counts.get(s, 0) for s in OrderStatus},
        "monthly": monthly,
        "courier_performance": performance,
    }
