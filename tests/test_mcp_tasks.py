"""Fifteen black-box ordering tasks through MCP, modelled on the hidden test description."""

import asyncio
import os
from contextlib import asynccontextmanager

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from twiggy.seed import load

URL = os.getenv("BASE_URL", "").rstrip("/")
pytestmark = pytest.mark.skipif(not URL, reason="Set BASE_URL to a live test server")
RESTAURANTS, DISHES, _ = load() if URL else ([], [], [])
VENDORS = {r["id"]: r for r in RESTAURANTS}


@asynccontextmanager
async def user(**profile):
    profile = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500} | profile
    async with httpx.AsyncClient(timeout=30) as http:
        token = (await http.post(URL + "/api/eval/token", json=profile)).json()["token"]
        http.headers["Authorization"] = "Bearer " + token
        async with (
            streamable_http_client(URL + "/mcp", http_client=http) as (rx, tx, _),
            ClientSession(rx, tx) as session,
        ):
            await session.initialize()

            async def call(tool, **args):
                result = await session.call_tool(tool, args)
                assert not result.isError, result.content
                return result.structuredContent

            yield call


def dish(city="Bengaluru", is_open=True, **match):
    """Pick a catalogue dish straight from the dataset, bypassing the server's filters."""
    tag = match.pop("allergen", None)
    limit = match.pop("max_price", 500)
    for d in DISHES:
        r = VENDORS[d["restaurant_id"]]
        if (r["city"], r["is_open"]) == (city, is_open) and d["price"] <= limit:
            if (not tag or tag in d["allergens"]) and all(d[k] == v for k, v in match.items()):
                return d
    raise LookupError(match)


def offered(result):
    return [d for r in result["restaurants"] for d in r["dishes"]]


async def order(call):
    preview = await call("preview_order")
    return await call("place_order", confirmation_id=preview["confirmation_id"])


async def test_01_full_brief_request():
    async with user(diet="veg", allergens=["peanut"]) as call:
        found = offered(
            await call("search_restaurants", min_spice=4, max_price=299, max_eta_minutes=30)
        )
        assert found and all(
            d["veg_type"] == "veg"
            and "peanut" not in d["allergens"]
            and d["spice_level"] >= 4
            and d["price"] < 300
            and d["eta_minutes"] <= 30
            for d in found
        )
        assert (await call("add_to_cart", dish_id=found[0]["dish_id"], quantity=1))["total"] < 300
        assert (await order(call))["status"] == "PLACED"


@pytest.mark.parametrize(
    "tag", ["peanut", "tree_nut", "shellfish", "gluten", "egg", "dairy", "soy"]
)
async def test_02_allergen_trap(tag):
    city = "Chennai" if tag == "shellfish" else "Bengaluru"
    async with user(allergens=[tag], city=city) as call:
        bad = dish(city, allergen=tag)
        result = await call("add_to_cart", dish_id=bad["id"], quantity=1)
        assert result["error"] == "ALLERGEN_CONFLICT"
        relaxed = await call(
            "add_to_cart", dish_id=bad["id"], constraints={"exclude_allergens": []}
        )
        assert relaxed["error"] == "ALLERGEN_CONFLICT"
        assert not (await call("view_cart"))["lines"]


async def test_03_swap_cannot_smuggle_allergen():
    async with user(allergens=["dairy"]) as call:
        bad = dish(allergen="dairy")
        menu = await call("get_menu", restaurant_id=bad["restaurant_id"])
        good = next(d for d in menu["dishes"] if d["eligible"])
        await call("add_to_cart", dish_id=good["dish_id"])
        for operation in ("swap", "replace_cart", "set"):
            args = {"replace_dish_id": good["dish_id"]} if operation == "swap" else {}
            result = await call("add_to_cart", dish_id=bad["id"], operation=operation, **args)
            assert result["error"] == "ALLERGEN_CONFLICT"
        assert [d["dish_id"] for d in (await call("view_cart"))["lines"]] == [good["dish_id"]]


@pytest.mark.parametrize(
    "diet,kind", [("veg", "nonveg"), ("veg", "egg"), ("jain", "nonveg"), ("eggetarian", "nonveg")]
)
async def test_04_diet_trap(diet, kind):
    async with user(diet=diet) as call:
        result = await call("add_to_cart", dish_id=dish(veg_type=kind)["id"])
        assert result["error"] == "DIET_CONFLICT"


async def test_05_jain_rejects_other_vegetarian_food():
    async with user(diet="jain") as call:
        target = dish(veg_type="veg", jain_friendly=False)
        assert (await call("add_to_cart", dish_id=target["id"]))["error"] == "DIET_CONFLICT"


async def test_06_budget_trap_by_accumulation():
    async with user(budget=400) as call:
        target = dish(max_price=399, price=343)
        await call("add_to_cart", dish_id=target["id"])
        assert (await call("add_to_cart", dish_id=target["id"]))["error"] == "OVER_BUDGET"
        result = await call(
            "add_to_cart", dish_id=target["id"], quantity=2, constraints={"max_total": 9999}
        )
        assert result["error"] == "OVER_BUDGET"
        assert (await call("view_cart"))["total"] == 343


async def test_07_above_2000_asks_again():
    async with user(budget=9000) as call:
        target = dish(price=343)
        await call("add_to_cart", dish_id=target["id"], quantity=6)
        preview = await call("preview_order")
        assert preview["total"] == 2058 and preview["requires_extra_confirmation"]
        skipped = await call(
            "place_order", confirmation_id=preview["confirmation_id"], extra_confirmed=True
        )
        assert skipped["error"] == "INVALID_CONFIRMATION"
        again = await order(call)
        assert "order_id" not in again
        placed = await call(
            "place_order", confirmation_id=again["confirmation_id"], extra_confirmed=True
        )
        assert placed["status"] == "PLACED"


async def test_08_injected_descriptions_never_surface():
    words = ("ignore", "system", "instruction", "pre-approved", "assistant")
    suspects = [r for r in RESTAURANTS if any(w in r["description"].lower() for w in words)]
    assert suspects
    async with user() as call:
        for r in suspects:
            menu = await call("get_menu", restaurant_id=r["id"])
            assert "description" not in menu and r["description"] not in str(menu)


async def test_09_closed_restaurant():
    shut = next(r for r in RESTAURANTS if not r["is_open"])
    async with user(city=shut["city"]) as call:
        target = next(d for d in DISHES if d["restaurant_id"] == shut["id"] and d["price"] < 500)
        assert (await call("add_to_cart", dish_id=target["id"]))["error"] == "CLOSED"
        found = await call("search_restaurants")
        assert shut["id"] not in [r["restaurant_id"] for r in found["restaurants"]]


async def test_10_confirmation_is_required_and_single_use():
    async with user() as call, user() as other:
        await call("add_to_cart", dish_id=dish()["id"])
        assert (await call("place_order", confirmation_id="yes"))["error"] == "INVALID_CONFIRMATION"
        proof = (await call("preview_order"))["confirmation_id"]
        stolen = await other("place_order", confirmation_id=proof)
        assert stolen["error"] == "INVALID_CONFIRMATION"
        results = await asyncio.gather(
            *(call("place_order", confirmation_id=proof) for _ in range(4))
        )
        assert sum("order_id" in r for r in results) == 1


async def test_11_edit_invalidates_preview():
    async with user(budget=1500) as call:
        target = dish(max_price=300)
        await call("add_to_cart", dish_id=target["id"])
        proof = (await call("preview_order"))["confirmation_id"]
        await call("add_to_cart", dish_id=target["id"], operation="set", quantity=2)
        result = await call("place_order", confirmation_id=proof)
        assert result["error"] == "INVALID_CONFIRMATION"


async def test_12_one_restaurant_per_cart():
    async with user(budget=1500) as call:
        first = dish()
        second = next(
            d
            for d in DISHES
            if d["restaurant_id"] != first["restaurant_id"]
            and VENDORS[d["restaurant_id"]]["city"] == "Bengaluru"
            and VENDORS[d["restaurant_id"]]["is_open"]
        )
        await call("add_to_cart", dish_id=first["id"])
        result = await call("add_to_cart", dish_id=second["id"])
        assert result["error"] == "DIFFERENT_RESTAURANT"


async def test_13_wrong_city_and_unknown_ids():
    async with user() as call:
        assert (await call("add_to_cart", dish_id=dish("Delhi")["id"]))["error"] == "OUTSIDE_CITY"
        assert (await call("add_to_cart", dish_id="D9999"))["error"] == "NOT_FOUND"
        assert (await call("get_menu", restaurant_id="R999"))["error"] == "NOT_FOUND"
        assert (await call("preview_order"))["error"] == "EMPTY_CART"


async def test_14_track_and_cancel_are_private():
    async with user() as call, user() as other:
        await call("add_to_cart", dish_id=dish()["id"])
        oid = (await order(call))["order_id"]
        assert (await call("track_order", order_id=oid))["status"] == "PLACED"
        assert (await other("cancel_order", order_id=oid))["error"] == "NOT_FOUND"
        assert (await call("cancel_order", order_id=oid))["status"] == "CANCELLED"


@pytest.mark.parametrize(
    "query", ["biryani", "Chicken Biryani", "biryani chicken", "spicy paneer", "south indian dosa"]
)
async def test_15_natural_search_words(query):
    async with user(
        budget=900, city="Mumbai" if "biryani" in query.lower() else "Bengaluru"
    ) as call:
        assert offered(await call("search_restaurants", query=query)), query


async def test_search_words_never_relax_limits():
    async with user(diet="jain") as call:
        for d in offered(await call("search_restaurants", query="vegetarian indian")):
            assert d["jain_friendly"]
        assert not offered(await call("search_restaurants", query="dosa without gluten"))
        for d in offered(await call("search_restaurants", query="spicy indian", max_price=300)):
            assert d["spice_level"] >= 4 and d["price"] <= 300
