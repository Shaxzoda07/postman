"""Bot rejimlari: webhook (Render) yoki polling (lokal). Ikkalasi bir vaqtda ishlamaydi."""
import asyncio
import logging

from aiogram.types import Update

from app.bot.instance import close_bot, get_bot, get_dispatcher
from app.config import settings

log = logging.getLogger("bot.runner")
_polling_task: asyncio.Task | None = None

WEBHOOK_PATH = "/api/telegram/webhook"


async def start_bot():
    global _polling_task
    bot = get_bot()
    if not bot:
        log.info("Bot o'chiq (BOT_TOKEN yo'q yoki BOT_MODE=off)")
        return
    dp = get_dispatcher()
    try:
        if settings.BOT_MODE == "webhook":
            url = settings.BACKEND_URL.rstrip("/") + WEBHOOK_PATH
            await bot.set_webhook(
                url=url,
                secret_token=settings.WEBHOOK_SECRET or None,
                allowed_updates=dp.resolve_used_update_types(),
                drop_pending_updates=False,
            )
            log.info("Webhook o'rnatildi: %s", url)
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            _polling_task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
            log.info("Polling ishga tushdi")
    except Exception as exc:  # noqa: BLE001
        log.error("Botni ishga tushirib bo'lmadi: %s", exc)


async def stop_bot():
    global _polling_task
    if _polling_task:
        _polling_task.cancel()
        try:
            await _polling_task
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            pass
        _polling_task = None
    await close_bot()


async def feed_update(data: dict):
    bot = get_bot()
    if not bot:
        return
    update = Update.model_validate(data, context={"bot": bot})
    await get_dispatcher().feed_update(bot, update)
