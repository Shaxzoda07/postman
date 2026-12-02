from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Role, User
from app.schemas import LoginIn, PasswordChangeIn, RegisterIn, TokenOut, UserOut
from app.utils.deps import get_current_user, require_admin
from app.utils.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

_DUMMY_HASH = hash_password("dummy-password-for-timing")


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    ok = verify_password(data.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok or not user.is_active:
        raise HTTPException(401, "Email yoki parol noto'g'ri")
    return TokenOut(access_token=create_access_token(user.id, user.role.value), user=UserOut.model_validate(user))


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    """Ochiq ro'yxatdan o'tish yo'q: faqat admin yangi foydalanuvchi (admin yoki kuryer) qo'sha oladi."""
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "Bu email allaqachon ro'yxatdan o'tgan")
    if data.telegram_id and db.scalar(select(User.id).where(User.telegram_id == data.telegram_id)):
        raise HTTPException(409, "Bu Telegram ID boshqa foydalanuvchiga biriktirilgan")
    user = User(
        full_name=data.full_name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role=data.role,
        telegram_id=data.telegram_id,
        phone=data.phone,
    )
    db.add(user)
    db.commit()
    return user


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/password")
def change_password(data: PasswordChangeIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not verify_password(data.old_password, user.password_hash):
        raise HTTPException(400, "Eski parol noto'g'ri")
    user.password_hash = hash_password(data.new_password)
    db.add(user)
    db.commit()
    return {"ok": True}
