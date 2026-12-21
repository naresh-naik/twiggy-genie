"""Check five public GitHub Pages replays on a phone and desktop viewport."""

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    for width in [390, 1280]:
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.goto("https://naresh-naik.github.io/twiggy-genie/")
        tabs = page.locator("#tabs button")
        expect(tabs).to_have_count(5, timeout=10000)
        for i in range(5):
            tabs.nth(i).click()
            for _ in range(5):
                assert page.evaluate("document.body.scrollWidth <= innerWidth")
                if "Replay" in page.inner_text("#next"):
                    break
                page.click("#next")
            assert (
                page.inner_text("#status")
                == ["CANCELLED", "PLACED", "PLACED", "PLACED", "No order placed"][i]
            )
            page.click("#next")
            assert page.is_disabled("#prev")
        print(width, "passed")
    browser.close()
