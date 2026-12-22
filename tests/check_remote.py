"""Check a Twiggy test deployment from outside its host without a GitHub session."""

import asyncio
import os
from urllib.parse import urlsplit

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def verify(base):
    origin = urlsplit(base)
    if origin.scheme != "https" and origin.hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Use an HTTPS URL for public checks")
    async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
        health = await client.get(base + "/health")
        if health.status_code != 200 or "application/json" not in health.headers.get(
            "content-type", ""
        ):
            raise SystemExit(
                f"Health failed (HTTP {health.status_code}). Check port visibility and service startup."
            )
        if health.json().get("ok") is not True:
            raise SystemExit("Unexpected health response")
        url = base + "/mcp"
        if (await client.post(url, json={})).status_code != 401:
            raise SystemExit("Expected HTTP 401 without a bearer token")
        profile = {"diet": "veg", "city": "Bengaluru", "budget": 500, "allergens": ["peanut"]}
        response = await client.post(base + "/api/eval/token", json=profile)
        token = response.raise_for_status().json()["token"]
        client.headers["Authorization"] = "Bearer " + token
        async with streamable_http_client(url, http_client=client) as (rx, tx, _):
            async with ClientSession(rx, tx) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                if {t.name for t in tools} != TOOLS or not all(
                    t.inputSchema and t.outputSchema for t in tools
                ):
                    raise SystemExit("Missing tools or schemas")
                cart = await session.call_tool("view_cart", {})
                if cart.isError or (cart.structuredContent or {}).get("lines") != []:
                    raise SystemExit("Fresh user did not receive an empty cart")
    print(
        "Passed health, anonymous rejection, eval token, eight typed tools and authenticated cart read."
    )


if __name__ == "__main__":
    asyncio.run(verify(os.environ["BASE_URL"].rstrip("/")))
