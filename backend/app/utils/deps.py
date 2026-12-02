from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Role, User
from app.utils.security import decode_access_token

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Tizimga kiring", headers={"WWW-Authenticate": "Bearer"})
    if not creds:
        raise unauthorized
    payload = decode_access_token(creds.credentials)
    if not payload:
        raise unauthorized
    try:
        user = db.get(User, int(payload.get("sub")))
    except (TypeError, ValueError):
        raise unauthorized
    if not user or not user.is_active:
        raise unauthorized
    return user


def require_roles(*roles: Role):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Sizda bu amal uchun ruxsat yo'q")
        return user

    return checker


require_admin = require_roles(Role.admin)
require_courier = require_roles(Role.courier)
require_staff = require_roles(Role.admin, Role.courier)
