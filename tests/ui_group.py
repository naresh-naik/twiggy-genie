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
        page = browser.new_page()
        page.add_init_script("""window.SpeechRecognition = class {
          start() { setTimeout(()=>{this.onresult({results:[[{transcript:'order dosa'}]]});this.onend()},10) }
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
    host.click("#mic")
    expect(host.locator("#input")).to_have_value("order dosa")
    expect(host.locator("#count")).to_have_text("0")
    host.click("#send")
    host.click(".listen")
    assert "yes" in host.evaluate("window.spoken")
    host.click("#sharing summary")
    host.click("#share")
    expect(host.locator("#invite")).to_be_visible()
    guest = member(host.input_value("#invite"), True)
    guest.locator("#menu button").first.click()
    expect(guest.locator("#groupNotice")).to_contain_text("Added", timeout=12000)
    host.click("#refresh")
    expect(host.locator("#count")).to_have_text("2", timeout=10000)
    expect(host.locator(".preview .primary")).to_be_disabled()
    host.click("#revoke")
    expect(host.locator("#shareStatus")).to_contain_text("revoked")
    guest.click("#retry")
    expect(guest.locator("#groupNotice")).to_contain_text("Inactive")
    browser.close()
    print("Speech event simulation, host approval invalidation and guest isolation passed")
