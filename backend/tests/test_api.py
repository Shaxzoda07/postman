from tests.conftest import login


def courier_id(client, admin_h, email_idx=0):
    return client.get("/api/couriers", headers=admin_h).json()[email_idx]["id"]


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", json={"email": "admin@test.uz", "password": "xato-parol"})
    assert r.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_public_register_is_closed(client, c1_h):
    body = {"full_name": "Yangi Admin", "email": "x@test.uz", "password": "password123", "role": "admin"}
    assert client.post("/api/auth/register", json=body).status_code == 401
    assert client.post("/api/auth/register", json=body, headers=c1_h).status_code == 403


def test_admin_can_register(client, admin_h):
    body = {"full_name": "Yangi Kuryer", "email": "n@test.uz", "password": "password123", "role": "courier"}
    r = client.post("/api/auth/register", json=body, headers=admin_h)
    assert r.status_code == 201
    assert "password_hash" not in r.json()


def test_create_order_and_public_tracking(client, make_order):
    o = make_order()
    assert o["tracking_number"].startswith("PZ")
    assert o["customer_phone"] == "+998901234567"
    r = client.get(f"/api/orders/track/{o['tracking_number'].lower()}")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "new" and data["status_label"] == "Buyurtma qabul qilindi"
    assert "customer_phone" not in data and "delivery_address" not in data
    assert len(data["history"]) == 1
    assert client.get("/api/orders/track/PZ000000").status_code == 404


def test_tracking_numbers_unique(make_order):
    nums = {make_order()["tracking_number"] for _ in range(15)}
    assert len(nums) == 15


def test_orders_admin_only(client, c1_h, make_order):
    make_order()
    assert client.get("/api/orders").status_code == 401
    assert client.get("/api/orders", headers=c1_h).status_code == 403


def test_search_and_filter(client, admin_h, make_order):
    a = make_order(customer_name="Sardor Karimov")
    make_order(customer_name="Dilnoza Aliyeva")
    r = client.get("/api/orders", params={"q": a["tracking_number"]}, headers=admin_h)
    assert [x["id"] for x in r.json()] == [a["id"]]
    r = client.get("/api/orders", params={"q": "dilnoza"}, headers=admin_h)
    assert len(r.json()) == 1
    assert len(client.get("/api/orders", params={"status": "new"}, headers=admin_h).json()) == 2
    assert client.get("/api/orders", params={"status": "delivered"}, headers=admin_h).json() == []


def test_full_workflow(client, admin_h, c1_h, make_order):
    o = make_order()
    cid = courier_id(client, admin_h, 1)  # c1 (ro'yxat teskari tartibda)
    r = client.post(f"/api/orders/{o['id']}/assign", json={"courier_id": cid}, headers=admin_h)
    assert r.status_code == 200 and r.json()["status"] == "assigned"
    aid = r.json()["pending_assignment_id"]
    assert aid

    mine = client.get("/api/courier/orders", headers=c1_h).json()
    assert len(mine) == 1 and mine[0]["pending_assignment_id"] == aid

    r = client.post(f"/api/courier/assignments/{aid}/accept", headers=c1_h)
    assert r.status_code == 200 and r.json()["status"] == "accepted"
    # ikki marta qabul qilib bo'lmaydi
    assert client.post(f"/api/courier/assignments/{aid}/accept", headers=c1_h).status_code == 400

    r = client.patch(f"/api/orders/{o['id']}/status", json={"status": "in_transit"}, headers=c1_h)
    assert r.status_code == 200 and r.json()["status"] == "in_transit"

    r = client.post(f"/api/courier/orders/{o['id']}/deliver", headers=c1_h)
    assert r.status_code == 200 and r.json()["status"] == "delivered"

    tr = client.get(f"/api/orders/track/{o['tracking_number']}").json()
    assert [h["status"] for h in tr["history"]] == ["new", "assigned", "accepted", "in_transit", "delivered"]
    assert tr["courier_name"] == "Kuryer Bir"

    st = client.get("/api/statistics", headers=admin_h).json()
    assert st["total_orders"] == 1 and st["delivered"] == 1 and st["total_couriers"] == 2
    # yakunlangan buyurtmani o'zgartirib bo'lmaydi
    assert client.patch(f"/api/orders/{o['id']}/status", json={"status": "cancelled"}, headers=admin_h).status_code == 400


def test_courier_isolation(client, admin_h, c1_h, c2_h, make_order):
    o = make_order()
    cid1 = courier_id(client, admin_h, 1)
    r = client.post(f"/api/orders/{o['id']}/assign", json={"courier_id": cid1}, headers=admin_h)
    aid = r.json()["pending_assignment_id"]
    assert client.get("/api/courier/orders", headers=c2_h).json() == []
    assert client.get(f"/api/courier/orders/{o['id']}", headers=c2_h).status_code == 404
    assert client.post(f"/api/courier/assignments/{aid}/accept", headers=c2_h).status_code == 404
    assert client.post(f"/api/courier/orders/{o['id']}/deliver", headers=c2_h).status_code == 403
    assert client.patch(f"/api/orders/{o['id']}/status", json={"status": "in_transit"}, headers=c2_h).status_code == 403


def test_reject_returns_order_to_admin(client, admin_h, c1_h, make_order):
    o = make_order()
    cid = courier_id(client, admin_h, 1)
    aid = client.post(f"/api/orders/{o['id']}/assign", json={"courier_id": cid}, headers=admin_h).json()["pending_assignment_id"]
    r = client.post(f"/api/courier/assignments/{aid}/reject", json={"reason": "Mashina buzilgan"}, headers=c1_h)
    assert r.status_code == 200
    assert r.json()["status"] == "preparing" and r.json()["courier_id"] is None
    assert client.get("/api/courier/orders", headers=c1_h).json()[0]["status"] == "preparing"


def test_cannot_skip_courier_steps(client, admin_h, make_order):
    o = make_order()
    r = client.patch(f"/api/orders/{o['id']}/status", json={"status": "delivered"}, headers=admin_h)
    assert r.status_code == 400  # kuryer yo'q
    r = client.patch(f"/api/orders/{o['id']}/status", json={"status": "cancelled"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["status"] == "cancelled"


def test_courier_management(client, admin_h):
    r = client.post("/api/couriers", json={"full_name": "Yangi Kuryer", "email": "k@test.uz", "password": "password123", "telegram_id": 333}, headers=admin_h)
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.post("/api/couriers", json={"full_name": "Dublikat", "email": "k@test.uz", "password": "password123"}, headers=admin_h).status_code == 409
    r = client.patch(f"/api/couriers/{cid}", json={"is_active": False}, headers=admin_h)
    assert r.json()["is_active"] is False
    # faolsiz kuryer tizimga kira olmaydi
    assert client.post("/api/auth/login", json={"email": "k@test.uz", "password": "password123"}).status_code == 401


def test_validation_error_is_uzbek(client, admin_h):
    r = client.post("/api/orders", json={"customer_name": "A", "customer_phone": "1", "delivery_address": "x"}, headers=admin_h)
    assert r.status_code == 422 and "noto'g'ri" in r.json()["detail"]


def test_webhook_requires_secret(client):
    assert client.post("/api/telegram/webhook", json={}).status_code == 403
    assert client.post("/api/telegram/webhook", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "xato"}).status_code == 403
    ok = client.post("/api/telegram/webhook", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "hook-secret"})
    assert ok.status_code == 200


def test_customer_phone_linking(client, make_order):
    from app.database import SessionLocal
    from app.services.orders import link_customer_phone

    o = make_order()
    with SessionLocal() as db:
        assert link_customer_phone(db, "+998901234567", 5555) == 1
    # keyingi buyurtma avtomatik bog'lanadi
    o2 = make_order()
    assert o2["telegram_linked"] is True


def test_change_password(client, admin_h):
    assert client.post("/api/auth/password", json={"old_password": "xato", "new_password": "yangiparol1"}, headers=admin_h).status_code == 400
    assert client.post("/api/auth/password", json={"old_password": "adminpass1", "new_password": "yangiparol1"}, headers=admin_h).status_code == 200
    login(client, "admin@test.uz", "yangiparol1")
