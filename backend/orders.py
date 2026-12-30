"""Orders and their payment records."""
import os
import secrets
from datetime import datetime, timezone

from sqlalchemy import Connection, insert, select, update
from sqlalchemy.exc import IntegrityError

from . import store
from .database import is_online, order_items, orders, payments


class OrderError(Exception):
    """A problem to show to the customer."""


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)  # stored as UTC


def can_order(db: Connection) -> bool:
    """Online, orders need a real database. Vercel's temporary files would lose them."""
    return not (is_online() and db.dialect.name == "sqlite")


def test_payments_on() -> bool:
    """Test payments work on your computer. Online they stay off unless TEST_PAYMENTS=on."""
    return not is_online() or os.getenv("TEST_PAYMENTS") == "on"


def payment_methods() -> list[dict]:
    test = [{"id": m, "test": True} for m in ("upi", "card", "netbanking")] if test_payments_on() else []
    return [{"id": "cod", "test": False}, *test]


def _add_payment(db: Connection, order_id: int, method: str, amount: int, status: str) -> None:
    db.execute(insert(payments).values(
        order_id=order_id, method=method, provider="cash" if method == "cod" else "test",
        reference="PAY-" + secrets.token_hex(6).upper(), amount=amount, currency="INR",
        status=status, created_at=_now(), updated_at=_now()))


def create(db: Connection, new) -> dict:
    if not can_order(db):
        raise OrderError("Online ordering is not open yet.")
    if new.method not in [m["id"] for m in payment_methods()]:
        raise OrderError("This payment method is not available.")
    existing = db.scalar(select(orders.c.token).where(orders.c.request_id == new.request_id))
    if existing:
        return find(db, existing)

    quantities: dict[int, int] = {}
    for item in new.items:
        quantities[item.id] = quantities.get(item.id, 0) + item.quantity
    cart = store.price_cart(db, quantities)
    if len(cart["lines"]) != len(quantities):
        raise OrderError("A product in your cart is no longer sold. Remove it and try again.")
    if cart["total"] != new.expected_total:
        raise OrderError("Prices have changed since you opened the cart. Check the new total and try again.")

    token = secrets.token_urlsafe(24)
    cash = new.method == "cod"
    try:
        order_id = db.execute(insert(orders).values(
            token=token, request_id=new.request_id, customer_name=new.customer_name, phone=new.phone,
            address=new.address, pin_code=new.pin_code, status="confirmed" if cash else "awaiting_payment",
            regular_total=cart["regular"], total=cart["total"], created_at=_now())).inserted_primary_key[0]
        db.execute(insert(order_items), [
            {"order_id": order_id, "product_id": l["id"], "name": l["name"], "quantity": l["quantity"],
             "total": l["total"]} for l in cart["lines"]])
        _add_payment(db, order_id, new.method, cart["total"], "due_on_delivery" if cash else "pending")
        db.commit()  # order, items and payment are saved together or not at all
    except IntegrityError:
        db.rollback()  # the same request arrived twice at the same moment
        token = db.scalar(select(orders.c.token).where(orders.c.request_id == new.request_id))
        if not token:
            raise
    return find(db, token)


def find(db: Connection, token: str) -> dict | None:
    order = db.execute(select(orders).where(orders.c.token == token)).mappings().first()
    if not order:
        return None
    items = db.execute(select(order_items.c.name, order_items.c.quantity, order_items.c.total)
                       .where(order_items.c.order_id == order["id"]).order_by(order_items.c.id)).mappings()
    paid = db.execute(select(payments.c.method, payments.c.reference, payments.c.amount, payments.c.status)
                      .where(payments.c.order_id == order["id"]).order_by(payments.c.id)).mappings()
    return {"number": order["id"], "token": token, "status": order["status"], "total": order["total"],
            "items": [dict(i) for i in items], "payments": [dict(p) for p in paid]}


def pay_test(db: Connection, token: str, method: str, success: bool) -> dict:
    if not test_payments_on():
        raise OrderError("Test payments are turned off.")
    # Lock the order so two payments cannot both succeed.
    order = db.execute(select(orders).where(orders.c.token == token).with_for_update()).mappings().one()
    if order["status"] != "awaiting_payment":
        raise OrderError("This order does not need a payment.")
    status = "paid" if success else "failed"
    pending = db.execute(update(payments).where(
        payments.c.order_id == order["id"], payments.c.status == "pending", payments.c.method == method)
        .values(status=status, updated_at=_now()))
    if not pending.rowcount:  # a new attempt after a failed one
        _add_payment(db, order["id"], method, order["total"], status)
    if success:
        db.execute(update(orders).where(orders.c.id == order["id"]).values(status="confirmed"))
    db.commit()
    return find(db, token)
