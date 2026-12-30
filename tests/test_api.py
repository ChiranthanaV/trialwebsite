"""Runs on SQLite. Set TEST_DATABASE_URL to a MySQL database whose name contains "test" to run on MySQL."""
import os
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.engine import make_url

from backend import database, store
from backend.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        assert "test" in make_url(url).database, "These tests erase the database they use"
        database.metadata.drop_all(database.build_engine(url))
    else:
        url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    monkeypatch.setattr(database, "database_url", lambda: url)
    monkeypatch.setattr(store, "now", lambda: datetime(2026, 12, 30, tzinfo=timezone.utc))
    with TestClient(app) as c:
        yield c


def test_industrial_headings_and_sub_categories(client):
    tree = {c["name"]: [s["name"] for s in c["children"]]
            for c in client.get("/api/categories").json() if c["group"] == "industrial"}
    assert tree == {
        "Industrial tools & equipment": ["Drilling machines", "Grinding machines", "Welding machines", "CNC machines"],
        "Measuring instruments": ["Vernier calipers", "Micrometers", "Temperature sensors"],
        "Motors & power transmission": ["Electric motors", "Gearboxes", "Chain drives", "V-belts"],
        "Hydraulic & pneumatic systems": ["Hydraulic pumps", "Hydraulic cylinders", "Air compressors", "Pneumatic valves"],
    }


def test_every_category_has_a_page_and_products(client):
    for main in client.get("/api/categories").json():
        for cat in [main, *main["children"]]:
            assert client.get(f"/category/{cat['id']}").status_code == 200
            assert client.get("/api/products", params={"category": cat["id"]}).json(), cat["id"]


def test_every_product_has_both_offers(client):
    for p in client.get("/api/products").json():
        assert [o["id"] for o in p["offers"]] == ["christmas", "newyear"]
        assert p["final_price"] == p["price"] - sum(o["saving"] for o in p["offers"])


def test_offers_stop_at_their_end_time(client, monkeypatch):
    monkeypatch.setattr(store, "now", lambda: datetime(2027, 1, 5, 18, 30, tzinfo=timezone.utc))  # 6 Jan, 00:00 IST
    p = client.get("/api/products/1").json()
    assert p["offers"] == [] and p["final_price"] == p["price"] == 4999
    assert client.get("/api/offers").json() == []


@pytest.mark.parametrize("query,expected", [("drills", {101, 102}), ("CNC", {107, 108}), ("measuring digital", {202, 204}), ("%", set())])
def test_search(client, query, expected):
    assert {p["id"] for p in client.get("/api/products", params={"q": query}).json()} == expected


def test_sort(client):
    prices = [p["final_price"] for p in client.get("/api/products?sort=price_low").json()]
    assert prices == sorted(prices)


def test_cart(client):
    body = client.post("/api/cart/price", json={"items": [{"id": 1, "quantity": 2}, {"id": 9999, "quantity": 1}]}).json()
    assert (body["count"], body["regular"], body["total"]) == (2, 9998, 5398)
    assert [s["amount"] for s in body["savings"]] == [4000, 600]
    assert client.post("/api/cart/price", json={"items": []}).json()["total"] == 0
    assert client.post("/api/cart/price", json={"items": [{"id": 1, "quantity": -1}]}).status_code == 422


def test_location(client):
    name = lambda lat, lon: client.get("/api/location", params={"lat": lat, "lon": lon}).json()["name"]
    assert name(12.9, 77.6) == "Bengaluru"
    assert name(51.5, -0.12) == "51.50, -0.12"
    assert client.get("/api/location?lat=200&lon=0").status_code == 422


def test_missing_things(client):
    assert client.get("/api/products/9999").status_code == 404
    assert client.get("/api/products?category=nope").status_code == 404
    assert client.get("/category/nope").status_code == 404
    assert client.get("/backend/main.py").status_code == 404


ORDER = {"request_id": "a" * 20, "items": [{"id": 1, "quantity": 2}], "expected_total": 5398, "customer_name": "Asha",
         "phone": "9876543210", "address": "12 Market Road, Bengaluru", "pin_code": "560001", "method": "cod"}


def rows(table):
    with database.engine.connect() as db:
        return [dict(r) for r in db.execute(select(table)).mappings()]


def test_cash_order_is_saved(client):
    body = client.post("/api/orders", json=ORDER).json()
    assert (body["status"], body["total"]) == ("confirmed", 5398)
    assert body["payments"][0]["status"] == "due_on_delivery"
    [payment] = rows(database.payments)
    assert (payment["method"], payment["amount"], payment["currency"]) == ("cod", 5398, "INR")
    assert rows(database.order_items)[0]["quantity"] == 2
    assert client.get(f"/api/orders/{body['token']}").json() == body


def test_same_request_makes_one_order(client):
    first, second = (client.post("/api/orders", json=ORDER).json() for _ in range(2))
    assert first == second and len(rows(database.orders)) == len(rows(database.payments)) == 1


def test_failed_then_successful_payment(client):
    order = client.post("/api/orders", json={**ORDER, "method": "upi"}).json()
    assert order["status"] == "awaiting_payment"
    pay = lambda **body: client.post(f"/api/orders/{order['token']}/test-payment", json=body)
    assert pay(method="upi", success=False).json()["status"] == "awaiting_payment"
    assert pay(method="card", success=True).json()["status"] == "confirmed"
    assert [(p["method"], p["status"]) for p in rows(database.payments)] == [("upi", "failed"), ("card", "paid")]
    assert pay(method="card", success=True).status_code == 409


def test_orders_reject_bad_input(client):
    for bad in ({"phone": "123"}, {"pin_code": "0"}, {"items": []}, {"method": "gold"}, {"customer_name": "  "}):
        assert client.post("/api/orders", json={**ORDER, **bad}).status_code == 422, bad
    for bad in ({"expected_total": 1}, {"items": [{"id": 9999, "quantity": 1}]}):
        assert client.post("/api/orders", json={**ORDER, **bad}).status_code == 409, bad
    assert client.get("/api/orders/unknown").status_code == 404
    assert rows(database.orders) == []


def test_test_payments_are_off_online(client, monkeypatch):
    monkeypatch.setattr("backend.orders.can_order", lambda db: True)
    order = client.post("/api/orders", json={**ORDER, "method": "upi"}).json()
    monkeypatch.setenv("APP_ENV", "production")
    assert [m["id"] for m in client.get("/api/payment-methods").json()] == ["cod"]
    assert client.post("/api/orders", json={**ORDER, "request_id": "b" * 20, "method": "card"}).status_code == 409
    assert client.post(f"/api/orders/{order['token']}/test-payment", json={"method": "upi", "success": True}).status_code == 409


def test_updating_the_catalog_keeps_orders(client):
    client.post("/api/orders", json=ORDER)
    with database.engine.begin() as db:
        database.load_catalog(db)
    assert len(rows(database.orders)) == len(rows(database.order_items)) == 1


def test_health(client):
    expected = "mysql" if os.getenv("TEST_DATABASE_URL") else "sqlite"
    assert client.get("/api/health").json() == {"status": "ok", "database": expected}


def test_changes_in_the_database_survive_a_restart(client):
    with database.engine.begin() as db:
        db.execute(update(database.products).where(database.products.c.id == 1).values(price=6000))
    with TestClient(app) as restarted:
        assert restarted.get("/api/products/1").json()["price"] == 6000
    with database.engine.begin() as db:
        database.load_catalog(db)
    assert client.get("/api/products/1").json()["price"] == 4999


def test_special_characters_are_stored_correctly(client):
    assert client.get("/api/products/107").json()["details"] == "300 × 400 mm bed"


def test_online_store_refuses_to_run_without_a_database(monkeypatch):
    monkeypatch.setattr(database, "load_dotenv", lambda _: None)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError):
        database.database_url()


def test_tidb_settings_from_vercel(monkeypatch):
    monkeypatch.setattr(database, "load_dotenv", lambda _: None)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    for key, value in {"HOST": "x.tidbcloud.com", "PORT": "4000", "USER": "abc.root", "PASSWORD": "p@ss/1", "DATABASE": "shop"}.items():
        monkeypatch.setenv(f"TIDB_{key}", value)
    url = make_url(database.database_url())
    assert (url.host, url.port, url.username, url.password, url.database) == ("x.tidbcloud.com", 4000, "abc.root", "p@ss/1", "shop")


@pytest.mark.parametrize("url,encrypted", [
    ("mysql://a:b@gateway.tidbcloud.com:4000/shop", True),
    ("mysql://a:b@db.example.com/shop?sslaccept=strict", True),
    ("mysql://a:b@db.example.com/shop?ssl-mode=REQUIRED", True),
    ("mysql://a:b@127.0.0.1:3306/shop", False),
])
def test_encryption(url, encrypted, monkeypatch):
    seen = {}
    monkeypatch.setattr(database, "create_engine", lambda parsed, **options: seen.update(url=parsed, **options))
    database.build_engine(url)
    assert ("ssl" in seen["connect_args"]) == encrypted
    assert not seen["url"].query


def test_vercel_installs_the_same_packages():
    lines = (database.ROOT / "requirements.txt").read_text().split()
    project = (database.ROOT / "pyproject.toml").read_text()
    assert lines and all(f'"{line}"' in project for line in lines)


def test_vercel_without_a_database_shows_products_but_takes_no_orders(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "load_dotenv", lambda _: None)
    monkeypatch.setattr(database.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(store, "now", lambda: datetime(2026, 12, 30, tzinfo=timezone.utc))
    for key in ("DATABASE_URL", "TIDB_HOST"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("VERCEL", "1")
    with TestClient(app) as c:
        assert len(c.get("/api/products").json()) == 46
        assert c.post("/api/cart/price", json={"items": [{"id": 1, "quantity": 1}]}).json()["can_order"] is False
        refused = c.post("/api/orders", json=ORDER)
        assert (refused.status_code, refused.json()["detail"]) == (409, "Online ordering is not open yet.")
