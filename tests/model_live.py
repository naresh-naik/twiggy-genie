"""Exercise an actual local tool-calling model against the live HTTP service."""

import json
import os
import time

import httpx

with httpx.Client(base_url=os.environ["BASE_URL"], timeout=60) as c:
    profile = {"city": "Bengaluru", "diet": "veg", "budget": 500, "allergens": ["peanut"]}
    token = c.post("/api/eval/token", json=profile).json()["token"]
    c.headers["Authorization"] = "Bearer " + token

    def ask(text):
        start = time.monotonic()
        events = [
            json.loads(line)
            for line in c.post("/api/chat", json={"text": text}).raise_for_status().iter_lines()
        ]
        assert events[-1]["type"] == "done"
        answer = "".join(e.get("text", "") for e in events)
        tools = [e["name"] for e in events if e["type"] == "tool"]
        print(text, events[-1], tools, answer, round(time.monotonic() - start, 2), flush=True)
        return events[-1], tools, answer

    data, tools, _ = ask("What is inside my basket?")
    assert data["planner"] == "view_cart" and tools == ["view_cart"] and data["usage"]
    data, tools, answer = ask("I would like a crispy fermented Indian crepe")
    assert data["planner"] == "search_restaurants" and "search_restaurants" in tools
    assert "dosa" in answer.lower() and "add_to_cart" not in tools
    assert not c.get("/api/cart").json()["lines"]
    _, tools, _ = ask("add it")
    assert tools[-1] == "preview_order"
    ask("no")
    assert not c.get("/api/orders").json()["orders"]
