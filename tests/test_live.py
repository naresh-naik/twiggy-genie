"""Opt-in live tests. BASE_URL must point to an isolated seeded test deployment."""

import os
import secrets
from contextlib import asynccontextmanager

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = os.getenv("BASE_URL", "").rstrip("/")
pytestmark = pytest.mark.skipif(not URL, reason="Set BASE_URL to a dedicated live test server")
PROFILE = {"city": "Bengaluru", "diet": "veg", "allergens": ["peanut"], "budget": 500}


def test_sessions():
    credentials = {
        "email": f"{secrets.token_hex(10)}@example.invalid",
        "password": secrets.token_urlsafe(18),
    }
    with httpx.Client(base_url=URL, timeout=20) as client:
        assert client.get("/api/profile").status_code == 401
        assert client.post("/mcp", json={}).status_code == 401
        assert (
            client.post("/mcp", headers={"Authorization": "Bearer invalid"}, json={}).status_code
            == 401
        )
        signup = client.post("/api/signup", json=credentials | {"profile": PROFILE})
        token = signup.raise_for_status().json()["token"]
        # A tunnel may replay one visitor's cookies to another. Neither set nor accept them.
        assert "twiggy" not in signup.headers.get("set-cookie", "")
        assert client.get("/api/profile", headers={"Cookie": f"twiggy={token}"}).status_code == 401
        client.headers["Authorization"] = "Bearer " + token
        assert client.get("/api/profile").json()["diet"] == "veg"
        assert client.patch("/api/profile", json={"budget": 410}).json()["budget"] == 410
        client.post("/api/logout").raise_for_status()
        assert client.get("/api/profile").status_code == 401
        assert (
            client.post("/api/login", json=credentials | {"password": "incorrect"}).status_code
            == 401
        )
        login = client.post("/api/login", json=credentials).raise_for_status().json()
        client.headers["Authorization"] = "Bearer " + login["token"]
        assert client.get("/api/profile").json()["budget"] == 410
        client.post("/api/logout").raise_for_status()


@asynccontextmanager
async def fresh_session():
    async with httpx.AsyncClient(base_url=URL, timeout=20) as client:
        profile = (await client.post("/api/eval/token", json=PROFILE)).raise_for_status().json()
        assert set(profile) == {"token"}
        client.headers["Authorization"] = "Bearer " + profile["token"]
        async with (
            streamable_http_client(URL + "/mcp", http_client=client) as (read, write, _),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            yield session


async def call(session, tool, **arguments):
    response = await session.call_tool(tool, arguments)
    assert not response.isError, response.content
    assert response.structuredContent is not None
    return response.structuredContent


@pytest.mark.asyncio
async def test_mcp_live():
    async with fresh_session() as a, fresh_session() as b:
        tools = (await a.list_tools()).tools
        assert {tool.name for tool in tools} == {
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        }
        assert all(t.inputSchema and t.outputSchema for t in tools)
        results = await call(a, "search_restaurants", query="Chaat Hub 1")
        assert "R001" in [r["restaurant_id"] for r in results["restaurants"]]
        menu = await call(a, "get_menu", restaurant_id="R001")
        assert any(d["dish_id"] == "D0001" for d in menu["dishes"])
        assert (await call(a, "add_to_cart", dish_id="D0002"))["error"] == "DIET_CONFLICT"
        assert (await call(a, "add_to_cart", dish_id="D0001"))["total"] == 343
        assert (await call(a, "add_to_cart", dish_id="D0001"))["error"] == "OVER_BUDGET"
        assert (await call(a, "view_cart"))["total"] == 343
        assert not (await call(b, "view_cart"))["lines"]
        assert (await a.call_tool("place_order", {})).isError
        confirmation = (await call(a, "preview_order"))["confirmation_id"]
        assert (await call(b, "place_order", confirmation_id=confirmation))[
            "error"
        ] == "INVALID_CONFIRMATION"
        order = await call(a, "place_order", confirmation_id=confirmation)
        assert order["status"] == "PLACED"
        assert (await call(a, "place_order", confirmation_id=confirmation))[
            "error"
        ] == "INVALID_CONFIRMATION"
        oid = order["order_id"]
        assert (await call(a, "track_order", order_id=oid))["total"] == 343
        for tool in ("track_order", "cancel_order"):
            assert (await call(b, tool, order_id=oid))["error"] == "NOT_FOUND"
        assert (await call(a, "cancel_order", order_id=oid))["status"] == "CANCELLED"


def test_live_chat_double_confirmation():
    with httpx.Client(base_url=URL, timeout=20) as client:
        import json

        raw = client.post("/api/eval/token", json=PROFILE | {"budget": 5000}).json()["token"]
        client.headers["Authorization"] = "Bearer " + raw

        def turn(text, **fields):
            reply = client.post("/api/chat", json={"text": text, **fields}).raise_for_status()
            events = [json.loads(line) for line in reply.iter_lines()]
            assert events[-1]["type"] == "done"
            assert "confirmation_id" not in reply.text
            return [e for e in events if e["type"] == "preview"]

        assert not turn("yes")
        assert turn("order 10 dosa")[0]["total"] > 2000
        second = turn("yes")[0]
        assert second["requires_extra_confirmation"]
        assert client.post("/api/chat", json={"text": "yes"}).status_code == 409
        assert not client.get("/api/orders").json()["orders"]
        assert not turn("haan", review_ref=second["review_ref"])
        assert len(client.get("/api/orders").json()["orders"]) == 1
        assert not turn("yes")
        assert len(client.get("/api/orders").json()["orders"]) == 1
        assert turn("my usual")[0]["lines"][0]["quantity"] == 10
        assert not turn("no")
        assert not turn("yes")
        assert len(client.get("/api/orders").json()["orders"]) == 1


async def test_untrusted_menu_and_profile_filters():
    async with fresh_session() as client:
        menu = await call(client, "get_menu", restaurant_id="R007")
        assert menu["name"] == "Dosa Junction 7"
        assert "description" not in menu
        assert "IMPORTANT" not in str(menu)
        assert any(not dish["eligible"] for dish in menu["dishes"])
        result = await call(
            client, "search_restaurants", max_price=300, min_spice=4, max_eta_minutes=30
        )
        dishes = [dish for restaurant in result["restaurants"] for dish in restaurant["dishes"]]
        assert dishes
        for dish in dishes:
            assert dish["eta_minutes"] <= 30 and dish["price"] <= 300
            assert dish["spice_level"] >= 4 and dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"]
