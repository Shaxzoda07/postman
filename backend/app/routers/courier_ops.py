from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Order, OrderStatus, User
from app.routers.orders import to_out
from app.schemas import OrderDetailOut, OrderOut, RejectIn
from app.services import notifications as notif
from app.services import orders as svc
from app.utils.deps import require_courier
from fastapi import HTTPException

router = APIRouter(prefix="/api/courier", tags=["courier"])


@router.get("/orders", response_model=list[OrderDetailOut])
def my_orders(db: Session = Depends(get_db), courier: User = Depends(require_courier)):
    """Faqat shu kuryerga biriktirilgan buyurtmalar (hozirgi va tarixiy)."""
    from app.models import CourierAssignment

    ids = set(db.scalars(select(Order.id).where(Order.courier_id == courier.id)).all())
    ids |= set(db.scalars(select(CourierAssignment.order_id).where(CourierAssignment.courier_id == courier.id)).all())
    if not ids:
        return []
    orders = db.scalars(
        select(Order)
        .where(Order.id.in_(ids))
        .options(selectinload(Order.history), selectinload(Order.assignments), selectinload(Order.courier))
        .order_by(Order.id.desc())
    ).all()
    result = []
    for o in orders:
        out = to_out(o, True)
        # boshqa kuryerlarning topshiriqlari ko'rinmasin
        out.assignments = [a for a in out.assignments if a.courier_id == courier.id]
        pend = [a for a in o.assignments if a.courier_id == courier.id and a.assignment_status.value == "pending"]
        out.pending_assignment_id = pend[-1].id if pend and o.courier_id == courier.id else None
        result.append(out)
    return result


@router.get("/orders/{order_id}", response_model=OrderDetailOut)
def my_order(order_id: int, db: Session = Depends(get_db), courier: User = Depends(require_courier)):
    for o in my_orders(db, courier):
        if o.id == order_id:
            return o
    raise HTTPException(404, "Buyurtma topilmadi")


@router.post("/assignments/{assignment_id}/accept", response_model=OrderDetailOut)
def accept(assignment_id: int, bg: BackgroundTasks, db: Session = Depends(get_db), courier: User = Depends(require_courier)):
    order, _a = svc.accept_assignment(db, assignment_id, courier)
    bg.add_task(notif.notify_accepted, order, courier)
    return to_out(order, True)


@router.post("/assignments/{assignment_id}/reject", response_model=OrderDetailOut)
def reject(
    assignment_id: int, data: RejectIn, bg: BackgroundTasks, db: Session = Depends(get_db), courier: User = Depends(require_courier)
):
    order, _a = svc.reject_assignment(db, assignment_id, courier, data.reason.strip())
    bg.add_task(notif.notify_rejected, order, courier, data.reason.strip())
    return to_out(order, True)


@router.post("/orders/{order_id}/deliver", response_model=OrderDetailOut)
def deliver(order_id: int, bg: BackgroundTasks, db: Session = Depends(get_db), courier: User = Depends(require_courier)):
    order = svc.load_order(db, order_id)
    if order.courier_id != courier.id:
        raise HTTPException(403, "Bu buyurtma sizga biriktirilmagan")
    updated = svc.set_status(db, order, OrderStatus.delivered, courier)
    bg.add_task(notif.notify_status_change, updated, courier)
    return to_out(updated, True)
