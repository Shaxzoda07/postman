import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update(
    DATABASE_URL=f"sqlite:///{_tmp}/test.db",
    BOT_MODE="off",
    BOT_TOKEN="",
    RUN_MIGRATIONS_ON_STARTUP="false",
    SECRET_KEY="test-secret-key-test-secret-key-123456",
    WEBHOOK_SECRET="hook-secret",
    ADMIN_EMAIL="",
    ADMIN_PASSWORD="",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, User  # noqa: E402
from app.utils.security import hash_password  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add(User(full_name="Admin", email="admin@test.uz", password_hash=hash_password("adminpass1"), role=Role.admin))
        db.add(User(full_name="Kuryer Bir", email="c1@test.uz", password_hash=hash_password("courier123"), role=Role.courier, telegram_id=111))
        db.add(User(full_name="Kuryer Ikki", email="c2@test.uz", password_hash=hash_password("courier123"), role=Role.courier, telegram_id=222))
        db.commit()
    yield


@pytest.fixture
def client():
    return TestClient(app)


def login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def admin_h(client):
    return login(client, "admin@test.uz", "adminpass1")


@pytest.fixture
def c1_h(client):
    return login(client, "c1@test.uz", "courier123")


@pytest.fixture
def c2_h(client):
    return login(client, "c2@test.uz", "courier123")


@pytest.fixture
def make_order(client, admin_h):
    def _make(**over):
        body = {"customer_name": "Ali Valiyev", "customer_phone": "+998 90 123 45 67", "delivery_address": "Toshkent, Chilonzor 5"}
        body.update(over)
        r = client.post("/api/orders", json=body, headers=admin_h)
        assert r.status_code == 201, r.text
        return r.json()

    return _make
