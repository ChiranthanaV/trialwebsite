"""Database connection and tables.

The connection comes from DATABASE_URL, set in .env on your computer or in the
host's settings online, for example mysql://user:password@host:3306/online_store.
TiDB Cloud's Vercel integration sets TIDB_HOST and similar names, which work too.
Without either, a local SQLite file is used. On Vercel that file is temporary, so the
store shows its products there but takes no orders until a database is connected.
"""
import os
import ssl
import tempfile
import time
from pathlib import Path

import certifi
from dotenv import load_dotenv
from sqlalchemy import (Boolean, CheckConstraint, Column, DateTime, Engine, ForeignKey, Integer, MetaData, String, Table,
                        create_engine, delete, event, func, insert, select)
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import DBAPIError

from . import catalog

ROOT = Path(__file__).resolve().parent.parent
MYSQL = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}
metadata = MetaData()

categories = Table(
    "categories", metadata,
    Column("id", String(64), primary_key=True),
    Column("parent_id", ForeignKey("categories.id")),
    Column("name", String(120), nullable=False),
    Column("grp", String(32), nullable=False),
    Column("tint", String(16), nullable=False),
    Column("art", String(64), nullable=False),
    Column("position", Integer, nullable=False), **MYSQL)
products = Table(
    "products", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(200), nullable=False),
    Column("details", String(200), nullable=False),
    Column("category_id", ForeignKey("categories.id"), nullable=False),
    Column("price", Integer, CheckConstraint("price > 0"), nullable=False),
    Column("art", String(64), nullable=False),
    Column("trending", Boolean, nullable=False), **MYSQL)
offers = Table(
    "offers", metadata,
    Column("id", String(64), primary_key=True),
    Column("name", String(120), nullable=False),
    Column("starts", String(32), nullable=False),
    Column("ends", String(32), nullable=False),
    Column("sequence", Integer, nullable=False), **MYSQL)
product_offers = Table(
    "product_offers", metadata,
    Column("product_id", ForeignKey("products.id"), primary_key=True),
    Column("offer_id", ForeignKey("offers.id"), primary_key=True),
    Column("percent", Integer, CheckConstraint("percent BETWEEN 1 AND 90"), nullable=False), **MYSQL)

orders = Table(
    "orders", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("token", String(64), nullable=False, unique=True),       # private link to the order
    Column("request_id", String(64), nullable=False, unique=True),  # stops a double click ordering twice
    Column("customer_name", String(100), nullable=False),
    Column("phone", String(20), nullable=False),
    Column("address", String(300), nullable=False),
    Column("pin_code", String(10), nullable=False),
    Column("status", String(20), nullable=False),                   # awaiting_payment, confirmed
    Column("regular_total", Integer, nullable=False),
    Column("total", Integer, nullable=False),
    Column("created_at", DateTime, nullable=False), **MYSQL)
order_items = Table(
    "order_items", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("order_id", ForeignKey("orders.id"), nullable=False),
    Column("product_id", Integer, nullable=False),                  # name and price are copied, as products can change
    Column("name", String(200), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("total", Integer, nullable=False), **MYSQL)
# One row per payment attempt. Never add card numbers, CVVs, UPI PINs or passwords here.
payments = Table(
    "payments", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("order_id", ForeignKey("orders.id"), nullable=False),
    Column("method", String(20), nullable=False),                   # cod, upi, card, netbanking
    Column("provider", String(20), nullable=False),                 # cash, test
    Column("reference", String(64), nullable=False, unique=True),
    Column("amount", Integer, nullable=False),                      # rupees
    Column("currency", String(3), nullable=False),
    Column("status", String(20), nullable=False),                   # due_on_delivery, pending, paid, failed
    Column("created_at", DateTime, nullable=False),
    Column("updated_at", DateTime, nullable=False), **MYSQL)


def is_online() -> bool:
    return bool(os.getenv("VERCEL") or os.getenv("RAILWAY_ENVIRONMENT")) or os.getenv("APP_ENV") == "production"


def database_url() -> str:
    load_dotenv(ROOT / ".env")
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        return url
    if os.getenv("TIDB_HOST"):
        return URL.create("mysql", os.environ["TIDB_USER"], os.environ["TIDB_PASSWORD"], os.environ["TIDB_HOST"],
                          int(os.getenv("TIDB_PORT", "4000")), os.getenv("TIDB_DATABASE") or "test"
                          ).render_as_string(hide_password=False)
    if os.getenv("VERCEL"):
        return f"sqlite:///{(Path(tempfile.gettempdir()) / 'store.db').as_posix()}"
    if is_online():
        raise RuntimeError("DATABASE_URL is not set. Online, the store needs a MySQL database.")
    return f"sqlite:///{(ROOT / 'backend' / 'store.db').as_posix()}"


def build_engine(url: str) -> Engine:
    parsed = make_url(url)
    if parsed.drivername == "mysql":
        parsed = parsed.set(drivername="mysql+pymysql")
    if parsed.drivername.startswith("sqlite"):
        engine = create_engine(parsed, connect_args={"check_same_thread": False})
        event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys = ON"))
        return engine
    connect_args = {"connect_timeout": 10}
    # Cloud databases need encryption. Providers ask for it with differently named URL options.
    tls_options = [key for key in parsed.query if key.lower().replace("-", "").replace("_", "").startswith("ssl")]
    if tls_options or (parsed.host or "").endswith(".tidbcloud.com"):
        parsed = parsed.difference_update_query(tls_options)
        connect_args["ssl"] = ssl.create_default_context(cafile=certifi.where())
    # Check connections before use, because MySQL closes ones that sit idle.
    return create_engine(parsed, pool_pre_ping=True, pool_recycle=280, connect_args=connect_args)


engine: Engine | None = None


def start(url: str | None = None) -> None:
    """Connect, create missing tables, and fill them if they are empty. Existing data is kept."""
    global engine
    engine = build_engine(url or database_url())
    for attempt in range(4):
        try:
            metadata.create_all(engine)
            with engine.begin() as db:
                if not db.scalar(select(func.count()).select_from(categories)):
                    load_catalog(db)
            return
        except DBAPIError:
            # Online, two copies may start together and both try to create the tables.
            if attempt == 3:
                raise
            time.sleep(0.5 * (attempt + 1))


def get_db():
    """One connection per request."""
    with engine.connect() as db:
        yield db


def load_catalog(db) -> None:
    """Replace everything in the catalog tables with the contents of catalog.py."""
    db.execute(delete(product_offers))
    db.execute(delete(products))
    db.execute(delete(offers))
    db.execute(delete(categories).where(categories.c.parent_id.is_not(None)))
    db.execute(delete(categories))

    mains, subs = [], []
    for cat_id, name, group, tint, art, children in catalog.CATEGORIES:
        shared = {"grp": group, "tint": tint, "art": art}
        mains.append({"id": cat_id, "parent_id": None, "name": name, "position": len(mains) + len(subs), **shared})
        for child_id, child_name in children:
            subs.append({"id": child_id, "parent_id": cat_id, "name": child_name,
                         "position": len(mains) + len(subs), **shared})
    db.execute(insert(categories), mains)
    db.execute(insert(categories), subs)
    db.execute(insert(offers), [dict(zip(("id", "name", "starts", "ends"), o), sequence=i)
                                for i, o in enumerate(catalog.OFFERS)])
    keys = ("id", "name", "details", "category_id", "price", "christmas", "newyear", "art", "trending")
    rows = [dict(zip(keys, p)) for p in catalog.PRODUCTS]
    links = [{"product_id": r["id"], "offer_id": offer, "percent": r.pop(offer)}
             for r in rows for offer in ("christmas", "newyear")]
    db.execute(insert(products), rows)
    db.execute(insert(product_offers), links)
