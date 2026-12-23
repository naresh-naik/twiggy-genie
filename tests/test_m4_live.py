"""Use a synthetic diner on a seeded test deployment. One simulated order is placed."""

import json
import os

import httpx
import pytest

URL = os.getenv("BASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Set BASE_URL to an isolated test service")


def test_genie_conversation():
    with httpx.Client(base_url=URL, timeout=60) as client:
        profile = dict(city="Bengaluru", diet="veg", allergens=["peanut"], budget=1500)
        token = client.post("/api/eval/token", json=profile).raise_for_status().json()["token"]
        client.headers["Authorization"] = "Bearer " + token

        def turn(text, *, approve=False):
            result = client.post("/api/chat", json={"text": text}).raise_for_status()
            events = [json.loads(s) for s in result.iter_lines() if s]
            assert events[-1]["type"] == "done"
            assert "confirmation_id" not in result.text
            tools = [e["name"] for e in events if e["type"] == "tool"]
            reviews = [e for e in events if e["type"] == "preview"]
            reply = "".join(e["text"] for e in events if e["type"] == "text")
            orders = client.get("/api/orders").raise_for_status().json()["orders"]
            cart = client.get("/api/cart").raise_for_status().json()
            print(text, tools, cart["total"], len(orders))
            assert len(orders) == tools.count("place_order") == int(approve)
            if reviews:
                assert len(reviews) == 1 and "preview_order" in tools
                assert reviews[0]["lines"] == cart["lines"]
                assert reviews[0]["total"] == cart["total"]
                assert "yes" in reply.lower()
            return reply, tools, reviews, cart, orders

        for text in ("make it two", "something nice", "Should I get dosa or paneer?"):
            reply, tools, reviews, cart, _ = turn(text)
            assert reply.count("?") == 1 and not reviews and not cart["lines"]
            assert "add_to_cart" not in tools
        turn("yes")
        _, tools, first, _, _ = turn("order spicy paneer")
        assert "search_restaurants" in tools and "add_to_cart" in tools
        original = first[0]["lines"][0]
        assert "paneer" in original["name"].lower() and original["spice_level"] >= 4
        _, _, second, _, _ = turn("make it two")
        doubled = second[0]["lines"][0]
        assert doubled["dish_id"] == original["dish_id"] and doubled["quantity"] == 2
        _, _, third, _, _ = turn("swap the paneer for something less spicy")
        replacement = third[0]["lines"][0]
        assert replacement["dish_id"] != original["dish_id"]
        assert replacement["quantity"] == 2 and replacement["spice_level"] < original["spice_level"]
        print(
            original["name"],
            original["spice_level"],
            replacement["name"],
            replacement["spice_level"],
        )
        for response in ("yes?", "no"):
            turn(response)
            turn("yes")
            _, _, latest, _, _ = turn("review cart")
            assert latest[0]["lines"] == third[0]["lines"]
        _, _, _, cart, orders = turn("yes", approve=True)
        assert not cart["lines"]
        assert orders[0]["items"] == latest[0]["lines"]
        assert orders[0]["total"] == latest[0]["total"]
