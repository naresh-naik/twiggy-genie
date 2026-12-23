"""Black-box regression tests. Use an isolated, seeded server."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import httpx
import pytest

URL = os.getenv("BASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Requires a live test server")


@pytest.fixture
def diner():
    with httpx.Client(base_url=URL, timeout=25) as client:
        token = client.post(
            "/api/eval/token", json={"city": "Bengaluru", "diet": "veg", "budget": 5000}
        ).json()["token"]
        client.headers["Authorization"] = "Bearer " + token
        yield client


def say(client, text, *, racing=False, **kw):
    r = client.post("/api/chat", json={"text": text}, **kw)
    if r.status_code == 409:
        return []
    r.raise_for_status()
    events = [json.loads(s) for s in r.iter_lines()]
    # Both requests can pass the HTTP lock check before either stream starts.
    if racing and events == [
        {"type": "error", "message": "The review changed. Please preview again."}
    ]:
        return []
    assert events[-1]["type"] == "done"
    return [e for e in events if e["type"] == "preview"]


def orders(client):
    return client.get("/api/orders").json()["orders"]


def test_overlapping_approvals(diner):
    assert say(diner, "order 10 dosa")[0]["requires_extra_confirmation"]
    barrier = Barrier(2)

    def approve(_):
        barrier.wait(timeout=5)
        return say(diner, "yes", racing=True)

    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(approve, range(2)))
    assert sum(map(len, replies)) == 1
    assert not orders(diner)
    second = next(reply[0] for reply in replies if reply)
    assert diner.post("/api/chat", json={"text": "yes"}).status_code == 409
    assert not orders(diner)
    diner.post(
        "/api/chat", json={"text": "yes", "review_ref": second["review_ref"]}
    ).raise_for_status()
    assert len(orders(diner)) == 1


def test_separate_sessions(diner):
    other = diner.post("/api/token").json()["token"]
    assert say(diner, "order dosa")
    say(diner, "yes", headers={"Authorization": "Bearer " + other})
    assert not orders(diner)


@pytest.mark.parametrize("reply", ["yes?", "yes??", "yes please?", "no", "cancel", "not yet"])
def test_uncertain_or_negative(diner, reply):
    assert say(diner, "order dosa")
    say(diner, reply)
    assert not orders(diner)


@pytest.mark.parametrize(
    "text",
    [
        "order -2 dosa",
        "order 1.5 dosa",
        "order 0 dosa",
        "order dosa without sesame",
        "order 2 dosa under ₹100",
    ],
)
def test_invalid_or_impossible(diner, text):
    assert not say(diner, text)
    assert not diner.get("/api/cart").json()["lines"]


def test_profile_change_during_preview(diner):
    assert say(diner, "order dosa")
    diner.patch("/api/profile", json={"budget": 50}).raise_for_status()
    say(diner, "yes")
    assert not orders(diner)
    assert "OVER_BUDGET" in diner.get("/api/cart").json()["blockers"]


@pytest.mark.parametrize(
    "phrase,excluded",
    [
        ("without peanuts & dairy", ["dairy", "peanut"]),
        ("without dairy/soy", ["dairy", "soy"]),
        ("no peanuts and no dairy", ["dairy", "peanut"]),
        ("without peanuts, dairy and soy", ["dairy", "peanut", "soy"]),
    ],
)
def test_grouped_allergens(phrase, excluded):
    from twiggy.genie import parse

    assert parse("dosa " + phrase)[0]["exclude_allergens"] == excluded


def test_stale_tab(diner):
    first = say(diner, "order dosa")[0]
    second = say(diner, "make it two")[0]
    assert first["review_ref"] != second["review_ref"]
    stale = diner.post("/api/chat", json={"text": "yes", "review_ref": first["review_ref"]})
    assert stale.status_code == 409
    # The web app sends an empty reference when no review is on screen.
    blank = diner.post("/api/chat", json={"text": "yes", "review_ref": ""})
    assert blank.status_code == 409
    assert not orders(diner)
    accepted = diner.post("/api/chat", json={"text": "yes", "review_ref": second["review_ref"]})
    accepted.raise_for_status()
    assert orders(diner)[0]["items"][0]["quantity"] == 2


def test_guest_avoidance_persists_after_join(diner):
    diner.post("/api/cart/items", json={"dish_id": "D0001"}).raise_for_status()
    token = diner.post("/api/groups").json()["token"]
    with httpx.Client(base_url=URL) as guest:
        user = guest.post(
            "/api/eval/token", json={"city": "Bengaluru", "diet": "veg", "allergens": ["tree_nut"]}
        ).json()
        guest.headers["Authorization"] = "Bearer " + user["token"]
        menu = guest.post("/api/groups/menu", json={"token": token}).json()
        assert all("tree_nut" not in item["allergens"] for item in menu["dishes"])
        addition = {"token": token, "revision": menu["revision"], "quantity": 1, "dish_id": "D0003"}
        assert guest.post("/api/groups/add", json=addition).status_code == 409
        guest.post("/api/groups/add", json=addition | {"dish_id": "D0001"}).raise_for_status()
    assert (
        diner.post("/api/cart/items", json={"dish_id": "D0003"}).json()["error"]
        == "ALLERGEN_CONFLICT"
    )
    assert diner.get("/api/cart").json()["total"] == 686


def test_no_approval_after_edit_from_another_tab(diner):
    original = say(diner, "order dosa")[0]
    item = original["lines"][0]["dish_id"]
    diner.post(
        "/api/cart/items", json={"dish_id": item, "operation": "set", "quantity": 2}
    ).raise_for_status()
    say(diner, "yes")
    assert not orders(diner)
    assert diner.get("/api/cart").json()["lines"][0]["quantity"] == 2
