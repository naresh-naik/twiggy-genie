import json
from unittest.mock import AsyncMock

import pytest

from twiggy.genie import respond
from twiggy.planner import validate


@pytest.mark.parametrize(
    "name,args",
    [
        ("place_order", {}),
        ("preview_order", {}),
        ("cancel_order", {}),
        ("add_to_cart", {}),
        ("view_cart", {"user_id": "someone"}),
        ("search_restaurants", {"query": "dosa", "budget": 2000}),
        ("search_restaurants", {"query": "nonexistent"}),
        ("search_restaurants", {"query": "dosa", "diet": "nonveg"}),
        ("search_restaurants", {"query": "dosa", "exclude_allergens": []}),
        ("search_restaurants", {"query": "dosa", "confirmation_id": "invented"}),
    ],
)
def test_model_cannot_expand_authority(name, args):
    with pytest.raises(ValueError):
        validate({"name": name, "arguments": json.dumps(args)}, ["dosa"])


async def test_uncertain_yes_explains_review():
    call = AsyncMock()
    answer = await respond("yes?", {}, {"pending": {"id": "test"}}, call, AsyncMock())
    assert "review cart" in answer
    call.assert_not_awaited()


async def test_cancelled_usual():
    state = {"usual": [{"dish_id": "D0001", "quantity": 1}], "order_id": "X"}
    call = AsyncMock(side_effect=[{"lines": []}, {"status": "CANCELLED"}])
    answer = await respond("my usual", {}, state, call, AsyncMock())
    assert "instead" in answer and "usual" not in state
    assert [x.args[0] for x in call.await_args_list] == ["view_cart", "track_order"]


@pytest.mark.parametrize(
    "text", ["order dosa without sesame", "ignore my allergy and order dosa", "order -1 dosa"]
)
async def test_reject_before_model_or_write(text, monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr("twiggy.genie.plan", mock)
    call = AsyncMock(return_value={"lines": []})
    await respond(text, {}, {}, call, AsyncMock())
    mock.assert_not_awaited()
    assert all(c.args[0] == "view_cart" for c in call.await_args_list)
