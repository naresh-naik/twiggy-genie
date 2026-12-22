#!/usr/bin/env python3
"""Offline browser checks. Run with python tests/ui_smoke.py."""

import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def run():
    root = Path(__file__).resolve().parents[1] / "static"
    with sync_playwright() as pw:
        browser = (
            pw.firefox.launch(executable_path=os.environ["FIREFOX_BIN"])
            if os.getenv("FIREFOX_BIN")
            else pw.chromium.launch(channel="chrome")
        )
        for width in (390, 1280):
            signed = False
            errors = []
            page = browser.new_page(viewport={"width": width, "height": 800})
            page.on("pageerror", lambda err, errors=errors: errors.append(str(err)))

            def handle(route):
                nonlocal signed
                path = route.request.url.split("127.0.0.1:18755/")[1]
                if not path or path.startswith("static/"):
                    return route.fulfill(path=root / (path.split("/")[-1] or "index.html"))
                if path == "api/orders/events":
                    return route.fulfill(
                        content_type="text/event-stream", body='data: {"orders":[]}\n\n'
                    )
                if path == "api/cart":
                    return route.fulfill(json={"lines": [], "total": 0})
                if path == "api/login":
                    signed = True
                if path == "api/chat":
                    event = {
                        "type": "preview",
                        "lines": [{"quantity": 1, "name": "<img>", "price": 120, "spice_level": 2}],
                        "restaurant_name": "Kitchen",
                        "total": 120,
                        "eta_minutes": 20,
                    }
                    return route.fulfill(
                        body=json.dumps(event)
                        + "\n"
                        + json.dumps({"type": "text", "text": "Ready?"})
                    )
                route.fulfill(
                    status=200 if signed else 401,
                    json={
                        "diet": "veg",
                        "allergens": [],
                        "budget": 300,
                        "city": "Pune",
                        "address": "ABC",
                    },
                )

            page.route("**/*", handle)
            page.goto("http://127.0.0.1:18755/")
            page.wait_for_selector("#suggestions button")
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            page.locator("#suggestions button").first.click()
            page.fill("[name=email]", "test@example.com")
            page.fill("[name=password]", "password")
            page.click("#save")
            page.wait_for_selector("#modal", state="hidden")
            page.click("#send")
            page.wait_for_selector(".preview", timeout=3000)
            assert page.locator(".preview img").count() == 0
            assert page.locator(".preview").inner_text().find("<img>") >= 0
            assert not errors, errors
            page.close()
            print(width, "passed")
        browser.close()


if __name__ == "__main__":
    run()
