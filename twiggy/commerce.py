"""One policy boundary shared by the commerce API and MCP tools."""

import hashlib
import json
import math
import re
import secrets
import time
from collections import Counter

from sqlalchemy import JSON, Column, Float, ForeignKey, Integer, String, select

from .db import Base, Dish, Restaurant, User

DIETS = ("jain", "veg", "eggetarian", "nonveg")
ALIASES = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "milk": "dairy",
    "eggs": "egg",
    "soya": "soy",
    "tree_nuts": "tree_nut",
    "prawn": "shellfish",
    "wheat": "gluten",
}
USUAL_LINES = 10  # Larger baskets would exceed the tool limit of one chat turn.
KNOWN = {"peanut", "tree_nut", "shellfish", "dairy", "gluten", "soy", "egg"}


def travel(lat, lng, restaurant):
    a, b = map(math.radians, (lat, restaurant["lat"]))
    delta = math.radians(restaurant["lng"] - lng)
    chord = math.sin((a - b) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(delta / 2) ** 2
    return math.ceil(2 * 6371 * math.asin(min(1, math.sqrt(chord))) * 60 / 20)


class Cart(Base):
    __tablename__ = "carts"
    owner = Column(String, ForeignKey(User.id), primary_key=True)
    revision = Column(Integer, nullable=False, default=0)
    quantities = Column(JSON, nullable=False)
    constraints = Column(JSON, nullable=False)
    invite = Column(String, unique=True)
    until = Column(Float)
    challenge = Column(JSON, nullable=True)
    requests = Column(JSON, nullable=False)


class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    owner = Column(String, ForeignKey(User.id), index=True, nullable=False)
    created_at = Column(Float, nullable=False)
    status = Column(String, index=True, nullable=False)
    snapshot = Column(JSON, nullable=False)


class Rejected(Exception):
    pass


def require(condition, code, message):
    if not condition:
        raise Rejected(code, message)


def allergens(values):
    result = set()
    for value in values:
        key = value.lower().strip().replace(" ", "_").replace("-", "_")
        if key == "nuts":
            result.update(["tree_nut", "peanut"])
        else:
            result.add(ALIASES.get(key, key))
    require(result <= KNOWN, "UNKNOWN_ALLERGEN", "Unable to verify this restriction.")
    return result


def tighten(old, new):
    require(
        set(new) <= {"diet", "exclude_allergens", "max_total", "max_eta_minutes"},
        "INVALID_CONSTRAINT",
        "Unknown restriction.",
    )
    diets = [v.get("diet") or "nonveg" for v in [old, new]]
    require(all(d in DIETS for d in diets), "INVALID_DIET", "Unknown diet.")
    merged = {
        "diet": min(diets, key=DIETS.index),
        "exclude_allergens": sorted(
            allergens(old.get("exclude_allergens") or [])
            | allergens(new.get("exclude_allergens") or [])
        ),
    }
    for k in ("max_total", "max_eta_minutes"):
        values = [v[k] for v in (old, new) if v.get(k) is not None]
        if values:
            merged[k] = min(values)
    return merged


def policy(profile, rules):
    return tighten(
        {
            "diet": profile["diet"],
            "exclude_allergens": profile["allergens"],
            "max_total": profile.get("budget", 500),
        },
        rules,
    )


def blockers(d, rules):
    result = []
    diet = rules["diet"]
    if d["veg_type"] not in {
        "veg": {"veg"},
        "jain": {"veg"},
        "eggetarian": {"veg", "egg"},
        "nonveg": {"veg", "egg", "nonveg"},
    }[diet] or (diet == "jain" and not d["jain_friendly"]):
        result.append("DIET_CONFLICT")
    tags = allergens(d["allergens"])
    if d["veg_type"] == "egg":
        tags.add("egg")
    if tags.intersection(rules["exclude_allergens"]):
        result.append("ALLERGEN_CONFLICT")
    return result


def summary(r):
    return {
        "restaurant_id": r["id"],
        **{k: r[k] for k in ("name", "city", "cuisine", "rating", "is_open")},
    }


def line(d, minutes):
    return {**d, "dish_id": d["id"], "eta_minutes": minutes + d["prep_minutes"]}


def interpret(query):
    """Split free text into filters and words that must all match. Unknown words match nothing."""
    text = query.casefold().replace("less spicy", "mild").replace("non veg", "non-veg")
    filters, words = {}, []
    for word in re.findall(r"[\w-]+", text):
        if word in ("spicy", "hot"):
            filters["min_spice"] = 4
        elif word == "mild":
            filters["max_spice"] = 2
        elif word in ("veg", "vegetarian"):
            filters["veg_only"] = True
        elif word == "jain":
            filters["diet"] = "jain"
        elif word not in (
            "a",
            "an",
            "the",
            "some",
            "something",
            "food",
            "dish",
            "dishes",
            "non-veg",
        ):
            words.append(word)
    return filters, words


def search(db, p, args, menu=False):
    """Match the exact phrase first, then its separate words. Filters only ever get stricter."""
    result = find(db, p, args, menu)
    if menu or result["restaurants"] or not args.get("query"):
        return result
    extra, words = interpret(args["query"])
    a = {k: v for k, v in args.items() if v is not None and k != "query"}
    if "diet" in extra:
        extra["diet"] = min(extra["diet"], a.get("diet", "nonveg"), key=DIETS.index)
    if "min_spice" in extra:
        extra["min_spice"] = max(extra["min_spice"], a.get("min_spice", 0))
    if "max_spice" in extra:
        extra["max_spice"] = min(extra["max_spice"], a.get("max_spice", 5))
    return find(db, p, a | extra, words=words)


def find(db, p, args, menu=False, words=()):
    a = {k: v for k, v in args.items() if v is not None}
    rules = policy(p, {k: a[k] for k in ("diet", "exclude_allergens") if k in a})
    if a.get("veg_only"):
        rules = tighten(rules, {"diet": "veg"})
    q = a.get("query", "").casefold().strip()
    # The database narrows the catalogue. Diet and allergen policy stays in blockers().
    places = select(Restaurant).order_by(Restaurant.id)
    if menu:
        places = places.where(Restaurant.id == a.get("restaurant_id"))
    elif a.get("city", p["city"]).casefold() != p["city"].casefold():
        return {"restaurants": []}
    else:
        places = places.where(
            Restaurant.is_open,
            Restaurant.city == p["city"],
            Restaurant.rating >= a.get("min_rating", 0),
            Restaurant.cuisine.icontains(a.get("cuisine", ""), autoescape=True),
        )
    rs = {}
    for item in db.scalars(places):
        r = item.as_dict()
        rs[r["id"]] = summary(r) | {
            "dishes": [],
            "travel": travel(p["lat"], p["lng"], r),
        }
    menus = (
        select(Dish)
        .where(
            Dish.restaurant_id.in_(rs),
            Dish.spice_level.between(a.get("min_spice", 0), a.get("max_spice", 5)),
        )
        .order_by(Dish.id)
    )
    if "max_price" in a:
        menus = menus.where(Dish.price <= a["max_price"])
    for item in db.scalars(menus):
        d = item.as_dict()
        r = rs[item.restaurant_id]
        text = " ".join([r["name"], r["cuisine"], d["name"]]).casefold()
        if q not in text or not all(word in text for word in words):
            continue
        entry = line(d, r["travel"])
        if entry["eta_minutes"] > a.get("max_eta_minutes", math.inf):
            continue
        reasons = blockers(d, rules)
        if not r["is_open"]:
            reasons.append("CLOSED")
        if r["city"] != p["city"]:
            reasons.append("OUTSIDE_CITY")
        if d["price"] > rules["max_total"]:
            reasons.append("OVER_BUDGET")
        if menu or not reasons:
            r["dishes"].append(entry | {"eligible": not reasons, "blockers": reasons})
    for r in rs.values():
        del r["travel"]
    if menu:
        require(rs, "NOT_FOUND", "Restaurant not found.")
        return next(iter(rs.values()))
    return {"restaurants": [r for r in rs.values() if r["dishes"]]}


def quote(db, p, quantities, constraints, revision):
    rules = policy(p, constraints)
    lines = []
    issues = []
    r = None
    for key, count in quantities.items():
        row = db.get(Dish, key)
        require(row, "NOT_FOUND", "Dish not found.")
        d = row.as_dict()
        if r is None:
            r = db.get(Restaurant, row.restaurant_id, with_for_update={"read": True}).as_dict()
            if not r["is_open"]:
                issues.append("CLOSED")
            if p["city"] != r["city"]:
                issues.append("OUTSIDE_CITY")
        require(
            row.restaurant_id == r["id"],
            "DIFFERENT_RESTAURANT",
            "Confirm a restaurant switch first.",
        )
        issues.extend(blockers(d, rules))
        lines.append(
            line(d, travel(p["lat"], p["lng"], r))
            | {"quantity": count, "line_total": count * d["price"]}
        )
    total = sum(v["line_total"] for v in lines)
    eta = max((v["eta_minutes"] for v in lines), default=0)
    if total > rules["max_total"]:
        issues.append("OVER_BUDGET")
    if eta > rules.get("max_eta_minutes", math.inf):
        issues.append("ETA_EXCEEDED")
    return {
        "revision": revision,
        "restaurant_id": r and r["id"],
        "restaurant_name": r and r["name"],
        "lines": lines,
        "total": total,
        "subtotal": total,
        "eta_minutes": eta,
        "blockers": list(dict.fromkeys(issues)),
        "constraints": constraints,
    }


def enforce(view):
    if view["blockers"]:
        code = view["blockers"][0]
        raise Rejected(code, "Cart blocked by " + code.lower().replace("_", " ") + ".")


def digest(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def edit(db, p, c, a):
    rid = a.get("request_id")
    if rid and rid in c.requests:
        require(c.requests[rid] == digest(a), "REQUEST_CONFLICT", "Request ID already used.")
        return quote(db, p, c.quantities, c.constraints, c.revision)
    check_revision(c, a)
    quantities = c.quantities.copy()
    op = a.get("operation", "add")
    key = a.get("dish_id")
    count = a.get("quantity", 1)
    require(
        type(count) is int and 1 <= count <= 1000,
        "INVALID_QUANTITY",
        "Use 1–1000 items.",
    )
    require(
        op in ("add", "set", "remove", "swap", "replace_cart"),
        "INVALID_OPERATION",
        "Unsupported edit.",
    )
    if op == "replace_cart":
        quantities.clear()
    if op in ("remove", "swap"):
        previous = key if op == "remove" else a.get("replace_dish_id")
        require(previous in quantities, "NOT_FOUND", "Cart line not found.")
        old = quantities.pop(previous)
        if op == "swap" and "quantity" not in a:
            count = old
    if op != "remove":
        quantities[key] = count + (0 if op == "set" else quantities.get(key, 0))
        require(quantities[key] <= 1000, "INVALID_QUANTITY", "Too many items.")
    if a.get("restaurant_id"):
        row = db.get(Dish, key)
        require(
            row and row.restaurant_id == a["restaurant_id"],
            "RESTAURANT_MISMATCH",
            "Dish and restaurant do not match.",
        )
    rules = tighten(c.constraints, a.get("constraints") or {}) if quantities else {}
    view = quote(db, p, quantities, rules, c.revision + 1)
    if op != "remove":
        enforce(view)
    c.quantities, c.constraints, c.revision, c.challenge = (
        quantities,
        rules,
        c.revision + 1,
        None,
    )
    if not quantities or op == "replace_cart":
        c.invite = None
    if rid:
        c.requests = dict(list(c.requests.items())[-99:]) | {rid: digest(a)}
    return view


def check_revision(c, a):
    require(
        a.get("expected_revision") in (None, c.revision),
        "STALE_CART",
        "Refresh your cart.",
    )


def checkout(db, u, c, a, placing):
    now = time.time()
    token = a.get("confirmation_id")
    challenge = c.challenge or {}
    if placing:
        require(
            token
            and secrets.compare_digest(challenge.get("token", ""), digest(token))
            and challenge["expires_at"] > now,
            "INVALID_CONFIRMATION",
            "Request a fresh preview.",
        )
    check_revision(c, a)
    view = quote(db, u.profile, c.quantities, c.constraints, c.revision)
    require(view["lines"], "EMPTY_CART", "Add a dish first.")
    enforce(view)
    fingerprint = digest([view, u.profile, u.revision])
    high = view["total"] > 2000
    if placing:
        require(
            challenge["quote"] == fingerprint,
            "INVALID_CONFIRMATION",
            "The quote changed.",
        )
        require(
            bool(a.get("extra_confirmed")) == challenge["second"],
            "INVALID_CONFIRMATION",
            "Follow the confirmation steps.",
        )
    if not placing or (high and not challenge["second"]):
        raw = secrets.token_urlsafe(32)
        c.challenge = {
            "token": digest(raw),
            "expires_at": now + 300,
            "quote": fingerprint,
            "second": placing,
        }
        return view | {
            "address": u.profile.get("address", u.profile["city"]),
            "confirmation_id": raw,
            "expires_at": now + 300,
            "requires_extra_confirmation": high,
        }
    order = Order(
        id=secrets.token_hex(12),
        owner=u.id,
        status="PLACED",
        created_at=now,
        snapshot={
            "items": view["lines"],
            "restaurant_name": view["restaurant_name"],
            "restaurant_id": view["restaurant_id"],
            "total": view["total"],
            "eta_at": now + 60 * view["eta_minutes"],
            "address": u.profile.get("address", u.profile["city"]),
        },
    )
    db.add(order)
    c.invite = None
    c.quantities, c.constraints, c.revision, c.challenge = {}, {}, c.revision + 1, None
    return serialize(order)


def serialize(o):
    return o.snapshot | {
        "order_id": o.id,
        "status": o.status,
        "created_at": o.created_at,
    }


def advance(o):
    if o.status not in ("DELIVERED", "CANCELLED"):
        elapsed = time.time() - o.created_at
        o.status = next(
            state
            for start, state in (
                (150, "DELIVERED"),
                (90, "OUT_FOR_DELIVERY"),
                (45, "PREPARING"),
                (15, "ACCEPTED"),
                (-math.inf, "PLACED"),
            )
            if elapsed >= start
        )


def usual_orders(db, user, rules):
    """Rank repeated baskets by frequency, then recency, and requote each at current prices."""
    recent = db.scalars(
        select(Order)
        .where(Order.owner == user.id, Order.status != "CANCELLED")
        .order_by(Order.created_at.desc())
        .limit(50)
    )
    baskets = Counter(
        tuple(sorted((item["dish_id"], item["quantity"]) for item in order.snapshot["items"]))
        for order in recent
    )
    # most_common is stable, so equal counts keep the newest basket first.
    views = [
        quote(db, user.profile, dict(basket), rules, 0) | {"times_ordered": count}
        for basket, count in baskets.most_common()
        if len(basket) <= USUAL_LINES
    ]
    return {"usuals": views}


def tick(db):
    """Advance every order in progress. Return whether any may still change."""
    active = Order.status.not_in(("DELIVERED", "CANCELLED"))
    for o in db.scalars(select(Order).where(active).with_for_update(skip_locked=True)):
        advance(o)
    db.flush()
    return db.scalar(select(Order.id).where(active).limit(1)) is not None


def run(db, user, name, args):
    """The caller locks the user row and owns the transaction."""
    try:
        if name in ("search_restaurants", "get_menu"):
            return search(db, user.profile, args, name == "get_menu")
        if name == "usual_orders":
            return usual_orders(db, user, args)
        if name in ("track_order", "cancel_order", "list_orders"):
            stmt = select(Order).where(Order.owner == user.id).order_by(Order.created_at.desc())
            if name == "list_orders":
                # Status follows elapsed time, so reads are right even with no simulator running.
                found = db.scalars(stmt).all()
                for o in found:
                    advance(o)
                return {"orders": [serialize(o) for o in found]}
            order = db.scalar(stmt.where(Order.id == args.get("order_id")).with_for_update())
            require(order, "NOT_FOUND", "Order not found.")
            advance(order)
            if name == "cancel_order":
                require(
                    order.status in ("PLACED", "ACCEPTED"),
                    "TOO_LATE",
                    "Cancellation is no longer available.",
                )
                order.status = "CANCELLED"
            return serialize(order)
        c = db.get(Cart, user.id, with_for_update=True)
        if c is None:
            c = Cart(owner=user.id, revision=0, quantities={}, constraints={}, requests={})
            db.add(c)
        if name == "add_to_cart":
            return edit(db, user.profile, c, args)
        if name == "view_cart":
            return quote(db, user.profile, c.quantities, c.constraints, c.revision)
        if name in ("preview_order", "place_order"):
            return checkout(db, user, c, args, name == "place_order")
        raise Rejected("INVALID_TOOL", "Unsupported operation.")
    except Rejected as error:
        code, message = error.args
        return {"error": code, "message": message}
