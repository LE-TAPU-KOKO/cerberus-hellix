"""Browser checks for the context study and three independently signed roles."""

import json

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(locale="en-US", viewport={"width": 1400, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8731/?v=0.6")

    def click(label):
        page.get_by_role("button", name=label, exact=True).click(timeout=5000)

    def widths():
        for width in [390, 768, 1024, 1280, 1400]:
            page.set_viewport_size({"width": width, "height": 960})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width

    expect(page.locator(".caseHead")).to_contain_text("payments.api")
    click("Research lab")
    click("Verified context")
    panel = page.locator(".ctxLab")
    expect(panel).to_contain_text("0 / 365")
    click("Synthetic login")
    expect(page.get_by_label("Context history")).to_be_disabled()
    expect(panel).to_contain_text("10 / 180")
    click("Cloud IAM")
    page.get_by_label("Context history").select_option("all")
    expect(panel).to_contain_text("74,482")
    click("Purchases")
    expect(panel).to_contain_text("7,640 / 14,151")
    page.get_by_label("Signed scenario").select_option("mobile")
    expect(panel).to_contain_text("80 / 175")
    with page.expect_download() as info:
        click("Export results")
    assert "transfer" in json.loads(info.value.path().read_text())
    widths()
    page.screenshot(path=".hellix/context.png", full_page=True)
    click("Replay signed login")
    expect(page.locator(".caseHead")).to_contain_text("LOGIN-4")
    expect(page.locator(".decision .status")).to_have_text("Inconclusive")
    detail = page.locator(".signedContext")
    expect(detail).to_contain_text("Device binding mismatch")
    expect(detail).to_contain_text("Three signatures verified")
    widths()
    detail.screenshot(path=".hellix/signed.png")
    page.get_by_text("LOGIN-2", exact=True).first.click(timeout=4000)
    expect(detail).to_contain_text("Score withheld")
    expect(detail).to_contain_text("stale")
    assert not errors, errors
    browser.close()
    print("Passed context study, signed request, stale claim, export and five widths.")
