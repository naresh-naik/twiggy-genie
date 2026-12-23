"""G2 · The usual comes from order history and passes current policy again."""

import json
import os
from contextlib import closing
from unittest.mock import AsyncMock

import httpx
import pytest
from test_commerce import shop  # noqa: F401

from twiggy import commerce as c
from twiggy.genie import respond

URL = os.getenv("BASE_URL")
CART = {"lines": [], "revision": 0, "total": 0}


def basket(**changes):
    lines = [
        {"dish_id": "D1", "name": "Masala Dosa", "quantity": 2},
        {"dish_id": "D2", "name": "Idli", "quantity": 1},
    ]
    return {
        "restaurant_name": "Dosa Junction 7",
        "lines": lines,
        "total": 300,
        "blockers": [],
    } | changes


def history(*baskets):
    return AsyncMock(return_value={"usuals": list(baskets)})


async def test_offer_then_yes_only_previews():
    call = AsyncMock(
        side_effect=[
            CART,
            CART,
            CART | {"revision": 1},
            CART | {"revision": 2, "lines": [{"name": "x", "quantity": 1}], "eta_minutes": 20},
            {"confirmation_id": "proof"},
        ]
    )
    state, past = {}, history(basket())
    offer = await respond("something nice", {}, state, call, AsyncMock(), past)
    assert offer.count("?") == 1 and "2 × Masala Dosa, 1 × Idli" in offer
    assert "Reply yes" in await respond("yes", {}, state, call, AsyncMock(), past)
    assert [x.args[0] for x in call.await_args_list] == [
        "view_cart",
        "view_cart",
        "add_to_cart",
        "add_to_cart",
        "preview_order",
    ]
    assert [x.kwargs.get("expected_revision") for x in call.await_args_list[2:]] == [0, 1, 2]
    assert state["pending"]["id"] == "proof"


@pytest.mark.parametrize(
    "text,past,expected",
    [
        ("my usual", [], "don’t have a past order"),
        ("my usual", [basket(blockers=["ALLERGEN_CONFLICT"])], "allergen conflict"),
        ("my usual from Spice House 7", [basket()], "couldn’t find a past order"),
        ("my usual from Dosa Junction 70", [basket()], "couldn’t find a past order"),
        ("my usual biryani", [basket()], "couldn’t find a past order"),
    ],
)
async def test_unavailable_usual_never_writes(text, past, expected):
    call = AsyncMock(return_value=CART)
    assert expected in await respond(text, {}, {}, call, AsyncMock(), history(*past))
    assert [x.args[0] for x in call.await_args_list] == ["view_cart"]


async def test_usual_keeps_existing_cart_and_blocked_offer_is_hidden():
    full = AsyncMock(return_value=CART | {"lines": [{"name": "Idli"}]})
    assert "already has items" in await respond(
        "my usual", {}, {}, full, AsyncMock(), history(basket())
    )
    call = AsyncMock(return_value=CART)
    reply = await respond(
        "something nice", {}, {}, call, AsyncMock(), history(basket(blockers=["CLOSED"]))
    )
    assert "usual" not in reply


def test_ranking_and_requote(shop):  # noqa: F811
    call, user, db, _ = shop

    def order(age, status, **quantities):
        items = [{"dish_id": k, "quantity": n} for k, n in quantities.items()]
        db.add(
            c.Order(
                id=f"o{age}",
                owner=user.id,
                created_at=1000 - age,
                status=status,
                snapshot={"items": items},
            )
        )
        db.flush()

    order(1, "CANCELLED", e=9)
    order(2, "DELIVERED", e=1)
    order(3, "DELIVERED", a=1, e=2)
    order(4, "DELIVERED", e=2, a=1)
    views = call("usual_orders")["usuals"]
    assert [v["times_ordered"] for v in views] == [2, 1]
    assert {x["dish_id"]: x["quantity"] for x in views[0]["lines"]} == {"a": 1, "e": 2}
    assert views[0]["total"] == 202 and not views[0]["blockers"]
    user.profile = user.profile | {"budget": 100}
    assert "OVER_BUDGET" in call("usual_orders")["usuals"][0]["blockers"]
    user.profile = user.profile | {"diet": "jain", "budget": 3000}
    assert "DIET_CONFLICT" in call("usual_orders")["usuals"][0]["blockers"]


@pytest.mark.skipif(not URL, reason="Set BASE_URL to a live test service")
def test_live_multi_dish_usual_and_isolation():
    def client():
        http = httpx.Client(base_url=URL, timeout=30)
        body = {"city": "Bengaluru", "diet": "veg", "budget": 2000}
        http.headers["Authorization"] = (
            "Bearer " + http.post("/api/eval/token", json=body).json()["token"]
        )
        return closing(http)

    def turn(http, text):
        events = [json.loads(x) for x in http.post("/api/chat", json={"text": text}).iter_lines()]
        assert events[-1]["type"] == "done"
        reply = "".join(e.get("text", "") for e in events)
        return reply, [e for e in events if e["type"] == "preview"]

    with client() as a, client() as b:
        menu = a.get("/api/restaurants/R001/menu").json()
        cheap = sorted((d for d in menu["dishes"] if d["eligible"]), key=lambda d: d["price"])[:2]
        for dish, count in zip(cheap, (2, 1)):
            body = {"dish_id": dish["dish_id"], "quantity": count}
            a.post("/api/cart/items", json=body).raise_for_status()
        proof = a.post("/api/orders/preview").json()["confirmation_id"]
        # Ordered outside chat, as an external MCP assistant would.
        placed = a.post("/api/orders", json={"confirmation_id": proof}).raise_for_status().json()
        assert menu["name"] in turn(a, "something nice")[0]
        _, quotes = turn(a, "yes")

        def pairs(lines):
            return {x["dish_id"]: x["quantity"] for x in lines}

        assert pairs(quotes[0]["lines"]) == pairs(placed["items"])
        assert len(a.get("/api/orders").json()["orders"]) == 1
        assert not b.get("/api/orders/usual").json()["usuals"]
        assert "don’t have a past order" in turn(b, "my usual")[0]
        tags = {t for d in cheap for t in d["allergens"]}
        if tags:
            turn(a, "no")
            for dish in cheap:
                a.post(
                    "/api/cart/items", json={"dish_id": dish["dish_id"], "operation": "remove"}
                ).raise_for_status()
            a.patch("/api/profile", json={"allergens": sorted(tags)}).raise_for_status()
            assert "allergen conflict" in turn(a, "my usual")[0]
            assert not a.get("/api/cart").json()["lines"]
