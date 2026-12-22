from unittest.mock import AsyncMock

import pytest

from twiggy.genie import parse, respond


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "spicy under ₹300 in 30 minutes no peanuts",
            {"exclude_allergens": ["peanut"], "max_total": 299, "max_eta_minutes": 30},
        ),
        ("jain gluten free", {"diet": "jain", "exclude_allergens": ["gluten"]}),
        (
            "veg dosa 300 ke andar bina moongfali",
            {"diet": "veg", "max_total": 300, "exclude_allergens": ["peanut"]},
        ),
        ("no peanuts and dairy", {"exclude_allergens": ["dairy", "peanut"]}),
    ],
)
def test_parse(text, expected):
    assert parse(text)[0] == expected


@pytest.mark.asyncio
async def test_confirmation():
    state = {}
    calls = []
    line = {
        "name": "Masala Dosa",
        "dish_id": "D1",
        "price": 120,
        "quantity": 1,
        "spice_level": 3,
        "eta_minutes": 25,
    }
    cart = {"lines": [], "revision": 0, "total": 0, "eta_minutes": 25, "restaurant_id": "R1"}

    async def call(name, **kw):
        calls.append((name, kw))
        if name == "view_cart":
            return cart
        if name == "search_restaurants":
            return {"restaurants": [{"restaurant_id": "R1", "dishes": [line]}]}
        if name == "add_to_cart":
            cart.update(
                lines=[dict(line, quantity=kw["quantity"])],
                revision=cart["revision"] + 1,
                total=kw["quantity"] * 120,
            )
            return cart
        if name == "preview_order":
            return {"confirmation_id": str(cart["revision"])}
        if name == "place_order":
            if not kw["extra_confirmed"]:
                return {"requires_extra_confirmation": True, "confirmation_id": "challenge"}
            return {"order_id": "A"}
        raise AssertionError(name)

    async def ask(s):
        return await respond(s, {"budget": 5000}, state, call, AsyncMock())

    assert "?" in await ask("make it two")
    assert "?" in await ask("dosa without sesame")
    assert "yes" in await ask("ek dosa")
    assert "yes" in await ask("make it two")
    await ask("no")
    await ask("yes")
    assert not any(n == "place_order" for n, _ in calls)
    await ask("make it 20")
    assert "again" in await ask("yes")
    assert "placed" in await ask("haan")
    assert calls[-1][1] == {"confirmation_id": "challenge", "extra_confirmed": True}
    assert "?" in await ask("yes")


@pytest.mark.parametrize("available", [True, False])
async def test_fewer_only_when_one_fits(available):
    async def call(name, **args):
        if name == "view_cart":
            return {"lines": [], "total": 0}
        assert name == "search_restaurants"
        matches = available and args["max_price"] >= 300
        return {"restaurants": [{"dishes": [{"name": "Chicken Biryani"}]}] if matches else []}

    reply = await respond(
        "chicken biryani for two", {"city": "Pune", "budget": 500}, {}, call, AsyncMock()
    )
    assert ("fewer" in reply) is available


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "text",
    ["Should I get dosa or paneer?", "order dosa or paneer", "dosa ya idli", "one or two dosas"],
)
async def test_unresolved_choice(text):
    call = AsyncMock()
    state = {"pending": {"id": "old"}}
    answer = await respond(text, {"budget": 500}, state, call, AsyncMock())
    assert answer.count("?") == 1
    assert "pending" not in state
    call.assert_not_awaited()


def test_allergen_disjunction_is_not_a_dish_choice():
    rules, search = parse("order dosa with no peanuts or dairy")
    assert rules["exclude_allergens"] == ["dairy", "peanut"]
    assert search["query"] == "dosa"
