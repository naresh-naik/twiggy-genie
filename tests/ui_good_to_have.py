"""Check the chat UI with one simulated order. Allow three minutes for delivery."""

import os
import secrets
import time

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page()
    email = secrets.token_hex(10) + "@example.invalid"
    password = secrets.token_urlsafe(20)
    streams, polls, errors = [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def observe(response):
        if response.url.endswith("/api/orders/events"):
            streams.append(response.headers.get("content-type", ""))
        if response.url.endswith("/api/orders"):
            polls.append(response.status)

    page.on("response", observe)
    page.goto(os.environ["BASE_URL"])
    page.click("#join")
    page.fill("[name=email]", email)
    page.fill("[name=password]", password)
    page.fill("[name=address]", "Test Street")
    page.fill("[name=budget]", "1500")
    page.click("#save")
    expect(page.locator("#account")).to_have_text("Profile", timeout=15000)

    def send(text):
        page.fill("#input", text)
        page.click("#send")
        expect(page.locator("#send")).to_be_enabled(timeout=30000)

    send("order two dosa")
    traces = page.locator("#feed .trace").all_text_contents()
    print("G1", traces, flush=True)
    for tool in ["view cart", "search restaurants", "add to cart", "preview order"]:
        assert any(tool in line for line in traces)
    preview = page.locator(".preview").last.inner_text()
    expect(page.locator("#count")).to_have_text("2")
    start = time.monotonic()
    send("yes")
    expect(page.locator("#order")).to_contain_text("placed", timeout=10000)
    for status in ("accepted", "preparing", "out for delivery", "delivered"):
        expect(page.locator("#feed .trace").filter(has_text="Order " + status)).to_have_count(
            1, timeout=80000
        )
        expect(page.locator("#order")).to_contain_text(status)
        print("G3", status, round(time.monotonic() - start, 1), flush=True)
    assert streams and all(t.startswith("text/event-stream") for t in streams) and not polls
    print("SSE verified without polling", flush=True)
    page.click("#account")
    # Signing out reloads the page. Wait until its script has attached the handlers.
    with page.expect_response(lambda r: r.url.endswith("/api/profile") and r.status == 401):
        page.click("#alternate")
    expect(page.locator("#join")).to_be_visible(timeout=10000)
    page.click("#account")
    page.fill("[name=email]", email)
    page.fill("[name=password]", password)
    page.click("#save")
    expect(page.locator("#account")).to_have_text("Profile", timeout=15000)
    chip = page.locator("#usual")
    expect(chip).to_be_visible(timeout=10000)
    assert "Your usual from" in chip.inner_text() and "2 ×" in chip.inner_text()
    if shot := os.getenv("SHOT"):
        page.screenshot(path=shot)
    chip.click()
    expect(page.locator(".preview")).to_have_count(1, timeout=30000)
    expect(page.locator("#send")).to_be_enabled(timeout=30000)
    expect(page.locator("#count")).to_have_text("2")
    assert page.locator(".preview").last.inner_text() == preview
    assert not any("place order" in t for t in page.locator("#feed .trace").all_text_contents())
    print("G2 identical restaurant, items, quantity and quote after signing back in", flush=True)
    send("no")
    assert not errors, errors
    browser.close()
