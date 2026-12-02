from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import settings

_bot: Bot | None = None
_dp: Dispatcher | None = None


def get_bot() -> Bot | None:
    global _bot
    if _bot is None and settings.BOT_TOKEN and settings.BOT_MODE != "off":
        _bot = Bot(token=settings.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    return _bot


def get_dispatcher() -> Dispatcher:
    global _dp
    if _dp is None:
        from app.bot.handlers import router

        _dp = Dispatcher(storage=MemoryStorage())
        _dp.include_router(router)
    return _dp


async def close_bot():
    global _bot
    if _bot:
        await _bot.session.close()
        _bot = None
