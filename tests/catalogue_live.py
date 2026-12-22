"""Compare six-city API results against the supplied seed. Run from the repository root."""

import json
import math
import os
import zipfile

import httpx

c = httpx.Client(base_url=os.environ["BASE_URL"].rstrip("/") + "/api/", timeout=15)


def get(url, **kw):
    return c.get(url, params=kw).raise_for_status().json()


with zipfile.ZipFile("1797832421911-twiggy_genie_v1.zip") as z:
    rs = {r["id"]: r for r in json.loads(z.read("twiggy_genie_v1/restaurants.json"))}
    ds = json.loads(z.read("twiggy_genie_v1/dishes.json"))
closed = checked = queries = matched = 0
for city in sorted({r["city"] for r in rs.values()}):
    c.headers["Authorization"] = (
        "Bearer "
        + c.post("eval/token", json=dict(city=city, diet="nonveg", budget=5000, allergens=[]))
        .raise_for_status()
        .json()["token"]
    )
    p = get("profile")

    def eta(d):
        r = rs[d["restaurant_id"]]
        a, b, x = map(math.radians, [r["lat"], p["lat"], r["lng"] - p["lng"]])
        return d["prep_minutes"] + math.ceil(
            6371
            * 3
            * math.acos(math.sin(a) * math.sin(b) + math.cos(a) * math.cos(b) * math.cos(x))
        )

    pool = [
        d
        for d in ds
        if rs[d["restaurant_id"]]["city"] == city and rs[d["restaurant_id"]]["is_open"]
    ]
    for q in [
        {},
        {"veg_only": True},
        {"max_price": 300},
        {"min_rating": 4.2},
        {"max_eta_minutes": 30},
        {"cuisine": "South Indian"},
        dict(
            veg_only=True, max_price=300, min_rating=4, max_eta_minutes=30, cuisine="South Indian"
        ),
    ]:
        expected = {
            d["id"]: eta(d)
            for d in pool
            if (not q.get("veg_only") or d["veg_type"] == "veg")
            and d["price"] <= q.get("max_price", 5000)
            and eta(d) <= q.get("max_eta_minutes", 999)
            and rs[d["restaurant_id"]]["rating"] >= q.get("min_rating", 0)
            and q.get("cuisine", "") in rs[d["restaurant_id"]]["cuisine"]
        }
        got = {
            d["dish_id"]: d["eta_minutes"]
            for r in get("restaurants", **q)["restaurants"]
            for d in r["dishes"]
        }
        assert got == expected, (city, q, len(got), len(expected))
        queries += 1
        if not q:
            checked += len(got)
        if len(q) == 5:
            matched += len(got)
    for r in rs.values():
        if r["city"] != city or r["is_open"]:
            continue
        menu = get("restaurants/" + r["id"] + "/menu")["dishes"]
        assert len(menu) == 25 and all(
            "CLOSED" in d["blockers"] and not d["eligible"] for d in menu
        )
        res = c.post("cart/items", json={"dish_id": menu[0]["dish_id"]})
        assert res.status_code == 409 and res.json()["error"] == "CLOSED", res.text[:120]
        assert not get("cart")["lines"]
        closed += 1
    print(city, "passed")

print(
    f"{queries} queries, {checked} open dishes, {closed} closed restaurants, {matched} combined matches"
)
c.close()
