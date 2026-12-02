from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///./parcel.db"
    BOT_TOKEN: str = ""
    ADMIN_GROUP_ID: str = ""
    COURIER_GROUP_ID: str = ""
    SECRET_KEY: str = "dev-secret-change-me"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    WEBHOOK_SECRET: str = ""
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""
    BOT_MODE: str = "polling"  # webhook | polling | off
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12
    RUN_MIGRATIONS_ON_STARTUP: bool = True

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_db_url(cls, v: str) -> str:
        # Render "postgres://..." yoki "postgresql://..." beradi, SQLAlchemy uchun driver kerak
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg2://" + v[len("postgresql://"):]
        return v

    @property
    def cors_origins(self) -> list[str]:
        origins = {self.FRONTEND_URL.rstrip("/"), "http://localhost:5173", "http://127.0.0.1:5173"}
        return [o for o in origins if o]

    @property
    def bot_enabled(self) -> bool:
        return bool(self.BOT_TOKEN) and self.BOT_MODE != "off"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
