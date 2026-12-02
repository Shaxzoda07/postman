from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import AssignmentStatus, OrderStatus, Role
from app.utils.phone import normalize_phone


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Auth / Users ----------
class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Role = Role.courier
    telegram_id: int | None = None
    phone: str | None = Field(default=None, max_length=32)


class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(ORM):
    id: int
    full_name: str
    email: str
    role: Role
    telegram_id: int | None = None
    phone: str | None = None
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CourierCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    telegram_id: int | None = None
    phone: str | None = Field(default=None, max_length=32)


class CourierUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    telegram_id: int | None = None
    phone: str | None = Field(default=None, max_length=32)
    is_active: bool | None = None


class CourierOut(UserOut):
    total_orders: int = 0
    delivered_orders: int = 0
    active_orders: int = 0


# ---------- Orders ----------
class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=7, max_length=32)
    delivery_address: str = Field(min_length=5, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    estimated_delivery: datetime | None = None

    @field_validator("customer_phone")
    @classmethod
    def phone_ok(cls, v: str) -> str:
        n = normalize_phone(v)
        if len(n) < 10:
            raise ValueError("Telefon raqami noto'g'ri")
        return n


class OrderUpdate(BaseModel):
    customer_name: str | None = Field(default=None, min_length=2, max_length=120)
    customer_phone: str | None = Field(default=None, min_length=7, max_length=32)
    delivery_address: str | None = Field(default=None, min_length=5, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    estimated_delivery: datetime | None = None

    @field_validator("customer_phone")
    @classmethod
    def phone_ok(cls, v: str | None) -> str | None:
        if v is None:
            return v
        n = normalize_phone(v)
        if len(n) < 10:
            raise ValueError("Telefon raqami noto'g'ri")
        return n


class StatusUpdate(BaseModel):
    status: OrderStatus
    description: str | None = Field(default=None, max_length=500)


class AssignIn(BaseModel):
    courier_id: int


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class HistoryOut(ORM):
    id: int
    status: OrderStatus
    description: str | None = None
    changed_by: str | None = None
    created_at: datetime


class AssignmentOut(ORM):
    id: int
    order_id: int
    courier_id: int
    assignment_status: AssignmentStatus
    reject_reason: str | None = None
    assigned_at: datetime
    accepted_at: datetime | None = None
    completed_at: datetime | None = None


class CourierBrief(ORM):
    id: int
    full_name: str
    phone: str | None = None


class OrderOut(ORM):
    id: int
    tracking_number: str
    customer_name: str
    customer_phone: str
    delivery_address: str
    description: str | None = None
    status: OrderStatus
    courier_id: int | None = None
    courier: CourierBrief | None = None
    created_at: datetime
    updated_at: datetime
    estimated_delivery: datetime | None = None
    telegram_linked: bool = False


class OrderDetailOut(OrderOut):
    history: list[HistoryOut] = []
    assignments: list[AssignmentOut] = []
    pending_assignment_id: int | None = None


class PublicTrackOut(BaseModel):
    """Mijozga ko'rinadigan ochiq ma'lumot (telefon va manzil to'liq ko'rsatilmaydi)."""

    tracking_number: str
    status: OrderStatus
    status_label: str
    created_at: datetime
    estimated_delivery: datetime | None = None
    courier_name: str | None = None
    courier_phone: str | None = None
    history: list[HistoryOut]
