"""Every meal-time idea must lead to a dish that this city and diet can order."""

import json
import os
import secrets

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("BASE_URL", "http://127.0.0.1:8000")
CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]
PERIODS = {0: "Breakfast", 6: "Lunch", 11: "Snack", 15: "Dinner", 20: "Late night"}

checked = 0
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    for city in CITIES:
        for diet in ("veg", "jain"):
            context = browser.new_context()
            account = {
                "email": secrets.token_hex(10) + "@example.invalid",
                "password": secrets.token_urlsafe(18),
                "profile": {"city": city, "diet": diet, "budget": 500},
            }
            token = context.request.post(BASE + "/api/signup", data=account).json()["token"]
            context.add_init_script(f"localStorage.setItem('twiggy', {json.dumps(token)})")
            auth = {"Authorization": "Bearer " + token}
            page = context.new_page()
            with page.expect_response(lambda r: r.url.endswith("/api/restaurants")):
                page.goto(BASE)
            expect(page.locator("#sharing")).to_be_visible()
            chip = page.locator("#suggestions button").last
            for utc, period in PERIODS.items():
                page.clock.set_fixed_time(f"2026-01-01T{utc:02d}:00:00Z")
                page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                expect(chip).to_contain_text(period)
                idea = chip.inner_text().split(" · ")[1]
                reply = context.request.post(
                    BASE + "/api/chat", data={"text": "Suggest " + idea}, headers=auth
                )
                text = "".join(json.loads(x).get("text", "") for x in reply.text().splitlines())
                assert "One option" in text, (city, diet, period, idea, text)
                checked += 1
            context.close()
    browser.close()
print(f"{checked} meal-time ideas led to an orderable dish")
