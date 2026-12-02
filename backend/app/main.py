import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text

from app.bot.runner import start_bot, stop_bot
from app.config import settings
from app.database import SessionLocal, engine
from app.models import Role, User
from app.routers import auth, courier_ops, couriers, orders, statistics, telegram
from app.utils.security import hash_password

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

BASE_DIR = Path(__file__).resolve().parent.parent


def run_migrations():
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    command.upgrade(cfg, "head")


def ensure_initial_admin():
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        log.warning("ADMIN_EMAIL/ADMIN_PASSWORD berilmagan: boshlang'ich admin yaratilmadi")
        return
    with SessionLocal() as db:
        email = settings.ADMIN_EMAIL.lower()
        if db.scalar(select(User.id).where(User.email == email)):
            return
        db.add(User(full_name="Administrator", email=email, password_hash=hash_password(settings.ADMIN_PASSWORD), role=Role.admin))
        db.commit()
        log.info("Boshlang'ich admin yaratildi: %s", email)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.RUN_MIGRATIONS_ON_STARTUP:
        await asyncio.to_thread(run_migrations)  # so'rovlar qabul qilinishidan oldin
    await asyncio.to_thread(ensure_initial_admin)
    await start_bot()
    yield
    await stop_bot()
    engine.dispose()


app = FastAPI(title="Parcel Tracking API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth.router, orders.router, couriers.router, courier_ops.router, statistics.router, telegram.router):
    app.include_router(r)


@app.get("/health", tags=["system"])
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}
    except Exception:  # noqa: BLE001
        return JSONResponse({"status": "error", "database": "unavailable"}, status_code=503)


@app.exception_handler(RequestValidationError)
async def validation_handler(_req: Request, exc: RequestValidationError):
    fields = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"] if p not in ("body", "query", "path"))
        fields.append(f"{loc}: {err['msg']}" if loc else err["msg"])
    return JSONResponse({"detail": "Kiritilgan ma'lumotlar noto'g'ri: " + "; ".join(fields)}, status_code=422)


@app.exception_handler(Exception)
async def unhandled(_req: Request, exc: Exception):
    log.exception("Kutilmagan xatolik", exc_info=exc)
    return JSONResponse({"detail": "Serverda xatolik yuz berdi"}, status_code=500)
