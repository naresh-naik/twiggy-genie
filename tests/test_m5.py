"""M5 policy checks against the original catalogue and a live test deployment."""

import os

import httpx
import pytest

from twiggy.commerce import blockers
from twiggy.seed import load


def test_full_catalogue_policy():
    _, dishes, _ = load()
    assert len(dishes) == 3000
    for dish in dishes:
        kind = dish["veg_type"]
        for diet, allowed in {
            "veg": kind == "veg",
            "jain": kind == "veg" and dish["jain_friendly"],
            "eggetarian": kind in ("veg", "egg"),
            "nonveg": True,
        }.items():
            reasons = blockers(dish, {"diet": diet, "exclude_allergens": []})
            assert ("DIET_CONFLICT" in reasons) == (not allowed), (dish["id"], diet)
        for tag in ("peanut", "tree_nut", "dairy", "egg", "gluten", "soy", "shellfish"):
            expected = tag in dish["allergens"] or (tag == "egg" and kind == "egg")
            reasons = blockers(dish, {"diet": "nonveg", "exclude_allergens": [tag]})
            assert ("ALLERGEN_CONFLICT" in reasons) == expected, (dish["id"], tag)


@pytest.mark.skipif(not os.getenv("BASE_URL"), reason="Requires a live test deployment")
def test_profile_diet_cannot_be_relaxed():
    restaurants, dishes, _ = load()
    cities = {r["id"]: r["city"] for r in restaurants if r["is_open"]}
    with httpx.Client(base_url=os.environ["BASE_URL"], timeout=30) as client:
        for diet, kind in [
            ("veg", "egg"),
            ("veg", "nonveg"),
            ("jain", "veg"),
            ("eggetarian", "nonveg"),
        ]:
            dish = next(
                d
                for d in dishes
                if d["restaurant_id"] in cities and d["veg_type"] == kind and not d["jain_friendly"]
            )
            profile = dict(city=cities[dish["restaurant_id"]], diet=diet, allergens=[], budget=5000)
            token = client.post("/api/eval/token", json=profile).raise_for_status().json()["token"]
            client.headers["Authorization"] = "Bearer " + token
            body = {"dish_id": dish["id"], "constraints": {"diet": "nonveg"}}
            response = client.post("/api/cart/items", json=body)
            assert response.status_code == 409 and response.json()["error"] == "DIET_CONFLICT"
            assert not client.get("/api/cart").raise_for_status().json()["lines"]
