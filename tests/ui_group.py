"""Two isolated browser accounts and simulated Web Speech events."""

import os
import secrets

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = (
        pw.firefox.launch(executable_path=os.environ["FIREFOX_BIN"])
        if os.getenv("FIREFOX_BIN")
        else pw.chromium.launch(channel="chrome")
    )

    def member(url, guest=False):
        page = browser.new_page(bypass_csp=True)  # wait_for_function evaluates a string
        page.add_init_script("""window.SpeechRecognition = class {
          start() { setTimeout(()=>{this.onresult({results:[[{transcript:this.lang==='hi-IN'?'मुझे एक डोसा चाहिए':'order dosa'}]]});this.onend()},10) }
        };
        window.speechSynthesis.speak = u=>window.spoken=u.text;""")
        page.goto(url)
        page.click("#alternate" if guest else "#join")
        page.fill("[name=email]", secrets.token_hex(12) + "@example.invalid")
        page.fill("[name=password]", secrets.token_urlsafe(18))
        page.fill("[name=address]", "Demo")
        page.fill("[name=budget]", "1500")
        page.click("#save")
        expect(page.locator("#account")).to_have_text("Profile", timeout=15000)
        return page

    host = member(os.getenv("BASE_URL", "http://127.0.0.1:8000"))
    for utc, label in [
        (0, "Breakfast"),
        (6, "Lunch"),
        (11, "Snack"),
        (15, "Dinner"),
        (20, "Late night"),
    ]:
        host.clock.set_fixed_time(f"2026-01-01T{utc:02d}:00:00Z")
        host.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(host.locator("#suggestions button").last).to_contain_text(label)
    host.select_option("#language", "hi-IN")
    host.check("#autoSpeak")
    host.click("#mic")
    expect(host.locator("#input")).to_have_value("मुझे एक डोसा चाहिए")
    expect(host.locator("#count")).to_have_text("0")
    host.click("#send")
    host.wait_for_function("window.spoken?.includes('yes')")
    host.click("#quiet")
    expect(host.locator("#quiet")).to_be_hidden()
    host.click(".listen")
    assert "yes" in host.evaluate("window.spoken")
    host.click("#sharing summary")
    host.click("#share")
    expect(host.locator("#invite")).to_be_visible()
    guest = member(host.input_value("#invite"), True)
    option = guest.locator("#menu .row").filter(has=guest.locator('option[value="2"]')).first
    option.locator("select").select_option("2")
    option.locator("button").click()
    expect(guest.locator("#groupNotice")).to_contain_text("Added", timeout=12000)
    host.click("#refresh")
    expect(host.locator("#count")).to_have_text("3", timeout=10000)
    expect(host.locator(".preview .primary")).to_be_disabled()
    host.click("#revoke")
    expect(host.locator("#shareStatus")).to_contain_text("revoked")
    guest.click("#retry")
    expect(guest.locator("#groupNotice")).to_contain_text("Inactive")
    browser.close()
    print("Speech event simulation, host approval invalidation and guest isolation passed")
