import hmac
import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from app.bot.runner import WEBHOOK_PATH, feed_update
from app.config import settings
from app.models import User
from app.services import notifications as notif
from app.utils.deps import require_admin

log = logging.getLogger("telegram")
router = APIRouter(tags=["telegram"])


@router.post(WEBHOOK_PATH, include_in_schema=False)
async def webhook(request: Request):
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not settings.WEBHOOK_SECRET or not hmac.compare_digest(secret, settings.WEBHOOK_SECRET):
        raise HTTPException(403, "Forbidden")
    try:
        await feed_update(await request.json())
    except Exception:  # noqa: BLE001
        log.exception("Webhook update'ni qayta ishlashda xatolik")
    return {"ok": True}


@router.get("/api/settings/info", tags=["settings"])
def info(_admin: User = Depends(require_admin)):
    """Sozlamalar holati (maxfiy qiymatlarsiz)."""
    return {
        "bot_enabled": settings.bot_enabled,
        "bot_mode": settings.BOT_MODE,
        "admin_group_configured": bool(settings.ADMIN_GROUP_ID),
        "courier_group_configured": bool(settings.COURIER_GROUP_ID),
        "webhook_secret_configured": bool(settings.WEBHOOK_SECRET),
        "frontend_url": settings.FRONTEND_URL,
        "backend_url": settings.BACKEND_URL,
    }


@router.post("/api/settings/test-notification", tags=["settings"])
async def test_notification(_admin: User = Depends(require_admin)):
    admin_ok = await notif.notify_admin_group("🔔 Test xabar: admin guruhi ulangan.")
    courier_ok = await notif.notify_courier_group("🔔 Test xabar: kuryer guruhi ulangan.")
    return {"admin_group": admin_ok, "courier_group": courier_ok}
