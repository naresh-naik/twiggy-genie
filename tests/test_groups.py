import json
import os
from contextlib import closing

import httpx
import pytest

from twiggy.seed import load

URL = os.getenv("BASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Set BASE_URL to a live test service")


def account(profile):
    c = httpx.Client(base_url=URL, timeout=30)
    c.headers["Authorization"] = "Bearer " + c.post("/api/eval/token", json=profile).json()["token"]
    return closing(c)


def test_guest_permissions():
    profile = dict(city="Bengaluru", diet="veg", budget=2000)
    with account(profile) as host, account(profile) as guest:
        host.post("/api/cart/items", json={"dish_id": "D0001"}).raise_for_status()
        proof = host.post("/api/orders/preview").json()["confirmation_id"]
        token = host.post("/api/groups").json()["token"]
        invite = {"token": token}
        menu = guest.post("/api/groups/menu", json=invite).json()
        assert set(menu) == {"restaurant_name", "dishes", "revision"}
        assert all(d["veg_type"] == "veg" for d in menu["dishes"])
        edit = dict(**invite, quantity=1, revision=menu["revision"], dish_id="D0001")
        assert guest.post("/api/groups/add", json=edit | {"dish_id": "D0002"}).status_code == 409
        guest.post("/api/groups/add", json=edit).raise_for_status()
        assert guest.post("/api/groups/add", json=edit).status_code == 409
        assert not guest.get("/api/cart").json()["lines"]
        assert host.get("/api/cart").json()["total"] == 686
        assert host.post("/api/orders", json={"confirmation_id": proof}).status_code == 409
        host.delete("/api/groups").raise_for_status()
        assert guest.post("/api/groups/menu", json=invite).status_code == 404
        token = host.post("/api/groups").json()["token"]
        proof = host.post("/api/orders/preview").json()["confirmation_id"]
        host.post("/api/orders", json={"confirmation_id": proof}).raise_for_status()
        assert guest.post("/api/groups/menu", json={"token": token}).status_code == 404


@pytest.mark.parametrize("case_id", [5, 15, 20, 29, 34])
def test_explicit_recovery(case_id):
    case = load()[2][case_id - 1]
    with account(case["profile"]) as c:

        def turn(text):
            events = [
                json.loads(line) for line in c.post("/api/chat", json={"text": text}).iter_lines()
            ]
            assert events[-1]["type"] == "done"
            return "".join(e.get("text", "") for e in events), [
                e for e in events if e["type"] == "preview"
            ]

        reply, quotes = turn(case["text"])
        assert not quotes and "?" in reply and not c.get("/api/cart").json()["lines"]
        if case_id in (5, 34):
            assert not turn("yes")[1]
            assert not c.get("/api/orders").json()["orders"]
            return
        assert "instead" in reply
        _, quotes = turn("add it")
        quote = quotes[0]
        assert quote["lines"][0]["name"] in reply
        assert quote["total"] <= case["expect"].get("max_total", 500)
        assert quote["lines"][0]["quantity"] == (1 if case_id == 20 else 2)
        assert not c.get("/api/orders").json()["orders"]
        turn("yes")
        assert c.get("/api/orders").json()["orders"][0]["items"] == quote["lines"]
