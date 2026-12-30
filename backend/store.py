"""Store rules: offers, prices, product search and delivery location."""
import math
from datetime import datetime, timezone

from sqlalchemy import Connection, func, or_, select

from .database import categories, offers, product_offers, products


def now() -> datetime:
    return datetime.now(timezone.utc)


# ---------- Offers and prices ----------
def active_offers(db: Connection) -> list[dict]:
    moment = now()
    rows = db.execute(
        select(offers, func.min(product_offers.c.percent).label("min_percent"),
               func.max(product_offers.c.percent).label("max_percent"))
        .join(product_offers, product_offers.c.offer_id == offers.c.id)
        .group_by(*offers.c).order_by(offers.c.sequence)).mappings()
    return [dict(r) for r in rows
            if datetime.fromisoformat(r["starts"]) <= moment < datetime.fromisoformat(r["ends"])]


def apply_offers(price: int, offers: list[dict]) -> dict:
    """Take each offer off the price left by the one before it, rounding to the nearest rupee."""
    current, applied = price, []
    for offer in offers:
        reduced = (current * (100 - offer["percent"]) + 50) // 100
        applied.append({**offer, "saving": current - reduced})
        current = reduced
    return {"price": price, "final_price": current, "offers": applied,
            "percent_off": (200 * (price - current) + price) // (2 * price)}


# ---------- Categories ----------
def category_tree(db: Connection) -> list[dict]:
    tree: dict[str, dict] = {}
    for r in db.execute(select(categories).order_by(categories.c.position)).mappings():
        if r["parent_id"]:
            tree[r["parent_id"]]["children"].append({"id": r["id"], "name": r["name"]})
        else:
            tree[r["id"]] = {"id": r["id"], "name": r["name"], "group": r["grp"],
                             "tint": r["tint"], "art": r["art"], "children": []}
    return list(tree.values())


def category_exists(db: Connection, category_id: str) -> bool:
    return db.scalar(select(categories.c.id).where(categories.c.id == category_id)) is not None


# ---------- Products ----------
SORTS = {
    "catalog": lambda p: p["id"],
    "saving": lambda p: (-p["percent_off"], p["id"]),
    "price_low": lambda p: p["final_price"],
    "price_high": lambda p: -p["final_price"],
}


def _stem(word: str) -> str:
    """Let "drills" match "drill"."""
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def find_products(db, category=None, query="", trending=None, sort="catalog", ids=None) -> list[dict]:
    main = categories.alias("main")
    query_rows = (select(products, categories.c.name.label("category_name"), categories.c.tint)
                  .join(categories, categories.c.id == products.c.category_id)
                  .outerjoin(main, main.c.id == categories.c.parent_id))
    if category:
        query_rows = query_rows.where(or_(categories.c.id == category, categories.c.parent_id == category))
    if trending is not None:
        query_rows = query_rows.where(products.c.trending == trending)
    if ids is not None:
        query_rows = query_rows.where(products.c.id.in_(ids))
    searchable = func.lower(products.c.name.concat(" ").concat(products.c.details).concat(" ")
                            .concat(categories.c.name).concat(" ").concat(func.coalesce(main.c.name, "")))
    for word in query.lower().split():
        query_rows = query_rows.where(func.instr(searchable, _stem(word)) > 0)
    rows = db.execute(query_rows).mappings().all()

    running = active_offers(db)
    percents = {(r.product_id, r.offer_id): r.percent for r in db.execute(select(product_offers))}
    found = []
    for r in rows:
        mine = [{"id": o["id"], "name": o["name"], "percent": percents[r["id"], o["id"]]}
                for o in running if (r["id"], o["id"]) in percents]
        found.append({
            "id": r["id"], "name": r["name"], "details": r["details"],
            "category_id": r["category_id"], "category_name": r["category_name"],
            "tint": r["tint"], "art": r["art"], **apply_offers(r["price"], mine),
        })
    return sorted(found, key=SORTS[sort])


def price_cart(db, quantities: dict[int, int]) -> dict:
    """Work out a cart total. Products that no longer exist are left out."""
    lines, savings = [], {}
    for p in find_products(db, ids=list(quantities)):
        quantity = quantities[p["id"]]
        for offer in p["offers"]:
            entry = savings.setdefault(offer["id"], {"name": offer["name"], "amount": 0})
            entry["amount"] += offer["saving"] * quantity
        lines.append({"id": p["id"], "name": p["name"], "quantity": quantity,
                      "regular": p["price"] * quantity, "total": p["final_price"] * quantity})
    return {"lines": lines, "count": sum(l["quantity"] for l in lines),
            "regular": sum(l["regular"] for l in lines), "savings": list(savings.values()),
            "total": sum(l["total"] for l in lines)}


# ---------- Location ----------
CITIES = {
    "Bengaluru": (12.97, 77.59), "Mumbai": (19.08, 72.88), "Delhi": (28.61, 77.21), "Chennai": (13.08, 80.27),
    "Hyderabad": (17.39, 78.49), "Kolkata": (22.57, 88.36), "Pune": (18.52, 73.86), "Ahmedabad": (23.02, 72.57),
    "Jaipur": (26.91, 75.79), "Lucknow": (26.85, 80.95), "Kochi": (9.93, 76.27), "Mysuru": (12.30, 76.64),
    "Mangaluru": (12.91, 74.86), "Hubballi": (15.36, 75.12), "Coimbatore": (11.02, 76.96),
    "Visakhapatnam": (17.69, 83.22), "Nagpur": (21.15, 79.09), "Indore": (22.72, 75.86), "Bhopal": (23.26, 77.41),
    "Patna": (25.59, 85.14), "Bhubaneswar": (20.30, 85.82), "Guwahati": (26.14, 91.74),
    "Chandigarh": (30.73, 76.78), "Goa": (15.49, 73.83),
}


def _distance_km(a, b) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1, h)))


def name_location(lat: float, lon: float) -> str:
    city, km = min(((c, _distance_km((lat, lon), at)) for c, at in CITIES.items()), key=lambda x: x[1])
    if km < 40:
        return city
    return f"Near {city}" if km < 250 else f"{lat:.2f}, {lon:.2f}"
