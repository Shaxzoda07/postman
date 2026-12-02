import secrets
import string

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.order import Order

_ALPHABET = string.digits


def generate_tracking_number(db: Session) -> str:
    """PZ + 6 ta raqam (masalan PZ482913). Bazada yagona ekanligi tekshiriladi."""
    for _ in range(50):
        candidate = "PZ" + "".join(secrets.choice(_ALPHABET) for _ in range(6))
        if not db.scalar(select(Order.id).where(Order.tracking_number == candidate)):
            return candidate
    raise RuntimeError("Tracking raqam yaratib bo'lmadi")
