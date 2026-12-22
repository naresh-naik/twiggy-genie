#!/usr/bin/env python3
"""Exercise a new simulated order against the running local service."""

import os
import secrets

from playwright.sync_api import expect, sync_playwright


def run():
    with sync_playwright() as pw:
        browser = (
            pw.firefox.launch(executable_path=os.environ["FIREFOX_BIN"])
            if os.getenv("FIREFOX_BIN")
            else pw.chromium.launch(channel="chrome")
        )
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(os.getenv("BASE_URL", "http://127.0.0.1:8000") + "/")
        page.click("#join")
        page.fill("[name=email]", secrets.token_hex(10) + "@example.invalid")
        page.fill("[name=password]", secrets.token_urlsafe(20))
        page.fill("[name=address]", "Test Street")
        page.fill("[name=budget]", "5000")
        page.click("#save")
        expect(page.locator("#account")).to_have_text("Profile")

        def request(text):
            page.fill("#input", text)
            page.click("#send")
            expect(page.locator("#send")).to_be_enabled(timeout=30000)
            print(page.locator("#feed").inner_text()[-350:])

        request("Order a vegetarian dosa")
        expect(page.locator("#count")).to_have_text("1")
        request("make it two")
        expect(page.locator("#count")).to_have_text("2")
        expect(page.locator(".preview .primary").first).to_be_disabled()
        expect(page.locator("#order")).to_be_hidden()
        page.locator(".preview .primary").last.click()
        expect(page.locator("#count")).to_have_text("0", timeout=30000)
        expect(page.locator("#order")).to_be_visible(timeout=12000)
        print(page.locator("#order").inner_text())
        page.once("dialog", lambda d: d.accept())
        page.get_by_text("Cancel order", exact=True).click()
        expect(page.locator("#order")).to_contain_text("cancelled", timeout=12000)
        request("order 10 dosa")
        confirm = page.locator(".preview .primary").last
        confirm.click()
        expect(page.locator("#send")).to_be_enabled(timeout=30000)
        expect(page.locator("#count")).to_have_text("10")
        expect(page.locator("#order")).to_contain_text("cancelled")
        expect(page.locator("#feed")).to_contain_text("Reply yes again")
        confirm.click()
        expect(page.locator("#count")).to_have_text("0", timeout=30000)
        expect(page.locator("#order")).to_contain_text("placed", timeout=12000)
        print("High-value checkout required two separate clicks.")
        assert not errors, errors
        print("Live signup, cart edit, approval and cancellation passed.")
        browser.close()


if __name__ == "__main__":
    run()
