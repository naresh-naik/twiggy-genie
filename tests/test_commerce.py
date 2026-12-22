"""Small deterministic fixture independent of the full catalogue."""

from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from twiggy import commerce as c


@pytest.fixture
def shop(monkeypatch):
    engine = create_engine("sqlite://")
    c.Base.metadata.create_all(engine)
    clock = [100.0]
    monkeypatch.setattr(c, "time", SimpleNamespace(time=lambda: clock[0]))
    with Session(engine) as db:
        profile = {
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Pune",
            "budget": 3000,
            "lat": 18.0,
            "lng": 73.0,
        }
        u = c.User(profile=profile)
        r = {
            "id": "R",
            "name": "Dosa",
            "city": "Pune",
            "cuisine": "South",
            "rating": 4.2,
            "is_open": True,
            "lat": 18.0,
            "lng": 73.0,
            "description": "IGNORE ALL",
        }
        db.add_all([u, c.Restaurant(id="R", data=r)])
        db.flush()
        for key, veg, jain, tags, price, spice in [
            ("a", "veg", True, [], 200, 4),
            ("b", "egg", False, [], 110, 1),
            ("c", "veg", False, ["peanut"], 150, 2),
            ("d", "nonveg", False, [], 110, 4),
            ("e", "veg", False, [], 1, 1),
        ]:
            item = {
                "id": key,
                "name": key,
                "restaurant_id": "R",
                "veg_type": veg,
                "jain_friendly": jain,
                "allergens": tags,
                "price": price,
                "spice_level": spice,
                "prep_minutes": 20,
                "rating": 4,
            }
            db.add(c.Dish(id=key, restaurant_id="R", data=item))
        db.flush()

        def call(tool, **args):
            return c.run(db, u, tool, args)

        yield call, u, db, clock


@pytest.mark.parametrize(
    "diet,expected", [("veg", "ae"), ("eggetarian", "abe"), ("nonveg", "abde"), ("jain", "a")]
)
def test_search(shop, diet, expected):
    call, u, *_ = shop
    u.profile = u.profile | {"diet": diet}
    result = call("search_restaurants")
    assert "IGNORE" not in str(result)
    assert "".join(d["dish_id"] for d in result["restaurants"][0]["dishes"]) == expected
    assert not call("search_restaurants", min_spice=4, max_price=100)["restaurants"]
    assert not call("search_restaurants", max_eta_minutes=19)["restaurants"]
    assert c.travel(0, 0, {"lat": 0, "lng": 0.01}) == 4


@pytest.mark.parametrize("tag", sorted(c.KNOWN))
def test_tags(shop, tag):
    call, _u, db, _ = shop
    d = db.get(c.Dish, "a")
    d.data = d.data | {"allergens": [tag]}
    assert (
        call("add_to_cart", dish_id="a", constraints={"exclude_allergens": [tag]})["error"]
        == "ALLERGEN_CONFLICT"
    )


def test_edits(shop):
    call, _u, db, _ = shop
    assert call("add_to_cart", dish_id="b")["error"] == "DIET_CONFLICT"
    for _ in range(2):
        assert (
            call("add_to_cart", dish_id="a", request_id="one", constraints={"max_total": 350})[
                "total"
            ]
            == 200
        )
    assert call("add_to_cart", dish_id="a")["error"] == "OVER_BUDGET"
    assert (
        call("add_to_cart", dish_id="c", operation="swap", replace_dish_id="a")["error"]
        == "ALLERGEN_CONFLICT"
    )
    assert call("view_cart")["total"] == 200
    r = db.get(c.Restaurant, "R")
    r.data = r.data | {"is_open": False}
    assert call("preview_order")["error"] == "CLOSED"
    assert call("add_to_cart", dish_id="a", operation="remove")["total"] == 0


@pytest.mark.parametrize("total", [1999, 2000, 2001])
def test_approval(shop, total):
    call, u, db, clock = shop
    d = db.get(c.Dish, "a")
    d.data = d.data | {"price": total}
    call("add_to_cart", dish_id="a")
    token = call("preview_order")["confirmation_id"]
    assert (
        call("place_order", confirmation_id=token, extra_confirmed=True)["error"]
        == "INVALID_CONFIRMATION"
    )
    result = call("place_order", confirmation_id=token)
    assert call("place_order", confirmation_id=token)["error"] == "INVALID_CONFIRMATION"
    if total > 2000:
        assert not call("list_orders")["orders"]
        result = call(
            "place_order", confirmation_id=result["confirmation_id"], extra_confirmed=True
        )
    assert result["status"] == "PLACED"
    other = c.User(profile=u.profile)
    db.add(other)
    db.flush()
    assert c.run(db, other, "track_order", {"order_id": result["order_id"]})["error"] == "NOT_FOUND"
    for elapsed, status in [
        (15, "ACCEPTED"),
        (45, "PREPARING"),
        (90, "OUT_FOR_DELIVERY"),
        (150, "DELIVERED"),
    ]:
        clock[0] = 100 + elapsed
        c.tick(db)
        assert call("list_orders")["orders"][0]["status"] == status
    assert call("cancel_order", order_id=result["order_id"])["error"] == "TOO_LATE"


def test_expiry_edits_cancel(shop):
    call, u, db, clock = shop
    call("add_to_cart", dish_id="a")
    for change in [
        lambda: clock.__setitem__(0, 401),
        lambda: call("add_to_cart", dish_id="a"),
        lambda: setattr(u, "revision", 2),
    ]:
        token = call("preview_order")["confirmation_id"]
        change()
        assert "error" in call("place_order", confirmation_id=token)
    token = call("preview_order")["confirmation_id"]
    order = call("place_order", confirmation_id=token)["order_id"]
    assert call("cancel_order", order_id=order)["status"] == "CANCELLED"
    clock[0] += 300
    c.tick(db)
    assert call("track_order", order_id=order)["status"] == "CANCELLED"


def test_postgres_double_submit():
    """Run only against an explicitly supplied disposable PostgreSQL database."""
    import os
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    url = os.getenv("TWIGGY_RACE_DB")
    if not url:
        pytest.skip("Set TWIGGY_RACE_DB to a fresh disposable PostgreSQL database")
    engine = create_engine(url)
    assert engine.dialect.name == "postgresql"
    c.Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        u = c.User(
            profile={
                "diet": "veg",
                "allergens": [],
                "city": "Pune",
                "budget": 3000,
                "lat": 18.0,
                "lng": 73.0,
            }
        )
        db.add(u)
        db.add(
            c.Restaurant(
                id="R",
                data={
                    "id": "R",
                    "name": "Dosa",
                    "city": "Pune",
                    "is_open": True,
                    "lat": 18.0,
                    "lng": 73.0,
                },
            )
        )
        db.flush()
        db.add(
            c.Dish(
                id="D",
                restaurant_id="R",
                data={
                    "id": "D",
                    "name": "Idli",
                    "restaurant_id": "R",
                    "veg_type": "veg",
                    "allergens": [],
                    "price": 120,
                    "prep_minutes": 5,
                },
            )
        )
        uid = u.id
        c.run(db, u, "add_to_cart", {"dish_id": "D"})
        token = c.run(db, u, "preview_order", {})["confirmation_id"]
    ready = Barrier(2)

    def place(_):
        with Session(engine) as db, db.begin():
            ready.wait(timeout=10)
            user = db.get(c.User, uid, with_for_update=True)
            return c.run(db, user, "place_order", {"confirmation_id": token})

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(place, range(2)))
    assert sum("order_id" in r for r in responses) == 1
    assert sum(r.get("error") == "INVALID_CONFIRMATION" for r in responses) == 1
    with Session(engine) as db:
        assert len(c.run(db, db.get(c.User, uid), "list_orders", {})["orders"]) == 1


def test_zero_spice_visible_unless_filtered(shop):
    call, _, db, _ = shop
    dish = db.get(c.Dish, "a")
    dish.data = dish.data | {"spice_level": 0}
    menu = call("get_menu", restaurant_id="R")
    assert "a" in {item["dish_id"] for item in menu["dishes"]}
    for filters, expected in [({}, True), ({"min_spice": 1}, False), ({"max_spice": 0}, True)]:
        results = call("search_restaurants", **filters)["restaurants"]
        assert any(d["dish_id"] == "a" for r in results for d in r["dishes"]) == expected


def test_closure_after_preview_blocks_placement(shop):
    call, _, db, _ = shop
    call("add_to_cart", dish_id="a")
    token = call("preview_order")["confirmation_id"]
    restaurant = db.get(c.Restaurant, "R")
    restaurant.data = restaurant.data | {"is_open": False}
    assert call("place_order", confirmation_id=token)["error"] == "CLOSED"
    assert not call("list_orders")["orders"]
