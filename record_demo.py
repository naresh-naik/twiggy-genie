"""Record synthetic local turns for the public, read-only GitHub Pages walkthrough."""

import json
import re
import sys
from pathlib import Path

import httpx

scenarios = [
    ("Edit a meal", "Bengaluru", "veg", 1200, ["order dosa", "make it two", "yes", "cancel order"]),
    (
        "Avoid peanuts",
        "Bengaluru",
        "veg",
        500,
        ["order something spicy under ₹300 in 30 minutes, no peanuts", "yes"],
    ),
    ("Approve twice", "Bengaluru", "veg", 5000, ["order 10 dosa", "yes", "haan"]),
    ("Choose an alternative", "Delhi", "nonveg", 500, ["chicken biryani for two", "add it", "yes"]),
    (
        "Clarify first",
        "Bengaluru",
        "veg",
        500,
        ["make it two", "veg dosa 300 ke andar bina moongfali", "no"],
    ),
]
records = []
for title, city, diet, budget, turns in scenarios:
    sample = {
        "title": title,
        "profile": f"{city} · {diet} · ₹{budget} limit · No peanuts",
        "turns": [],
    }
    with httpx.Client(base_url=sys.argv[1], timeout=30) as client:
        raw = client.post(
            "/api/eval/token", json=dict(city=city, diet=diet, budget=budget, allergens=["peanut"])
        ).json()["token"]
        client.headers["Authorization"] = "Bearer " + raw
        for turn in turns:
            events = [
                json.loads(line)
                for line in client.post("/api/chat", json={"text": turn}).iter_lines()
            ]
            assert events[-1]["type"] == "done"
            cart = client.get("/api/cart").json()
            orders = client.get("/api/orders").json()["orders"]
            answer = "".join(e.get("text", "") for e in events)
            sample["turns"].append(
                dict(
                    prompt=turn,
                    answer=re.sub(r"[a-f0-9]{24}", "• demo", answer),
                    tools=[e["name"] for e in events if e["type"] == "tool"],
                    lines=[
                        f"{line['quantity']} × {line['name']} · ₹{line['line_total']}"
                        for line in cart["lines"]
                    ],
                    restaurant=cart["restaurant_name"],
                    total=cart["total"],
                    status=orders[0]["status"] if orders else "No order placed",
                )
            )
    records.append(sample)
Path("docs/turns.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
