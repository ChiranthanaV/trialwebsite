"""Web server: the store's API plus the pages in frontend/."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from . import database, orders, store
from .database import get_db

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    database.start()
    yield


app = FastAPI(title="Store API", lifespan=lifespan)


@app.get("/api/health")
def health(db=Depends(get_db)):
    """Used by the host to check that the store and its database are working."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": db.dialect.name}


@app.get("/api/categories")
def categories(db=Depends(get_db)):
    """Main headings, each with its sub-categories."""
    return store.category_tree(db)


@app.get("/api/offers")
def offers(db=Depends(get_db)):
    """Offers running right now, in the order they are applied."""
    return store.active_offers(db)


@app.get("/api/products")
def products(
    category: str | None = None,
    q: str = Query("", max_length=100),
    trending: bool | None = None,
    sort: Literal["catalog", "saving", "price_low", "price_high"] = "catalog",
    db=Depends(get_db),
):
    """Products with offers applied. A main heading includes all its sub-categories."""
    if category and not store.category_exists(db, category):
        raise HTTPException(404, "Category not found")
    return store.find_products(db, category, q, trending, sort)


@app.get("/api/products/{product_id}")
def product(product_id: int, db=Depends(get_db)):
    found = store.find_products(db, ids=[product_id])
    if not found:
        raise HTTPException(404, "Product not found")
    return found[0]


class CartItem(BaseModel):
    id: int
    quantity: int = Field(ge=1, le=99)


class Cart(BaseModel):
    items: list[CartItem] = Field(max_length=200)


@app.post("/api/cart/price")
def cart_price(cart: Cart, db=Depends(get_db)):
    """Price a cart. The browser sends only product ids and quantities, never prices."""
    quantities: dict[int, int] = {}
    for item in cart.items:
        quantities[item.id] = quantities.get(item.id, 0) + item.quantity
    return {**store.price_cart(db, quantities), "can_order": orders.can_order(db)}


class NewOrder(Cart):
    model_config = ConfigDict(str_strip_whitespace=True)
    items: list[CartItem] = Field(min_length=1, max_length=200)
    request_id: str = Field(min_length=16, max_length=64)
    expected_total: int
    customer_name: str = Field(min_length=2, max_length=100)
    phone: str = Field(pattern=r"^(\+91[ -]?)?[6-9][0-9]{9}$")
    address: str = Field(min_length=8, max_length=300)
    pin_code: str = Field(pattern=r"^[1-9][0-9]{5}$")
    method: Literal["cod", "upi", "card", "netbanking"]


class PretendPayment(BaseModel):
    method: Literal["upi", "card", "netbanking"]
    success: bool


@app.get("/api/payment-methods")
def payment_methods():
    return orders.payment_methods()


@app.post("/api/orders", status_code=201)
def create_order(order: NewOrder, db=Depends(get_db)):
    """Save an order with its first payment record."""
    try:
        return orders.create(db, order)
    except orders.OrderError as error:
        raise HTTPException(409, str(error))


@app.get("/api/orders/{token}")
def get_order(token: str, db=Depends(get_db)):
    found = orders.find(db, token)
    if not found:
        raise HTTPException(404, "Order not found")
    return found


@app.post("/api/orders/{token}/test-payment")
def test_payment(token: str, payment: PretendPayment, db=Depends(get_db)):
    """Pretend to pay. Replace this with a payment provider before selling anything."""
    if not orders.find(db, token):
        raise HTTPException(404, "Order not found")
    try:
        return orders.pay_test(db, token, payment.method, payment.success)
    except orders.OrderError as error:
        raise HTTPException(409, str(error))


@app.get("/api/location")
def location(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)):
    return {"name": store.name_location(lat, lon)}


@app.get("/api/cities")
def cities():
    return sorted(store.CITIES)


@app.get("/category/{category_id}", include_in_schema=False)
def category_page(category_id: str, db=Depends(get_db)):
    status = 200 if store.category_exists(db, category_id) else 404
    return FileResponse(FRONTEND / "index.html", status_code=status)


app.mount("/", StaticFiles(directory=FRONTEND, html=True))
