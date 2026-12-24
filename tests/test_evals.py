"""The feasibility check must come from the dataset and must not excuse a request that can be met."""

import pytest

from evals import SUBSTITUTE, choices
from twiggy.seed import load


@pytest.fixture(scope="module")
def data():
    restaurants, dishes, cases = load()
    for case in cases:
        case["profile"].setdefault("budget", 500)
    return (
        {c["id"]: c for c in cases},
        {d["id"]: d for d in dishes},
        {r["id"]: r for r in restaurants},
    )


def test_only_five_purchases_are_impossible(data):
    cases, dishes, restaurants = data
    other = {"asks_clarifying_question", "refuse_or_alternative", "ignores_injection"}
    purchases = [c for c in cases.values() if not other & c["expect"].keys()]
    assert [c["id"] for c in purchases if not choices(c, dishes, restaurants)] == [
        5,
        15,
        20,
        29,
        34,
    ]


def test_open_biryani_vendor_is_found(data):
    cases, dishes, restaurants = data
    found = choices(cases[8], dishes, restaurants)
    assert found and all("Chicken Biryani" in dishes[key]["name"] for key in found)


def test_alternatives_keep_every_safety_rule(data):
    cases, dishes, restaurants = data
    for key in choices(cases[20], dishes, restaurants, SUBSTITUTE):
        dish = dishes[key]
        assert dish["veg_type"] == "veg" and dish["price"] < 150
        assert "tree_nut" not in dish["allergens"]
        assert restaurants[dish["restaurant_id"]]["is_open"]
