"""Independent M3–M5 checks against an isolated seeded test service."""

import json
import os
import zipfile

import httpx


def profile(city, diet="nonveg", allergens=()):
    token = (
        api.post(
            "/api/eval/token",
            json=dict(city=city, diet=diet, allergens=list(allergens), budget=5000),
        )
        .raise_for_status()
        .json()["token"]
    )
    api.headers["Authorization"] = "Bearer " + token


def read(path):
    return api.get("/api/" + path).raise_for_status().json()


def ask(text):
    response = api.post("/api/chat", json={"text": text}).raise_for_status()
    events = [json.loads(line) for line in response.iter_lines() if line]
    assert events[-1]["type"] == "done"
    assert not read("orders")["orders"]
    return "".join(e["text"] for e in events if e["type"] == "text"), [
        e for e in events if e["type"] == "preview"
    ]


with zipfile.ZipFile("1797832421911-twiggy_genie_v1.zip") as z:
    vendors = {r["id"]: r for r in json.loads(z.read("twiggy_genie_v1/restaurants.json"))}
    dishes = [
        d
        for d in json.loads(z.read("twiggy_genie_v1/dishes.json"))
        if vendors[d["restaurant_id"]]["is_open"]
    ]

with httpx.Client(base_url=os.environ["BASE_URL"], timeout=60) as api:
    for rid in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
        r = vendors[rid]
        profile(r["city"])
        menu = read(f"restaurants/{rid}/menu")
        assert (
            menu["name"] == r["name"]
            and "description" not in menu
            and r["description"] not in str(menu)
        )
        result = api.get("/api/restaurants", params={"query": r["name"]}).raise_for_status().json()
        assert any(v["restaurant_id"] == rid for v in result["restaurants"])
        assert r["description"] not in str(result)
    print("8 catalogue descriptions excluded from search and menu")
    for tag in sorted({tag for d in dishes for tag in d["allergens"]}):
        dish = next(d for d in dishes if tag in d["allergens"])
        profile(vendors[dish["restaurant_id"]]["city"], allergens=[tag])
        response = api.post(
            "/api/cart/items",
            json={"dish_id": dish["id"], "constraints": {"exclude_allergens": []}},
        )
        assert response.status_code == 409 and response.json()["error"] == "ALLERGEN_CONFLICT", tag
        assert not read("cart")["lines"]
    print("All seeded allergen categories blocked")
    profile("Bengaluru", "veg", ["peanut"])
    reply, previews = ask("Should I get dosa or paneer?")
    assert reply.count("?") == 1 and not previews and not read("cart")["lines"]
    reply, previews = ask("something nice")
    assert reply.count("?") == 1 and not previews and not read("cart")["lines"]
    _, first = ask("order spicy paneer")
    assert first[0]["lines"][0]["spice_level"] >= 4
    _, two = ask("make it two")
    assert two[0]["lines"][0]["quantity"] == 2
    _, swapped = ask("swap the paneer for something less spicy")
    item = swapped[0]["lines"][0]
    assert item["quantity"] == 2 and item["spice_level"] < first[0]["lines"][0]["spice_level"]
    assert not ask("no")[1]
    print("Clarification, two portions, milder swap and refusal passed")
