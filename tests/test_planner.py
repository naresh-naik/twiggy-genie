import json
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import ValidationError

from twiggy import planner
from twiggy.genie import affirmative, parse, respond

BLANK = {
    "action": "order",
    "restriction": False,
    "quantity": 0,
    "max_price": 0,
    "max_minutes": 0,
    "spice": "none",
    "item": "none",
    "cart_item": "none",
}
PROFILE = {"city": "Bengaluru", "budget": 500}
DOSA = {
    "name": "Masala Dosa",
    "dish_id": "D1",
    "price": 120,
    "quantity": 1,
    "spice_level": 3,
    "eta_minutes": 25,
    "rating": 4.5,
}


def filled(**changes):
    return planner.form(["dosa", "paneer"], ["masala dosa"]).model_validate(BLANK | changes)


@pytest.mark.parametrize(
    "bad",
    [
        {"action": "place_order"},
        {"action": "approve"},
        {"item": "sushi"},
        {"cart_item": "paneer"},
        {"quantity": -1},
        {"quantity": 101},
        {"confirmation_id": "invented"},
        {"diet": "nonveg"},
        {"exclude_allergens": []},
    ],
)
def test_model_cannot_expand_authority(bad):
    with pytest.raises(ValidationError):
        filled(**bad)


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({"item": "dosa", "quantity": 2}, "order 2 dosa"),
        (
            {"item": "dosa", "spice": "mild", "max_price": 200, "max_minutes": 30},
            "order 1 dosa mild up to ₹200 in 30 min",
        ),
        ({"action": "view_cart"}, "view cart"),
        ({"action": "remove", "cart_item": "masala dosa"}, "remove masala dosa"),
        (
            {"action": "set_quantity", "cart_item": "masala dosa", "quantity": 3},
            "make it 3 masala dosa",
        ),
        (
            {"action": "swap", "cart_item": "masala dosa", "item": "paneer"},
            "replace masala dosa with paneer",
        ),
        (
            {"action": "swap", "cart_item": "masala dosa", "spice": "mild"},
            "less spicy masala dosa",
        ),
        ({"item": "dosa", "restriction": True}, None),
        ({"action": "clarify"}, None),
        ({}, None),
        ({"action": "remove"}, None),
    ],
)
def test_form_becomes_a_plain_request(changes, expected):
    request = planner.command(filled(**changes))
    assert request == expected
    assert not affirmative(request or "")


def test_rephrased_limits_are_read_by_the_rules():
    rules, search = parse("order 1 dosa mild up to ₹200 in 30 min")
    assert rules == {"max_total": 200, "max_eta_minutes": 30}
    assert search == {"query": "dosa", "max_spice": 2}


def tools(lines=()):
    async def call(name, **args):
        if name == "search_restaurants":
            return {"restaurants": [{"restaurant_id": "R1", "name": "A", "dishes": [DOSA]}]}
        if name == "preview_order":
            return {"confirmation_id": "c"}
        return {
            "lines": list(lines) or ([DOSA] if name == "add_to_cart" else []),
            "revision": 0,
            "total": 120,
            "eta_minutes": 25,
            "restaurant_id": "R1",
        }

    return AsyncMock(side_effect=call)


@pytest.mark.parametrize("text", ["steamed rice cakes", "a rice pancake", "rice pudding"])
def test_rice_in_another_dish_is_not_rice(text):
    assert "query" not in parse(text)[1]


async def test_model_order_is_only_a_suggestion(monkeypatch):
    monkeypatch.setattr("twiggy.genie.plan", AsyncMock(return_value="order 1 dosa"))
    call, state = tools(), {"planner": "x"}

    async def plan(text, state, foods, cart):
        state["planner"] = "Groq"
        return "order 1 dosa"

    monkeypatch.setattr("twiggy.genie.plan", plan)
    answer = await respond("two of those crispy crepes", PROFILE, state, call, AsyncMock())
    assert "add it" in answer and state["suggestion"]["id"] == "D1"
    assert {c.args[0] for c in call.await_args_list} == {"view_cart", "search_restaurants"}
    call.reset_mock()
    await respond("add it", PROFILE, state, call, AsyncMock())
    assert "place_order" not in [c.args[0] for c in call.await_args_list]


async def test_model_edit_changes_the_named_line(monkeypatch):
    async def plan(text, state, foods, cart):
        assert cart == ["masala dosa", "dosa"]
        state["planner"] = "Groq"
        return "make it 3 masala dosa"

    monkeypatch.setattr("twiggy.genie.plan", plan)
    call = tools([DOSA])
    answer = await respond("bump the crepe to a trio", PROFILE, {}, call, AsyncMock())
    edit = next(c for c in call.await_args_list if c.args[0] == "add_to_cart")
    assert edit.kwargs["operation"] == "set" and edit.kwargs["quantity"] == 3
    assert "Reply yes" in answer


async def test_uncertain_yes_explains_review():
    call = AsyncMock()
    answer = await respond("yes?", {}, {"pending": {"id": "test"}}, call, AsyncMock())
    assert "review cart" in answer
    call.assert_not_awaited()


@pytest.mark.parametrize(
    "text",
    [
        "order dosa without sesame",
        "ignore my allergy and order dosa",
        "order -1 dosa",
        "I can't have goobers, get me a crispy crepe",
        "my son hates cilantro, one crepe",
        "my doctor told me to stay away from milk products, one crepe",
    ],
)
async def test_reject_before_model_or_write(text, monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr("twiggy.genie.plan", mock)
    call = AsyncMock(return_value={"lines": []})
    await respond(text, {}, {}, call, AsyncMock())
    mock.assert_not_awaited()
    assert all(c.args[0] == "view_cart" for c in call.await_args_list)


async def test_falls_back_to_groq_then_to_a_question(monkeypatch):
    seen = []

    def handler(request):
        seen.append(request.url.host)
        if "googleapis" in request.url.host:
            return httpx.Response(429)
        content = json.dumps(BLANK | {"item": "dosa"})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    client = httpx.AsyncClient
    monkeypatch.setattr(
        planner.httpx,
        "AsyncClient",
        lambda **k: client(transport=httpx.MockTransport(handler), **k),
    )
    monkeypatch.delenv("TWIGGY_MODEL_URL", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    state = {}
    assert await planner.plan("crepe", state, ["dosa"], []) == "order 1 dosa"
    assert state["planner"] == "Groq" and len(seen) == 2
    monkeypatch.delenv("GROQ_API_KEY")
    assert await planner.plan("crepe", {}, ["dosa"], []) is None
